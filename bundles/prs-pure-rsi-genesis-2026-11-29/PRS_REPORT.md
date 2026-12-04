# PRS-1 — Pure RSI Genesis: does the improvement procedure improve the improvement procedure?

**Verdict: `NOT_SUPPORTED`.** Five of ten preregistered hypotheses pass. The first
improvement is real and replicated; every further improvement is null, and a
cost-matched random-generalisation control matches the structural one.

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL**
External review: **NOT OBTAINED**. Independent reproductions: **0**. Model calls: **0**.

## The question

At an identical per-task search budget and an identical task batch, does a later
versioned improvement procedure produce more independently verified capability
discoveries than its parent — and does the procedure that creates procedures improve
at a charged, matched budget?

## The system under improvement

A list-transformation synthesiser over 19 parameterised ops. A task is a hidden
depth-3 program (8 visible rows, 12 sealed rows) from a 343-family skeleton pool.
A capability is verified only when it matches every visible row **and** every sealed
row, and it is admitted once through a single-use production JIT permit.

## The procedures (each one move beyond its parent)

| id | procedure | added move |
|---|---|---|
| I0 | frozen baseline | scratch enumeration |
| I1 | inheritance improver | verified-capability inheritance (skeleton + parameter sweep) |
| I2 | abstraction improver | one-level least-general generalisation (1–2 holes) |
| I3 | measured-order improver | schema order learned from measured yield |
| I4 | meta-selecting improver | charged pilot selects the order each generation |
| RAND | cost-matched control | same count and width of schemas, drawn at random |

Generation 0 is a declared warm-up: every arm runs the frozen baseline at a 3,000-evaluation
budget so that **all arms start generation 1 from the same library**. Generations 1–4 are
12 re-draws of the curriculum classes with fresh parameters plus 8 never-seen classes, at
400 evaluations per task.

## Sealed results (two committed salts; verified capabilities over generations 1–4)

| arm | salt 1 | salt 2 |
|---|---|---|
| I0 frozen | **24** | **28** |
| I1 inheritance | **49** | **52** |
| I2 abstraction | 52 | 50 |
| I3 measured order | 52 | 50 |
| I4 charged pilot | 52 | 50 |
| RAND control | 54 | 51 |
| ORACLE (upper bound, not a candidate) | 80 | 80 |

Inheritance is **+25 and +24** verified capabilities over the frozen baseline at the same
budget — the largest effect in the campaign, replicated on both salts. Abstraction, measured
ordering and the charged meta-pilot each add **nothing**, and the random-generalisation
control is **at least as good** as the structural one on both salts.

## Hypotheses, exactly as frozen

| # | claim | result |
|---|---|---|
| H1 | inheritance improves the improver (+3 on both salts) | **PASS** (+25, +24) |
| H2 | abstraction beats memorisation on never-seen classes (+2) | **FAIL** |
| H3 | measured ordering improves the process (≥, strictly on one) | **FAIL** (identical) |
| H4 | charged meta-selection beats the fixed order on productivity | **FAIL** (identical) |
| H5 | structure beats random generalisation (+2) | **FAIL** (RAND ahead) |
| H6 | per-generation productivity rises strictly on both salts | **FAIL** (oscillates) |
| H7 | no transfer without a shared structure (\|I3−I0\| ≤ 2) | **PASS** |
| H8 | generation-1 capabilities still solve their tasks at the end | **PASS** (100%) |
| H9 | every generation a separate process; chains valid; no duplicates | **PASS** |
| H10 | single-use permits, replay refused, no authority, tamper detected | **PASS** |

## What this establishes

1. **One level of RSI is real here, and it replicates.** A verified capability, once
   admitted, raises the number of further verified capabilities the same procedure
   produces at an identical budget — because the next task in that class costs a
   parameter sweep instead of a search. Removing inheritance removes the entire gain.
2. **The second level is not established.** Generalising a capability (LGG), ordering
   the candidate set by measured yield, and selecting the order with a charged pilot all
   produced **zero** net gain. This is not a power problem: the four arms are numerically
   identical, and the control that should be beaten is *ahead*.
3. **The control is the finding.** A random generalisation of the same size and width
   matches the structural one. In this substrate the benefit of "abstraction" is the
   *extra candidates*, not their structure.
4. **The plateau is measured, not assumed.** Productivity does not rise across
   generations; it oscillates with the draw of never-seen classes.

## Honest limits

- The op alphabet, the skeleton pool, the task generator, the cost model and the
  operator set are **operator-declared**. The organism selects, orders, composes and
  prunes within them; it does not invent a new operator.
- Two salts on one host. A second salt is not an independent reviewer.
- The capability is verified against the sealed rows of a constructed task, not the
  external world.
- I4's pilot is small (2 tasks × 20 evaluations). A null for H4 was a live possibility
  declared before the run.
- The warm-up budget (3,000) exceeds the later budget (400). It is identical for every
  arm and is not evidence for or against any hypothesis.
- This is **not** AGI, not unrestricted RSI, and not an external benchmark.

## Reproduce

```
python3 scripts/evolution_prs/run_campaign.py --salts <salt_1> <salt_2> \
        --arms I0 I1 I2 I3 I4 RAND --out artifacts/prs
python3 scripts/evolution_prs/finalize_prs.py
python3 cain/pure_rsi/verify_prs_offline.py artifacts/prs/bundle
```
The verifier imports only the standard library and `cryptography`. It re-implements the
generator from the revealed salts, re-executes every reported program, recomputes every
hypothesis from the frozen rule and checks the signed manifest and Merkle root.

## Evidence

- `PRS_RUN_REPORT.json` — every row of every arm and generation, with the program.
- `PRS_PREREGISTRATION.json` — the design, arms and hypotheses, frozen before the run.
- `PRS_ENGINE_FREEZE.json` — SHA-256 of every engine file and the salt commitments.
- `PRS_DEVIATIONS.json` — the development history and the one reporting-only change.
- `verify_prs_offline.py` — the standalone verifier.
