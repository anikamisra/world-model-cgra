"""DreamerV3's workload, measured from its own code: parameters per module, and MACs of acting,
imagination and one training step (forward and backward).

Everything is read off DreamerV3 (third_party/dreamerv3 @ e01491f, size1m + dmc_proprio, walker-walk
spaces, float32):
  * parameters: nj.init of Agent.loss, grouped by module, and marked by the phase that needs them
    (acting, imagination, training only);
  * MACs: jax.make_jaxpr of the function, dead code removed (as XLA does), summing dot_general
    sizes, with scan bodies multiplied by their trip count, and each dot_general attributed to the agent.py / rssm.py source line that
    issued it (so the training step splits into world model, imagination, actor-critic);
  * training: jax.grad of Agent.loss at the default batch (16 x 64), which includes the backward
    pass. The optimizer (AGC + LaProp) is elementwise over the parameters and is listed separately.
  * how often each runs per environment step, from configs.yaml (envs, train_ratio).

Usage: python -m fullstep.eval.workload -> fullstep/results/workload.{json,md}
"""
import collections
import json
import os
import pathlib
import re
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[2]
RESULTS = REPO / 'fullstep' / 'results'
os.environ.setdefault('JAX_PLATFORMS', 'cpu')
os.environ.setdefault('MUJOCO_GL', 'disable')
DV3 = REPO / 'third_party' / 'dreamerv3'
if str(DV3) not in sys.path:
  sys.path.insert(0, str(DV3))

from fullstep.eval.kernel_inventory import ACT_DIM, OBS_SHAPES, line_text  # noqa: E402

PHASE_OF_PREFIX = [
    # (parameter name regex, module label, needed for)
    (r'^enc/', 'encoder (MLP)', 'acting'),
    (r'^dyn/(dynin\d|dynin\dnorm|dynhid\d|dynhid\dnorm|dyngru)/', 'RSSM sequence model (_core)', 'acting'),
    (r'^dyn/(obs\d|obs\dnorm|obslogit)/', 'RSSM posterior (encoder head)', 'acting'),
    (r'^dyn/(prior\d|prior\dnorm|priorlogit)/', 'RSSM prior (dynamics predictor)', 'imagination'),
    (r'^pol/', 'actor', 'acting'),
    (r'^dec/', 'decoder', 'training only'),
    (r'^rew/', 'reward head', 'training only'),
    (r'^con/', 'continue head', 'training only'),
    (r'^val/', 'critic', 'training only'),
    (r'^slowval/', 'slow critic (EMA of critic)', 'training only'),
    (r'^(retnorm|valnorm|advnorm)/', 'return / value normalizer statistics', 'training only'),
]


def build(batch=16, length=64):
  import elements
  import embodied.jax.nets as nn
  import jax
  import jax.numpy as jnp
  import ninjax as nj
  import ruamel.yaml as yaml
  from dreamerv3 import agent as agent_lib
  configs = yaml.YAML(typ='safe').load((DV3 / 'dreamerv3' / 'configs.yaml').read_text())
  config = elements.Config(configs['defaults'])
  for name in ('size1m', 'dmc_proprio'):
    config = config.update(configs[name])
  nn.COMPUTE_DTYPE = jnp.float32
  obs_space = {k: elements.Space(np.float32, s) for k, s in OBS_SHAPES.items()}
  obs_space.update({'reward': elements.Space(np.float32), 'is_first': elements.Space(bool),
                    'is_last': elements.Space(bool), 'is_terminal': elements.Space(bool)})
  act_space = {'action': elements.Space(np.float32, (ACT_DIM,), -1.0, 1.0)}
  agent_config = elements.Config(
      **config.agent, logdir='/nonexistent', seed=0, jax=config.jax, batch_size=config.batch_size,
      batch_length=config.batch_length, replay_context=config.replay_context,
      report_length=config.report_length, replica=0, replicas=1)
  model = object.__new__(agent_lib.Agent)
  model.__init__(obs_space, act_space, agent_config)

  def obs_batch(shape):
    o = {k: jnp.zeros(shape + s, jnp.float32) for k, s in OBS_SHAPES.items()}
    o.update(is_first=jnp.zeros(shape, bool), is_last=jnp.zeros(shape, bool),
             is_terminal=jnp.zeros(shape, bool), reward=jnp.zeros(shape, jnp.float32))
    return o

  carry = model.init_train(batch)[:3]
  obs = obs_batch((batch, length))
  prevact = {'action': jnp.zeros((batch, length, ACT_DIM), jnp.float32)}
  key = jax.random.PRNGKey(0)
  train_loss = lambda c, o, a: model.loss(c, o, a, training=True)
  params = nj.init(train_loss)({}, carry, obs, prevact, seed=0)
  pure_loss = nj.pure(train_loss)

  def loss_value(p):
    _, (loss, _) = pure_loss(p, carry, obs, prevact, seed=key)
    return loss

  trainable = {k: v for k, v in params.items() if jnp.issubdtype(v.dtype, jnp.floating)
               and not re.match(r'^(retnorm|valnorm|advnorm|slowval)/', k)}
  frozen = {k: v for k, v in params.items() if k not in trainable}

  def grad_fn(tp):
    return jax.grad(lambda t: loss_value({**t, **frozen}))(tp)

  fwd = jax.make_jaxpr(loss_value)(params)
  bwd = jax.make_jaxpr(grad_fn)(trainable)
  pol_carry = model.init_policy(1)
  pol = jax.make_jaxpr(lambda p, c, o, k: nj.pure(model.policy)(p, c, o, seed=k))(
      {k: v for k, v in params.items() if re.match(model.policy_keys, k)}, pol_carry,
      obs_batch((1,)), key)
  shapes = {k: tuple(np.shape(v)) for k, v in params.items()}
  return dict(config=config, model=model, fwd=fwd, bwd=bwd, pol=pol, shapes=shapes,
              trainable=sorted(trainable), batch=batch, length=length)


