# Supplement

This supplement belongs to the manuscript

> T. Mieno, *Authorization Freshness at the Generation Boundary of Distributed
> Retrieval-Augmented Generation*.

Section 5 of the manuscript refers to it. It holds what a reader may want
beside the text: how to read the rules and lemmas of the theories, which
record supports which result, and one request of the deterministic experiment
read row by row. It repeats no result table of the manuscript. The top-level
`README.md` maps the names of the manuscript to the names in the files.

| Part | Content | Goes with |
|---|---|---|
| S1 | How to read a rule and a lemma | Sections 2.1 and 4.2, Figure 5 |
| S2 | The gate theory rule by rule | Sections 4 and 4.1, Table 5 |
| S3 | The split gate and an execution that fails | Section 4.2, Figures 5 and 6 |
| S4 | The handoff rules of the two combined theories | Sections 2.5, 3 and 4.6 |
| S5 | Records for auditing each result | Table 3, Section 5 |
| S6 | The clocks in the resource records | Section 5 |
| S7 | One request of the deterministic record | Sections 4.3 to 4.5 |

## S1. How to read a rule and a lemma

A Tamarin theory is a text file with rules and lemmas. A rule has a name and
three lists.

```
rule Use_B_up:
  [ Cached(r,w), Policy(r,'B','up'), Epoch(r,e) ]
  --[ Input(r,'reader','B',w), GeneratorCalled(r,w), AttemptEpoch(r,w,e) ]->
  [ Policy(r,'B','up'), Epoch(r,e) ]
```

* The first list names the facts that the rule consumes. The rule can fire
  only when the current state holds all of them, and firing removes them.
* The list between `--[` and `]->` names the actions that the trace records.
  A lemma speaks about actions and about nothing else.
* The last list names the facts that the rule produces.
* A rule reads a fact by consuming it and producing it again. `Use_B_up` reads
  the policy fact and the epoch fact in this way. It consumes `Cached(r,w)`
  without producing it again, so a worker uses its candidates once.
* A name in single quotes is a public constant, for example `'A'`, `'B'`,
  `'AB'`, `'up'`, `'down'`, `'reader'`, `'W1'` and `'W2'`. Every other name
  is a variable. `Fr(~r)` creates a fresh value `~r`.
* In the combined theories, `Out(t)` sends the term `t` to the network and
  `In(t)` receives it from the network. The adversary controls the network.
  A fact whose name begins with `!` is persistent, and a rule reads it without
  consuming it. `K(m)` in a lemma says that the adversary knows `m`.

A lemma is a formula over the actions of a trace.

```
lemma Q_fresh:
  "All r u f w #i #j. Revoked(r,u,f) @ i & Input(r,u,f,w) @ j ==> not (#i < #j)"
```

* `#i` and `#j` are positions of a trace. `F @ i` says that the action `F`
  occurs at position `i`, and `#i < #j` says that `i` comes first.
* A lemma without a keyword holds if every trace of the theory satisfies the
  formula. The summary of Tamarin prints `all-traces` for it. A lemma with the
  keyword `exists-trace` holds if at least one trace satisfies the formula.
* The summary at the end of a log prints one line per lemma, for example
  `Q_fresh (all-traces): verified (210 steps)`. For an `all-traces` lemma,
  `falsified - found trace` means that Tamarin found a counterexample. For an
  `exists-trace` lemma, `verified` means that Tamarin found a witness.
* A run with `--prove=NAME` selects one lemma. The summary then prints
  `analysis incomplete (1 steps)` for every other lemma. That line is no
  verdict.

## S2. The gate theory rule by rule

`theories/authorization_only/q_B.spthy` holds the theory `RAG_Q_B` with
twelve rules and seven lemmas. It starts at retrieval and has no key exchange.

