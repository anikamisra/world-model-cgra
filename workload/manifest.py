"""vectors/MANIFEST.md: SHA256 of every committed vector file and of the exported parameters,
plus counts, seeds and the source checkpoint (spec §3.3, §5).

Usage (repo root):
  .venv/bin/python workload/manifest.py write --logdir LOGDIR   # after dumping vectors
  .venv/bin/python workload/manifest.py check                   # make verify-step2

`check` recomputes every listed hash and fails if a file is missing, changed or unlisted, or
if the vector set exceeds 25 MB. The checkpoint itself is outside git ($WMCGRA_ARTIFACTS); its
SHA256 is recorded here and in every real vector file.
"""
import argparse
import os
import pathlib
import pickle
import json
import re
import sys


REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'workload'))
import vectorlib  # noqa: E402

MANIFEST = REPO / 'vectors' / 'MANIFEST.md'
BUDGET_BYTES = 25 * 1000 * 1000
ROW = re.compile(r'^\| `([^`]+)` \| (\d+) \| ([0-9a-f]{64}) \|$')


def tracked_files():
  return vectorlib.files() + [vectorlib.CORE_PARAMS]


def rel(p):
  return str(pathlib.Path(p).relative_to(REPO))


def pretty_path(p):
  p = str(pathlib.Path(p).expanduser().resolve())
  art = os.environ.get('WMCGRA_ARTIFACTS')
  if art and p.startswith(str(pathlib.Path(art).resolve())):
    return '$WMCGRA_ARTIFACTS' + p[len(str(pathlib.Path(art).resolve())):]
  return p.replace(str(pathlib.Path.home()), '~')


def write(logdir):
  from export_params import latest_checkpoint, sha256
  ckpt = latest_checkpoint(logdir)
  ckpt_sha = sha256(ckpt / 'agent.pkl')
  step = int(pickle.loads((ckpt / 'step.pkl').read_bytes()))
  params = vectorlib.load(vectorlib.CORE_PARAMS)
  assert str(params['checkpoint_sha256']) == ckpt_sha, 'params/ were exported from another checkpoint'
  counts = []
  for source in vectorlib.SOURCES:
    fs = vectorlib.files(source)
    seeds, steps = set(), 0
    for f in fs:
      d = vectorlib.load(f)
      steps += int(d['x'].shape[0])
      seeds.add(int(d['seed']) if 'seed' in d else int(f.stem.split('_')[0]))
      if source != 'directed':
        assert str(d['checkpoint_sha256']) == ckpt_sha, f'{f} comes from another checkpoint'
    counts.append((source, len(fs), steps, ', '.join(map(str, sorted(seeds))) or '-'))
  files = tracked_files()
  sizes = {f: f.stat().st_size for f in files}
  vec_bytes = sum(s for f, s in sizes.items() if f != vectorlib.CORE_PARAMS)
  md = ['# Vector manifest (size1m)', '',
        'Machine-written by `workload/manifest.py write`. `workload/manifest.py check` '
        '(run by `make verify-step2`) recomputes every hash below.', '',
        '## Source checkpoint (outside git)', '', '| Item | Value |', '| --- | --- |',
        f'| Checkpoint `agent.pkl` SHA256 | `{ckpt_sha}` |',
        f'| Checkpoint step (env steps) | {step} |',
        f'| Checkpoint path | `{pretty_path(ckpt)}` |',
        f"| Task, preset | {params['task']}, {params['preset']} |",
        f"| DreamerV3 commit | `{params['dreamerv3_commit']}` |", '',
        '## Counts', '', '| Source | Files | Steps | Seeds |', '| --- | --- | --- | --- |']
  md += [f'| {s} | {n} | {t} | {seeds} |' for s, n, t, seeds in counts]
  md += ['', f'Vector set: {vec_bytes} bytes (budget {BUDGET_BYTES} bytes).', '',
         '## Files', '', '| Path | Bytes | SHA256 |', '| --- | --- | --- |']
  md += [f'| `{rel(f)}` | {sizes[f]} | {vectorlib.sha256(f)} |' for f in files]
  MANIFEST.write_text('\n'.join(md) + '\n')
  print(f'wrote {rel(MANIFEST)}: {len(files)} files, vector set {vec_bytes} bytes')
  return 0


def check():
  listed = {}
  for line in MANIFEST.read_text().splitlines():
    m = ROW.match(line)
    if m:
      listed[m.group(1)] = (int(m.group(2)), m.group(3))
  errors = []
  present = {rel(f) for f in tracked_files()}
  for path in sorted(present - set(listed)):
    errors.append(f'unlisted: {path}')
  vec_bytes = 0
  for path, (size, digest) in sorted(listed.items()):
    f = REPO / path
    if not f.is_file():
      errors.append(f'missing: {path}')
      continue
    if f.stat().st_size != size or vectorlib.sha256(f) != digest:
      errors.append(f'changed: {path}')
    if f != vectorlib.CORE_PARAMS:
      vec_bytes += f.stat().st_size
  if vec_bytes > BUDGET_BYTES:
    errors.append(f'vector set is {vec_bytes} bytes, over the {BUDGET_BYTES}-byte budget')
  for e in errors:
    print('manifest:', e)
  if not errors:
    write_vector_set(vec_bytes)
  print(f"manifest check: {len(listed)} files, vector set {vec_bytes} bytes: {'FAIL' if errors else 'PASS'}")
  return 1 if errors else 0


def write_vector_set(vec_bytes):
  """results/step2/vector_set.{json,md}: files and steps per source, total bytes, source checkpoints."""
  sets, ckpts = {}, set()
  for source in ('imagine', 'observe', 'directed'):
    fs = vectorlib.files(source)
    steps = 0
    for f in fs:
      d = vectorlib.load(f)
      steps += int(d['x'].shape[0])
      if source != 'directed':
        ckpts.add(str(d['checkpoint_sha256']))
    sets[source] = dict(files=len(fs), steps=steps)
  res = dict(sets=sets, vector_bytes=vec_bytes, budget_bytes=BUDGET_BYTES, real_checkpoints=sorted(ckpts))
  out = REPO / 'results' / 'step2'
  out.mkdir(parents=True, exist_ok=True)
  (out / 'vector_set.json').write_text(json.dumps(res, indent=1) + '\n')
  md = ['# Committed vector set (Step 2)', '',
        f'Machine-written by `workload/manifest.py check` from `{rel(MANIFEST)}` and the vector files.', '',
        '| Source | Files | Steps |', '| --- | --- | --- |']
  md += [f"| {k} | {v['files']} | {v['steps']} |" for k, v in sets.items()]
  md += ['', f'Vector set: {vec_bytes:,} bytes (budget {BUDGET_BYTES:,}). Checkpoints of the real (imagine, observe) '
         f"files: {', '.join(c[:8] + '...' for c in sorted(ckpts))}.", '']
  (out / 'vector_set.md').write_text('\n'.join(md))


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  sub = ap.add_subparsers(dest='cmd', required=True)
  w = sub.add_parser('write')
  w.add_argument('--logdir', required=True)
  sub.add_parser('check')
  args = ap.parse_args()
  return write(args.logdir) if args.cmd == 'write' else check()


if __name__ == '__main__':
  sys.exit(main())
