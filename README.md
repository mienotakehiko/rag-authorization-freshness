# rag-authorization-freshness

Tamarin theories, a deterministic experiment, a replay checker and run records for the manuscript

> T. Mieno, *Authorization Freshness at the Generation Boundary of Distributed
> Retrieval-Augmented Generation*.

Author: Takehiko Mieno, Business Development Division, EPSON AVASYS Corporation, Nagano, Japan.

License: MIT License (see `LICENSE`).

Two trusted generation workers hold the same retrieval result. The reader's
permission for one fragment is revoked, or the policy authority becomes
unavailable, before a worker hands its input to the generator. The manuscript
compares two ways of deciding what a worker may hand off:

| Name in the manuscript | Name in the files | Decision used at the handoff |
|---|---|---|
| baseline | mode A, `*_A` | the decision made at retrieval time is carried forward |
| gate | mode B, `*_B` | the current permission is read and the input committed in one step |

The manuscript and the files also name the four replay schedules, some
theories and the members of the group differently:

| Name in the manuscript | Name in the files |
|---|---|
| normal operation | `normal` |
| prior revocation (revocation of A before both inputs) | `revoked` |
| interleaved revocation (revocation of A between the two inputs) | `between` |
| authority loss before both inputs | `offline` |
| authorization theories | `theories/authorization_only/` |
| split gate | `q_split.spthy` |
| ratchet tree model | `theories/ratchet_tree/mls_ratchet_tree_semantic_final.spthy` |
| earlier versions of the model | `theories/ratchet_tree/earlier_versions/` |
| receiver keys of Alice and Bob | `!ResolutionKey`, `!ResolutionPK`, rules `Alice_resolution_key` and `Bob_resolution_key` |
| L1, L2, L3 | `L1_baseline_secrecy`, `L2_forward_secrecy`, `L3_post_compromise_security` |
| W1, W2 and the distribution service | Alice, Bob and Charlie in the ratchet tree model |

The service delivers the fragments under the keys of an MLS group. The
manuscript models that group with a Tamarin model of an MLS ratchet tree with
three members and proves forward secrecy and security after compromise on
it. The model, eight earlier versions of it and the records of their runs
are part of this repository.

The study uses symbolic models, ground replays and a deterministic simulation.
The simulation records fragment identifiers at a mock generator.

`supplement/README.md` is the supplement that Section V of the manuscript
refers to. It explains how to read a rule and a lemma, goes through the gate
theory rule by rule, names the record to inspect for each family of results
and follows one request of the deterministic experiment.

## Layout

```
theories/
  ratchet_tree/         Tamarin model of an MLS ratchet tree with three members
    earlier_versions/   eight earlier versions of that model
  authorization_only/   baseline, atomic gate and split gate without the delivery rules
  premise/              combined theories with an existence query for the secrecy premise
  combined/             ratchet tree model and RAG rules together, one theory per mode
  invariants/           combined gate theory with one observation action and auxiliary invariants
  guided/               combined theories with ordering conditions added to two queries
  replay/               eight theories, each fixing one execution of a combined theory
experiment/             deterministic driver, observer and six schedules
checker/                ground replay of the eight executions and policy enumeration (Python, no Tamarin)
scripts/                static checks of the derived theories and of the ratchet tree records; rerun script for the Tamarin jobs
results/
  ratchet_tree/         runs of the ratchet tree model and of its earlier versions, with their own README
  deterministic/        two recorded runs, including the two observation files
  dec06_metadata/       shared metadata for the first authorization and combined runs
  <other families>/     solver logs, resource records and execution metadata
  summary.tsv           selected solver runs (see Further records for the December 6 series)
metadata/               job list, theory hashes, environment of the recorded runs
supplement/             reading guide for the manuscript: rules, lemmas, records and one audited request
provenance/             the runner scripts and job definitions as they were used
SHA256SUMS              SHA-256 of every file (rewrite with scripts/update_sha256sums.py)
```

Figure 3 of the manuscript shows how the folders under `theories/` relate.

## Theories

