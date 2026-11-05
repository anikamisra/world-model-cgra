# Kernel placement (Step 3)

Machine-written by `cgra/placement.py` from CGRA-ME's `mapping.dot` and `final.dot` of every scheduled kernel (the listed Step 3 mappings of each array in `rtl/generated/`). A context is a cycle within the II; each function unit runs at most one op per context. Constants are counted, not listed.

| Array | Kernel | II | Ops | PEs computing | PEs only routing or holding constants | Memory ports used | IO pins used |
| --- | --- | --- | --- | --- | --- | --- | --- |
| gru4 | `gru_mac` | 2 | 29 | 14 | 2 | 6 | 0 |
| gru4 | `gru_gate_r_x` | 3 | 30 | 12 | 4 | 6 | 0 |
| gru4 | `gru_gate_h_x` | 2 | 28 | 14 | 2 | 6 | 0 |
| hycube4 | `gru_mac1` | 1 | 16 | 13 | 2 | 3 | 2 |
| hycube4 | `gru_pre` | 2 | 26 | 13 | 3 | 3 | 3 |
| hycube4 | `gru_act` | 5 | 38 | 12 | 4 | 3 | 3 |
| hycube4 | `gru_rc` | 2 | 33 | 16 | 0 | 3 | 0 |
| hycube4 | `gru_blend` | 3 | 36 | 16 | 0 | 4 | 0 |
| hycube8 | `gru_mac1` | 1 | 16 | 13 | 3 | 3 | 2 |
| hycube8 | `gru_pre` | 1 | 26 | 22 | 24 | 4 | 3 |
| hycube8 | `gru_act` | 2 | 38 | 24 | 35 | 4 | 3 |
| hycube8 | `gru_rc` | 1 | 33 | 30 | 26 | 3 | 0 |
| hycube8 | `gru_blend` | 2 | 36 | 20 | 34 | 4 | 0 |

## gru4: `gru_mac` (II 2)

- `mem_0`: c1 mem_unit store
- `mem_3`: c0 mem_unit load
- `mem_right_0`: c0 mem_unit load
- `mem_right_1`: c0 mem_unit load
- `mem_right_2`: c1 mem_unit load
- `mem_right_3`: c0 mem_unit store, c1 mem_unit store
- `pe_c0_r0`: c0 ALU ashr; 1 const
- `pe_c0_r1`: c0 ALU and, c1 ALU add; 2 const
- `pe_c0_r2`: c0 MUL mul, c1 ALU shl; 2 const
- `pe_c0_r3`: c0 MUL add; 1 const
- `pe_c1_r0`: c0 ALU add, c1 ALU shl; 2 const
- `pe_c1_r1`: c1 ALU add; 1 const
- `pe_c1_r2`: c1 ALU add; 1 const
- `pe_c1_r3`: routes
- `pe_c2_r0`: c1 ALU shl; 1 const
- `pe_c2_r1`: c0 ALU mul, c1 ALU add
- `pe_c2_r2`: c0 ALU add, c1 ALU add; 1 const
- `pe_c2_r3`: routes
- `pe_c3_r0`: c0 ALU add; 1 const
- `pe_c3_r1`: c0 ALU mul, c1 ALU add
- `pe_c3_r2`: c0 ALU add, c1 ALU add; 2 const
- `pe_c3_r3`: c0 ALU add, c1 ALU mul

## gru4: `gru_gate_r_x` (II 3)

- `mem_1`: c1 mem_unit load
- `mem_2`: c1 mem_unit load
- `mem_3`: c1 mem_unit load
- `mem_right_0`: c1 mem_unit load
- `mem_right_2`: c1 mem_unit load
- `mem_right_3`: c1 mem_unit load, c2 mem_unit store
- `pe_c0_r0`: c1 ALU add; 1 const
- `pe_c0_r1`: c0 MUL add, c1 MUL add; 2 const
- `pe_c0_r2`: c0 ALU sub, c1 MUL add; 1 const
- `pe_c0_r3`: routes
- `pe_c1_r0`: c1 ALU add; 1 const
- `pe_c1_r1`: c0 ALU shl, c1 ALU add, c2 ALU shl; 3 const
- `pe_c1_r2`: c0 ALU add, c1 ALU add, c2 ALU shl; 3 const
- `pe_c1_r3`: c1 ALU add; 1 const
- `pe_c2_r0`: routes
- `pe_c2_r1`: c1 ALU add
- `pe_c2_r2`: routes
- `pe_c2_r3`: c1 ALU add; 1 const
- `pe_c3_r0`: c0 ALU shl, c1 ALU add, c2 ACT rsat16; 2 const
- `pe_c3_r1`: c0 ACT act16, c1 ALU mul, c2 ACT rsat16; 2 const
- `pe_c3_r2`: c0 ALU sub, c2 ACT rsat16; 1 const
- `pe_c3_r3`: routes

