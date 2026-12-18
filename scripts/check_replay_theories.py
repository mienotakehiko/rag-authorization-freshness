#!/usr/bin/env python3
"""Compare the eight replay theories with the combined theories. No Tamarin is involved.

Usage:  python3 scripts/check_replay_theories.py

A replay theory fixes one execution of a combined theory.  A witness found in
it is a witness in the combined theory if deleting the added facts and actions
gives back rules of the combined theory and no restriction was dropped.  For
each mode (A = baseline, B = gate) and schedule this script checks that

  1. the builtins, functions and restrictions of the combined theory are kept;
  2. the rules of the replay theory, in order, are the rules of the fixed
     schedule, and each equals the combined rule of the same position once
     the facts and actions whose names start with "Repl" are deleted;
  3. every rule carries exactly one action ReplAt('pNN') for its position, one
     linking fact from its predecessor and one to its successor;
  4. the recorded execution in checker/traces/ is reproduced by applying the
     combined rules in that order, and the ground linking facts agree with it;
  5. the target lemma is an exists-trace lemma that mentions no added action.

The result is printed and written to out/replay_projection_check.tsv.
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "checker"))
import replay_reference as replay  # noqa: E402

TARGET = {"normal": "P_path_both_replay", "revoked": "healed_cached_revoke_replay",
          "between": "between_workers_replay",
          "offline": {"A": "offline_call_replay", "B": "offline_reject_replay"}}


def source(path):
    text = Path(path).read_text(encoding="utf-8-sig")
    return re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", text, flags=re.S))


def compact(text):
    return re.sub(r"\s+", "", text)


def check(mode, case):
    req = replay.require
    orig = source(ROOT / "theories" / "combined" / f"combined_{mode}.spthy")
    model = source(ROOT / "theories" / "replay" / f"replay_{mode}_{case}.spthy")
    decl = r"(?m)^(?:builtins|functions):[^\n]*"
    req(list(map(compact, re.findall(decl, orig))) == list(map(compact, re.findall(decl, model))), "declarations")
    restr = r'(?m)^restriction\s+(\w+):\s*"([^"]+)"'
    kept = {k: compact(v) for k, v in re.findall(restr, model)}
    for name, formula in re.findall(restr, orig):
        req(kept.get(name) == compact(formula), "original restriction missing: " + name)
    added = sorted(set(kept) - {n for n, _ in re.findall(restr, orig)})

    schedule = replay.schedule(case)
    rules = {n: replay.build_rule(orig, n) for n, _ in schedule}
    trace = replay.replay(rules, schedule)
    receipt = replay.check_trace(mode, case, trace)
    archived = json.loads((ROOT / "checker" / "traces" / f"trace_{mode}_{case}.json").read_text())
    req(json.loads(json.dumps(trace)) == archived, "archived execution differs")

    names = re.findall(r"(?m)^rule\s+(\w+):", model)
    req(len(names) == len(trace), "number of rules")
    carry, edge, ground_links = {}, [], True
    for row, name in zip(trace, names):
        i = row["i"]
        pre, act, out = replay.build_rule(model, name)
        projected = tuple([t for t in side if not t[0].startswith("Repl")] for side in (pre, act, out))
        req(projected == rules[row["rule"]], f"rule {i} ({name}) does not project to {row['rule']}")
        links_in = [t for t in pre if t[0].startswith("Repl")]
        marks = [t for t in act if t[0].startswith("Repl")]
        links_out = [t for t in out if t[0].startswith("Repl")]
        req(marks == [("ReplAt", f"'p{i:02d}'")], f"position action at {i}")
        req(len(links_in) == (0 if i == 1 else 1) and (i == 1 or links_in[0][0] == f"ReplFlow{i-1:02d}"), f"incoming link at {i}")
        req(len(links_out) == (0 if i == len(trace) else 1) and (i == len(trace) or links_out[0][0] == f"ReplFlow{i:02d}"), f"outgoing link at {i}")
        env = {**row["substitution"], **carry}
        try:
            before = [replay.substitute(t, env) for t in links_in]
            after = [replay.substitute(t, env) for t in links_out]
            ground_links &= before == edge and all(replay.ground(t) for t in after)
            edge = after
        except Exception:
            ground_links = False
        for key, value in row["substitution"].items():
            if key.startswith("~"):
                carry["replayK" + value.split("-")[1]] = value

    target = TARGET[case] if isinstance(TARGET[case], str) else TARGET[case][mode]
    lemma = re.search(r"(?m)^lemma\s+" + target + r"\s*:\s*exists-trace\s*\"([^\"]+)\"", model)
    req(lemma is not None, "target lemma " + target)
    req("Repl" not in lemma[1], "target lemma mentions an added action")
    return dict(mode=mode, schedule=case, rules=len(names), projects_to_combined_rules="yes",
                restrictions_kept="yes", restrictions_added=",".join(added),
                ground_links_match_execution="yes" if ground_links else "no",
                target_lemma=target, W1=receipt["W1"], W2=receipt["W2"])


def main():
    rows = [check(mode, case) for mode in "AB" for case in ("normal", "revoked", "between", "offline")]
    out = ROOT / "out"
    out.mkdir(exist_ok=True)
    with (out / "replay_projection_check.tsv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print("  ".join(f"{k}={v}" for k, v in r.items()))
    print("all eight replay theories project to the combined theories")
    return 0


if __name__ == "__main__":
    sys.exit(main())
