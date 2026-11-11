"""Which kernels make up one DreamerV3 acting step? Read off the real code, not a hand list.

Traces DreamerV3's own Agent.policy (third_party/dreamerv3 @ e01491f, size1m, walker-walk spaces,
float32, batch 1, DreamerV3's own samplers) to a jaxpr, flattens every nested call, and attributes
each primitive to
  * the model-level source line that issued it (the innermost frame in dreamerv3/*.py), and
  * the library function that implements it (the innermost frame in embodied/jax/*.py),
using the traceback JAX records for every equation. Each attributed primitive is then assigned to
one kernel class by the rules in CLASSIFY; the script fails if any primitive is left unassigned,
so the inventory is complete by construction.

Outputs fullstep/results/kernel_inventory.{json,md}:
  * kernel classes: primitive count, element operations, MACs, where they occur;
  * every Linear layer: K, N, blocks, MACs, the norm and activation that follow;
  * the raw attribution (model line, library function, primitive, count, elements).

Usage: python -m fullstep.eval.kernel_inventory
"""
import collections
import json
import math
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

OBS_SHAPES = {'height': (), 'orientations': (14,), 'velocity': (9,)}
ACT_DIM = 6
CALLS = {'pjit', 'custom_vjp_call_jaxpr', 'custom_jvp_call', 'closed_call', 'remat', 'checkpoint',
         'custom_vjp_call', 'core_call', 'xla_call'}


def build_policy():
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
  carry = model.init_policy(1)
  obs = {k: jnp.zeros((1,) + s, jnp.float32) for k, s in OBS_SHAPES.items()}
  obs.update(is_first=jnp.array([False]), is_last=jnp.array([False]),
             is_terminal=jnp.array([False]), reward=jnp.zeros((1,), jnp.float32))
  params = nj.init(model.policy)({}, carry, obs, seed=0)
  fn = nj.pure(model.policy)
  closed = jax.make_jaxpr(lambda p, c, o, k: fn(p, c, o, seed=k))(
      params, carry, obs, jax.random.PRNGKey(0))
  shapes = {k: tuple(np.shape(v)) for k, v in params.items()}
  return closed, shapes


def sub_jaxprs(params):
  import jax
  for v in params.values():
    vs = v if isinstance(v, (list, tuple)) else [v]
    for x in vs:
      if isinstance(x, jax.core.ClosedJaxpr):
        yield x.jaxpr
      elif isinstance(x, jax.core.Jaxpr):
        yield x


def leaves(jaxpr):
  for e in jaxpr.eqns:
    subs = list(sub_jaxprs(e.params))
    if subs:
      for s in subs:
        yield from leaves(s)
    else:
      yield e


_LINES = {}
_QUAL = {}


def line_text(path, n):
  if path not in _LINES:
    _LINES[path] = pathlib.Path(path).read_text().splitlines()
  return _LINES[path][n - 1].strip()


