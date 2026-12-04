#!/usr/bin/env python3
"""Standalone record-level verifier for OEL-3 (joint identification). Imports no CAIN code."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

FAILS, CHECKS = [], 0
PROCS = ("MARG", "JOINT", "RANDJ")
FAMS = ["PX_A", "PX_C", "PX_E", "PX_N"]
GATED = ["PX_A", "PX_C", "PX_E"]
SESOI = 0.10


def ok(name, cond, detail=None):
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILS.append({"check": name, "detail": detail})


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def merkle(hashes):
    layer = sorted(hashes)
    while len(layer) > 1:
        if len(layer) % 2:
            layer.append(layer[-1])
        layer = [sha((layer[i] + layer[i + 1]).encode()) for i in range(0, len(layer), 2)]
    return layer[0]


def decide(xs):
    n = len(xs); m = float(np.mean(xs)); sd = float(np.std(xs, ddof=1)); se = sd / n ** 0.5
    lo, hi = m - 1.96 * se, m + 1.96 * se
    mde = round(2.802 * se, 6)
    out = ("CONFIRMED" if m >= SESOI and lo > 0 else "NEGATIVE" if hi < 0 else
           "INFORMATIVE_NULL" if mde <= SESOI else "UNDERPOWERED")
    return {"n": n, "mean": round(m, 6), "ci95": [round(lo, 6), round(hi, 6)], "mde80": mde,
            "required_n_80pct_for_SESOI": int(np.ceil((2.802 * sd / SESOI) ** 2)) if sd > 0 else 0,
            "outcome": out}


def main(bundle: Path):
    man = json.loads((bundle / "MANIFEST.json").read_text())
    body = {k: v for k, v in man.items() if k != "signature"}
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(man["public_key"])).verify(
            bytes.fromhex(man["signature"]), canon(body))
        ok("manifest signature", True)
    except Exception as e:
        ok("manifest signature", False, str(e))
    hs = []
    for rel, h in man["files"].items():
        p = bundle / rel
        ok(f"file {rel}", p.exists() and sha(p.read_bytes()) == h)
        hs.append(h)
    ok("merkle root", merkle(hs) == man["merkle_root"])

    rep = json.loads((bundle / "OEL4_RUN_REPORT.json").read_text())
    salts = json.loads((bundle / "SALTS.revealed.json").read_text())["salts"]
    ok("salt commitment", sha(canon(salts)) == rep["salt_commitment"])
    pre = json.loads((bundle / "OEL4_PREREGISTRATION.json").read_text())
    ok("prereg commitment", pre["salt_commitment"] == rep["salt_commitment"])
    ok("prereg before report", pre["frozen_at"] <= rep["generated_at"])
    rb = (bundle / "OEL4_ROWS.json").read_bytes()
    ok("rows sha", sha(rb) == rep["rows_sha256"])
    rows = json.loads(rb)

    mem = Ed25519PublicKey.from_public_bytes(bytes.fromhex((bundle / "OEL4_MEMORY_PUBKEY.hex").read_text().strip()))
    for ent in sorted((bundle / "entries").glob("*.json")):
        prev, bad = "0" * 64, 0
        for r in json.loads(ent.read_text()):
            b = {"id": r["id"], "kind": r["kind"], "payload": r["payload"], "prev_hash": r["prev_hash"], "at": r["at"]}
            if r["prev_hash"] != prev or sha(canon(b)) != r["entry_hash"]:
                bad += 1
            try:
                mem.verify(bytes.fromhex(r["sig"]), canon(b))
            except Exception:
                bad += 1
            prev = r["entry_hash"]
        ok(f"memory chain {ent.name}", bad == 0, {"bad": bad})

    res = rep["results"]
    for s in salts:
        for p in PROCS:
            calc = {}
            for f in FAMS:
                v = [r["sealed"] for r in rows if r["salt"] == s and r["proc"] == p and r["family"] == f]
                ok(f"n {s} {p} {f}", len(v) == 24)
                calc[f] = round(float(np.mean(v)), 8)
            ok(f"sealed {s} {p}", calc == res[s]["procs"][p]["sealed"], {"calc": calc})
        for f in FAMS:
            def vec(p):
                return [r["sealed"] for r in sorted((r for r in rows if r["salt"] == s and r["proc"] == p
                                                     and r["family"] == f), key=lambda r: r["index"])]
            d = decide([round(x - y, 8) for x, y in zip(vec("JOINT"), vec("MARG"))])
            ok(f"decide {s} {f}", d == res[s]["decide"][f], {"calc": d})

    def m(s, p, f):
        return res[s]["procs"][p]["sealed"][f]
    h1 = all(m(s, "JOINT", "PX_C") >= 0.90 and m(s, "MARG", "PX_C") <= 0.85 for s in res)
    h2 = all(res[s]["decide"]["PX_C"]["outcome"] == "CONFIRMED" for s in res)
    h3 = all(m(s, "JOINT", "PX_E") >= 0.90 and res[s]["decide"]["PX_E"]["outcome"] == "CONFIRMED" for s in res)
    h4 = all(m(s, "JOINT", "PX_A") >= m(s, "MARG", "PX_A") - 0.01 for s in res)
    jm = float(np.mean([m(s, "JOINT", f) for s in res for f in GATED]))
    rm = float(np.mean([m(s, "RANDJ", f) for s in res for f in GATED]))
    h5 = rm >= jm - 0.03
    H6 = rep["hypotheses"]["H6"]
    h6 = bool(H6["second_process"].get("ok")) and H6["second_process"].get("vector") == H6["local"]
    loc = [next(r["sealed"] for r in rows if r["salt"] == "replication" and r["proc"] == "JOINT"
                and r["family"] == f and r["index"] == i) for f in ("PX_C", "PX_E") for i in (0, 1)]
    ok("H6 local vector from rows", loc == H6["local"])
    h7 = all(g["chain_ok"] and g["duplicate"] == "DUPLICATE_REFUSED" and not g["grants_authority_any"]
             and not g["executable_any"] for g in rep["governance"].values())
    calc = {"H1": h1, "H2": h2, "H3": h3, "H4": h4, "H5": h5, "H6": h6, "H7": h7}
    for k, v in calc.items():
        ok(f"hypothesis {k}", rep["hypotheses"][k]["pass"] == v, {"recomputed": v})
    vd = ("JOINT_IDENTIFICATION_SUPPORTED" if all(calc.values()) else
          "JOINT_IDENTIFICATION_PARTIAL" if h1 and h2 else "JOINT_IDENTIFICATION_NOT_SUPPORTED")
    ok("verdict", rep["verdict"] == vd, {"recomputed": vd})
    ok("model calls", rep.get("model_calls") == 0)
    ok("status line", rep.get("status_line") == "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL")
    print(json.dumps({"checks": CHECKS, "failed": len(FAILS), "failures": FAILS, "verdict": vd,
                      "hypotheses": calc}, indent=1))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()))
