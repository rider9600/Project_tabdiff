# T-Drive results (table tdrive_k300, test split)

The files behind the numbers in `docs/results_tdrive.md` and the final report.

| File | What it is |
|---|---|
| `summary_ci.md` | One row per method: mean ± 95% interval over 3 sampling seeds (10, 11, 12) |
| `evaluation.json` | Every metric for every method and seed (`real_test`, `independent`, `markov`, `default`, `graph0.1`, `random0.1`, `difftraj_ft`, `difftraj_sc`) |
| `evaluation_log.txt` | Log of the evaluation run |
| `validation/checkpoint_selection.json` | Validation scores used to choose the checkpoint (epochs 500 to 2000) |

The published files contain aggregate results. The TabDiff and DiffTraj per-trip sample tables stay in authorized storage under the [T-Drive data card](../../DATA.md). See [authorized reuse](../../docs/tdrive.md) for instructions that use those tables.