def qualname(path, n):
  """'module.Class.function' enclosing line n of a source file (from its AST)."""
  import ast
  if path not in _QUAL:
    tree = ast.parse(pathlib.Path(path).read_text())
    spans = []

    def visit(node, prefix):
      for ch in ast.iter_child_nodes(node):
        if isinstance(ch, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
          q = prefix + [ch.name]
          spans.append((ch.lineno, ch.end_lineno, '.'.join(q)))
          visit(ch, q)
    visit(tree, [])
    _QUAL[path] = spans
  best = None
  for a, b, q in _QUAL[path]:
    if a <= n <= b and (best is None or a >= best[0]):
      best = (a, q)
  mod = pathlib.Path(path).stem
  return f'{mod}.{best[1]}' if best else mod


def attribute(e):
  """((model site, model line text), (library qualname, library line text)) of one equation.

  model = innermost frame in dreamerv3/rssm.py or dreamerv3/agent.py;
  library = innermost frame in embodied/jax/*.py (None when the op is issued directly by the
  model line, e.g. jax.nn.silu called from rssm.py)."""
  tb = e.source_info.traceback
  frames = list(tb.frames) if tb is not None else []
  model = lib = None
  for f in frames:  # innermost first
    fn = f.file_name
    if model is None and lib is None and '/embodied/jax/' in fn:
      lib = (qualname(fn, f.line_num), line_text(fn, f.line_num))
    if model is None and re.search(r'/dreamerv3/(rssm|agent)\.py$', fn):
      model = (f'{pathlib.Path(fn).name}:{f.line_num}', line_text(fn, f.line_num))
  return model, lib


def elems(e):
  n = 0
  for v in e.outvars:
    n += int(np.prod(v.aval.shape)) if hasattr(v.aval, 'shape') else 1
  return n


def macs(e):
  if e.primitive.name != 'dot_general':
    return 0
  (lc, rc), (lb, rb) = e.params['dimension_numbers']
  lhs = e.invars[0].aval.shape
  out = e.outvars[0].aval.shape
  return int(np.prod(out)) * int(np.prod([lhs[i] for i in lc]))


# Kernel classes, tried in order. Each rule sees (primitive, model line text, library qualname,
# library line text).
RNG_PRIMS = ('random_bits', 'random_split', 'random_seed', 'random_wrap', 'random_unwrap',
             'random_fold_in', 'threefry2x32')
MOVE_PRIMS = ('concatenate', 'reshape', 'broadcast_in_dim', 'squeeze', 'slice', 'convert_element_type',
              'transpose', 'split', 'copy', 'copy_p', 'expand_dims', 'name', 'stop_gradient',
              'optimization_barrier', 'dynamic_slice', 'gather', 'iota')

CLASSIFY = [
    ('diagnostic: isfinite checks of the outputs (not needed in hardware)',
     lambda p, mt, lq, lt: 'finite' in mt),
    ('dead code: minent / maxent entropies of the action head (unused when acting)',
     lambda p, mt, lq, lt: lq.endswith('Normal.entropy')),
    ('RNG: key split and random bits (threefry2x32)', lambda p, mt, lq, lt: p in RNG_PRIMS),
    ('posterior sample: Gumbel-max argmax, one-hot, straight-through',
     lambda p, mt, lq, lt: lq in ('outs.Categorical.sample', 'outs.OneHot.sample',
                                  'outs.OneHot._onehot_with_grad')),
    ('posterior distribution: unimix softmax -> log probs',
     lambda p, mt, lq, lt: lq == 'outs.Categorical.__init__'),
    ('action sample: eps = sqrt(2) erfinv(u); a = mean + std eps',
     lambda p, mt, lq, lt: lq == 'outs.Normal.sample'),
    ('action head: tanh(mean); std = lo + (hi - lo) sigmoid(s + 2)',
     lambda p, mt, lq, lt: lq.startswith('heads.Head.bounded_normal')),
    ('RNG: key split and random bits (threefry2x32)', lambda p, mt, lq, lt: 'nj.seed' in mt),
    ('block GEMV (BlockLinear)', lambda p, mt, lq, lt: p == 'dot_general' and lq == 'nets.BlockLinear.__call__'),
    ('GEMV (Linear)', lambda p, mt, lq, lt: p == 'dot_general'),
    ('bias add', lambda p, mt, lq, lt: p == 'add' and lq in ('nets.Linear.__call__',
                                                             'nets.BlockLinear.__call__')),
    ('RMSNorm: mean of squares, rsqrt, scale', lambda p, mt, lq, lt: lq == 'nets.Norm.__call__'),
    ('SiLU: x sigmoid(x)', lambda p, mt, lq, lt: 'act(self.act)' in (lt or '') or 'nn.act(' in mt),
    ('symlog of the observation', lambda p, mt, lq, lt: lq == 'nets.symlog'),
    ('reset / availability masks (select)', lambda p, mt, lq, lt: lq in (
        'nets.mask', 'nets.where', 'nets.where.fn', 'nets.available', 'nets.available.fn')
     or 'nn.mask(' in mt or '~reset' in mt),
    ('GRU gating: sigmoid(r), tanh(r c), sigmoid(u - 1), blend',
     lambda p, mt, lq, lt: re.search(r'^(reset|cand|update|deter) = ', mt) is not None),
    ('action clip: a / max(1, |a|)', lambda p, mt, lq, lt: 'action /= ' in mt),
    ('data movement: concat, repeat, reshape, split, cast', lambda p, mt, lq, lt: p in MOVE_PRIMS),
]


def classify(p, model, lib):
  mt = model[1] if model else ''
  lq, lt = lib if lib else ('', '')
  for name, pred in CLASSIFY:
    if pred(p, mt, lq, lt):
      return name
  return None


def layer_table(shapes):
  """Every Linear / BlockLinear of the policy with its shape and what follows it."""
  rows = []
  for k, shp in sorted(shapes.items()):
    if not k.endswith('/kernel'):
      continue
    name = k[:-len('/kernel')]
    if len(shp) == 3:
      G, I, O = shp
      K, N, mac = I, O, G * I * O
    else:
      G, (K, N) = 1, shp
      mac = K * N
    norm = None
    for cand in (name + 'norm/scale', name.replace('linear', 'norm') + '/scale'):
      if cand in shapes:
        norm = shapes[cand][0]
    rows.append(dict(layer=name, K=K, N=N, blocks=G, macs=int(mac), norm_len=norm))
  order = ['enc/mlp0', 'enc/mlp1', 'enc/mlp2', 'dyn/dynin0', 'dyn/dynin1', 'dyn/dynin2',
           'dyn/dynhid0', 'dyn/dyngru', 'dyn/obs0', 'dyn/obslogit', 'pol/mlp/linear0',
           'pol/mlp/linear1', 'pol/mlp/linear2', 'pol/head/action/mean', 'pol/head/action/stddev']
  rows.sort(key=lambda r: order.index(r['layer']) if r['layer'] in order else 99)
  return rows


def main():
  closed, shapes = build_policy()
  raw = collections.defaultdict(lambda: [0, 0, 0])
  classes = collections.defaultdict(lambda: dict(prims=0, elems=0, macs=0, prim_set=collections.Counter(),
                                                  sites=set()))
  unassigned = []
  for e in leaves(closed.jaxpr):
    model, lib = attribute(e)
    site, text = model if model else (None, None)
    p = e.primitive.name
    c = classify(p, model, lib)
    if c is None:
      unassigned.append((p, site, text, lib))
      continue
    key = (c, site or '-', text or '-', lib[0] if lib else '-', p)
    raw[key][0] += 1
    raw[key][1] += elems(e)
    raw[key][2] += macs(e)
    k = classes[c]
    k['prims'] += 1
    k['elems'] += elems(e)
    k['macs'] += macs(e)
    k['prim_set'][p] += 1
    if site:
      k['sites'].add(site)
  if unassigned:
    for u in unassigned[:40]:
      print('UNASSIGNED', u)
    raise SystemExit(f'{len(unassigned)} primitives not assigned to a kernel class')
  layers = layer_table(shapes)
  total_eqns = sum(1 for _ in leaves(closed.jaxpr))
  res = dict(
      source='DreamerV3 Agent.policy @ e01491f, size1m + dmc_proprio (walker-walk), float32, batch 1',
      primitives=total_eqns,
      classes={c: dict(prims=v['prims'], elems=v['elems'], macs=v['macs'],
                       primitives=dict(v['prim_set'].most_common()), sites=sorted(v['sites']))
               for c, v in sorted(classes.items(), key=lambda kv: -kv[1]['macs'] - kv[1]['elems'] * 1e-6)},
      layers=layers,
      raw=[dict(cls=k[0], site=k[1], line=k[2], lib=k[3], prim=k[4], count=v[0], elems=v[1], macs=v[2])
           for k, v in sorted(raw.items())])
  RESULTS.mkdir(parents=True, exist_ok=True)
  (RESULTS / 'kernel_inventory.json').write_text(json.dumps(res, indent=1))
  (RESULTS / 'kernel_inventory.md').write_text(to_md(res))
  print(to_md(res))


def to_md(r):
  L = ['# Kernel inventory of one DreamerV3 acting step', '',
       '<!-- Written by fullstep/eval/kernel_inventory.py. Do not edit. -->', '',
       f'Source: {r["source"]}. The jaxpr of `Agent.policy` has {r["primitives"]} primitive '
       'operations after flattening nested calls; every one is attributed to a source line and '
       'assigned to exactly one kernel class below.', '',
       '## Kernel classes', '',
       '| kernel class | primitives | element ops | MACs | JAX primitives | model source lines |',
       '|---|---|---|---|---|---|']
  for c, v in r['classes'].items():
    prims = ', '.join(f'{k}×{n}' for k, n in v['primitives'].items())
    sites = ', '.join(v['sites']) if v['sites'] else '-'
    L.append(f'| {c} | {v["prims"]} | {v["elems"]:,} | {v["macs"]:,} | {prims} | {sites} |')
  L += ['', '## Linear layers', '', '| layer | K (in) | N (out) | blocks | MACs | RMSNorm length |',
        '|---|---|---|---|---|---|']
  tot = 0
  for l in r['layers']:
    L.append(f'| {l["layer"]} | {l["K"]} | {l["N"]} | {l["blocks"]} | {l["macs"]:,} | '
             f'{l["norm_len"] or "-"} |')
    tot += l['macs']
  L += [f'| **total** | | | | **{tot:,}** | |', '',
        'MACs here are dense, as JAX computes them: `dyn/dynin1` and the z part of '
        '`pol/mlp/linear0` multiply a one-hot vector (32 of 128 entries are 1).', '',
        '## Attribution (model line → library function → primitive)', '',
        '| kernel class | model site | model line | library | primitive | count | elements | MACs |',
        '|---|---|---|---|---|---|---|---|']
  for x in r['raw']:
    line = x['line'].replace('|', '\\|')
    if len(line) > 70:
      line = line[:67] + '...'
    L.append(f'| {x["cls"]} | {x["site"]} | `{line}` | {x["lib"]} | {x["prim"]} | {x["count"]} | '
             f'{x["elems"]:,} | {x["macs"]:,} |')
  L.append('')
  return '\n'.join(L)


if __name__ == '__main__':
  main()
