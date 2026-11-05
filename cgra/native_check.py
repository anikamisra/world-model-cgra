"""Native bit-exactness check of the Step 3 C kernels (spec §6 Step 3). Runs inside the wmcgra-hw
container (clang 14, numpy):  scripts/hw.sh python3 cgra/native_check.py

cgra/kernels/native_test.c is the same C as the CGRA-ME kernels (cgra/kernels/*/*.c), compiled with clang for the host. For every committed vector file and every one of the
8 blocks it runs every step of a closed loop with h kept in memory (never rewritten), in each
kernel variant (full: gru_mac + gru_gate; split: gru_mac + gru_gate_r + gru_gate_h; micro: the
micro-kernel sequence of the generic arrays, native_test.c micro_step), and compares h after each step with
golden.fixed bit for bit:
  directed files: their own x (golden.fixed.rollout_fx with x_given);
  imagine/observe files: the closed loop of spec §3.2 (x_t from golden.host.host_f32 on the
    previous fixed-point h, stoch/action teacher-forced) -- the same x_t the RTL replays.
Pad bytes of the memory image hold a non-zero pattern, so the kernels may not rely on zeros there.
Writes results/step3/native_check.{json,md}; exits 1 on any mismatch.
"""
import json
import pathlib
import subprocess
import sys
import tempfile

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'workload'))
from golden import fixed, tanh_table  # noqa: E402
from golden import params as P  # noqa: E402
import vectorlib  # noqa: E402

KERNELS = REPO / 'cgra' / 'kernels'
OUT = REPO / 'results' / 'step3'
PAD_PATTERN = 0xA5
VARIANTS = ('full', 'split', 'micro')


def build(tmp):
  exe = tmp / 'native_test'
  cmd = ['clang', '-std=gnu11', '-O2', '-Wall', '-Werror', '-o', str(exe), str(KERNELS / 'native_test.c')]
  subprocess.run(cmd, check=True)
  return exe, ' '.join(cmd[:-3] + ['native_test.c'])


def image(Wq, bq, h0q):
  """CGRA byte address space for one block: W, b, h0 and the tanh table; pads hold PAD_PATTERN."""
  mem = np.full(P.CGRA_MEM_BYTES, PAD_PATTERN, np.uint8)

  def put16(base, values):
    v = np.asarray(values, np.int64).reshape(-1)
    assert v.min() >= -32768 and v.max() <= 32767
    mem[base:base + 2 * v.size] = v.astype('<i2').view(np.uint8)
  put16(P.CGRA_W, Wq)          # row-major: W[i][j] at 2*(i*3B + j)
  put16(P.CGRA_BIAS, bq)
  put16(P.CGRA_H, h0q)
  base, slope = tanh_table.table()
  put16(P.CGRA_TBASE, base)
  put16(P.CGRA_TSLOPE, slope)
  return mem


def expected(d, core):
  """Golden closed loop: (xq [T, BLOCKS, B], h [T, BLOCKS, B]) and the quantized parameters."""
  q = [fixed.quantize_block_params(d['W'][k], d['b'][k]) for k in range(P.BLOCKS)]
  Wq, bq = np.stack([w for w, _ in q]), np.stack([b for _, b in q])
  if 'stoch' in d:
    out = fixed.rollout_fx(d['h_in'][0], d['stoch'], d['action'], Wq, bq, core)
  else:
    out = fixed.rollout_fx(d['h_in'][0], None, None, Wq, bq, None, x_given=d['x'])
  fixed.check_hw_acc_range(out['xq'], Wq, bq)  # the 32-bit C would wrap outside it
  return out, Wq, bq


def run_native(exe, tmp, variant, mem, xq):
  T = xq.shape[0]
  (tmp / 'image.bin').write_bytes(mem.tobytes())
  (tmp / 'x.bin').write_bytes(np.asarray(xq, '<i2').tobytes())
  subprocess.run([str(exe), variant, str(tmp / 'image.bin'), str(T), str(tmp / 'x.bin'), str(tmp / 'h.bin')],
                 check=True)
  return np.frombuffer((tmp / 'h.bin').read_bytes(), '<i2').reshape(T, P.B).astype(np.int64)


def main():
  core, _ = vectorlib.core_params()
  rows = []
  with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:  # NFS may keep .nfs* files briefly
    tmp = pathlib.Path(t)
    exe, build_cmd = build(tmp)
    for path in vectorlib.files():
      d = vectorlib.load(path)
      out, Wq, bq = expected(d, core)
      T = out['h'].shape[0]
      for variant in VARIANTS:
        mismatched_steps = 0
        for k in range(P.BLOCKS):
          got = run_native(exe, tmp, variant, image(Wq[k], bq[k], out['h0q'][k]), out['xq'][:, k])
          mismatched_steps += int((got != out['h'][:, k]).any(axis=1).sum())
        rows.append(dict(file=str(path.relative_to(REPO)), source=path.parent.name, variant=variant,
                         steps=T, blocks=P.BLOCKS, block_steps=T * P.BLOCKS,
                         mismatched_block_steps=mismatched_steps))
  totals = {v: dict(files=sum(1 for r in rows if r['variant'] == v),
                    block_steps=sum(r['block_steps'] for r in rows if r['variant'] == v),
                    mismatched=sum(r['mismatched_block_steps'] for r in rows if r['variant'] == v))
            for v in VARIANTS}
  passed = all(r['mismatched_block_steps'] == 0 for r in rows)
  OUT.mkdir(parents=True, exist_ok=True)
  clang = subprocess.run(['clang', '--version'], capture_output=True, text=True).stdout.splitlines()[0]
  (OUT / 'native_check.json').write_text(json.dumps(dict(compiler=clang, build=build_cmd, totals=totals,
                                                         passed=passed, rows=rows), indent=2) + '\n')
  md = ['# Native check of the C kernels (Step 3)', '',
        'Machine-written by `cgra/native_check.py`: the CGRA-ME kernel C (`cgra/kernels/`), compiled with '
        f'`{build_cmd}` ({clang}), run on every committed vector file, every block, every step of the closed '
        'loop (h kept in memory), and compared with `golden.fixed` bit for bit.', '',
        '| Gate variant | Kernels per step | Files | Block-steps checked | Mismatches |', '| --- | --- | --- | --- | --- |']
  names = {'full': 'gru_mac, gru_gate', 'split': 'gru_mac, gru_gate_r, gru_gate_h',
           'micro': 'gru_mac1 x3, gru_pre x3, gru_act x3, gru_rc, gru_blend'}
  md += [f"| {v} | {names[v]} | {totals[v]['files']} | {totals[v]['block_steps']} | {totals[v]['mismatched']} |"
         for v in VARIANTS]
  md += ['', '| Source | Files | Steps per file | Block-steps per variant |', '| --- | --- | --- | --- |']
  for src in vectorlib.SOURCES:
    rs = [r for r in rows if r['source'] == src and r['variant'] == 'full']
    if rs:
      md.append(f"| {src} | {len(rs)} | {', '.join(sorted({str(r['steps']) for r in rs}))} | {sum(r['block_steps'] for r in rs)} |")
  md += ['', f"**{'PASS: bit-exact' if passed else 'FAIL'}**", '']
  (OUT / 'native_check.md').write_text('\n'.join(md))
  print('\n'.join(md))
  return 0 if passed else 1


if __name__ == '__main__':
  sys.exit(main())
