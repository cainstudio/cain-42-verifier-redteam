# OEL-2 — invented macro

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL** · external review NOT OBTAINED · 0 model calls

**Verdict: `INVENTED_MACRO_NOT_SUPPORTED`** · generated 2026-11-30T12:07:33Z

## Sealed accuracy

| arm | PX_A | PX_C | PX_D |
|---|---|---|---|
| FROZEN | 0.4969 | 0.5081 | 0.9344 |
| DECLARED | 1.0000 | 0.6328 | 0.5116 |
| SEARCH | 1.0000 | 0.7066 | 0.8897 |
| SEARCH_RANDOM | 0.5316 | 0.5100 | 0.4744 |
| ORACLE | 1.0000 | 0.7066 | 0.8897 |

## Hypotheses

- **H1** — `FAIL`
- **H2** — `PASS`
- **H3** — `PASS`
- **H4** — `PASS`
- **H5** — `PASS`
- **H6** — `PASS`

## Decidability (RSD-1)

SESOI **0.1**, n **16**, MDE80 **0.039904**, outcome **INFORMATIVE_NULL**.

## Diagnosis

The declared pipeline fits stage-1 on marginal dev accuracy. A parity stage masked by a balanced residual is therefore not identified, so even the per-family oracle composition reaches only ~0.71 on PX_C. The binding constraint is stage-1 identifiability, not the search. Published as a negative.
