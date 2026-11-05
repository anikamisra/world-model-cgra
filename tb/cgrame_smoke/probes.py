"""Step 0 CGRA-ME capability probes. Runs inside the wmcgra-hw container:
    scripts/hw.sh python3 tb/cgrame_smoke/probes.py
Writes results/step0/probes/{cgrame_lists.txt, ir_probe.json, ashr_probe.json}.

1. cgrame --mapper-list / --arch-list / --arch-opts-list / --mapper-help output.
2. IR probe: clang 14 -O3 canonicalizes branch-free clamp/abs into `select` / `llvm.abs`, which
   CGRA-ME's DFG pass rejects. A pass pipeline without InstCombine keeps them as plain integer ops;
   the DFG pass then accepts the loop.
3. ASHR probe: CGRA-ME's FuncUnit emitted `assign c = a >>> b;` on unsigned ports (a logical
   shift). cgra/cgra-me.patch emits `$signed(a) >>> b`. Both variants of the generated op module
   are simulated with Icarus on negative inputs.
"""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

REPO = Path('/work')
SRC = REPO / 'tb' / 'cgrame_smoke' / 'probe_src'
WORK = Path('/artifacts/work/step0/probes')
OUT = REPO / 'results' / 'step0' / 'probes'
LIB = os.environ['CGRA_ME_LIBDIR']
# Optimization pipeline without InstCombine (used again in Step 3).
NO_INSTCOMBINE = ('globalopt,function(sroa,mem2reg,early-cse,simplifycfg,loop-simplify,lcssa,'
                  'loop-mssa(loop-rotate,licm),indvars,gvn,dce,adce,simplifycfg)')
OPS = r'select|llvm\.(?:smin|smax|abs|umin|umax)|icmp [a-z]+|ashr|lshr|and |xor |mul |add |sub |phi |load |store '


def sh(cmd, cwd=WORK):
  return subprocess.run(cmd, cwd=cwd, shell=True, capture_output=True, text=True)


def histogram(text):
  hist = {}
  for m in re.findall(OPS, text):
    key = m.strip()
    hist[key] = hist.get(key, 0) + 1
  return dict(sorted(hist.items()))


def func_body(ll, name):
  m = re.search(r'define[^\n]*@' + name + r'\(.*?\n}\n', ll, re.S)
  return m.group(0) if m else ''


