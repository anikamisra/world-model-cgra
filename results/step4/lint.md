# Lint (Step 4)

Machine-written by `rtl/lint.py`: `verilator --lint-only -Wall` (Verilator 5.020 2024-01-01 rev (Debian 5.020-1)) of `rtl/gru_block.sv` with each array of `rtl/generated/`. Waivers: `rtl/lint.vlt` (CGRA-ME's generated `cgrame.v` only; each rule is justified in that file), plus inline waivers in our own RTL, listed in its header: UNUSEDSIGNAL on two unused array outputs in `rtl/gru_block.sv`, UNUSEDPARAM in the two constants packages. "Without waivers" counts warnings without `lint.vlt`; the inline waivers apply in both runs.

| Array | Warnings with waivers | Warnings without waivers (rule, file: count) |
| --- | --- | --- |
| gru4 | 0 | DECLFILENAME rtl/generated/gru4/cgrame.v: 1; GENUNNAMED rtl/generated/gru4/cgrame.v: 4; UNOPTFLAT rtl/generated/gru4/cgrame.v: 6; UNUSEDPARAM rtl/generated/gru4/cgrame.v: 23; UNUSEDSIGNAL rtl/generated/gru4/cgrame.v: 28; WIDTHEXPAND rtl/generated/gru4/cgrame.v: 2; WIDTHTRUNC rtl/generated/gru4/cgrame.v: 3 |
| hycube4 | 0 | DECLFILENAME rtl/generated/hycube4/cgrame.v: 1; GENUNNAMED rtl/generated/hycube4/cgrame.v: 2; UNOPTFLAT rtl/generated/hycube4/cgrame.v: 2; UNUSEDPARAM rtl/generated/hycube4/cgrame.v: 18; UNUSEDSIGNAL rtl/generated/hycube4/cgrame.v: 25; WIDTHEXPAND rtl/generated/hycube4/cgrame.v: 4; WIDTHTRUNC rtl/generated/hycube4/cgrame.v: 2 |
| hycube8 | 0 | DECLFILENAME rtl/generated/hycube8/cgrame.v: 1; GENUNNAMED rtl/generated/hycube8/cgrame.v: 2; UNOPTFLAT rtl/generated/hycube8/cgrame.v: 2; UNUSEDPARAM rtl/generated/hycube8/cgrame.v: 18; UNUSEDSIGNAL rtl/generated/hycube8/cgrame.v: 21; WIDTHEXPAND rtl/generated/hycube8/cgrame.v: 1; WIDTHTRUNC rtl/generated/hycube8/cgrame.v: 3 |

**PASS: lint-clean with the listed waivers**
