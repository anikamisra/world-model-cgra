"""Bit-exactness check of the custom FU ops (cgra/ops/gen_ops.py) against golden/fixed.py.
Runs inside the wmcgra-hw container:  scripts/hw.sh python3 tb/ops/check_ops.py

Simulates the generated Verilog bodies (wrapped in CGRA-ME's CustomModule interface) with Icarus:
  act16: every 16-bit input (65,536) in both modes, vs golden.fixed.tanh_fx / sigmoid_fx;
  rsat16: k = 0..16 on 20,000 inputs (edge values and seeded random 32-bit words), vs
          sat16(rnd_shift(v, k)) (k >= 1) and sat16(v) (k = 0).
Writes results/step3/ops_check.{json,md}; exits 1 on any mismatch.
"""
import json
import pathlib
import subprocess
import sys
import tempfile

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'cgra' / 'ops'))
from golden import fixed  # noqa: E402
import gen_ops  # noqa: E402

KS = list(range(0, 17))


def rsat_inputs():
  rng = np.random.default_rng(573)
  edge = [0, 1, -1, 2, -2, 32767, 32768, -32768, -32769, 65535, 65536, -65536, 2**31 - 1, -2**31,
          2**24 - 1, -2**24, 12345678, -12345678]
  vals = edge + rng.integers(-2**31, 2**31, 20000 - len(edge)).tolist()
  return np.array(vals, np.int64)


def main():
  xs = np.arange(-32768, 32768, dtype=np.int64)
  rv = rsat_inputs()
  with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
    d = pathlib.Path(t)
    (d / 'act.hex').write_text(''.join(f'{v & 0xFFFFFFFF:08x}\n' for v in xs))
    (d / 'rsat.hex').write_text(''.join(f'{v & 0xFFFFFFFF:08x}\n' for v in rv))
    tb = [gen_ops.verilog_module('op_act16', gen_ops.act16_body()),
          gen_ops.verilog_module('op_rsat16', gen_ops.rsat16_body()),
          'module tb;',
          f'  reg [31:0] av [0:{len(xs) - 1}]; reg [31:0] rvv [0:{len(rv) - 1}];',
          '  reg [31:0] a, b, ra, rb; wire [31:0] c, rc; integer i, m, f;',
          '  op_act16 u_act(.a(a), .b(b), .c(c));', '  op_rsat16 u_rsat(.a(ra), .b(rb), .c(rc));',
          '  initial begin',
          '    $readmemh("act.hex", av); $readmemh("rsat.hex", rvv); f = $fopen("out.txt", "w");',
          f'    for (m = 0; m < 2; m = m + 1) for (i = 0; i < {len(xs)}; i = i + 1) begin',
          '      a = av[i]; b = m; #1; $fwrite(f, "%0d\\n", $signed(c)); end',
          f'    for (m = 0; m <= {KS[-1]}; m = m + 1) for (i = 0; i < {len(rv)}; i = i + 1) begin',
          '      ra = rvv[i]; rb = m; #1; $fwrite(f, "%0d\\n", $signed(rc)); end',
          '    $fclose(f); $finish;', '  end', 'endmodule', '']
    (d / 'tb.v').write_text('\n'.join(tb))
    subprocess.run(['iverilog', '-g2012', '-o', 'tb.vvp', 'tb.v'], cwd=d, check=True)
    subprocess.run(['vvp', '-n', 'tb.vvp'], cwd=d, check=True, stdout=subprocess.DEVNULL)
    got = np.array([int(l) for l in (d / 'out.txt').read_text().split()], np.int64)
  n = len(xs)
  tanh_got, sig_got, rsat_got = got[:n], got[n:2 * n], got[2 * n:].reshape(len(KS), len(rv))
  tanh_bad = int((tanh_got != fixed.tanh_fx(xs)).sum())
  sig_bad = int((sig_got != fixed.sigmoid_fx(xs)).sum())
  rsat_exp = np.stack([fixed.sat(v if k == 0 else fixed.rnd_shift(rv, k), 16) if k else fixed.sat(rv, 16)
                       for k, v in zip(KS, [rv] * len(KS))])
  rsat_bad = int((rsat_got != rsat_exp).sum())
  result = dict(act16_tanh=dict(inputs=n, mismatches=tanh_bad), act16_sigmoid=dict(inputs=n, mismatches=sig_bad),
                rsat16=dict(inputs=int(rsat_got.size), shifts=f'{KS[0]}..{KS[-1]}', mismatches=rsat_bad))
  result['pass'] = tanh_bad == sig_bad == rsat_bad == 0
  out = REPO / 'results' / 'step3'
  out.mkdir(parents=True, exist_ok=True)
  (out / 'ops_check.json').write_text(json.dumps(result, indent=2) + '\n')
  md = ['# Custom FU ops vs the golden model (Step 3)', '',
        'Machine-written by `tb/ops/check_ops.py`: the Verilog of `cgra/ops/gen_ops.py` (as included in CGRA-ME '
        'through `cgra/cgra-me.patch`), simulated with Icarus Verilog, against `golden/fixed.py`.', '',
        '| Op | Inputs | Mismatches |', '| --- | --- | --- |',
        f'| act16, b = 0 (tanh_fx), every 16-bit input | {n} | {tanh_bad} |',
        f'| act16, b = 1 (sigmoid_fx), every 16-bit input | {n} | {sig_bad} |',
        f'| rsat16, k = {KS[0]}..{KS[-1]}, edge and seeded random 32-bit inputs | {rsat_got.size} | {rsat_bad} |',
        '', f"**{'PASS: bit-exact' if result['pass'] else 'FAIL'}**", '']
  (out / 'ops_check.md').write_text('\n'.join(md))
  print('\n'.join(md))
  return 0 if result['pass'] else 1


if __name__ == '__main__':
  sys.exit(main())