def main():
  if WORK.exists():
    shutil.rmtree(WORK)
  WORK.mkdir(parents=True)
  OUT.mkdir(parents=True, exist_ok=True)

  # 1. lists
  parts = []
  for args in ['--mapper-list', '--arch-list', '--arch-opts-list adres', '--arch-opts-list hycube',
               '-m ClusteredMapper --mapper-help', '-m ILPMapper --mapper-help']:
    r = sh(f'cgrame {args}')
    text = '\n'.join(l for l in (r.stdout + r.stderr).splitlines() if 'of CGRA-ME' not in l)
    parts.append(f'$ cgrame {args}\n{text.strip()}\n')
  (OUT / 'cgrame_lists.txt').write_text('\n'.join(parts))

  # 2. IR probe
  shutil.copy(SRC / 'idioms.c', WORK)
  shutil.copy(SRC / 'clamp_loop.c', WORK)
  ir = {'clang': sh('clang --version').stdout.splitlines()[0], 'O3': {}, 'no_instcombine': {}}
  sh('clang -O3 -fno-vectorize -fno-slp-vectorize -fno-unroll-loops -S -emit-llvm idioms.c -o o3.ll')
  sh('clang -O0 -Xclang -disable-O0-optnone -emit-llvm -c idioms.c -o i0.bc && '
     f'opt -passes="{NO_INSTCOMBINE}" i0.bc -o i1.bc && llvm-dis i1.bc -o noic.ll')
  for fn in ['sat16_branchfree', 'abs_branchfree', 'sat16_ternary', 'min_ternary']:
    ir['O3'][fn] = histogram(func_body((WORK / 'o3.ll').read_text(), fn))
    ir['no_instcombine'][fn] = histogram(func_body((WORK / 'noic.ll').read_text(), fn))
  r = sh(f'python3 {os.environ["CGRA_ME_SCRIPTSDIR"]}LoopParser.py clamp_loop.c clamp_loop.tagged.c clamp_loop.tag'
         ' && clang -O0 -Xclang -disable-O0-optnone -fno-vectorize -fno-slp-vectorize -fno-unroll-loops'
         ' -emit-llvm -c clamp_loop.tagged.c -o l0.bc'
         f' && opt -passes="{NO_INSTCOMBINE}" l0.bc -o l1.bc'
         f' && opt l1.bc -o /dev/null --load {LIB}llvm-pass-dfggen.so --load-pass-plugin {LIB}llvm-pass-dfggen.so'
         ' --passes=dfg-out -loop-tags loop --in-tag-pairs clamp_loop.tag')
  dfg = (WORK / 'graph_loop.dot')
  ops = {}
  if dfg.is_file():
    for op in re.findall(r'opcode=([a-z_]+)', dfg.read_text()):
      ops[op] = ops.get(op, 0) + 1
  ir['no_instcombine_pipeline'] = NO_INSTCOMBINE
  ir['clamp_loop_dfg'] = {'generated': r.returncode == 0 and dfg.is_file(), 'opcodes': dict(sorted(ops.items()))}
  ir['clamp_loop_dfg']['unsupported_present'] = any(k in ops for k in ('select',))
  (OUT / 'ir_probe.json').write_text(json.dumps(ir, indent=2) + '\n')

  # 3. ASHR probe
  (WORK / 'rtl').mkdir()
  sh('cgrame -c adres --arch-opts "rows=2 cols=2" --gen-verilog rtl')
  v = (WORK / 'rtl' / 'cgrame.v').read_text()
  mod = re.search(r'module cgrame_op_ashr_32b.*?endmodule', v, re.S).group(0)
  patched_line = re.search(r'assign c = [^;]*;', mod).group(0)
  unpatched = mod.replace('cgrame_op_ashr_32b', 'ashr_unpatched').replace('$signed(a) >>> b', 'a >>> b')
  cases = [(-100, 3), (-1, 1), (-32768, 13), (12345, 4), (-2147483648, 31)]
  tb = ['module tb;', '  reg [31:0] a, b; wire [31:0] c_new, c_old;',
        '  cgrame_op_ashr_32b #(.size(32)) u_new(.a(a), .b(b), .c(c_new));',
        '  ashr_unpatched #(.size(32)) u_old(.a(a), .b(b), .c(c_old));', '  initial begin']
  for a, b in cases:
    tb.append(f"    a = 32'h{a & 0xffffffff:08x}; b = {b}; #1 $display(\"%0d %0d %0d %0d\", $signed(a), b, $signed(c_new), $signed(c_old));")
  tb += ['    $finish;', '  end', 'endmodule']
  (WORK / 'ashr.v').write_text(mod + '\n' + unpatched + '\n' + '\n'.join(tb) + '\n')
  r = sh('iverilog -g2012 -o ashr.vvp ashr.v && vvp -n ashr.vvp')
  rows = []
  for line in r.stdout.splitlines():
    f = line.split()
    if len(f) == 4 and all(re.fullmatch(r'-?\d+', x) for x in f):
      a, b, new, old = map(int, f)
      rows.append({'a': a, 'shift': b, 'patched': new, 'unpatched': old, 'expected': a >> b,
                   'patched_ok': new == a >> b, 'unpatched_ok': old == a >> b})
  (OUT / 'ashr_probe.json').write_text(json.dumps(
      {'generated_line': patched_line, 'cases': rows,
       'patched_all_correct': bool(rows) and all(x['patched_ok'] for x in rows),
       'unpatched_wrong_on_negative': any(not x['unpatched_ok'] for x in rows if x['a'] < 0)}, indent=2) + '\n')
  print((OUT / 'ashr_probe.json').read_text())
  print(json.dumps(ir['clamp_loop_dfg']))
  ok = (ir['clamp_loop_dfg']['generated'] and not ir['clamp_loop_dfg']['unsupported_present']
        and bool(rows) and all(x['patched_ok'] for x in rows))
  return 0 if ok else 1


if __name__ == '__main__':
  raise SystemExit(main())
