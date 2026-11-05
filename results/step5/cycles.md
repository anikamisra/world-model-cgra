# Cycle counts (Step 5)

Machine-written by `eval/cycles.py` from `results/step5/regression.json` (RTL, every regression step), `results/step3/analytical.json` (model), `results/step3/mapping.csv` and `rtl/generated/<arch>/manifest.json`. With host = start to done + 2B = 128 words of host transfer (x in, h out) at 1 word per cycle. Full step = 8 block runs, reported as 8 x the block step (spec §3.4: one array instance per block, W_k resident), i.e. array-cycles; one instance running all 8 blocks in turn would also reload W, b and h, 12,544 words per block, which is not counted. Rollout = 15 steps.

| Array | RTL: start to done | RTL: with host | Model: kernel + config | RTL - model | RTL / model | Full step (RTL, with host) | 15-step rollout (RTL, with host) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| gru4 | 19413 | 19541 | 8645 + 10482 = 19127 | 286 | 1.015 | 156328 | 2344920 |
| hycube4 | 48235 | 48363 | 14170 + 32898 = 47068 | 1167 | 1.025 | 386904 | 5803560 |
| hycube8 | 65791 | 65919 | 13260 + 51462 = 64722 | 1069 | 1.016 | 527352 | 7910280 |

Where the RTL's cycles go (one block step):

| Array | Config loads x chain bits | Share of start to done | Kernel runs (Step 3 testbench cycles) | Per-run overhead (II + tail + 1 stop cycle) | Residual |
| --- | --- | --- | --- | --- | --- |
| gru4 | 3 x 3494 = 10482 | 54.0% | 8673 | 258 | 0 |
| hycube4 | 6 x 5483 = 32898 | 68.2% | 14361 | 976 | 0 |
| hycube8 | 6 x 8577 = 51462 | 78.2% | 13479 | 850 | 0 |