| Rule | Consumes | Records | Produces |
|---|---|---|---|
| `Search` | `Fr(~r)` | `Searched(~r,'reader')` | `Policy(~r,'AB','up')`, `Epoch(~r,'e0')`, `Pending(~r,'W1')`, `Pending(~r,'W2')` |
| `Store` | `Pending(r,w)` | `Stored(r,w)` | `Cached(r,w)` |
| `ChangeEpoch` | `Epoch(r,'e0')` | `Rekey(r)` | `Epoch(r,'e1')` |
| `RevokeA` | `Policy(r,'AB','up')` | `Revoked(r,'reader','A')` | `Policy(r,'B','up')` |
| `RevokeB` | `Policy(r,'AB','up')` | `Revoked(r,'reader','B')` | `Policy(r,'A','up')` |
| `LoseAuthority` | `Policy(r,s,'up')` | `Unavailable(r)` | `Policy(r,s,'down')` |
| `Use_AB_up` | `Cached(r,w)`, `Policy(r,'AB','up')`, `Epoch(r,e)` | `Input(r,'reader','A',w)`, `Input(r,'reader','B',w)`, `GeneratorCalled(r,w)`, `AttemptEpoch(r,w,e)` | `Policy(r,'AB','up')`, `Epoch(r,e)` |
| `Use_A_up` | `Cached(r,w)`, `Policy(r,'A','up')`, `Epoch(r,e)` | `Input(r,'reader','A',w)`, `GeneratorCalled(r,w)`, `AttemptEpoch(r,w,e)` | `Policy(r,'A','up')`, `Epoch(r,e)` |
| `Use_B_up` | `Cached(r,w)`, `Policy(r,'B','up')`, `Epoch(r,e)` | `Input(r,'reader','B',w)`, `GeneratorCalled(r,w)`, `AttemptEpoch(r,w,e)` | `Policy(r,'B','up')`, `Epoch(r,e)` |
| `Use_AB_down` | `Cached(r,w)`, `Policy(r,'AB','down')`, `Epoch(r,e)` | `Rejected(r,w)`, `AttemptEpoch(r,w,e)` | `Policy(r,'AB','down')`, `Epoch(r,e)` |
| `Use_A_down` | `Cached(r,w)`, `Policy(r,'A','down')`, `Epoch(r,e)` | `Rejected(r,w)`, `AttemptEpoch(r,w,e)` | `Policy(r,'A','down')`, `Epoch(r,e)` |
| `Use_B_down` | `Cached(r,w)`, `Policy(r,'B','down')`, `Epoch(r,e)` | `Rejected(r,w)`, `AttemptEpoch(r,w,e)` | `Policy(r,'B','down')`, `Epoch(r,e)` |

The rules fix the bounds that Section 1.2 of the manuscript states.

1. One reader and two workers. `Search` creates a fresh request for the
   constant `'reader'` and the two pending workers `'W1'` and `'W2'`.
2. One store and one use per worker. `Store` turns `Pending(r,w)` into
   `Cached(r,w)`, and a use rule consumes `Cached(r,w)`.
3. One policy fact per request. `Search` produces it, and every rule that
   consumes it produces exactly one policy fact again.
4. No renewed grant and no second revocation. `RevokeA` and `RevokeB` fire
   only in the state `'AB'`, and no rule leads back to `'AB'`. One fragment
   always stays permitted.
5. Loss of the authority is permanent. No rule turns `'down'` into `'up'`.
6. An epoch change leaves permissions unchanged. `ChangeEpoch` affects only
   the epoch fact and can fire at most once per request.
7. The read and the commit are one step. A use rule reads the policy fact and
   records the input in the same rule, so no other rule fires between them.

| Lemma | Kind | Statement | Verdict (steps) | Record under `results/authorization_only/` |
|---|---|---|---|---|
| `normal_both` | exists-trace | W1 and W2 each input A and B for one request, and the trace has neither a revocation nor a loss of the authority | verified (12) | `atomic_normal/` |
| `use_after_revoke` | exists-trace | a revocation of A, then an input of B at W2 | verified (8) | `gate_all/` |
| `revoke_between_workers` | exists-trace | an input of A at W1, then a revocation of A, then an input of B at W2 | verified (12) | `gate_all/` |
| `Q_fresh` | all-traces | no input of a fragment after its revocation for the same request and reader | verified (210) | `atomic_fresh/` |
| `Q_available` | all-traces | no generator call after loss of the authority for the same request | verified (612) | `gate_all/` |
| `deny_when_unavailable` | exists-trace | loss of the authority, then a rejection at W1 | verified (7) | `gate_all/` |
| `use_after_rekey` | exists-trace | a change of epoch, then an attempt of W2 under the epoch `'e1'` | verified (7) | `gate_all/` |