## gru4: `gru_gate_h_x` (II 2)

- `mem_0`: c0 mem_unit load
- `mem_1`: c0 mem_unit load
- `mem_2`: c0 mem_unit load
- `mem_right_0`: c0 mem_unit store
- `mem_right_2`: c0 mem_unit load
- `mem_right_3`: c0 mem_unit load
- `pe_c0_r0`: c0 MUL add, c1 MUL add; 1 const
- `pe_c0_r1`: c0 ALU sub
- `pe_c0_r2`: c0 ALU shl, c1 ALU add; 2 const
- `pe_c0_r3`: c0 ALU add; 1 const
- `pe_c1_r0`: c0 ALU add, c1 ALU add; 2 const
- `pe_c1_r1`: c0 ALU shl; 1 const
- `pe_c1_r2`: c0 ALU shl, c1 ALU add; 1 const
- `pe_c1_r3`: c0 ALU add, c1 ALU add; 2 const
- `pe_c2_r0`: routes
- `pe_c2_r1`: c0 ALU ashr; 1 const
- `pe_c2_r2`: c0 ALU mul, c1 ALU add; 1 const
- `pe_c2_r3`: routes
- `pe_c3_r0`: c0 ACT rsat16; 1 const
- `pe_c3_r1`: c0 ACT act16, c1 ALU sub; 1 const
- `pe_c3_r2`: c0 ACT rsat16, c1 ACT act16; 2 const
- `pe_c3_r3`: c0 ALU add; 1 const

## hycube4: `gru_mac1` (II 1)

- `io_bottom_3`: c0 IOPin input
- `io_right_1`: c0 IOPin input
- `mem_0`: c0 mem_unit load
- `mem_1`: c0 mem_unit store
- `mem_2`: c0 mem_unit load
- `pe_c0_r0`: c0 ALU add
- `pe_c0_r1`: c0 ALU shl; 1 const
- `pe_c0_r2`: c0 ALU and; 1 const
- `pe_c0_r3`: c0 ALU add; 1 const
- `pe_c1_r0`: c0 ALU mul
- `pe_c1_r1`: c0 ALU mul; 1 const
- `pe_c1_r2`: c0 ALU add; 1 const
- `pe_c1_r3`: c0 ALU ashr; 1 const
- `pe_c2_r1`: c0 ALU add
- `pe_c2_r2`: c0 ALU shl; 1 const
- `pe_c2_r3`: c0 ALU shl; 1 const
- `pe_c3_r0`: routes
- `pe_c3_r1`: c0 ALU add
- `pe_c3_r2`: c0 ALU add
- `pe_c3_r3`: routes

## hycube4: `gru_pre` (II 2)

- `io_right_0`: c0 IOPin input
- `io_right_2`: c0 IOPin input
- `io_top_0`: c0 IOPin input
- `mem_0`: c0 mem_unit load, c1 mem_unit load
- `mem_2`: c1 mem_unit load
- `mem_3`: c0 mem_unit store
- `pe_c0_r0`: c1 ALU add
- `pe_c0_r1`: c0 ALU sub, c1 ALU shl; 1 const
- `pe_c0_r2`: routes
- `pe_c0_r3`: c0 ALU add, c1 ALU and; 1 const
- `pe_c1_r0`: c0 ALU add, c1 ALU add; 1 const
- `pe_c1_r1`: c0 ALU add, c1 ALU add; 1 const
- `pe_c1_r2`: c0 ALU add, c1 ALU add; 2 const
- `pe_c1_r3`: c0 ALU xor, c1 ALU ashr; 2 const
- `pe_c2_r0`: c0 ALU shl; 1 const
- `pe_c2_r1`: c0 ALU add, c1 ALU ashr; 2 const
- `pe_c2_r2`: c0 ALU and, c1 ALU ashr; 1 const
- `pe_c2_r3`: routes
- `pe_c3_r0`: c1 ALU add
- `pe_c3_r1`: c0 ALU shl, c1 ALU add; 2 const
- `pe_c3_r2`: c1 ALU add
- `pe_c3_r3`: routes

## hycube4: `gru_act` (II 5)

