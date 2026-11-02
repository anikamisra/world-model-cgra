"""Run a command and record its wall time.

Usage: python3 scripts/timeit.py OUT.json LABEL -- CMD [ARGS...]
Merges {LABEL: {"wall_s": <float>, "exit_code": <int>, "platform": ...}} into OUT.json
(creating it if needed) and exits with the command's exit code.
"""
import json
import pathlib
import platform
import subprocess
import sys
import time


def main():
  if len(sys.argv) < 5 or sys.argv[3] != '--':
    print(__doc__, file=sys.stderr)
    return 2
  out, label, cmd = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[4:]
  start = time.monotonic()
  code = subprocess.run(cmd).returncode
  wall = time.monotonic() - start
  data = json.loads(out.read_text()) if out.is_file() else {}
  data[label] = {'wall_s': round(wall, 1), 'exit_code': code,
                 'platform': f'{platform.system()} {platform.machine()}'}
  out.parent.mkdir(parents=True, exist_ok=True)
  out.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')
  return code


if __name__ == '__main__':
  sys.exit(main())