| File | Theory | Rules | Lemmas | Content | SHA-256 (first 16) |
|---|---|---:|---:|---|---|
| `theories/ratchet_tree/mls_ratchet_tree_semantic_final.spthy` | `MLS_RatchetTree_Semantic_Final` | 24 | 9 | Ratchet tree model: Alice, Bob and Charlie form an MLS group and update its keys | `054de69086fdbf5c` |
| `theories/authorization_only/q_A.spthy` | `RAG_Q_A` | 12 | 6 | Baseline without delivery rules. Both workers retain the decision made at retrieval. | `8adbbd51b773511b` |
| `theories/authorization_only/q_B.spthy` | `RAG_Q_B` | 12 | 7 | Gate without the delivery rules: the permission is read and the input committed in one rule | `2a9b1c4e23042429` |
| `theories/authorization_only/q_split.spthy` | `RAG_Q_B_Split` | 15 | 8 | The same gate with the check and the commit as separate rules | `2d7d4e59cc6c3e9a` |
| `theories/combined/combined_A.spthy` | `RAG_Composed_A` | 37 | 18 | Baseline: 24 rules of the ratchet tree model and 13 RAG rules | `0b43eabec578d120` |
| `theories/combined/combined_B.spthy` | `RAG_Composed_B` | 37 | 19 | Gate: 24 rules of the ratchet tree model and 13 RAG rules | `b872896104a6f25b` |
| `theories/premise/premise_A.spthy` | `RAG_Composed_A` | 37 | 19 | Baseline with the additional existence lemma `P_premise_only` | `27de3ef5fe761862` |
| `theories/premise/premise_B.spthy` | `RAG_Composed_B` | 37 | 20 | Gate with the additional existence lemma `P_premise_only` | `2a791f51eba47a91` |
| `theories/invariants/B_induct_Q_available.spthy` | `Combined_B_Induct_Q_available` | 37 | 2 | Gate with the observation action and one invariant on loss of the authority | `32d0f17ea61ee82a` |
| `theories/invariants/B_induct_Q_fresh.spthy` | `Combined_B_Induct_Q_fresh` | 37 | 3 | Gate with the observation action and two invariants on revocation | `ee2faa5523ecf513` |
| `theories/guided/guided_A.spthy` | `Combined_A_E3` | 37 | 20 | Baseline with ordering conditions added to the two path queries | `d50b9fab8d0b3759` |
| `theories/guided/guided_B.spthy` | `Combined_B_E3` | 37 | 21 | Gate with ordering conditions added to the two path queries | `dfe243ce20c0ce6f` |
| `theories/replay/replay_A_between.spthy` | `Replay_A_between` | 28 | 3 | Baseline, revocation of A between the two inputs | `1795188d18cd5696` |
| `theories/replay/replay_A_normal.spthy` | `Replay_A_normal` | 27 | 3 | Baseline, normal schedule | `36d1701d4af8630e` |
| `theories/replay/replay_A_offline.spthy` | `Replay_A_offline` | 28 | 3 | Baseline, loss of the authority before both inputs | `21e1d17d9006fa3b` |
| `theories/replay/replay_A_revoked.spthy` | `Replay_A_revoked` | 28 | 3 | Baseline, revocation of A before both inputs | `321754655c123e1f` |
| `theories/replay/replay_B_between.spthy` | `Replay_B_between` | 28 | 3 | Gate, revocation of A between the two inputs | `41cf5efbaad2719d` |
| `theories/replay/replay_B_normal.spthy` | `Replay_B_normal` | 27 | 3 | Gate, normal schedule | `365d9c529b96c7d7` |
| `theories/replay/replay_B_offline.spthy` | `Replay_B_offline` | 28 | 3 | Gate, loss of the authority before both inputs | `9deb303b6f5e2f94` |
| `theories/replay/replay_B_revoked.spthy` | `Replay_B_revoked` | 28 | 3 | Gate, revocation of A before both inputs | `ba4489fc9448320b` |

Each combined theory contains the 24 rules of the ratchet tree model without
change and 13 further rules for distribution, decoding, storage, policy
changes and handoff. The two combined theories differ in the actions of five
handoff rules and in three existence queries; `deny_when_unavailable` exists
only for the gate.

