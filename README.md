# CAIN-42 — verifier red team

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL**

Every bundle carries a verifier. A verifier that still passes after a file changes is a false witness — the exact failure mode the evidence line exists to prevent.

This repository takes **8 published bundles**, runs each verifier on a clean copy (must pass), flips one bit in a manifest-listed file, and runs it again (**must fail**).

Our run: **8/8 rejected the tamper**, clean copies accepted: **8/8**. Full table in `REDTEAM_RESULTS.json`.

```bash
python3 tamper.py
```

This tests rejection of a **byte change**. It does not test a semantically consistent forgery; that is what the tamper-suite bundles and re-signed mutation fixtures are for.

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL**
