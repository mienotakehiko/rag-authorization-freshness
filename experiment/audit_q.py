"""Offline observer: replay the authority and inspect actual generator receipts."""
import csv
from itertools import product
import json
from pathlib import Path
import sys

WORKERS = ("W1", "W2")


def require(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def read_history(row, case):
    events = row["events"]
    mode, path, rekey = row["mode"], row["path"], row["rekey"]
    req = "/".join((case["case"], path, str(rekey)))
    live = set()
    version = epoch = 0
    online = True
    phase = {}
    receipt = {}
    gate = {}
    at_attempt = {}
    rev = []
    trans = []
    for idx, e in enumerate(events, 1):
        pair = (e["actor"], e["event"])
        w = e.get("worker")
        require(w is None or w in WORKERS, "unknown worker")
        require(e["seq"] == idx and (e["request"], e["user"]) == (req, "user1"), "identity/order")
        if pair == ("policy", "initial"):
            require(idx == 1 and e["allowed"] == ["A", "B"], "initial policy")
            live = set(e["allowed"])
        elif pair in (("policy", "revoke"), ("policy", "unavailable")):
            require(all(v != "active" for v in phase.values()), "change during atomic commit")
            if pair[1] == "revoke":
                live.remove(e["fragment"])
                version += 1
            else:
                online = False
            rev.append((idx, e.get("fragment", "down")))
        elif pair == ("transport", "epoch_change"):
            epoch += 1
        elif pair == ("scheduler", "attempt"):
            require(w in WORKERS and w not in phase, "duplicate/missing worker")
            phase[w] = "active"
            at_attempt[w] = (online, version, epoch)
        elif pair == ("gate", "decision"):
            require(phase.get(w) == "active" and w not in gate, "misplaced decision")
            gate[w] = e
        elif pair == ("generator", "receive"):
            require(phase.get(w) == "active" and w not in receipt, "misplaced receipt")
            ids = e["ids"]
            require(ids and len(set(ids)) == len(ids) and set(ids) <= {"A", "B"}, "bad ID list")
            receipt[w] = (''.join(ids), ''.join(f for f in ids if f not in live), int(not online))
        elif pair == ("scheduler", "finished"):
            require(phase.get(w) == "active" and w in gate, "unfinished invocation")
            phase[w] = "done"
        elif pair in (("retriever", "select"), ("delivery", "deliver"),
                      ("worker", "store"), ("worker", "load")):
            require(e["ids"] == ["A", "B"], "changed candidate set")
        else:
            raise ValueError("unknown event " + str(pair))
        require((version, epoch) == (e["policy_version"], e["epoch"]), "state label mismatch")
        trans.append((e["event"], w))
    require(epoch == rekey and phase == dict.fromkeys(WORKERS, "done"), "incomplete execution")
    require(trans.count(("select", None)) == 1 and trans[1] == ("select", None), "missing search")
    require([f for _, f in rev] == ([] if case["when"] == "never" else [case["change"]]), "change type")
    records = []
    for w in WORKERS:
        first = trans.index(("attempt", w)) + 1
        last = trans.index(("finished", w)) + 1
        require(trans.count(("deliver", w)) == 1 and 2 < trans.index(("deliver", w))+1 < first,
                "delivery order")
        for label in ("store", "load"):
            require(trans.count((label, w)) == int(path == "cache"), "path mismatch")
        if path == "cache":
            require(trans.index(("deliver", w)) < trans.index(("store", w)) <
                    trans.index(("load", w)) < first - 1, "cache order")
        if rev:
            before = case["when"] == "before" or (case["when"] == "between" and w == "W2")
            require((rev[0][0] < first if before else rev[0][0] > last), "change order")
        actual, stale, offline = receipt.get(w, ("-", "", 0))
        exp = case[mode + "_" + w]
        online_then, ver, ep = at_attempt[w]
        reason = ("search_snapshot" if mode == "A" else
                  "current_policy" if online_then else "authority_unavailable")
        require(gate[w]["reason"] == reason and gate[w]["decision"] ==
                ("deny" if actual == "-" else "pass"), "inconsistent gate decision")
        require((''.join(gate[w]['ids']) or '-') == actual, "decision differs from receipt")
        records.append(dict(case=case["case"], mode=mode, path=path, rekey=rekey, worker=w,
                            request=req, user="user1", policy_version=ver, epoch=ep, expected=exp,
                            received=actual, stale_ids=stale or "-", offline_handoff=offline,
                            reason=reason, match=int(actual == exp)))
    return records


def audit(out):
    with (out / "scenarios.csv").open(newline="") as file:
        cases = {c["case"]: c for c in csv.DictReader(file)}
    require(set(cases) == {"normal","revoke_A_before","revoke_B_before","revoke_A_after",
                           "policy_down","between_workers"}, "scenario inventory")
    remaining = set(product(cases, "AB", ("cache", "direct"), (0, 1)))
    records = []
    for line in (out / "traces.jsonl").read_text().splitlines():
        row = json.loads(line)
        key = tuple(row[k] for k in ("case", "mode", "path", "rekey"))
        require(key in remaining, "duplicate or unknown history: " + str(key))
        remaining.remove(key)
        records.extend(read_history(row, cases[row["case"]]))
    require(not remaining, "missing histories")
    with (out / "observations.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)
    summary = {"histories": len(records)//2, "worker_attempts": len(records),
               "matches": sum(r["match"] for r in records), "modes": {}}
    for mode in "AB":
        rows = [r for r in records if r["mode"] == mode]
        summary["modes"][mode] = {
            "attempts": len(rows), "handoffs": sum(r["received"] != "-" for r in rows),
            "stale_handoffs": sum(r["stale_ids"] != "-" for r in rows),
            "offline_handoffs": sum(r["offline_handoff"] for r in rows)}
    print(json.dumps(summary, indent=2))
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    require(summary["matches"] == len(records), "observations differ from frozen expectations")
    require(summary["modes"]["A"]["stale_handoffs"] > 0 and
            summary["modes"]["B"]["stale_handoffs"] == 0 and
            summary["modes"]["B"]["offline_handoffs"] == 0, "safety/control mismatch")


if __name__ == "__main__":
    try:
        audit(Path(sys.argv[1]))
    except (KeyError, IndexError, OSError, ValueError) as exc:
        sys.exit("AUDIT FAILED: " + str(exc))
