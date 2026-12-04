#!/usr/bin/env python3
"""CTD standalone verifier — record level, imports no CAIN code."""
from __future__ import annotations
import hashlib
import json
import math
import sys
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL"
POLICIES = ("sia6", "split", "ctd", "oracle")


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def merkle(fs):
    layer = sorted(sha(p.read_bytes()) for p in fs)
    while len(layer) > 1:
        if len(layer) % 2:
            layer.append(layer[-1])
        layer = [sha((layer[i] + layer[i + 1]).encode()) for i in range(0, len(layer), 2)]
    return layer[0] if layer else sha(b"")


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    checks, failures = [], []

    def check(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": str(detail)[:200]})
        if not ok:
            failures.append(name)

    rd = json.loads((root / "CTD_ROWS.json").read_text())
    rep = json.loads((root / "CTD_RUN_REPORT.json").read_text())
    pre = json.loads((root / "CTD_PREREGISTRATION.json").read_text())
    frz = json.loads((root / "CTD_ENGINE_FREEZE.json").read_text())
    rev = json.loads((root / "SALTS.revealed.json").read_text())
    man = json.loads((root / "MANIFEST.json").read_text())

    body = {k: v for k, v in pre.items() if k != "prereg_sha256"}
    check("prereg hash", sha(canon(body)) == pre["prereg_sha256"])
    check("freeze binds prereg", frz["prereg_sha256"] == pre["prereg_sha256"])
    check("report/rows bind prereg", rep["prereg_sha256"] == pre["prereg_sha256"] == rd["prereg_sha256"])
    check("engine hashes agree", rep["engine_sha256"] == frz["files"] == rd["engine_sha256"] == pre["engine_files"])
    check("sealed", rep.get("sealed") is True and rd.get("sealed") is True and not rep.get("pilot"))
    salts = rev["salts"]
    check("salt commitment", sha(json.dumps(salts).encode()) == pre["salt_commitment"] == frz["salt_commitment"])
    check("salts used", rd["design"]["salts"] == salts == rep["design"]["salts"])
    if failures:
        print(json.dumps({"checks": len(checks), "passed": sum(c["ok"] for c in checks),
                          "failed": failures}, indent=1))
        return 1

    rows = rd["rows"]
    regs = list(rd["design"]["regimes"])
    worlds = rd["design"]["worlds_per_cell"]
    cap = rd["design"]["cap"]
    cells = {}
    for s in salts:
        for rg in regs:
            for p in POLICIES:
                rs = [r for r in rows if r["salt"] == s and r["regime"] == rg and r["policy"] == p]
                n = len(rs)
                tf = sum(r["true_found"] for r in rs)
                ff = sum(r["false_found"] for r in rs)
                sn = sum(r["selected_n"] for r in rs)
                cells[f"{s}|{rg}|{p}"] = {
                    "n": n, "mean_true": tf / n, "mean_false": ff / n,
                    "precision": (tf / sn) if sn else 1.0,
                    "mean_budget": sum(r["budget_used"] for r in rs) / n,
                    "max_budget": max(r["budget_used"] for r in rs)}
    check("world count", all(c["n"] == worlds for c in cells.values()))
    mism = [k for k, v in cells.items()
            if k not in rep["cells"] or any(abs(v[f] - rep["cells"][k][f]) > 1e-9 for f in v)]
    check("every cell recomputes", not mism, mism[:4])

    def m(rg, p, s, key="mean_true"):
        return cells[f"{s}|{rg}|{p}"][key]

    sparse = [r for r in regs if r.startswith("sparse")]
    nulls = [r for r in regs if r.startswith("null")]
    ns = "noshock|homog|0.15"
    strong = [r for r in sparse if r.split("|")[1] == "strong"]

    def avg(p, s, key="mean_true"):
        return sum(m(r, p, s, key) for r in sparse) / len(sparse)

    def paired(s, a, b, group, sesoi):
        idx = {(r["regime"], r["world"], r["policy"]): r["true_found"] for r in rows if r["salt"] == s}
        ds = [idx[(rg, w, a)] - idx[(rg, w, b)] for (rg, w, p) in idx if p == a and rg in group]
        n = len(ds)
        mu = sum(ds) / n
        sd = math.sqrt(sum((x - mu) ** 2 for x in ds) / (n - 1))
        se = sd / math.sqrt(n)
        mde = 2.801585 * se
        lo, hi = mu - 1.959964 * se, mu + 1.959964 * se
        out = ("CONFIRMED" if lo > 0 and mu >= sesoi else "NEGATIVE" if hi < 0
               else "INFORMATIVE_NULL" if hi < sesoi else "UNDERPOWERED" if mde > sesoi
               else "SIGNIFICANT_BELOW_SESOI")
        return {"n": n, "mean": mu, "sd": sd, "ci95": [lo, hi], "mde80": mde, "sesoi": sesoi,
                "n_for_80pct": math.ceil((2.801585 * sd / sesoi) ** 2) if sd > 0 else 1, "outcome": out}

    dec = {}
    for s in salts:
        dec[f"{s}|ctd_vs_split"] = paired(s, "ctd", "split", sparse, 0.25)
        dec[f"{s}|ctd_vs_sia6"] = paired(s, "ctd", "sia6", sparse, 0.10)
        dec[f"{s}|split_vs_sia6_strong"] = paired(s, "split", "sia6", strong, 0.10)
    keys = ("n", "mean", "sd", "mde80", "sesoi", "n_for_80pct")
    bad = [k for k, v in dec.items() if k not in rep["decidability"]
           or any(abs(v[f] - rep["decidability"][k][f]) > 1e-9 for f in keys)]
    check("decidability recomputes", not bad, bad[:4])

    def hyps(s):
        d1 = dec[f"{s}|ctd_vs_split"]
        d5 = dec[f"{s}|split_vs_sia6_strong"]
        return {
            "H1_confirm_to_decide_beats_the_fixed_split": d1["outcome"] == "CONFIRMED",
            "H2_ctd_repairs_the_end_to_end_negative": avg("ctd", s) >= avg("sia6", s) - 0.05,
            "H3_no_inflation_of_false_promotions":
                all(m(r, "ctd", s, "mean_false") <= 0.05 for r in nulls)
                and min(m(r, "ctd", s, "precision") for r in sparse) >= 0.95,
            "H4_ctd_respects_the_cap":
                avg("ctd", s, "mean_budget") <= cap
                and max(cells[f"{s}|{r}|ctd"]["max_budget"] for r in sparse + nulls) <= cap,
            "H5_the_fixed_split_loses_under_strong_loadings":
                d5["ci95"][1] < 0 and d5["mean"] <= -0.10,
            "H6_no_harm_without_a_shock": m(ns, "ctd", s) >= m(ns, "sia6", s) - 0.20,
        }

    h1 = hyps(salts[0])
    h2 = hyps(salts[1])
    h1["H7_replication"] = all(h2.values())
    for k, v in h1.items():
        check(k, rep["hypotheses"][k]["supported"] == v, v)
    primary = ("H1_confirm_to_decide_beats_the_fixed_split",
               "H2_ctd_repairs_the_end_to_end_negative",
               "H3_no_inflation_of_false_promotions", "H7_replication")
    ok = sum(1 for v in h1.values() if v)
    verdict = ("CONFIRMATION_PROTOCOL_REPAIRED" if ok == len(h1)
               else "PARTIAL" if all(h1[k] for k in primary) else "NOT_SUPPORTED")
    check("verdict", rep["verdict"] == verdict, verdict)
    check("salt-2 record", all(rep["hypotheses_salt2"][k]["supported"] == v for k, v in h2.items()))

    gov = rep["governance"]
    total = len(salts) * len(regs) * len(POLICIES) + 1
    check("governance chain", gov["chain_ok"] is True and gov["entries"] == total)
    check("governance probes", gov["duplicate_refused"] and gov["no_authority"] and gov["tamper_detected"])
    check("no authority from memory", gov["authority_grants"] == 0 and gov["executable"] is False)
    check("status", rep["status"] == STATUS == pre["status"])
    check("no model calls", rep.get("model_calls") == 0 and man.get("model_calls") == 0)
    check("external review not claimed", rep.get("external_review") == "NOT_OBTAINED"
          and man.get("external_review") == "NOT_OBTAINED")

    files = sorted(p for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts
                   and p.name not in ("MANIFEST.json", "MERKLE_ROOT.txt", "VERIFICATION_RESULTS.json",
                                      "TAMPER_RESULTS.json"))
    mb = {k: man[k] for k in ("schema", "study", "status", "name", "created_at", "verifier",
                              "pubkey_ed25519", "files", "merkle_root", "engine_withheld",
                              "external_review", "model_calls")}
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(man["pubkey_ed25519"])).verify(
            bytes.fromhex(man["signature"]), canon(mb))
        check("manifest signature", True)
    except Exception:
        check("manifest signature", False)
    check("file hashes", all(man["files"].get(str(p.relative_to(root))) == sha(p.read_bytes()) for p in files))
    check("manifest set", sorted(man["files"]) == sorted(str(p.relative_to(root)) for p in files))
    check("merkle", man["merkle_root"] == merkle(files))
    check("source withheld", man.get("engine_withheld") is True
          and not any(p.suffix == ".py" and "verify" not in p.name for p in files))
    print(json.dumps({"checks": len(checks), "passed": sum(c["ok"] for c in checks),
                      "failed": failures, "verdict": rep["verdict"]}, indent=1))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
