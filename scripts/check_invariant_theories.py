#!/usr/bin/env python3
"""Compare the two invariant theories with the combined gate theory. No Tamarin is involved.

Usage:  python3 scripts/check_invariant_theories.py

theories/invariants/B_induct_Q_fresh.spthy and B_induct_Q_available.spthy are
the combined gate theory (theories/combined/combined_B.spthy) with one action,
E2PolicyOut(r,p,a), added to every rule that outputs the Policy fact, and with
auxiliary lemmas over that action.  An action that no restriction and no
target formula mentions does not change which executions exist, so a lemma
proved in an invariant theory holds in the combined gate theory.  This script
checks the premises of that argument:

  1. builtins, functions and restrictions are identical;
  2. the rule names are identical and every rule is identical once the
     E2PolicyOut actions are deleted;
  3. the rules that received the action are exactly the rules with a Policy
     fact among their conclusions, and the action repeats that fact's terms;
  4. the target lemma (Q_fresh or Q_available) has the formula of the
     combined gate theory, and no restriction mentions E2PolicyOut.

The result is printed and written to out/invariant_theory_check.tsv.
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "checker"))
import replay_reference as replay  # noqa: E402


def source(path):
    text = Path(path).read_text(encoding="utf-8-sig")
    return re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", text, flags=re.S))


def compact(text):
    return re.sub(r"\s+", "", text)


def lemmas(text):
    found = {}
    for m in re.finditer(r'(?m)^lemma\s+(\w+)\s*(\[[^\]]*\])?\s*:\s*(all-traces|exists-trace)?\s*"([^"]+)"', text):
        found[m[1]] = (compact(m[2] or ""), m[3] or "all-traces", compact(m[4]))
    return found


def check(target):
    req = replay.require
    base = source(ROOT / "theories" / "combined" / "combined_B.spthy")
    model = source(ROOT / "theories" / "invariants" / f"B_induct_{target}.spthy")
    decl = r"(?m)^(?:builtins|functions):[^\n]*"
    req(list(map(compact, re.findall(decl, base))) == list(map(compact, re.findall(decl, model))), "declarations")
    restr = r'(?m)^restriction\s+(\w+):\s*"([^"]+)"'
    req([(n, compact(f)) for n, f in re.findall(restr, base)] == [(n, compact(f)) for n, f in re.findall(restr, model)], "restrictions")
    req(all("E2PolicyOut" not in f for _, f in re.findall(restr, model)), "a restriction mentions the added action")
    names = re.findall(r"(?m)^rule\s+(\w+):", base)
    req(names == re.findall(r"(?m)^rule\s+(\w+):", model), "rule names")
    labelled = []
    for name in names:
        pre, act, out = replay.build_rule(base, name)
        pre2, act2, out2 = replay.build_rule(model, name)
        extra = [t for t in act2 if t[0] == "E2PolicyOut"]
        req((pre2, [t for t in act2 if t[0] != "E2PolicyOut"], out2) == (pre, act, out), "rule differs beyond the added action: " + name)
        policy = [t for t in out if t[0] == "Policy"]
        req(len(extra) == len(policy), "added action and Policy conclusion do not correspond: " + name)
        req([t[1:] for t in extra] == [t[1:] for t in policy], "added action does not repeat the Policy terms: " + name)
        if extra:
            labelled.append(name)
    lb, lm = lemmas(base), lemmas(model)
    req(target in lm and lm[target][1:] == lb[target][1:], "target formula differs from the combined gate theory")
    helpers = sorted(n for n in lm if n not in lb)
    return dict(theory=f"B_induct_{target}.spthy", rules=len(names), rules_with_added_action=len(labelled),
                rules_identical_after_erasure="yes", restrictions_identical="yes", target_lemma=target,
                target_formula_identical="yes", auxiliary_lemmas=",".join(f"{n}{lm[n][0]}" for n in helpers),
                target_attributes=lm[target][0])


def main():
    rows = [check("Q_fresh"), check("Q_available")]
    out = ROOT / "out"
    out.mkdir(exist_ok=True)
    with (out / "invariant_theory_check.tsv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print("  ".join(f"{k}={v}" for k, v in r.items()))
    print("both invariant theories are the combined gate theory plus one observation action")
    return 0


if __name__ == "__main__":
    sys.exit(main())