The combined theories assume that a delivered package is authentic: a worker
stores a decoded package only if the distributor issued it under the same
state.

## The ratchet tree model

`theories/ratchet_tree/mls_ratchet_tree_semantic_final.spthy` has 24 rules
and nine lemmas. Alice creates the group and admits Bob and then Charlie,
each with a signed Welcome. Bob updates the node above Alice and Bob, and
Charlie updates the root. In the combined theories Charlie is the
distribution service, Alice is W1 and Bob is W2. Figure 4 of the manuscript
shows the tree and the order of the operations.

Modelling decisions:

* The derivation of a node key from a path secret is a public function
  (`node_sk/1`). Whoever learns a path secret derives the private key of
  that node.
* An authentication service validates the KeyPackages of Bob and Charlie
  (`!ValidKP`). Bob and Charlie verify Alice's signature on a Welcome against
  a trusted key (`!AlicePK`).
* Alice and Bob each hold a receiver key, a key pair that serves only to
  receive an update (`!ResolutionKey` and `!ResolutionPK` in the file).
  Charlie encrypts the new root secret to both public receiver keys. A
  receiver accepts the secret only if it yields the public key that the
  update carries. RFC 9420 encrypts a path secret to each public key in the
  resolution of a copath node (Sections 4.1.1 and 7.5). The receiver keys
  stand for those keys, and the identifiers in the file come from that term.
* The compromise rule `Reveal_NodeState` publishes the root secret of one
  epoch. It publishes no secret of the node below the root and no private
  receiver key.
* The model has no key schedule. A sender encrypts a message to the public
  key of the root. Bob's update is encrypted to the old key of the node
  above Alice and Bob, and an update carries no signature.

| Lemma | Kind | Statement | Verdict | Steps |
|---|---|---|---|---:|
| `exec_normal_flow_alice_recv` | exists-trace | Charlie sends a message and Alice receives it | verified | 22 |
| `exec_normal_flow_bob_recv` | exists-trace | Charlie sends a message and Bob receives it | verified | 18 |
| `L1_baseline_secrecy` | all-traces | L1: without any exposure the adversary never learns the message of the final send | verified | 52 |
| `exec_fs_current_compromise` | exists-trace | a send under the old root secret, then the update, then exposure of the new secret | verified | 14 |
| `L2_forward_secrecy` | all-traces | L2: with these events in this order and the old secret never exposed, the adversary never learns the message | verified | 1,347 |
| `L2_same_epoch_reveal_control` | all-traces | negative control: the claim of L2 with the secret of the sending epoch exposed | falsified | 12 |
| `exec_pcs_healing` | exists-trace | exposure of the old secret, the update, processing by Alice and by Bob, then a send under the new secret | verified | 30 |
| `L3_post_compromise_security` | all-traces | L3: with these events in this order and the new secret never exposed, the adversary never learns the message | verified | 4,336 |
| `L3_healed_epoch_reveal_control` | all-traces | negative control: the claim of L3 with the new secret exposed before the send | falsified | 30 |

One run of all nine lemmas took 475.65 s of processing time (7 min 56 s
elapsed) and peaked at 11.53 GB of memory. Ten runs of L2 and ten runs of
L3 gave the same verdict and the same step count every time. In this
repository 1 GB is 2^30 bytes. The records give the peak resident set size
in units of 1,024 bytes.

| Lemma | Runs | Verdict | Steps | Wall time, mean (s) | Sample standard deviation (s) | Peak memory, mean (GB) |
|---|---:|---|---:|---:|---:|---:|
| `L2_forward_secrecy` | 10 | verified | 1,347 | 54.74 | 2.94 | 0.92 |
| `L3_post_compromise_security` | 10 | verified | 4,336 | 212.16 | 7.91 | 4.62 |

Eight earlier versions of the model are in
`theories/ratchet_tree/earlier_versions/`. They differ in the derivation
function, in the validation of KeyPackages and in the key to which Charlie's
update is encrypted.