def frames_of(e):
  """[(file name, line, function, line text)] of DreamerV3 frames, innermost first."""
  tb = e.source_info.traceback
  out = []
  for f in (tb.frames if tb is not None else []):
    if re.search(r'/dreamerv3/(rssm|agent)\.py$', f.file_name):
      out.append((pathlib.Path(f.file_name).name, f.line_num, f.function_name,
                  line_text(f.file_name, f.line_num)))
  return tuple(out)


def dce(jaxpr):
  """Drop equations whose results are never used, as XLA does before running. Needed because
  ninjax's scan traces its body once outside the loop (`_prerun`) and discards the result."""
  from jax._src.interpreters import partial_eval as pe
  out, _ = pe.dce_jaxpr(jaxpr, [True] * len(jaxpr.outvars))
  return out


def count_macs(jaxpr, mult=1, out=None):
  """{(site, text): MACs} over a jaxpr; scan bodies count `length` times."""
  import jax
  out = collections.Counter() if out is None else out
  for e in jaxpr.eqns:
    m = mult * (e.params['length'] if e.primitive.name == 'scan' else 1)
    subs = []
    for v in e.params.values():
      for x in (v if isinstance(v, (list, tuple)) else [v]):
        if isinstance(x, jax.core.ClosedJaxpr):
          subs.append(x.jaxpr)
        elif isinstance(x, jax.core.Jaxpr):
          subs.append(x)
    if subs:
      for s in subs:
        count_macs(s, m, out)
      continue
    if e.primitive.name == 'dot_general':
      (lc, _), _ = e.params['dimension_numbers']
      lhs = e.invars[0].aval.shape
      n = int(np.prod(e.outvars[0].aval.shape)) * int(np.prod([lhs[i] for i in lc]))
      out[frames_of(e)] += mult * n
  return out


def _agent_lines(marker):
  src = (DV3 / 'dreamerv3' / 'agent.py').read_text().splitlines()
  return next(i + 1 for i, l in enumerate(src) if marker in l)


def train_part(frames):
  """Which part of Agent.loss issued a MAC (from its DreamerV3 call stack)."""
  repl_start = _agent_lines('los, reploss_out, mets = repl_loss(')
  texts = [t for _, _, _, t in frames]
  if any('policyfn = lambda' in t or 'lastact = policyfn(' in t for t in texts):
    return 'imagination: actor (one action per imagined step)'
  loss = [(ln, t) for f, ln, fn, t in frames if f == 'agent.py' and fn == 'loss']
  rssm_fns = {fn for f, _, fn, _ in frames if f == 'rssm.py'}
  if not loss:
    return 'other'
  ln, t = loss[0]
  if 'self.enc(' in t:
    return 'world model: encoder'
  if 'self.dyn.loss(' in t:
    if '_prior' in rssm_fns:
      return 'world model: RSSM prior (for the KL losses)'
    return 'world model: RSSM observe (sequence model + posterior)'
  if 'self.dec(' in t:
    return 'world model: decoder'
  if "losses['rew']" in t or "losses['con']" in t:
    return 'world model: reward + continue heads'
  if 'self.dyn.imagine(' in t:
    return 'imagination: RSSM (sequence model + prior)'
  if any(k in t for k in ('self.rew(inp, 2)', 'self.con(inp, 2)', 'self.pol(inp, 2)', 'self.val(inp, 2)',
                          'self.slowval(inp, 2)')):
    if ln > repl_start:
      return 'actor-critic: critic + slow critic on replayed states'
    return 'actor-critic: reward, continue, actor, critic, slow critic on imagined states'
  return 'other'


def split(counter):
  res = collections.Counter()
  for frames, n in counter.items():
    res[train_part(frames)] += n
  return dict(sorted(res.items(), key=lambda kv: -kv[1]))