- `io_bottom_2`: c0 IOPin input
- `io_right_1`: c0 IOPin input
- `io_right_3`: c0 IOPin input
- `mem_0`: c1 mem_unit load, c4 mem_unit store
- `mem_2`: c1 mem_unit load
- `mem_3`: c3 mem_unit load
- `pe_c0_r0`: c0 ALU shl, c4 ALU and; 2 const
- `pe_c0_r1`: c1 ALU add, c3 ALU xor; 2 const
- `pe_c0_r2`: c1 ALU add, c2 ALU add, c3 ALU mul, c4 ALU add; 3 const
- `pe_c0_r3`: c2 ALU and, c3 ALU xor, c4 ALU sub
- `pe_c1_r0`: c1 ALU add, c2 ALU ashr, c3 ALU and, c4 ALU add; 3 const
- `pe_c1_r1`: routes
- `pe_c1_r2`: c0 ALU ashr, c1 ALU add; 1 const
- `pe_c1_r3`: c0 ALU ashr, c1 ALU and, c3 ALU or, c4 ALU add; 2 const
- `pe_c2_r0`: c0 ALU ashr, c1 ALU add, c2 ALU ashr; 3 const
- `pe_c2_r1`: routes
- `pe_c2_r2`: routes
- `pe_c2_r3`: c1 ALU add, c2 ALU shl, c3 ALU add; 2 const
- `pe_c3_r0`: c0 ALU and, c2 ALU ashr, c3 ALU xor, c4 ALU sub; 2 const
- `pe_c3_r1`: routes
- `pe_c3_r2`: c1 ALU ashr
- `pe_c3_r3`: c0 ALU add, c3 ALU add

## hycube4: `gru_rc` (II 2)

- `mem_0`: c0 mem_unit load
- `mem_2`: c0 mem_unit load
- `mem_3`: c1 mem_unit store
- `pe_c0_r0`: c0 ALU add; 1 const
- `pe_c0_r1`: c0 ALU add, c1 ALU ashr; 2 const
- `pe_c0_r2`: c0 ALU ashr, c1 ALU and; 1 const
- `pe_c0_r3`: c0 ALU add, c1 ALU add; 2 const
- `pe_c1_r0`: c0 ALU add, c1 ALU add; 2 const
- `pe_c1_r1`: c0 ALU add, c1 ALU add; 2 const
- `pe_c1_r2`: c0 ALU ashr, c1 ALU add; 2 const
- `pe_c1_r3`: c0 ALU ashr, c1 ALU xor; 2 const
- `pe_c2_r0`: c0 ALU shl, c1 ALU add; 2 const
- `pe_c2_r1`: c0 ALU ashr, c1 ALU and; 1 const
- `pe_c2_r2`: c0 ALU add, c1 ALU add; 2 const
- `pe_c2_r3`: c0 ALU and, c1 ALU add; 1 const
- `pe_c3_r0`: c0 ALU add; 1 const
- `pe_c3_r1`: c0 ALU and, c1 ALU xor; 1 const
- `pe_c3_r2`: c0 ALU ashr, c1 ALU add; 2 const
- `pe_c3_r3`: c0 ALU mul, c1 ALU add; 1 const

## hycube4: `gru_blend` (II 3)

- `mem_0`: c1 mem_unit load
- `mem_1`: c1 mem_unit load
- `mem_2`: c1 mem_unit load
- `mem_3`: c0 mem_unit store
- `pe_c0_r0`: c0 ALU sub
- `pe_c0_r1`: c1 ALU add, c2 ALU add; 2 const
- `pe_c0_r2`: c0 ALU add, c1 ALU ashr; 2 const
- `pe_c0_r3`: c0 ALU add, c1 ALU xor, c2 ALU and; 2 const
- `pe_c1_r0`: c0 ALU add, c1 ALU ashr, c2 ALU and; 2 const
- `pe_c1_r1`: c1 ALU add; 1 const
- `pe_c1_r2`: c0 ALU add, c1 ALU add, c2 ALU add; 3 const
- `pe_c1_r3`: c0 ALU ashr; 1 const
- `pe_c2_r0`: c0 ALU add, c1 ALU add, c2 ALU shl; 3 const
- `pe_c2_r1`: c0 ALU xor, c2 ALU ashr; 2 const
- `pe_c2_r2`: c0 ALU and, c1 ALU add; 1 const
- `pe_c2_r3`: c1 ALU add, c2 ALU ashr; 2 const
- `pe_c3_r0`: c1 ALU add; 1 const
- `pe_c3_r1`: c1 ALU and, c2 ALU add; 1 const
- `pe_c3_r2`: c0 ALU mul, c1 ALU add; 1 const
- `pe_c3_r3`: c0 ALU add, c2 ALU ashr; 1 const