| Earlier version | Lemma that was run | Verdict | Steps |
|---|---|---|---:|
| `stage1_private_kdf.spthy` | `L1_baseline_secrecy` | verified | 3 |
| `stage1c_public_kdf_control.spthy` | `L1_baseline_secrecy` | falsified | 10 |
| `stage2_private_fs.spthy` | `L2_forward_secrecy` | verified | 18 |
| `stage3_private_pcs.spthy` | `L3_post_compromise_security` | verified | 18 |
| `stage4_p1_public_unauth_kp.spthy` | `L1_baseline_secrecy` | falsified | 16 |
| `stage4_p2_public_valid_kp.spthy` | `L1_baseline_secrecy` | verified | 244 |
| `stage5_public_fs.spthy` | `L2_forward_secrecy` | verified | 1,686 |
| `stage6_v1_simplified_pcs.spthy` | `L3_post_compromise_security` | falsified | 17 |

The three falsified results are controls. Each counterexample follows from
a modelling decision of that version and is not an attack on MLS.
`theories/ratchet_tree/earlier_versions/README.md` says what each version
changes.

The records of these runs are under `results/ratchet_tree/`, and
`results/ratchet_tree/README.md` describes them. In ten of the 113 record
files the absolute path of the local working directory was replaced by the
placeholder `<RUN_DIR>`. In two of them the placeholder `<HOST>` also replaces
the host name of the machine. `results/ratchet_tree/MANIFEST.tsv` lists each
file with the SHA-256 of the file here and of the original.

### Relation to the earlier ProVerif study

The model follows the normal flow of an earlier study, which verified three
flows of MLS with ProVerif:

> T. Mieno, H. Okazaki, K. Arai, Y. Futa, *Formal Security Verification of
> Messaging Layer Security Protocol Using ProVerif*. In: K. Daimi et al.
> (eds.), CSCE 2025, CCIS 2937, Springer.
> https://doi.org/10.1007/978-3-032-22208-4_14

The Tamarin model in this repository is new and is the work of the author of
the manuscript alone.

| | ProVerif study | Ratchet tree model in this repository |
|---|---|---|
| Members and tree | Alice, Bob and Charlie. Alice and Bob are below node X, and X and Charlie are below the root W | the same |
| Flows | three scripted flows: the normal flow (Stages 0 to 6), a flow in which Alice leaves the group, and a flow in which Charlie leaks the private key of the root | one model that follows the normal flow. No member leaves |
| Compromise | at a fixed step of a flow | the rule `Reveal_NodeState`, which can fire at any point of a trace and publishes the root secret of one epoch |
| Update after the compromise | Bob updates the tree, including the key of the root, in a further stage | Charlie's update of the root |
| Key schedule and message authentication codes | epoch, joiner, commit and membership secrets. Message authentication codes on commits and on published keys | none. An update carries no signature |
| Group message | encrypted to the public key of the root | the same |
| Message after the compromise and the update | no attack found. The study calls the property backward secrecy | `L3_post_compromise_security` verified, with a negative control |
| Message before the compromise | the message is encrypted to the key that leaks, and the output log of ProVerif shows that the attacker obtains it. The study does not examine forward secrecy | `L2_forward_secrecy` verified. The negative control `L2_same_epoch_reveal_control` covers the case of the study |
| Sender authentication | injective correspondence queries hold | not modeled |
| Reachability | ProVerif cannot prove the event queries, and the study reads reachability from the output log | four existence lemmas verified |

According to its reference list, the ProVerif models and logs of that study
are at https://github.com/mienotakehiko/sam25

## Recorded results of the other theories

The December 7 and 8 runs in the table below used a clean build of Tamarin
1.12.0 and Maude 3.5.1 (see `metadata/environment.json`). Times are wall-clock
times of one run, and memory is the peak resident set size. The table in
`results/summary.tsv` includes options and hashes for these runs and the
ratchet tree records. Its column `maxrss_kib` and the field of the same name
in the `result.json` files give the peak resident set size in units of 1,024
bytes. The section "Further records" indexes the December 6 series.

