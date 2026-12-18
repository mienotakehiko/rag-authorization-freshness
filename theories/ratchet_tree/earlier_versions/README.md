# Earlier versions of the ratchet tree model

Eight earlier versions of `../mls_ratchet_tree_semantic_final.spthy`, kept as
they were when the author ran them. The file names carry the order in which
the author built them. The earlier versions differ from the final model in
three modelling decisions, and their verdicts show which decision each proof
of the final model needs (Section III.B and Table 3 of the manuscript).

| File | Derivation of node keys | Alice's verification key | KeyPackages | Charlie's update is encrypted to | Lemma that was run | Verdict | Steps |
|---|---|---|---|---|---|---|---:|
| `stage1_private_kdf.spthy` | private function | taken from the network | not validated | old root key | `L1_baseline_secrecy` | verified | 3 |
| `stage1c_public_kdf_control.spthy` | public function | taken from the network | not validated | old root key | `L1_baseline_secrecy` | falsified | 10 |
| `stage2_private_fs.spthy` | private function | taken from the network | not validated | old root key | `L2_forward_secrecy` | verified | 18 |
| `stage3_private_pcs.spthy` | private function | taken from the network | not validated | old root key | `L3_post_compromise_security` | verified | 18 |
| `stage4_p1_public_unauth_kp.spthy` | public function | trusted | not validated | old root key | `L1_baseline_secrecy` | falsified | 16 |
| `stage4_p2_public_valid_kp.spthy` | public function | trusted | validated | old root key | `L1_baseline_secrecy` | verified | 244 |
| `stage5_public_fs.spthy` | public function | trusted | validated | old root key | `L2_forward_secrecy` | verified | 1,686 |
| `stage6_v1_simplified_pcs.spthy` | public function | trusted | validated | old root key | `L3_post_compromise_security` | falsified | 17 |
| final model | public function | trusted | validated by a rule of the authentication service | receiver keys of Alice and Bob | `L3_post_compromise_security` | verified | 4,336 |

How to read the table:

* `stage1` and `stage1c` differ only in the declaration of `node_sk/1`
  (private or public). With a private function the adversary cannot derive a
  node key from a path secret, which departs from RFC 9420. The proofs of
  `stage1`, `stage2` and `stage3` take 3, 18 and 18 steps.
* `stage4_p1` and `stage4_p2` differ only in the fact `!ValidKP`. Without it
  the adversary offers its own KeyPackage, reads the path secret in the
  Welcome and derives the node keys.
* `stage6_v1` encrypts Charlie's update to the key of the old root secret.
  After exposure of that secret the adversary opens the update. The final
  model encrypts the update to the receiver keys of Alice and Bob instead
  (`!ResolutionPK` in the file).
* `stage3` and `stage6_v1` state `L3_post_compromise_security` and its two
  companion lemmas without the two events in which Alice and Bob process the
  update. The final model adds these events to the three lemmas. It also
  adds the condition that no exposure occurs to `L1_baseline_secrecy`, which
  `stage5` and `stage6_v1` state without it under the name
  `L1_secrecy_MESSAGE`. Each earlier version was run for the one lemma in
  the table.
* The three falsified results are controls. Each counterexample follows from
  a modelling decision of that version and is not an attack on MLS.

The comments inside these files and inside the final model keep the working
names of that time. Some call a file a variant or a stage, and the final
model calls the receiver keys copath-resolution keys. The files are
unchanged, because their SHA-256 values identify the recorded runs.

The run records are in `results/ratchet_tree/earlier_versions/`. The logs
name the files by their former paths `theories/stages/<file>`. The record
`stage7_v2` there is a run of the final model under the former file name
`stage7_v2_copath_pcs.spthy`, which had the same SHA-256.

To rerun the earlier versions:

```
python3 scripts/reproduce.py --family ratchet_tree_earlier
```