## hycube8: `gru_mac1` (II 1)

- `io_top_2`: c0 IOPin input
- `io_top_3`: c0 IOPin input
- `mem_0`: c0 mem_unit load
- `mem_2`: c0 mem_unit load
- `mem_3`: c0 mem_unit store
- `pe_c0_r0`: c0 ALU mul
- `pe_c0_r1`: c0 ALU add
- `pe_c0_r2`: routes
- `pe_c0_r3`: routes
- `pe_c1_r0`: c0 ALU add
- `pe_c1_r1`: c0 ALU mul; 1 const
- `pe_c1_r2`: c0 ALU add; 1 const
- `pe_c1_r3`: c0 ALU shl; 1 const
- `pe_c2_r0`: c0 ALU add
- `pe_c2_r1`: c0 ALU add
- `pe_c2_r2`: c0 ALU shl; 1 const
- `pe_c2_r3`: c0 ALU and; 1 const
- `pe_c3_r0`: routes
- `pe_c3_r1`: c0 ALU shl; 1 const
- `pe_c3_r2`: c0 ALU ashr; 1 const
- `pe_c3_r3`: c0 ALU add; 1 const

## hycube8: `gru_pre` (II 1)

- `io_top_0`: c0 IOPin input
- `io_top_6`: c0 IOPin input
- `io_top_7`: c0 IOPin input
- `mem_0`: c0 mem_unit load
- `mem_1`: c0 mem_unit load
- `mem_2`: c0 mem_unit load
- `mem_7`: c0 mem_unit store
- `pe_c0_r0`: c0 ALU add
- `pe_c0_r1`: c0 ALU add
- `pe_c0_r2`: c0 ALU sub
- `pe_c0_r3`: c0 ALU add; 1 const
- `pe_c0_r4`: routes
- `pe_c0_r5`: c0 ALU ashr; 1 const
- `pe_c0_r6`: c0 ALU and
- `pe_c0_r7`: c0 ALU add; 1 const
- `pe_c1_r0`: c0 ALU shl; 1 const
- `pe_c1_r1`: c0 ALU add; 1 const
- `pe_c1_r2`: c0 ALU add
- `pe_c1_r3`: c0 ALU add; 1 const
- `pe_c1_r4`: routes
- `pe_c1_r5`: routes
- `pe_c1_r6`: c0 ALU xor; 1 const
- `pe_c2_r0`: routes
- `pe_c2_r1`: routes
- `pe_c2_r2`: c0 ALU add; 1 const
- `pe_c2_r3`: routes
- `pe_c2_r4`: routes
- `pe_c2_r5`: routes
- `pe_c3_r0`: c0 ALU shl; 1 const
- `pe_c3_r1`: routes
- `pe_c3_r2`: routes
- `pe_c3_r3`: routes
- `pe_c3_r4`: routes
- `pe_c3_r5`: routes
- `pe_c4_r0`: c0 ALU add; 1 const
- `pe_c4_r1`: routes
- `pe_c4_r2`: c0 ALU add; 1 const
- `pe_c4_r3`: c0 ALU ashr; 1 const
- `pe_c4_r4`: c0 ALU and
- `pe_c4_r5`: routes
- `pe_c5_r0`: c0 ALU shl; 1 const
- `pe_c5_r2`: routes
- `pe_c5_r3`: routes
- `pe_c5_r4`: c0 ALU ashr; 1 const
- `pe_c5_r5`: routes
- `pe_c6_r0`: c0 ALU add
- `pe_c6_r4`: routes
- `pe_c6_r5`: routes
- `pe_c7_r0`: c0 ALU add
- `pe_c7_r1`: routes
- `pe_c7_r2`: routes
- `pe_c7_r3`: routes
- `pe_c7_r4`: routes

## hycube8: `gru_act` (II 2)