| Record under `results/` | Theory | Lemma | Kind | Verdict | Steps | Time (s) | Memory (GB) |
|---|---|---|---|---|---:|---:|---:|
| `authorization_only/atomic_fresh` | `q_B.spthy` | `Q_fresh` | all-traces | verified | 210 | 1.3 | 0.08 |
| `authorization_only/atomic_normal` | `q_B.spthy` | `normal_both` | exists-trace | verified | 12 | 0.5 | 0.06 |
| `authorization_only/split_available` | `q_split.spthy` | `Q_available` | all-traces | falsified | 8 | 0.6 | 0.08 |
| `authorization_only/split_fresh` | `q_split.spthy` | `Q_fresh` | all-traces | falsified | 8 | 0.5 | 0.06 |
| `authorization_only/split_interval` | `q_split.spthy` | `E1_interval` | exists-trace | verified | 11 | 0.5 | 0.06 |
| `authorization_only/split_normal` | `q_split.spthy` | `normal_both` | exists-trace | verified | 12 | 0.5 | 0.06 |
| `combined_secrecy/A_clean_P` | `combined_A.spthy` | `P_new_payload` | all-traces | verified | 6,254 | 387.7 | 7.57 |
| `combined_secrecy/A_clean_control` | `combined_A.spthy` | `P_reveal_control` | all-traces | falsified | 31 | 427.7 | 5.22 |
| `combined_invariants/B_Q_available_induct` | `B_induct_Q_available.spthy` | `E2_down` | all-traces | verified | 1,526 | 46.0 | 3.33 |
| `combined_invariants/B_Q_available_induct` | `B_induct_Q_available.spthy` | `Q_available` | all-traces | verified | 54 | 46.0 | 3.33 |
| `combined_invariants/B_Q_fresh_induct` | `B_induct_Q_fresh.spthy` | `E2_removed_A` | all-traces | verified | 414 | 21.5 | 1.92 |
| `combined_invariants/B_Q_fresh_induct` | `B_induct_Q_fresh.spthy` | `E2_removed_B` | all-traces | verified | 414 | 21.5 | 1.92 |
| `combined_invariants/B_Q_fresh_induct` | `B_induct_Q_fresh.spthy` | `Q_fresh` | all-traces | verified | 22 | 21.5 | 1.92 |
| `combined_replay/A_between` | `replay_A_between.spthy` | `between_workers_replay` | exists-trace | verified | 41 | 109.7 | 6.99 |
| `combined_replay/A_normal` | `replay_A_normal.spthy` | `P_path_both_replay` | exists-trace | verified | 40 | 95.7 | 7.24 |
| `combined_replay/A_offline` | `replay_A_offline.spthy` | `offline_call_replay` | exists-trace | verified | 40 | 116.4 | 6.91 |
| `combined_replay/A_revoked` | `replay_A_revoked.spthy` | `healed_cached_revoke_replay` | exists-trace | verified | 40 | 106.0 | 6.73 |
| `combined_replay/B_between` | `replay_B_between.spthy` | `between_workers_replay` | exists-trace | verified | 40 | 107.3 | 6.95 |
| `combined_replay/B_normal` | `replay_B_normal.spthy` | `P_path_both_replay` | exists-trace | verified | 40 | 89.6 | 6.55 |
| `combined_replay/B_offline` | `replay_B_offline.spthy` | `offline_reject_replay` | exists-trace | verified | 40 | 103.9 | 6.87 |
| `combined_replay/B_revoked` | `replay_B_revoked.spthy` | `healed_cached_revoke_replay` | exists-trace | verified | 40 | 116.7 | 6.82 |

Runs that reached their time budget are records of direct search. A timeout
is the absence of an answer, not a finding that a property fails.

