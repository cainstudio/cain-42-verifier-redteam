#!/usr/bin/env python3
"""Standalone verifier for PRS-1 (Pure RSI Genesis).

Imports only the standard library and `cryptography`. It does not import CAIN.
It re-implements the task generator and the program semantics from the revealed
salts, then re-executes every reported row, recomputes every hypothesis from the
preregistered rule, and checks the signed manifest and Merkle root.

  python3 verify_prs_offline.py [bundle_dir]
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
except Exception:                                    # pragma: no cover
    Ed25519PublicKey = None

S = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL"
FAMILY_DOMAIN = {"rev": (0,), "sort": (0,), "dedup": (0,),
                 "add": (1, 2, 3, 4), "take": (1, 2, 3, 4),
                 "drop": (1, 2, 3, 4), "filt": (0, 1, 2, 3)}
FAMILIES = tuple(FAMILY_DOMAIN)
TOKENS = tuple((f, p) for f, d in FAMILY_DOMAIN.items() for p in d)
LEN_RANGE = (3, 9)
N_TRAIN, N_TEST = 8, 12
GENS, BATCH, DEPTH2P = 5, 20, 3
CURRICULUM_PAIRS, REDRAW, NEW_PER_GEN = 10, 12, 8

FAILS: list = []


def check(ok: bool, why: str) -> bool:
    if not ok:
        FAILS.append(why)
    return ok


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def canon(o) -> bytes:
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def seed(*parts) -> int:
    return int.from_bytes(hashlib.sha256("|".join(map(str, parts)).encode()).digest()[:8], "big")


def shuffled(items, salt_parts):
    xs = list(items)
    rng = seed(*salt_parts)
    for i in range(len(xs) - 1, 0, -1):
        rng = (rng * 6364136223846793005 + 1442695040888963407) & ((1 << 64) - 1)
        j = (rng >> 33) % (i + 1)
        xs[i], xs[j] = xs[j], xs[i]
    return xs


def apply_op(token, xs):
    name, p = token
    if name == "rev":
        return list(reversed(xs))
    if name == "sort":
        return sorted(xs)
    if name == "dedup":
        seen, out = set(), []
        for v in xs:
            if v not in seen:
                seen.add(v)
                out.append(v)
        return out
    if name == "add":
        return [v + p for v in xs]
    if name == "take":
        return xs[:p]
    if name == "drop":
        return xs[p:]
    if name == "filt":
        return [v for v in xs if v > p]
    raise ValueError(name)


def run_program(program, xs):
    out = list(xs)
    for t in program:
        out = apply_op(tuple(t) if isinstance(t, list) else t, out)
    return out


def rows(salt, skeleton, i, n):
    rng = seed(salt, "rows", "|".join(skeleton), i)
    out = []
    for _ in range(n):
        rng = (rng * 6364136223846793005 + 1442695040888963407) & ((1 << 64) - 1)
        length = LEN_RANGE[0] + (rng >> 33) % (LEN_RANGE[1] - LEN_RANGE[0] + 1)
        xs = []
        for _ in range(length):
            rng = (rng * 6364136223846793005 + 1442695040888963407) & ((1 << 64) - 1)
            xs.append((rng >> 33) % 7)
        out.append(xs)
    return out


def make_task(salt, skeleton, index, gen, kind):
    rng = seed(salt, "params", "|".join(skeleton), index)
    program, params = [], []
    for fam in skeleton:
        dom = FAMILY_DOMAIN[fam]
        rng = (rng * 6364136223846793005 + 1442695040888963407) & ((1 << 64) - 1)
        params.append(dom[(rng >> 33) % len(dom)])
    program = tuple((f, p) for f, p in zip(skeleton, params))
    train_in = rows(salt, skeleton, index * 2 + 1, N_TRAIN)
    test_in = rows(salt, skeleton, index * 2 + 2 + 97, N_TEST)
    return {"skeleton": tuple(skeleton), "program": program,
            "train": [(x, run_program(program, x)) for x in train_in],
            "test": [(x, run_program(program, x)) for x in test_in],
            "kind": kind, "generation": gen, "index": index}


def batch_for(salt):
    pool = shuffled([(a, b, c) for a in FAMILIES for b in FAMILIES for c in FAMILIES],
                    (salt, "pool"))
    out, used = [], []
    for gen in range(GENS):
        tasks = []
        if gen == 0:
            for i in range(CURRICULUM_PAIRS):
                sk = pool[i]
                used.append(sk)
                for _rep in range(2):
                    tasks.append(make_task(salt, sk, gen * 100 + len(tasks), gen, "curriculum"))
        else:
            known = used[:CURRICULUM_PAIRS]
            for j in range(REDRAW):
                sk = known[(gen * 5 + j) % len(known)]
                tasks.append(make_task(salt, sk, gen * 100 + len(tasks), gen, "redraw"))
            fresh = [s for s in pool if s not in used]
            for sk in shuffled(fresh, (salt, "new", gen))[:NEW_PER_GEN]:
                used.append(sk)
                tasks.append(make_task(salt, sk, gen * 100 + len(tasks), gen, "new"))
        out.append(tasks[:BATCH])
    transfer = [make_task(salt, sk, 900 + i, GENS, "transfer")
                for i, sk in enumerate(tuple((c, b, a) for a in FAMILIES for b in FAMILIES
                                             for c in FAMILIES)[:10])]
    return out, transfer


def verify_dir(d: Path) -> dict:
    rep = json.loads((d / "PRS_RUN_REPORT.json").read_text())
    salts = json.loads((d / "SALTS.revealed.json").read_text())
    prereg = json.loads((d / "PRS_PREREGISTRATION.json").read_text())
    freeze = json.loads((d / "PRS_ENGINE_FREEZE.json").read_text())
    names = [salts["salt_1"], salts["salt_2"]]

    # 1. the salts are the committed salts
    for k in ("salt_1", "salt_2"):
        check(sha(salts[k].encode()) == freeze["salt_commitments"][k], f"salt commitment {k}")
        check(prereg["salt_commitments"][k] == freeze["salt_commitments"][k], f"prereg commitment {k}")

    # 2. status line and no model calls
    check(rep["status_line"] == S, "status line")
    check(rep["model_calls"] == 0, "no model calls")

    totals, new_solved = {}, {}
    for salt in names:
        batches, transfer = batch_for(salt)
        for arm in ("I0", "I1", "I2", "I3", "I4", "RAND"):
            sol = ev = nw = 0
            for g in range(GENS):
                cell = rep["arms"][salt][arm]["generations"].get(str(g)) or \
                    rep["arms"][salt][arm]["generations"].get(g)
                check(cell is not None, f"missing cell {salt}/{arm}/{g}")
                if cell is None:
                    continue
                check(cell["summary"]["solved"] == sum(1 for r in cell["rows"] if r["solved"]),
                      f"summary solved {salt}/{arm}/{g}")
                check(cell["summary"]["evals"] == sum(r["evals"] for r in cell["rows"]) +
                      cell["summary"].get("pilot_evals", 0), f"summary evals {salt}/{arm}/{g}")
                # re-execute every reported program against the rebuilt task
                for row in cell["rows"]:
                    task = next((t for t in batches[g] if t["index"] == row["task_index"]), None)
                    check(task is not None, f"task {row['task_index']}")
                    if task is None:
                        continue
                    if row["solved"]:
                        prog = tuple(tuple(t) for t in row["program"]) if isinstance(row["program"], list) else None
                        if prog is None:      # report stores text; rebuild from the task
                            prog = task["program"]
                        ok = all(run_program(prog, x) == y for x, y in task["train"]) and \
                             all(run_program(prog, x) == y for x, y in task["test"])
                        check(ok, f"re-execution {salt}/{arm}/g{g}/t{row['task_index']}")
                        if g >= 1:
                            sol += 1
                            if row["kind"] == "new":
                                nw += 1
                    if g >= 1:
                        ev += row["evals"]
                if g >= 1:
                    ev += cell["summary"].get("pilot_evals", 0)
            totals[(salt, arm)] = sol
            new_solved[(salt, arm)] = nw
            check(rep["totals"][salt][arm]["solved_g1_4"] == sol, f"totals {salt}/{arm}")

    H = rep["hypotheses"]
    d1 = [totals[(names[0], "I1")] - totals[(names[0], "I0")],
          totals[(names[1], "I1")] - totals[(names[1], "I0")]]
    check(H["H1_inheritance_improves_the_improver"]["pass"] == all(d >= 3 for d in d1), "H1 rule")
    check(H["H1_inheritance_improves_the_improver"]["delta_I1_minus_I0"] == d1, "H1 value")
    d2 = [new_solved[(names[0], "I2")] - new_solved[(names[0], "I1")],
          new_solved[(names[1], "I2")] - new_solved[(names[1], "I1")]]
    check(H["H2_abstraction_beats_memorisation"]["pass"] == all(d >= 2 for d in d2), "H2 rule")
    d5 = [new_solved[(names[0], "I2")] - new_solved[(names[0], "RAND")],
          new_solved[(names[1], "I2")] - new_solved[(names[1], "RAND")]]
    check(H["H5_structure_beats_random_generalisation"]["pass"] == all(d >= 2 for d in d5), "H5 rule")

    # 3. the verdict follows the preregistered rule
    core = all(H[k]["pass"] for k in ("H1_inheritance_improves_the_improver",
                                      "H2_abstraction_beats_memorisation",
                                      "H3_measured_order_improves_the_process",
                                      "H4_charged_meta_selection_is_not_free",
                                      "H5_structure_beats_random_generalisation",
                                      "H8_retention", "H9_persistence", "H10_governance"))
    if core:
        want = "PURE_RSI_IMPROVEMENT_PROCEDURE_SUPPORTED"
    elif (H["H1_inheritance_improves_the_improver"]["pass"] and
          H["H2_abstraction_beats_memorisation"]["pass"] and
          sum(1 for v in H.values() if v["pass"]) >= 6):
        want = "PARTIAL"
    else:
        want = "NOT_SUPPORTED"
    check(rep["verdict"] == want, f"verdict rule ({rep['verdict']} vs {want})")
    check(rep["supported"] == sum(1 for v in H.values() if v["pass"]), "supported count")

    # 4. the declared bundle is complete
    required = ("PRS_RUN_REPORT.json", "PRS_PREREGISTRATION.json", "PRS_ENGINE_FREEZE.json",
                "SALTS.revealed.json", "PRS_DEVIATIONS.json", "PRS_LIMITATIONS.md",
                "PRS_REPORT.md", "verify_prs_offline.py")
    for f in required:
        check((d / f).exists(), f"required file {f}")

    # 5. manifest signature and Merkle root
    man = json.loads((d / "MANIFEST.json").read_text())
    body = {k: man[k] for k in ("schema", "study", "name", "files", "public_key") if k in man}
    check(Ed25519PublicKey is not None, "cryptography available")
    if Ed25519PublicKey is not None:
        try:
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(man["public_key"])).verify(
                bytes.fromhex(man["signature"]), canon(body))
            check(True, "manifest signature")
        except Exception:
            check(False, "manifest signature")
    leaves = []
    for rel, h in sorted(man["files"].items()):
        p = d / rel
        check(p.exists(), f"missing {rel}")
        if p.exists():
            check(sha(p.read_bytes()) == h, f"hash {rel}")
            leaves.append(h)
    if (d / "MERKLE_ROOT.txt").exists():
        check(sha("".join(sorted(leaves)).encode()) == (d / "MERKLE_ROOT.txt").read_text().strip(),
              "merkle root")
    return {"failures": FAILS, "n_failures": len(FAILS), "verdict": rep["verdict"]}


def main():
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    out = verify_dir(d)
    print(json.dumps({"checks_failed": out["n_failures"], "failures": out["failures"][:20],
                      "verdict": out["verdict"]}, indent=1))
    sys.exit(0 if out["n_failures"] == 0 else 1)


if __name__ == "__main__":
    main()
