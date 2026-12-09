# Memorable Recipe Receipt Check

Independent offline portfolio prototype inspired by Memorable's procedural memory. If a recorded recipe and a current input both literally say `quantity`, one may still count cases and the other copies. This checker compares **declared static metadata**, so the difference can be reviewed before somebody considers a saved recipe.

Memorable already documents artifact preconditions and checked replay ([technical white paper](https://www.memorable.sh/whitepaper), October 2026). This is a narrower, standalone audit example for typed input and evidence revision labels. It does not use Memorable's APIs, read traces, execute recipes, suggest calls, run replays, access the network, or validate real policies. A MATCH means only that modeled descriptors agree, not that a recipe is safe, suitable, or authorized to execute. Evidence revision labels are opaque, supplied input—not cryptographic proof or timestamps.

## Run locally

Python 3.10+; standard library only.

```sh
python3 review.py demo.json
python3 -m unittest -v
```

The fictional bookstore demo returns one MATCH, one REVIEW (supplied winter policy revision differs from spring), and one BLOCK (the same integer field uses cases instead of copies). The demo intentionally exits 1. Exit 0 means all rows MATCH. Exit 2 means malformed/unreadable input.

Each receipt declares a unique ID, a recipe ID, an evidence revision (or null), and a field contract. Each contract is a map from required input name to a kind (`text`, `integer`, `boolean`) and a unit label. Use `none` when a field has no units. Unknown structure, duplicate JSON keys and duplicate receipt IDs are rejected. Comparison is case-sensitive and ignores field order. Extra recorded inputs and missing or changed evidence revisions require review; recipe mismatch, missing required input, changed kind or unit block. All findings remain visible if levels are mixed. Input is limited to 256 KiB, 100 receipts and 64 fields per contract, and identifiers are short ASCII tokens.