| Record under `results/` | Theory | Lemma | Options | Budget (s) | Memory (GB) |
|---|---|---|---|---:|---:|
| `combined_direct/B_Q_available_S` | `combined_B.spthy` | `Q_available` | `--heuristic=S` | 900 | 50.0 |
| `combined_direct/B_Q_fresh_S` | `combined_B.spthy` | `Q_fresh` | `--heuristic=S` | 900 | 18.4 |
| `combined_guided/A_normal_guided` | `guided_A.spthy` | `P_path_both_guided` | `--heuristic=S` | 900 | 8.5 |
| `combined_guided/A_revoked_guided` | `guided_A.spthy` | `healed_cached_revoke_guided` | `--heuristic=S` | 900 | 10.4 |
| `combined_guided/B_normal_guided` | `guided_B.spthy` | `P_path_both_guided` | `--heuristic=S` | 900 | 9.5 |
| `combined_guided/B_revoked_guided` | `guided_B.spthy` | `healed_cached_revoke_guided` | `--heuristic=S` | 900 | 6.6 |

`results/combined_direct/previous_direct_default_heuristic.json` lists the
eight earlier direct queries on the combined theories (two existence queries
and two universal queries per mode, default heuristic, budget 900 s each).
All eight reached the budget. They were run with an earlier build of the same
Tamarin version.

Two first attempts failed and are kept: `atomic_normal` stopped because
the output could not be encoded under a non-UTF-8 locale, and `B_normal`
stopped because the derivation checks timed out under `--quit-on-warning`.
The reruns set `LC_ALL=C.UTF-8` and `--derivcheck-timeout=60`.

### The eight queries on the combined theories

| Query | Baseline (`combined_A`) | Gate (`combined_B`) |
|---|---|---|
| `P_path_both` (exists) | witness: `replay_A_normal` | witness: `replay_B_normal` |
| `healed_cached_revoke` (exists) | witness: `replay_A_revoked` | witness: `replay_B_revoked` |
| `Q_fresh` (all traces) | fails: `replay_A_revoked` and `replay_A_between` contain an input of the revoked fragment | holds: `B_induct_Q_fresh` |
| `Q_available` (all traces) | fails: `replay_A_offline` contains generator calls after loss of the authority | holds: `B_induct_Q_available` |

Why results on a derived theory carry over:

* **Replay theories.** Every rule of a replay theory is a rule of the
  combined theory plus facts that link it to its neighbours and one action
  that marks its position. The restriction of the combined theory is kept and
  two are added. Deleting the added facts and actions turns a trace of the
  replay theory into a trace of the combined theory with the same remaining
  actions. A witness therefore carries over. This holds for existence
  queries only.
* **Invariant theories.** They are the combined gate theory with one action
  added to each of the ten rules that output the policy fact. No restriction
  and no target formula mentions that action, so the executions are the same
  and a lemma proved there holds in the combined gate theory.

`scripts/check_replay_theories.py` and `scripts/check_invariant_theories.py`
check the stated correspondences on the files.

## Checks that need only Python 3

```
sha256sum -c SHA256SUMS
python3 checker/run_checker.py
python3 scripts/check_replay_theories.py
python3 scripts/check_invariant_theories.py
python3 scripts/check_ratchet_tree_records.py
```

`run_checker.py` replays the four schedules in each mode with ground terms
(27 rule applications for the normal schedule, 28 for the others) and
compares them with `checker/traces/`. Its receipts are

| Schedule | Baseline W1 | Baseline W2 | Gate W1 | Gate W2 |
|---|---|---|---|---|
| normal | A and B | A and B | A and B | A and B |
| revocation of A before both inputs | A and B | A and B | B | B |
| revocation of A between the two inputs | A and B | A and B | A and B | B |
| loss of the authority before both inputs | A and B | A and B | no call | no call |

It also enumerates the policy states of one request: six states and 17 edges
per mode, with 8 stale and 6 offline edges in the baseline and none under the
gate.

`check_ratchet_tree_records.py` compares the records under
`results/ratchet_tree/` with their manifest, with one another, with the
theory files and with `metadata/jobs.tsv`.

## Rerunning the Tamarin jobs

```
python3 scripts/reproduce.py --list
python3 scripts/reproduce.py --quick          # ten jobs, about a second each
python3 scripts/reproduce.py --family ratchet_tree ratchet_tree_earlier
python3 scripts/reproduce.py --family combined_replay
python3 scripts/reproduce.py --all
```

