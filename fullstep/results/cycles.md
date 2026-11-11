# Full acting step on the new array: cycles, memory, energy (analytical)

<!-- Written by fullstep/eval/cycle_model.py. Do not edit. -->

Planning clock 500 MHz. "in-order" = layers back to back with every epilogue exposed; "overlapped" = list schedule of the layer DAG (ARCH.md §4.4). Both include host I/O (observation in, action out). Unit pipeline depths are design targets, not measurements.

| preset | array | PEs | useful MACs | MAC bound | in-order cycles | overlapped cycles | overlapped us | MAC use | words per PE bank | weight SRAM Mbit | energy uJ (est.) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| size1m | 8x8 | 64 | 363,136 | 5,674 | 6,587 | 6,168 | 12.34 | 92% | 5,915 | 5.8 | 1.23-3.96 |
| size1m | 8x16 | 128 | 363,136 | 2,837 | 3,854 | 3,463 | 6.93 | 83% | 2,963 | 5.8 | 1.23-3.96 |
| size1m | 16x8 | 128 | 363,136 | 2,837 | 3,620 | 3,332 | 6.66 | 86% | 2,963 | 5.8 | 1.23-3.96 |
| size1m | 16x16 | 256 | 363,136 | 1,419 | 2,317 | 2,030 | 4.06 | 71% | 1,488 | 5.8 | 1.23-3.96 |
| size12m | 8x8 | 64 | 5,728,768 | 89,512 | 91,433 | 90,188 | 180.38 | 99% | 93,545 | 91.4 | 19.48-62.44 |
| size12m | 16x16 | 256 | 5,728,768 | 22,378 | 23,715 | 23,008 | 46.02 | 97% | 23,387 | 91.4 | 19.48-62.44 |

## Per layer: size1m, 8x8

| layer | kind | K | N | blocks | passes | K-split | MAC cycles | useful MACs | MAC use |
|---|---|---|---|---|---|---|---|---|---|
| enc/mlp0 | dense | 24 | 64 | 1 | 1 | 1 | 25 | 1,536 | 96% |
| enc/mlp1 | dense | 64 | 64 | 1 | 1 | 1 | 65 | 4,096 | 98% |
| enc/mlp2 | dense | 64 | 64 | 1 | 1 | 1 | 65 | 4,096 | 98% |
| dyn/dynin0 | dense | 512 | 64 | 1 | 1 | 1 | 513 | 32,768 | 100% |
| dyn/dynin1 | dense | 128 | 64 | 1 | 1 | 1 | 33 | 2,048 | 97% |
| dyn/dynin2 | dense | 6 | 64 | 1 | 1 | 1 | 7 | 384 | 86% |
| dyn/dynhid0 | block | 256 | 64 | 8 | 8 | 1 | 2,056 | 131,072 | 100% |
| dyn/dyngru | block | 64 | 192 | 8 | 24 | 1 | 1,560 | 98,304 | 98% |
| dyn/obs0 | dense | 576 | 64 | 1 | 1 | 1 | 577 | 36,864 | 100% |
| dyn/obslogit | dense | 64 | 128 | 1 | 2 | 1 | 130 | 8,192 | 98% |
| pol/mlp/linear0 | dense | 640 | 64 | 1 | 1 | 1 | 545 | 34,816 | 100% |
| pol/mlp/linear1 | dense | 64 | 64 | 1 | 1 | 1 | 65 | 4,096 | 98% |
| pol/mlp/linear2 | dense | 64 | 64 | 1 | 1 | 1 | 65 | 4,096 | 98% |
| pol/head (mean+stddev) | dense | 64 | 12 | 1 | 1 | 4 | 17 | 768 | 71% |

## Overlapped schedule: size1m, 8x8

| start | end | task | unit |
|---|---|---|---|
| 0 | 9 | symlog | epi |
| 0 | 519 | d0 | array |
| 519 | 558 | d1 | array |
| 519 | 567 | d0e | epi |
| 558 | 571 | d2 | array |
| 567 | 615 | d1e | epi |
| 571 | 602 | enc0 | array |
| 615 | 663 | d2e | epi |
| 655 | 2717 | hid | array |
| 663 | 711 | enc0e | epi |
| 2717 | 2788 | enc1 | array |
| 2717 | 2877 | hide | epi |
| 2813 | 4379 | gru | array |
| 2877 | 2925 | enc1e | epi |
| 4379 | 4399 | grue | gate |
| 4379 | 4450 | enc2 | array |
| 4450 | 4498 | enc2e | epi |
| 4450 | 4969 | p0_h | array |
| 4969 | 5040 | o_t | array |
| 5040 | 5558 | o_h | array |
| 5558 | 5606 | oe | epi |
| 5598 | 5734 | lg | array |
| 5734 | 5746 | lge | drain |
| 5746 | 5786 | samp | sampler |
| 5786 | 5824 | p0_z | array |
| 5824 | 5872 | p0e | epi |
| 5864 | 5935 | p1 | array |
| 5935 | 5983 | p1e | epi |
| 5975 | 6046 | p2 | array |
| 6046 | 6094 | p2e | epi |
| 6086 | 6109 | hd | array |
| 6109 | 6137 | hde | act |

## In-order schedule: size1m, 8x8

| layer | MAC cycles | epilogue cycles | total |
|---|---|---|---|
| enc/mlp0 | 31 | 48 | 79 |
| enc/mlp1 | 71 | 48 | 119 |
| enc/mlp2 | 71 | 48 | 119 |
| dyn/dynin0 | 519 | 48 | 567 |
| dyn/dynin1 | 39 | 48 | 87 |
| dyn/dynin2 | 13 | 48 | 61 |
| dyn/dynhid0 | 2062 | 160 | 2222 |
| dyn/dyngru | 1566 | 20 | 1586 |
| dyn/obs0 | 583 | 48 | 631 |
| dyn/obslogit | 136 | 52 | 188 |
| pol/mlp/linear0 | 551 | 48 | 599 |
| pol/mlp/linear1 | 71 | 48 | 119 |
| pol/mlp/linear2 | 71 | 48 | 119 |
| pol/head (mean+stddev) | 23 | 28 | 51 |

Logic area estimate (8x8): 0.65 mm^2 (Nangate45; PE and GRU gating unit synthesized in the rc_cgra work, norm SFU, scalar unit, sampler, action unit and controller estimated), weight SRAM 3.6 mm^2 at 0.6 um^2/bit (assumed).
