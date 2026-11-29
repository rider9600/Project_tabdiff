# T-Drive results (table tdrive_k300, test split)

The files behind the numbers in `docs/results_tdrive.md` and the final report.

| File | What it is |
|---|---|
| `summary_ci.md` | One row per method: mean ± 95% interval over 3 sampling seeds (10, 11, 12) |
| `evaluation.json` | Every metric for every method and seed (`real_test`, `independent`, `markov`, `default`, `graph0.1`, `random0.1`, `difftraj_ft`, `difftraj_sc`) |
| `evaluation_log.txt` | Log of the evaluation run |
| `test_samples/` | TabDiff synthetic tables, 8,761 rows each, checkpoint epoch 750: default sampler, graph-aware re-masking (strength 0.1), random re-masking control (strength 0.1); one per seed |
| `difftraj/` | DiffTraj trajectories decoded to the same transaction rows: fine-tuned (`finetune_`) and trained from scratch (`scratch_`); one per seed |
| `validation/checkpoint_selection.json` | Validation scores used to choose the checkpoint (epochs 500 to 2000) |

Each table has one 0/1 column per road segment (`e000` ... `e299`); `data_clean/tabdiff/tdrive_k300/edges.csv`
maps columns to road segments. Tables are gzip-compressed; `pandas.read_csv` reads them directly.
