"""Write results/step6/reproduce_fast.{json,md} from scripts/reproduce.sh's per-step log (spec §6 Step 6).

Usage: python3 scripts/reproduce_report.py results/step6/reproduce_fast.tsv
"""
import csv
import json
import platform
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / 'results' / 'step6'


def main():
  rows = [dict(step=r['step'], exit_code=int(r['exit_code']), wall_s=int(r['wall_s']))
          for r in csv.DictReader(open(sys.argv[1]), delimiter='\t')]
  commit = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=REPO, capture_output=True, text=True).stdout.strip()
  ok = len(rows) == 6 and all(r['exit_code'] == 0 for r in rows)
  total = sum(r['wall_s'] for r in rows)
  OUT.mkdir(parents=True, exist_ok=True)
  (OUT / 'reproduce_fast.json').write_text(json.dumps(dict(commit=commit, platform=f'{platform.system()} {platform.machine()}',
                                                           pass_=ok, total_wall_s=total, steps=rows), indent=1)
                                           .replace('"pass_"', '"pass"') + '\n')
  md = ['# make reproduce-fast (Step 6)', '',
        f'Machine-written by `scripts/reproduce_report.py` from `scripts/reproduce.sh --fast` at commit `{commit}` '
        f'({platform.system()} {platform.machine()}): the setup check, then each verify target in order.', '',
        '| Target | Exit code | Wall time (s) |', '| --- | --- | --- |']
  md += [f"| `make {r['step']}` | {r['exit_code']} | {r['wall_s']} |" for r in rows]
  md += ['', f"Total: {total} s. **{'PASS' if ok else 'FAIL'}**", '']
  (OUT / 'reproduce_fast.md').write_text('\n'.join(md))
  print('\n'.join(md))
  return 0 if ok else 1


if __name__ == '__main__':
  sys.exit(main())