The baseline theory of this family is
`theories/authorization_only/q_A.spthy`. It holds the theory `RAG_Q_A` with
the same twelve rule names and six lemmas. Each of its six use rules records
the inputs of A and B and a generator call, whatever the policy state. Its
logs are under `results/authorization_only/baseline_all/`, one file
`A_<lemma>.log` per lemma.

| Lemma | Kind | Statement | Verdict (steps) |
|---|---|---|---|
| `normal_both` | exists-trace | as in the gate theory | verified (12) |
| `use_after_revoke` | exists-trace | a revocation of A, then an input of A at W2 | verified (8) |
| `revoke_between_workers` | exists-trace | an input of A at W1, then a revocation of A, then an input of A at W2 | verified (12) |
| `Q_fresh` | all-traces | as in the gate theory | falsified (8) |
| `Q_available` | all-traces | as in the gate theory | falsified (7) |
| `use_after_rekey` | exists-trace | as in the gate theory | verified (7) |

The two revocation lemmas differ between the theories in the fragment of the
W2 input. The baseline theory asks for the revoked fragment A, so each of its
witnesses also violates `Q_fresh`. The gate theory asks for the surviving
fragment B. Table 5 of the manuscript gives the step counts of both theories,
and the sentence after that table states this difference.

## S3. The split gate and an execution that fails

`theories/authorization_only/q_split.spthy` holds the theory `RAG_Q_B_Split`
with 15 rules and eight lemmas. It differs from the gate theory in the three
use rules for an available authority. A check rule and a commit rule replace
each of them. The other nine rules and the first seven lemmas are the same.

| Rule of the gate | Rules of the split gate |
|---|---|
| `Use_AB_up` | `Check_AB_up`, `Commit_AB` |
| `Use_A_up` | `Check_A_up`, `Commit_A` |
| `Use_B_up` | `Check_B_up`, `Commit_B` |

A check rule consumes `Cached(r,w)`, reads the policy fact, records
`CheckedSet` and produces `PendingDecision(r,w,s)` for the checked state `s`.
A commit rule consumes `PendingDecision(r,w,s)`, reads the epoch fact and
records the inputs and the generator call. It names no policy fact.

The five rule applications below form an execution of the split gate. I
derived it by hand from the rules. It satisfies the formula of `E1_interval`
and violates `Q_fresh`. Tamarin reports `E1_interval` as verified (11 steps)
and `Q_fresh` as falsified (8 steps). These step counts measure the search of
the solver and not the length of an execution.

| Step | Rule | Facts after the step | Actions of the step |
|---:|---|---|---|
| 1 | `Search` | `Policy(r,'AB','up')`, `Epoch(r,'e0')`, `Pending(r,'W1')`, `Pending(r,'W2')` | `Searched(r,'reader')` |
| 2 | `Store` for W1 | `Cached(r,'W1')` replaces `Pending(r,'W1')` | `Stored(r,'W1')` |
| 3 | `Check_AB_up` for W1 | `PendingDecision(r,'W1','AB')` replaces `Cached(r,'W1')`. The policy fact stays `Policy(r,'AB','up')` | `CheckedSet(r,'reader','AB','W1')` |
| 4 | `RevokeA` | `Policy(r,'B','up')` replaces `Policy(r,'AB','up')` | `Revoked(r,'reader','A')` |
| 5 | `Commit_AB` for W1 | the rule consumes `PendingDecision(r,'W1','AB')` and reads `Epoch(r,'e0')` | `Input(r,'reader','A','W1')`, `Input(r,'reader','B','W1')`, `GeneratorCalled(r,'W1')`, `AttemptEpoch(r,'W1','e0')` |

Step 5 records an input of A after step 4 has revoked A. With `LoseAuthority`
as step 4, the policy fact becomes `Policy(r,'AB','down')`, step 5 still
fires, and the generator call follows the loss of the authority. That
execution violates `Q_available` (falsified, 8 steps).

The gate has no such execution. Only `Use_AB_up` and `Use_A_up` record an
input of A, and they need the policy state `'AB'` or `'A'` with the authority
up. After `RevokeA` the policy state is `'B'` in every later state, because no
rule leads away from it except `LoseAuthority`, which keeps `'B'`. The
invariant theories prove this statement for the combined gate theory
(`E2_removed_A`, `E2_removed_B` and `E2_down` in `theories/invariants/`).

