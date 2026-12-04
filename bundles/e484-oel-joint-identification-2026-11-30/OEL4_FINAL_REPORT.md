# OEL-3 — joint identification macro

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL** · external review NOT OBTAINED · 0 model calls

**Verdict: `JOINT_IDENTIFICATION_PARTIAL`** · generated 2026-11-30T14:40:24Z

## Sealed accuracy (24 worlds per family per salt)

| salt | procedure | PX_A | PX_C | PX_E (unseen) | PX_N (envelope) | pairs evaluated |
|---|---|---|---|---|---|---|
| primary | MARG | 1.0000 | 0.7458 | 0.8775 | 0.9996 | 0 |
| primary | JOINT | 1.0000 | 0.9921 | 1.0000 | 0.9996 | 1524096 |
| primary | RANDJ | 1.0000 | 0.9081 | 1.0000 | 0.9996 | 190464 |
| replication | MARG | 0.9946 | 0.7952 | 1.0000 | 0.9910 | 0 |
| replication | JOINT | 0.9946 | 0.9848 | 1.0000 | 0.9910 | 1524096 |
| replication | RANDJ | 0.9946 | 0.8804 | 1.0000 | 0.9910 | 190464 |

## Decidability (RSD-1, JOINT minus MARG, SESOI 0.10)

| salt | family | mean | 95% CI | MDE80 | outcome |
|---|---|---|---|---|---|
| primary | PX_A | 0.0 | [0.0, 0.0] | 0.0 | INFORMATIVE_NULL |
| primary | PX_C | 0.24625 | [0.222905, 0.269595] | 0.033374 | CONFIRMED |
| primary | PX_E | 0.1225 | [0.078546, 0.166454] | 0.062836 | CONFIRMED |
| primary | PX_N | 0.0 | [0.0, 0.0] | 0.0 | INFORMATIVE_NULL |
| replication | PX_A | 0.0 | [0.0, 0.0] | 0.0 | INFORMATIVE_NULL |
| replication | PX_C | 0.189583 | [0.175625, 0.203542] | 0.019955 | CONFIRMED |
| replication | PX_E | 0.0 | [0.0, 0.0] | 0.0 | INFORMATIVE_NULL |
| replication | PX_N | 0.0 | [0.0, 0.0] | 0.0 | INFORMATIVE_NULL |

## Hypotheses

- **H1** — `PASS`
- **H2** — `PASS`
- **H3** — `FAIL`
- **H4** — `PASS`
- **H5** — `FAIL`
- **H6** — `PASS`
- **H7** — `PASS`
