"""Check that every result number in docs/WRITEUP.md links to a file in results/ (spec §6 Step 6).

Usage (repo root): python3 scripts/check_writeup.py
Exits 1 and lists the offending blocks otherwise.

Scope: the parts of the write-up that report results: the Overview, every "### Results",
"### Rerun from a fresh clone" and "### Findings while verifying" section, and "Known limitations".
The other sections hold design parameters, spec targets and process facts, whose sources are
params/gru_params.yaml and docs/RSSM_team_plan.md; a result quoted there (e.g. under "Deviations from
the spec") cites its results/ file by convention, which this check does not enforce, but every
citation anywhere must name an existing file, and a bare name exactly one file under results/.
Rule: in scope, every paragraph, bullet item and table that contains a number cites a results
file: a path under results/, or the file name of one (e.g. `cycles.md`, which must then be unique
under results/). A table or a list may be cited once, by the paragraph that introduces it (the one
right before it). Every cited results file must exist.
Not counted as numbers: inline code and fenced code blocks; step, section, change and PR
references (Step 3, §3.1, change 8, PR #4); array sizes (4×4); versions (2.0.1); dates; the B = 64
block size; and names that contain digits (DreamerV3, H100, Nangate45, Q4.11, int16, 32-bit).
"""
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
WRITEUP = REPO / 'docs' / 'WRITEUP.md'
RESULTS = REPO / 'results'
SCOPED = re.compile(r'^(## Overview|### Results|### Rerun from a fresh clone|### Findings while verifying|'
                    r'## Known limitations)')
NOT_NUMBERS = [
    r'`[^`]*`',                                  # inline code
    r'\[[^\]]*\]\([^)]*\)',                       # links (their targets are checked separately)
    r'\bSteps? \d+(?:\s*[–-]\s*\d+)?', r'§\s?\d+(?:\.\d+)*', r'\bchanges? \d+(?:\s*[–-]\s*\d+)?',
    r'\bPRs? #\d+', r'\d+\s?×\s?\d+', r'\b\d+\.\d+\.\d+\b', r'\b20\d\d-\d\d-\d\d\b', r'\bB = 64\b',
    r'\bverify-step\d\b', r'\bstep\d\b',
    # names, not numbers: products, presets, formats and bit widths
    r'\bDreamerV3\b', r'\bsize1?2?m\b', r'\bH100\b', r'\bNangate45\b', r'\bsky130\b', r'\bx86_64\b',
    r'\barm64\b', r'\bM5\b', r'\bQ\d+\.\d+\b', r'\b(?:b?float|u?int)\d+\b', r'\b\d+-bit\b',
]


def blocks(lines):
  """(section heading, first line number, text, kind) for paragraphs, list items and tables."""
  out, cur, kind, start, section, fence = [], [], None, 0, '', False
  def flush():
    nonlocal cur, kind
    if cur:
      out.append((section, start, '\n'.join(cur), kind))
    cur, kind = [], None
  for i, line in enumerate(lines, 1):
    if line.startswith('```'):
      flush()
      fence = not fence
      continue
    if fence:
      continue
    if line.startswith('#'):
      flush()
      section = line.strip()
      continue
    if not line.strip() or line.strip() == '---':
      flush()
      continue
    k = 'table' if line.startswith('|') else 'item' if re.match(r'\s*(?:[-*]|\d+\.)\s', line) else None
    if k == 'item' and not line.startswith(' ') or (k == 'table' and kind != 'table') or (k is None and kind == 'table'):
      flush()
    if not cur:
      kind, start = (k or 'para'), i
    cur.append(line)
  flush()
  return out


def cites(text):
  names = set(re.findall(r'results/[\w./{},<>*-]+', text))
  names |= {n for n in re.findall(r'`([\w.{},<>*-]+\.(?:md|csv|json|png|\{[\w,]+\}))`', text)}
  return {n.rstrip('.,;:)') for n in names}


def expand(name):
  """results/x.{json,md} -> both; <arch> and * -> glob."""
  m = re.search(r'\{([^}]*)\}', name)
  if m:
    return [e for alt in m.group(1).split(',') for e in expand(name[:m.start()] + alt + name[m.end():])]
  return [re.sub(r'<[^>]*>', '*', name)]


def resolve(name):
  found = []
  for n in expand(name):
    found += list(REPO.glob(n)) if n.startswith('results/') else list(RESULTS.rglob(n))
  return found


def has_number(text):
  for pat in NOT_NUMBERS:
    text = re.sub(pat, ' ', text)
  return re.search(r'\d', text) is not None


def main():
  lines = WRITEUP.read_text().splitlines()
  bad, missing = [], []
  bl = blocks(lines)
  ambiguous = []
  for idx, (section, line_no, text, kind) in enumerate(bl):
    names = cites(text)
    for n in names:  # a cited results file must exist (bare names may also be other committed files)
      if not resolve(n) and (n.startswith('results/') or not any(list(REPO.rglob(e)) for e in expand(n))):
        missing.append((line_no, n))
      if not n.startswith('results/') and '<' not in n and '*' not in n:  # a bare name names one file
        many = [e for e in expand(n) if len(list(RESULTS.rglob(e))) > 1]
        if many:
          ambiguous.append((line_no, n, many))
    scoped = bool(SCOPED.match(section))
    if not scoped or not has_number(text):
      continue
    ok = any(resolve(n) for n in names)
    if not ok and idx > 0 and kind in ('table', 'item'):
      # a table or list may be cited by the paragraph (or list lead-in) right before it
      j = idx - 1
      while j >= 0 and bl[j][3] == kind and bl[j][0] == section:
        if any(resolve(n) for n in cites(bl[j][2])):
          ok = True
          break
        j -= 1
      if not ok and j >= 0 and bl[j][0] == section and any(resolve(n) for n in cites(bl[j][2])):
        ok = True
    if not ok:
      bad.append((line_no, section, text.splitlines()[0][:110]))
  for line_no, section, first in bad:
    print(f'docs/WRITEUP.md:{line_no}: [{section}] number without a results/ citation: {first}')
  for line_no, n in missing:
    print(f'docs/WRITEUP.md:{line_no}: cites {n}, which does not exist')
  for line_no, n, many in ambiguous:
    print(f'docs/WRITEUP.md:{line_no}: cites {n}, but results/ has several {", ".join(many)}: give the path')
  n_scoped = sum(1 for s, _, t, _ in bl if SCOPED.match(s) and has_number(t))
  print(f'check_writeup: {n_scoped} result blocks with numbers, {len(bad)} without a results/ citation, '
        f'{len(missing)} citations of missing files, {len(ambiguous)} ambiguous bare names')
  return 1 if bad or missing or ambiguous else 0


if __name__ == '__main__':
  sys.exit(main())
