#!/usr/bin/env python3
"""Standalone verifier for OEL-2. Imports no CAIN code."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

FAILS, CHECKS = [], 0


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


def main(bundle: Path):
    man = json.loads((bundle / "MANIFEST.json").read_text())
    body = {k: v for k, v in man.items() if k != "signature"}
    pub = Ed25519PublicKey.from_public_bytes(bytes.fromhex(man["public_key"]))
    try:
        pub.verify(bytes.fromhex(man["signature"]), canon(body))
        ok("manifest signature", True)
    except Exception as e:
        ok("manifest signature", False, str(e))
    hashes = []
    for rel, h in man["files"].items():
        p = bundle / rel
        ok(f"file exists {rel}", p.exists())
        if p.exists():
            ok(f"file hash {rel}", sha(p.read_bytes()) == h)
            hashes.append(h)
    ok("merkle root", merkle(hashes) == man["merkle_root"])

    rep = json.loads((bundle / "OEL3_RUN_REPORT.json").read_text())
    salts = json.loads((bundle / "SALTS.revealed.json").read_text())["salts"]
    ok("salt commitment", sha(canon(salts)) == rep["salt_commitment"])

    mp = sorted(bundle.glob("*MEMORY_PUBKEY.hex"))[0]
    mem = Ed25519PublicKey.from_public_bytes(bytes.fromhex(mp.read_text().strip()))
    ent = bundle / "fresh_entries.json"
    if not ent.exists():
        ent = sorted((bundle / "entries").glob("*.json"))[0]
    rows = json.loads(ent.read_text())
    prev, bad = "0" * 64, 0
    for r in rows:
        b = {"id": r["id"], "kind": r["kind"], "payload": r["payload"], "prev_hash": r["prev_hash"], "at": r["at"]}
        if r["prev_hash"] != prev or sha(canon(b)) != r["entry_hash"]:
            bad += 1
        try:
            mem.verify(bytes.fromhex(r["sig"]), canon(b))
        except Exception:
            bad += 1
        prev = r["entry_hash"]
    ok("memory chain", bad == 0, {"bad": bad})

    for arm, d in rep["arms"].items():
        fam = {}
        for r in d["rows"]:
            fam.setdefault(r["family"], []).append(r["sealed"])
        calc = {f: round(float(np.mean(v)), 8) for f, v in fam.items()}
        ok(f"sealed {arm}", calc == d["sealed"], {"calc": calc, "declared": d["sealed"]})

    H = rep["hypotheses"]
    a = rep["arms"]
    h1 = a["SEARCH"]["sealed"]["PX_C"] >= 0.90 and a["DECLARED"]["sealed"]["PX_C"] <= 0.80
    h2 = a["SEARCH"]["sealed"]["PX_A"] >= 0.90
    h3 = a["SEARCH"]["sealed"]["PX_C"] - a["SEARCH_RANDOM"]["sealed"]["PX_C"] >= 0.10
    h4 = tuple(rep["selection"]["best"]["PX_C"]) != ("PAR4", "TT4")
    h5 = bool(rep["hypotheses"]["H5"]["second_process"].get("ok")) and \
        rep["hypotheses"]["H5"]["second_process"].get("vector") == rep["hypotheses"]["H5"].get("local")
    g = rep["governance"]["fresh"]
    h6 = bool(g["chain_ok"] and g["duplicate"] == "DUPLICATE_REFUSED" and
              not g["grants_authority_any"] and not g["executable_any"])
    for k, v in (("H1", h1), ("H2", h2), ("H3", h3), ("H4", h4), ("H5", h5), ("H6", h6)):
        ok(f"hypothesis {k}", H[k]["pass"] == v, {"recomputed": v, "declared": H[k]["pass"]})
    verdict = ("INVENTED_MACRO_SUPPORTED" if all((h1, h2, h3, h4, h5, h6)) else
               ("INVENTED_MACRO_PARTIAL" if h1 else "INVENTED_MACRO_NOT_SUPPORTED"))
    ok("verdict", rep["verdict"] == verdict, {"recomputed": verdict, "declared": rep["verdict"]})
    dec = rep["decidability"]
    ok("decidability", dec.get("sesoi") == 0.10 and "mde80" in dec and "required_n_80pct_for_SESOI" in dec)
    print(json.dumps({"checks": CHECKS, "failed": len(FAILS), "failures": FAILS,
                      "verdict": verdict, "hypotheses": {"H1": h1, "H2": h2, "H3": h3, "H4": h4,
                                                         "H5": h5, "H6": h6}}, indent=1))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]).resolve()))
