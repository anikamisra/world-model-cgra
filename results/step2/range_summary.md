# Range summary (Step 2)

Machine-written by `workload/range_summary.py` from the committed vectors.

Real data: 30 files, 310 steps x 8 blocks (checkpoint 257f228bf4f0). Directed: 8 files (crafted to hit the limits; not checked against triggers).

| Quantity | Real data | Trigger (spec §3.1) | Directed |
| --- | --- | --- | --- |
| max abs x (float dump) | 9.6635 | >= 16 | 16.0000 |
| max abs x (closed loop, Q4.11) | 9.6641 | >= 16 | 16.0000 |
| max abs W | 2.5714 | >= 4 | 4.0000 |
| max abs b (-1 folded) | 1.1213 | >= 4 | 4.0000 |
| max abs accumulator partial sum (float, dumped x) | 20.2677 | >= 128 | 67.9999 |
| max abs accumulator partial sum (fixed, dumped x) | 20.2674 | >= 128 | 67.9999 |
| max abs accumulator partial sum (fixed, closed-loop x) | 20.2821 | >= 128 | 67.9999 |
| max abs gate pre-activation (float dump, checkpoint bias) | 21.2079 | - | 68.9999 |
| max abs h | 0.9946 | - | 1.0000 |

| Trigger | Fired |
| --- | --- |
| x_reaches_16 | False |
| w_reaches_4 | False |
| b_folded_reaches_4 | False |
| acc_partial_reaches_128 | False |

**Within all triggers**