The script takes the executable from `--tamarin`, from the environment
variable `TAMARIN`, or from `PATH`, runs each job with the recorded options
and compares verdicts and step counts with the record. The replay jobs and
the secrecy proof need about 8 GB of memory each, and the run of all nine
lemmas of the ratchet tree model about 12 GB and eight minutes. Jobs
recorded as timeouts are skipped unless `--include-timeouts` is given; one
of them had reached 50 GB when it was stopped.

## Scope

The ratchet tree model is not a model of the complete MLS protocol
(RFC 9420). It fixes three members and the order of their operations, and
its lemmas concern one update of the root. Its compromise rule exposes a
root secret of one epoch and no other state of a member.

The RAG models fix one reader, one request and two fragments. The workers
and the policy authority are trusted. Renewed grants and recovery of the
authority are not modeled. That the gate reads the permission and commits
the input in one step is an assumption of the model; `q_split.spthy` shows
that both authorization properties fail without it.

## Further records

The following December 6 records use the original filenames and formats.
The paths in commands and environment records refer to the directories used
at the time of measurement. The table maps those files to this repository.
The job list in `metadata/jobs.tsv` and the corresponding rerun script cover
the earlier inventory of jobs. The records below are separate from that list.

| Folder | Content |
|---|---|
| `results/authorization_only/baseline_all/` | Six baseline queries on `q_A.spthy` |
| `results/authorization_only/gate_all/` | Seven gate queries on `q_B.spthy`, including the first runs of `normal_both` and `Q_fresh` |
| `results/combined_secrecy/B_clean_P/` and `B_clean_control/` | Gate secrecy and negative control with the clean build |
| `results/combined_secrecy/first_series/` | First secrecy and control runs for both modes |
| `theories/premise/` and `results/combined_premise/` | `A_premise/` and `B_premise/` each contain a clean-build witness for `P_premise_only` |
| `results/combined_direct/first_series/` | Original logs for eight direct searches with a 900-second budget. Each ended with exit code 124. |
| `results/dec06_metadata/` | `symbolic/` covers both authorization folders. `joint/` covers the two `first_series/` folders. Each contains the original environment, tool versions and verdict table. |
| `experiment/` and `results/deterministic/` | Python driver, observer, schedule definitions and two runs (`run1/` and `run2/`) |

The first authorization and combined runs used Tamarin 1.12.0 with binary
SHA-256 beginning `9d3fcbaa65aeea24`. The premise runs and the gate secrecy
reruns used the clean build beginning `39cfd71ce7cd9028`. For each ordinary
solver run, read the selected lemma in the final summary and match the
`analyzed:` filename to the hash recorded in the corresponding environment.
The eight timed-out searches have no final verdict.

### Reading the two revocation queries

In `q_A.spthy`, both `use_after_revoke` and `revoke_between_workers` ask
whether W2 can use fragment A after its revocation. In `q_B.spthy`, both
queries ask whether W2 can still use fragment B. Each query is existential.
The separate universal lemma `Q_fresh` checks whether any revoked fragment
can reach the generator.

### Repeating the deterministic experiment

From the repository root, run the following commands in Bash. The temporary
directory holds a fresh run. The observer checks all 96 worker attempts.

```bash
trial=$(mktemp -d)
python3 experiment/run_q.py "$trial/run"
cmp "$trial/run/observations.csv" results/deterministic/run1/observations.csv
cmp "$trial/run/observations.csv" results/deterministic/run2/observations.csv
```

Each run combines six schedules, two paths, two epoch settings, two modes
and two workers. The driver records 48 histories with two worker attempts each.
The two archived observation files are identical byte for byte.

## Author and affiliation

Takehiko Mieno, Business Development Division, EPSON AVASYS Corporation, Nagano, Japan.

ORCID: https://orcid.org/0009-0002-1646-2333

## License

The files of this repository are available under the MIT License. See `LICENSE`.

## Citation

To cite the repository, see `CITATION.cff`.

## Acknowledgment

The author used the generative AI tools ChatGPT and Claude to edit parts of the text and check consistency with the recorded verification evidence.
The author checked the models, the proofs, the interpretation of the experiments and the final text and takes full responsibility for the content.