- `io_bottom_3`: c0 IOPin input
- `io_right_2`: c0 IOPin input
- `io_top_7`: c0 IOPin input
- `mem_2`: c0 mem_unit load
- `mem_4`: c0 mem_unit load
- `mem_6`: c1 mem_unit load
- `mem_7`: c1 mem_unit store
- `pe_c0_r0`: c0 ALU xor, c1 ALU sub
- `pe_c0_r1`: routes
- `pe_c0_r2`: routes
- `pe_c0_r3`: c0 ALU mul, c1 ALU add; 1 const
- `pe_c0_r4`: routes
- `pe_c0_r5`: routes
- `pe_c0_r6`: routes
- `pe_c1_r0`: routes
- `pe_c1_r1`: routes
- `pe_c1_r2`: routes
- `pe_c1_r3`: routes
- `pe_c1_r4`: routes
- `pe_c1_r5`: c0 ALU and, c1 ALU xor; 2 const
- `pe_c1_r6`: routes
- `pe_c1_r7`: c0 ALU ashr; 1 const
- `pe_c2_r0`: c0 ALU add; 1 const
- `pe_c2_r1`: c0 ALU ashr, c1 ALU add; 1 const
- `pe_c2_r2`: c1 ALU add; 1 const
- `pe_c2_r3`: c0 ALU and, c1 ALU ashr; 1 const
- `pe_c2_r4`: c0 ALU add; 1 const
- `pe_c2_r5`: routes
- `pe_c2_r6`: routes
- `pe_c2_r7`: c1 ALU add; 1 const
- `pe_c3_r0`: routes
- `pe_c3_r1`: routes
- `pe_c3_r2`: routes
- `pe_c3_r3`: routes
- `pe_c3_r4`: c0 ALU add, c1 ALU shl; 2 const
- `pe_c3_r5`: routes
- `pe_c3_r6`: c1 ALU add
- `pe_c3_r7`: routes
- `pe_c4_r0`: c1 ALU or
- `pe_c4_r1`: routes
- `pe_c4_r2`: routes
- `pe_c4_r3`: routes
- `pe_c4_r4`: routes
- `pe_c4_r5`: c0 ALU add, c1 ALU add; 2 const
- `pe_c4_r6`: c0 ALU ashr
- `pe_c4_r7`: c0 ALU ashr; 1 const
- `pe_c5_r0`: routes
- `pe_c5_r1`: c0 ALU and
- `pe_c5_r2`: routes
- `pe_c5_r3`: routes
- `pe_c5_r4`: routes
- `pe_c5_r5`: c0 ALU ashr, c1 ALU and; 1 const
- `pe_c5_r6`: c0 ALU and, c1 ALU sub; 1 const
- `pe_c5_r7`: c0 ALU xor
- `pe_c6_r0`: c0 ALU shl, c1 ALU add; 2 const
- `pe_c6_r1`: routes
- `pe_c6_r2`: routes
- `pe_c6_r3`: routes
- `pe_c6_r4`: routes
- `pe_c6_r5`: routes
- `pe_c6_r6`: routes
- `pe_c6_r7`: routes
- `pe_c7_r0`: c1 ALU add
- `pe_c7_r2`: c1 ALU add
- `pe_c7_r6`: routes
- `pe_c7_r7`: c1 ALU ashr; 1 const

## hycube8: `gru_rc` (II 1)

- `mem_0`: c0 mem_unit store
- `mem_6`: c0 mem_unit load
- `mem_7`: c0 mem_unit load
- `pe_c0_r1`: c0 ALU add; 1 const
- `pe_c0_r2`: routes
- `pe_c0_r3`: c0 ALU and
- `pe_c0_r4`: c0 ALU xor; 1 const
- `pe_c0_r5`: routes
- `pe_c0_r6`: routes
- `pe_c0_r7`: routes
- `pe_c1_r1`: c0 ALU add; 1 const
- `pe_c1_r2`: c0 ALU add; 1 const
- `pe_c1_r3`: routes
- `pe_c1_r4`: c0 ALU ashr; 1 const
- `pe_c1_r6`: c0 ALU add; 1 const
- `pe_c1_r7`: c0 ALU add; 1 const
- `pe_c2_r1`: c0 ALU and
- `pe_c2_r2`: routes
- `pe_c2_r3`: routes
- `pe_c2_r4`: routes
- `pe_c2_r6`: routes
- `pe_c2_r7`: c0 ALU add; 1 const
- `pe_c3_r0`: routes
- `pe_c3_r1`: c0 ALU ashr; 1 const
- `pe_c3_r2`: routes
- `pe_c3_r3`: routes
- `pe_c3_r4`: routes
- `pe_c3_r6`: routes
- `pe_c3_r7`: routes
- `pe_c4_r0`: c0 ALU ashr; 1 const
- `pe_c4_r1`: routes
- `pe_c4_r2`: c0 ALU add; 1 const
- `pe_c4_r4`: routes
- `pe_c4_r5`: c0 ALU add; 1 const
- `pe_c4_r6`: c0 ALU ashr; 1 const
- `pe_c4_r7`: c0 ALU add; 1 const
- `pe_c5_r0`: c0 ALU add; 1 const
- `pe_c5_r1`: c0 ALU xor; 1 const
- `pe_c5_r2`: c0 ALU ashr; 1 const
- `pe_c5_r4`: c0 ALU ashr; 1 const
- `pe_c5_r5`: c0 ALU add; 1 const
- `pe_c5_r6`: routes
- `pe_c5_r7`: c0 ALU shl; 1 const
- `pe_c6_r0`: c0 ALU mul
- `pe_c6_r1`: c0 ALU and
- `pe_c6_r2`: routes
- `pe_c6_r3`: c0 ALU add; 1 const
- `pe_c6_r4`: c0 ALU and
- `pe_c6_r5`: routes
- `pe_c6_r6`: routes
- `pe_c6_r7`: c0 ALU add; 1 const
- `pe_c7_r0`: c0 ALU add; 1 const
- `pe_c7_r1`: routes
- `pe_c7_r2`: routes
- `pe_c7_r3`: c0 ALU add; 1 const
- `pe_c7_r4`: routes
- `pe_c7_r5`: routes
- `pe_c7_r6`: routes
- `pe_c7_r7`: c0 ALU add; 1 const

