#!/usr/bin/env python3
"""Replay the eight fixed executions on the two combined theories and enumerate
the policy states of one request. No Tamarin is involved.

Usage:  python3 checker/run_checker.py [--out DIR]

For each mode (A = baseline, B = gate) and each schedule (normal, revoked,
between, offline) the script applies the rules of the combined theory in the
fixed order given by replay_reference.schedule(), with ground terms, and
records the actions of every rule application.  It then

  * compares each execution with the archived one in checker/traces/,
  * writes receipts.tsv (what each worker handed off in each execution),
  * writes policy_counts.tsv and policy_edges.tsv (states and labelled edges of
    the per-request policy projection).

Outputs go to DIR (default: out/checker).
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import replay_reference as R  # noqa: E402


def load_models():
    models = {}
    for mode, digest in R.HASHES.items():
        data = (ROOT / "theories" / "combined" / f"combined_{mode}.spthy").read_bytes()
        R.require(hashlib.sha256(data).hexdigest() == digest, "combined theory hash: " + mode)
        text = re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", data.decode(), flags=re.S))
        models[mode] = {n: R.build_rule(text, n) for n in re.findall(r"^rule (\w+):", text, re.M)}
    return models


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(ROOT / "out" / "checker"))
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    receipts, counts, edges, same = [], [], [], True
    for mode, rules in load_models().items():
        for kind in ("normal", "revoked", "between", "offline"):
            trace = R.replay(rules, R.schedule(kind))
            receipts.append(R.check_trace(mode, kind, trace))
            (out / f"trace_{mode}_{kind}.json").write_text(json.dumps(trace, indent=1) + "\n")
            archived = json.loads((HERE / "traces" / f"trace_{mode}_{kind}.json").read_text())
            ok = json.loads(json.dumps(trace)) == archived
            same &= ok
            print(f"mode {mode}  {kind:8s} {len(trace)} rule applications  matches archived trace: {ok}")
        count, items = R.policy_graph(mode, rules)
        counts.append(count)
        edges.extend(items)
        print(f"mode {mode}  policy projection: {count}")
    R.save_table(out / "receipts.tsv", receipts)
    R.save_table(out / "policy_counts.tsv", counts)
    R.save_table(out / "policy_edges.tsv", edges)
    print("written to", out)
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
