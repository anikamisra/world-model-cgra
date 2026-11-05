"""Lint rtl/gru_block.sv on each array with `verilator --lint-only -Wall` (spec §6 Step 4).

Runs inside the wmcgra-hw container:  python3 rtl/lint.py [--arch A ...]

Each array of rtl/generated/ is linted twice: without waivers, to count the warnings by rule and
file, and with rtl/lint.vlt, whose waivers cover only CGRA-ME's generated cgrame.v (each rule is
justified there; the file's header also lists the inline waivers in our own RTL). Writes results/step4/lint.{json,md}; exits 1 if any warning remains with the
waivers.
"""
import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
GEN = REPO / 'rtl' / 'generated'
OUT = REPO / 'results' / 'step4'
WAIVERS = 'rtl/lint.vlt'


def sources(arch):
  return ['rtl/gru_params_pkg.sv', f'rtl/generated/{arch}/gru_cgra_cfg_pkg.sv', f'rtl/generated/{arch}/cgrame.v',
          f'rtl/generated/{arch}/gru_array.sv', 'rtl/gru_scratchpad.sv', 'rtl/gru_cfg_rom.sv', 'rtl/gru_block.sv']


def lint(arch, waivers):
  cmd = ['verilator', '--lint-only', '-Wall', '--top-module', 'gru_block', *([WAIVERS] if waivers else []),
         *sources(arch)]
  r = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
  warnings = re.findall(r'^%(?:Warning|Error)-([A-Z0-9_]+): ([^:]+):', r.stderr, re.M)
  return ' '.join(cmd), Counter(warnings), r.returncode


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('--arch', nargs='*')
  args = ap.parse_args()
  archs = args.arch or sorted(d.name for d in GEN.iterdir() if (d / 'manifest.json').is_file())
  version = subprocess.run(['verilator', '--version'], capture_output=True, text=True).stdout.strip()
  rows = []
  for a in archs:
    _, raw, _ = lint(a, False)
    cmd, left, rc = lint(a, True)
    rows.append(dict(arch=a, command=cmd, warnings=sum(left.values()), remaining={f'{r} {f}': n for (r, f), n in left.items()},
                     waived={f'{r} {f}': n for (r, f), n in sorted(raw.items())}, clean=rc == 0 and not left))
  ok = all(r['clean'] for r in rows)
  OUT.mkdir(parents=True, exist_ok=True)
  (OUT / 'lint.json').write_text(json.dumps(dict(verilator=version, waivers=WAIVERS, clean=ok, rows=rows), indent=1) + '\n')
  md = ['# Lint (Step 4)', '',
        f'Machine-written by `rtl/lint.py`: `verilator --lint-only -Wall` ({version}) of `rtl/gru_block.sv` with each '
        f'array of `rtl/generated/`. Waivers: `{WAIVERS}` (CGRA-ME\'s generated `cgrame.v` only; each rule is justified '
        'in that file), plus inline waivers in our own RTL, listed in its header: UNUSEDSIGNAL on two unused array '
        'outputs in `rtl/gru_block.sv`, UNUSEDPARAM in the two constants packages. "Without waivers" counts warnings '
        'without `lint.vlt`; the inline waivers apply in both runs.', '',
        '| Array | Warnings with waivers | Warnings without waivers (rule, file: count) |', '| --- | --- | --- |']
  for r in rows:
    raw = '; '.join(f'{k}: {n}' for k, n in r['waived'].items()) or 'none'
    md.append(f"| {r['arch']} | {r['warnings']} | {raw} |")
  md += ['', f"**{'PASS: lint-clean with the listed waivers' if ok else 'FAIL'}**", '']
  (OUT / 'lint.md').write_text('\n'.join(md))
  print('\n'.join(md))
  return 0 if ok else 1


if __name__ == '__main__':
  sys.exit(main())