The records of the split gate are under `results/authorization_only/`:
`split_normal/` (12 steps), `split_fresh/` (8), `split_available/` (8) and
`split_interval/` (11).

## S4. The handoff rules of the two combined theories

`theories/combined/combined_A.spthy` (baseline) and
`theories/combined/combined_B.spthy` (gate) each add 13 rules to the 24 rules
of the ratchet tree model.

| Rule | Role |
|---|---|
| `RAG_Distribute` | the distribution service (Charlie) creates a fresh request and two fresh bodies, records `RagPayload` for each body under its root secret, produces `Policy(~r,'AB','up')` and the persistent fact `!Issued`, and sends the encrypted package |
| `RAG_Decode_W1`, `RAG_Decode_W2` | Alice (W1) and Bob (W2) decrypt a message from the network with the private key of the root |
| `RAG_Store` | a worker stores a decoded package only if `!Issued` holds for the same request, root secret and bodies. It records `Stored(r,w)` and produces `Cached(r,w)` |
| `RevokeA`, `RevokeB`, `LoseAuthority` | as in S2 |
| six use rules | as in the table below |

`RAG_Store` is where the combined theories assume that a delivered package is
authentic (Section 2.2 of the manuscript). The RAG rules of the combined
theories carry no epoch fact. The key state is the root secret of the ratchet
tree model.

The two theories have the same 13 rule names. They differ in the actions of
five use rules.

| Rule | Policy state that it reads | Baseline records | Gate records |
|---|---|---|---|
| `Use_AB_up` | `'AB'`, `'up'` | inputs of A and B, generator call | the same |
| `Use_A_up` | `'A'`, `'up'` | inputs of A and B, generator call | input of A, generator call |
| `Use_B_up` | `'B'`, `'up'` | inputs of A and B, generator call | input of B, generator call |
| `Use_AB_down` | `'AB'`, `'down'` | inputs of A and B, generator call | rejection |
| `Use_A_down` | `'A'`, `'down'` | inputs of A and B, generator call | rejection |
| `Use_B_down` | `'B'`, `'down'` | inputs of A and B, generator call | rejection |

This table is the formal content of the statement in Section 2.5 that the
rule of the second handoff has the same name in both theories and records
different inputs. Three existence lemmas follow the rules. `use_after_revoke`,
`revoke_between_workers` and `healed_cached_revoke` ask for the revoked
fragment A at the later input in the baseline theory and for the surviving
fragment B in the gate theory. `deny_when_unavailable` exists in the gate
theory alone.

## S5. Records for auditing each result

A reproducible unit depends on the method. Theory, target lemma, binary and
time budget identify a solver run. Event schedule, path, epoch setting, mode
and worker identify a deterministic observation. The combined theory and the
prescribed schedule identify a rule replay. The repository keeps the original
outputs under those identities.

Each solver run from December 7 or 8 has the four files listed below.
The December 6 records use different formats, as described in the
"Further records" section of the top-level `README.md`.
For the ratchet tree records, see `results/ratchet_tree/README.md`.

| File | Content |
|---|---|
| `launch.json` | job, theory, its SHA-256, budget, expected verdict and the command, written before the run |
| `proof.log` | the output of Tamarin. The summary of the lemmas stands at the end |
| `resources.txt` | the output of `/usr/bin/time -v` with the elapsed time, the peak resident set size and the exit status |
| `result.json` | the fields of `launch.json` and the outcome: status, exit status, wall time, peak memory, wellformedness (`wf`), the verdict and steps that the runner read from the log (`observed`) and the SHA-256 of the log |

The table below identifies the records for each result. For a completed
solver run, match the selected lemma in the final log summary to the
recorded verdict. For a timed-out run, check the time limit and exit
status. The file `results/summary.tsv` indexes the December 7 and 8 runs
and the ratchet tree results.

