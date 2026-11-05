# Step 1 numerics

Machine-written by `python -m golden.numerics`.

| Check | Measured | Limit | Result |
| --- | --- | --- | --- |
| float_ref + host.core_step vs RSSM._core (max abs diff, 8 blocks, batch 16) | 1.79e-07 | 1e-05 | PASS |
| tanh, all 65536 Q4.11 inputs (max abs err) | 0.0003924 | 0.0004 | PASS |
| sigmoid, all 65536 Q4.11 inputs (max abs err) | 0.0002977 | 0.00031 | PASS |
| one-step h, fixed vs float, synthetic (8 seeds x 64 x B) | 0.0008443 | 0.001953 (2^-9) | PASS |

**Overall: PASS**

## tanh_fx monotonicity (reported, not a pass criterion)

tanh_fx decreases 2 times per sign between consecutive Q4.11 inputs, by at most 1 LSB, after segments 68, 74 (all at segment boundaries): there the rounded base and slope put the end of a segment above the next base. sigmoid_fx inherits them.