## hycube8: `gru_blend` (II 2)

- `mem_0`: c0 mem_unit store
- `mem_5`: c0 mem_unit load
- `mem_6`: c0 mem_unit load
- `mem_7`: c0 mem_unit load
- `pe_c0_r0`: routes
- `pe_c0_r1`: routes
- `pe_c0_r2`: routes
- `pe_c0_r3`: routes
- `pe_c0_r4`: routes
- `pe_c0_r5`: routes
- `pe_c0_r6`: c0 ALU add; 1 const
- `pe_c0_r7`: c0 ALU sub
- `pe_c1_r0`: routes
- `pe_c1_r1`: routes
- `pe_c1_r3`: routes
- `pe_c1_r4`: routes
- `pe_c1_r5`: c0 ALU add, c1 ALU ashr; 2 const
- `pe_c1_r6`: c0 ALU add; 1 const
- `pe_c1_r7`: routes
- `pe_c2_r0`: c0 ALU add, c1 ALU add; 2 const
- `pe_c2_r1`: c0 ALU xor, c1 ALU and; 1 const
- `pe_c2_r3`: routes
- `pe_c2_r4`: routes
- `pe_c2_r5`: routes
- `pe_c2_r6`: routes
- `pe_c2_r7`: routes
- `pe_c3_r0`: c0 ALU add; 1 const
- `pe_c3_r1`: c1 ALU ashr; 1 const
- `pe_c3_r4`: routes
- `pe_c3_r5`: c0 ALU add, c1 ALU add; 2 const
- `pe_c3_r6`: c1 ALU add; 1 const
- `pe_c3_r7`: c0 ALU shl, c1 ALU add; 2 const
- `pe_c4_r0`: routes
- `pe_c4_r1`: routes
- `pe_c4_r4`: routes
- `pe_c4_r5`: c0 ALU ashr, c1 ALU and; 1 const
- `pe_c4_r6`: routes
- `pe_c4_r7`: routes
- `pe_c5_r0`: c0 ALU and, c1 ALU ashr; 1 const
- `pe_c5_r1`: routes
- `pe_c5_r2`: routes
- `pe_c5_r3`: routes
- `pe_c5_r4`: routes
- `pe_c5_r5`: c0 ALU add, c1 ALU add; 2 const
- `pe_c5_r7`: routes
- `pe_c6_r0`: routes
- `pe_c6_r1`: routes
- `pe_c6_r2`: routes
- `pe_c6_r5`: c0 ALU ashr; 1 const
- `pe_c6_r7`: routes
- `pe_c7_r0`: c0 ALU add, c1 ALU add; 1 const
- `pe_c7_r1`: c0 ALU ashr, c1 ALU add; 2 const
- `pe_c7_r2`: c0 ALU mul, c1 ALU add; 1 const
- `pe_c7_r3`: routes
- `pe_c7_r4`: routes
- `pe_c7_r5`: c0 ALU and, c1 ALU xor; 1 const
- `pe_c7_r6`: routes
- `pe_c7_r7`: c0 ALU add; 1 const
