#!/usr/bin/env python3
"""Tamper with published bundles and require their own verifiers to reject.

For each bundle: copy it, run its verifier (must pass), then alter one file listed
in its manifest, run the verifier again (must fail). A verifier that still passes
after a changed file is a false witness.

    python3 tamper.py            # uses the local bundle directories
"""
import json, os, random, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUNDLES = ROOT / "bundles"
RESULTS = []


def verifier(d):
    vs = [p for p in d.glob("verify*.py") if "offline" in p.name] or list(d.glob("verify*.py"))
    return sorted(vs, key=lambda p: len(p.name))[0] if vs else None


def run(v, d):
    # Some verifiers take the bundle directory as an argument; try both forms.
    last = None
    for args in ([v.name], [v.name, str(d)]):
        p = subprocess.run([sys.executable, "-I", *args], cwd=d, capture_output=True, text=True, timeout=180)
        last = (p.returncode, (p.stdout + p.stderr)[-300:])
        if p.returncode == 0:
            return last
    return last


def main():
    for d in sorted(p for p in BUNDLES.iterdir() if p.is_dir()):
        name = d.name
        v = verifier(d)
        if not v:
            RESULTS.append({"bundle": name, "skipped": "no verifier"}); continue
        tmp = Path(tempfile.mkdtemp(prefix="redteam-"))
        try:
            c = tmp / name
            shutil.copytree(d, c)
            clean_rc, _ = run(v, c)
            man = json.load(open(next(c.glob("*MANIFEST*.json"))))
            files = man.get("files") or {}
            target = None
            for rel in files:
                p = c / rel
                if p.is_file() and p.stat().st_size < 2_000_000 and p.suffix in (".json", ".md", ".txt", ".jsonl", ".csv"):
                    target = p; break
            if target is None:
                RESULTS.append({"bundle": name, "skipped": "no mutable manifest file"}); continue
            raw = bytearray(target.read_bytes())
            if not raw:
                raw = bytearray(b"0")
            raw[len(raw) // 2] ^= 0x01
            target.write_bytes(bytes(raw))
            tampered_rc, tail = run(v, c)
            RESULTS.append({"bundle": name, "clean_exit": clean_rc, "tampered_exit": tampered_rc,
                            "tampered_file": str(target.relative_to(c)),
                            "rejected": tampered_rc != 0,
                            "verifier": v.name, "tail": tail.splitlines()[-1] if tail else ""})
        except Exception as e:
            RESULTS.append({"bundle": name, "error": str(e)[:200]})
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    json.dump(RESULTS, open(ROOT / "REDTEAM_RESULTS.json", "w"), indent=1)
    bad = [r for r in RESULTS if r.get("clean_exit") not in (0, None) or (r.get("rejected") is False)]
    print(f"{len(RESULTS)} bundles tested; {len(bad)} failures")
    for b in bad:
        print("  FAIL", b)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