| Result family | Record to inspect | Check before using the result |
|---|---|---|
| Ratchet tree model | `results/ratchet_tree/full/full_once.log` for the nine lemmas, `results/ratchet_tree/repeat_L2_L3/` for the repeated runs of L2 and L3, `results/ratchet_tree/earlier_versions/` for the eight earlier versions | Match the digest of the theory, the verdicts and the step counts |
| Secrecy or control | `results/combined_secrecy/A_clean_P/` and `A_clean_control/` for the baseline theory, `B_clean_P/` and `B_clean_control/` for the gate theory | Match theory, quantified lemma, selected verdict and wellformedness result |
| Premise reachability | `theories/premise/` and `results/combined_premise/` | Confirm that the existential formula ends at the qualifying send |
| Authorization | the verdict table of the top-level `README.md`, then the log under `results/authorization_only/` | Distinguish the universal safety query from a witness that uses a surviving fragment |
| Synthetic handoff | `experiment/` and `results/deterministic/` | Match worker, schedule, received identifiers and the flag for an offline handoff |
| Rule replay | `checker/traces/trace_*.json` and the file `receipts.tsv` that `python3 checker/run_checker.py` writes to `out/checker/` | Read the action arguments and the call or rejection at the worker, not just the rule name |
| Policy projection | `policy_edges.tsv` and `policy_counts.tsv` from the same command | Retain the mode, the source policy, the state of the authority and both violation labels |
| Invariant proof | `theories/invariants/`, `results/combined_invariants/` and `python3 scripts/check_invariant_theories.py` | Confirm that the theory adds only observation actions and that Tamarin verified the invariants in the same run |
| Replay witness | `theories/replay/`, `results/combined_replay/` and `python3 scripts/check_replay_theories.py` | Confirm that erasing the added facts and actions gives the original rules and restriction, and identify the formula that the witness satisfies |
| Direct query that timed out | `results/combined_direct/` and `results/combined_guided/` | Check the budget and that the log has no final verdict for the selected lemma |

## S6. The clocks in the resource records

A record holds three clocks, and they cover different scopes. The two clean
runs on the combined baseline theory show them.

| Run under `results/combined_secrecy/` | Lemma and verdict | Processing time in `proof.log` | Elapsed time in `resources.txt` | `wall_s` in `result.json` |
|---|---|---:|---:|---:|
| `A_clean_P/` | `P_new_payload` verified (6,254 steps) | 387.15 s | 6:27.66 | 387.666 s |
| `A_clean_control/` | `P_reveal_control` falsified (31 steps) | 427.41 s | 7:07.66 | 427.671 s |

The solver reports its own processing time. `/usr/bin/time` measures the
enclosing command, and the runner measures the whole job. For the clean runs
on the combined gate theory (`B_clean_P/` and `B_clean_control/`), the three
clocks read 405.40, 405.93 and 423.681 seconds for the proof and 426.80,
427.07 and 447.108 seconds for the control. These two records store the
elapsed time in `time.txt` and the runner time in `verdicts.csv`. The control
needs 31 steps and more time than the proof with 6,254 steps. A step count is
therefore no proxy for time.

## S7. One request of the deterministic record

Open `results/deterministic/run1/observations.csv` or the identical file under
`run2/`. Filter on `request = between_workers/cache/1` to obtain the four rows
below. The fields `case`, `path` and `rekey` identify this combination of
interleaved revocation, cached delivery and an epoch change.

Read `epoch`, `policy_version`, `received`, `stale_ids`, `offline_handoff` and
`match` for each pair of `mode` and `worker`. The mode `A` is the baseline
and the mode `B` is the gate. A dash means the set is empty.
A nonempty `received` field indicates a call. The `offline_handoff` field
marks a call made while the authority was unavailable.

In each mode the row of W1 records epoch 1 and policy version 0. The row of
W2 records epoch 1 and policy version 1. The epoch is thus already new at both
uses, while the policy changes once between the uses. The two recorded columns
show this directly, without any inference of permissions from the key version.
The version labels 0 and 1 are local to this synthetic history.

| Mode | Worker | Received set | Stale identifiers | Call |
|---|---|---|---|---|
| Baseline | W1 | A and B | none | yes |
| Baseline | W2 | A and B | A | yes |
| Gate | W1 | A and B | none | yes |
| Gate | W2 | B | none | yes |

The authority stays available throughout this schedule. All four rows match
their expected results, including the stale row of the baseline. The match
flag answers whether the observed mode behaves as its defined semantics
predict. A match is therefore a successful test of the prediction, and the
field of stale identifiers can at the same time record a violation of the
desired safety property. Counting matches as secure handoffs would wrongly
count the input of the baseline at W2 as secure.