def main():
  b = build()
  cfg = b['config']
  shapes = b['shapes']
  groups = collections.OrderedDict()
  unmatched = []
  for k, s in sorted(shapes.items()):
    n = int(np.prod(s)) if s else 1
    for pat, label, phase in PHASE_OF_PREFIX:
      if re.match(pat, k):
        g = groups.setdefault(label, dict(phase=phase, params=0, tensors=0))
        g['params'] += n
        g['tensors'] += 1
        break
    else:
      unmatched.append(k)
  pol = count_macs(dce(b['pol'].jaxpr))
  fwd = count_macs(dce(b['fwd'].jaxpr))
  bwd = count_macs(dce(b['bwd'].jaxpr))
  fwd_parts = split(fwd)
  bwd_parts = split(bwd)
  B, T = b['batch'], b['length']
  H = cfg.agent.imag_length
  envs = cfg.run.envs
  train_ratio = cfg.run.train_ratio
  steps_per_train = B * T / train_ratio            # env steps between two training steps
  acting_macs = sum(pol.values())
  train_fwd = sum(fwd.values())
  train_total = sum(bwd.values())   # jax.grad's jaxpr holds the forward pass and the backward pass
  trainable_params = sum(int(np.prod(shapes[k])) for k in b['trainable'])
  res = dict(
      source='DreamerV3 @ e01491f, size1m + dmc_proprio (walker-walk), float32',
      config=dict(batch_size=B, batch_length=T, imag_length=H, imag_starts=B * T, envs=envs,
                  train_ratio=train_ratio, env_steps_per_train_step=steps_per_train,
                  run_steps=cfg.run.steps),
      params=groups, unmatched_params=unmatched, trainable_params=trainable_params,
      macs=dict(acting_step=acting_macs, train_step_forward=train_fwd,
                train_step_forward_backward=train_total, train_forward_parts=fwd_parts,
                train_forward_backward_parts=bwd_parts),
      per_env_step=dict(acting=acting_macs, training=train_total / steps_per_train,
                        ratio=train_total / steps_per_train / acting_macs))
  RESULTS.mkdir(parents=True, exist_ok=True)
  (RESULTS / 'workload.json').write_text(json.dumps(res, indent=1))
  (RESULTS / 'workload.md').write_text(to_md(res))
  print(to_md(res))


def to_md(r):
  c = r['config']
  L = ['# DreamerV3 workload: parameters and MACs per phase', '',
       '<!-- Written by fullstep/eval/workload.py. Do not edit. -->', '',
       f'Source: {r["source"]}. Batch {c["batch_size"]} x {c["batch_length"]}, imagination '
       f'{c["imag_starts"]} starts x {c["imag_length"]} steps, {c["envs"]} environments, train ratio '
       f'{c["train_ratio"]:g} (one training step every {c["env_steps_per_train_step"]:g} environment steps).',
       '', '## Parameters by module', '', '| module | needed for | tensors | parameters |',
       '|---|---|---|---|']
  tot = 0
  for label, g in r['params'].items():
    L.append(f'| {label} | {g["phase"]} | {g["tensors"]} | {g["params"]:,} |')
    tot += g['params']
  L.append(f'| **total** | | | **{tot:,}** |')
  acting = sum(g['params'] for g in r['params'].values() if g['phase'] == 'acting')
  imag = sum(g['params'] for g in r['params'].values() if g['phase'] == 'imagination')
  L += ['', f'Acting needs {acting:,} parameters ({100 * acting / tot:.1f}% of all); imagination adds '
        f'{imag:,} (the prior). Trainable parameters: {r["trainable_params"]:,} (the slow critic and the '
        'normalizer statistics are updated by rules, not gradients).', '',
        '## MACs', '', '| work | MACs |', '|---|---|']
  m = r['macs']
  L.append(f'| one acting step (Agent.policy, batch 1) | {m["acting_step"]:,} |')
  L.append(f'| one training step, forward only | {m["train_step_forward"]:,} |')
  L.append(f'| one training step, forward + backward | {m["train_step_forward_backward"]:,} |')
  L += ['', '### One training step, by part (attributed by call stack)', '',
        '| part | forward MACs | forward + backward MACs | share of forward + backward |', '|---|---|---|---|']
  fwd, both = m['train_forward_parts'], m['train_forward_backward_parts']
  s = sum(both.values())
  for k in both:
    L.append(f'| {k} | {fwd.get(k, 0):,} | {both[k]:,} | {100 * both[k] / s:.1f}% |')
  p = r['per_env_step']
  L += ['', '## Per environment step', '', '| | MACs |', '|---|---|',
        f'| acting (one policy step) | {p["acting"]:,.0f} |',
        f'| training (forward + backward), amortized | {p["training"]:,.0f} |',
        f'| training / acting | {p["ratio"]:,.0f}x |', '',
        'The optimizer (AGC clipping + LaProp) adds a few elementwise operations per trainable '
        'parameter per training step; it has no MACs.', '']
  return '\n'.join(L)


if __name__ == '__main__':
  main()
