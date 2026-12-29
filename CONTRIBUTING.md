# Contributing

Thanks for taking a look at ExpTree.

## Ground rules

- Python stdlib only for the core (`src/exptree`). numpy/scipy are optional and only for later DoE/BO work.
- No torch / RDKit / PyYAML hard dependencies. YAML goes through `src/exptree/yamlite.py` (subset parser).
- Data stays file-based (YAML / JSONL) so it is git-friendly and tool-agnostic. SQL stores are a projection.
- AI proposes, humans decide. Anything an LLM suggests should be recorded (ledger) with its evidence.

## Development

```bash
python tests/test_tree_priority.py
python tests/test_cheminfo.py
python tests/test_literature.py
python tests/test_paper_helicopter.py
python tests/test_surfactant_case.py
python tests/test_ledger.py
python tests/test_mcp_server.py
python tests/test_store.py
```

All tests are plain stdlib scripts (no pytest required). Run them before opening a PR.

## Adding a case

1. `projects/<case>/tree.yaml` — hypotheses with `prior`, `cost`, `falsification`, AND/OR gates, and an `outside: true` leaf.
2. `projects/<case>/README.md` — problem, sources, how to run (hide the answer at the end if it is a teaching case).
3. `projects/<case>/references.md` — literature used for the rationale.
4. `projects/<case>/data/*.csv` — experiment data (no personal or confidential data).

## Reporting issues

Please include the tree YAML (or a minimal reproduction) and the command you ran.
