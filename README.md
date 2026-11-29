# TabDiff course project

This project reproduces the Adult unconditional synthesis benchmark from [TabDiff (ICLR 2025)](https://proceedings.iclr.cc/paper_files/paper/2025/file/5c882988ce5fac487974ee4f415b96a9-Paper-Conference.pdf) and tests an inference-only extension that budgets numerical corrector calls. The original implementation is documented in [the upstream README](baseline_tabdiff/README_ORIGINAL.md).

## Results and deliverables

- [Adult 8,000-epoch results](results/adult_8000/all_results.json) contain the regular and EMA checkpoint metrics. The regular model reaches 0.76% Shape error, 1.46% Trend error, and 0.9135 XGBoost AUROC. The local DCR and custom alpha/beta results use different evaluation protocols from the paper.
- [Corrector-budget experiment](report/correction_experiment.tex) reduces denoiser calls from 99 to 75 on a three-seed Adult CPU pilot. Mean Shape error is 1.62% for both policies, and Trend error is 3.43% for the extension versus 3.39% for the original. [Raw runs and summaries](results/correction_budget/adult.json) include both matched-call controls, configuration, software versions, checkpoint hash, and timings.
- The submission comparison adds the 49-call baseline, Euler, central-window and random controls across 24 Adult CPU draws. [Run manifest and summaries](results/correction_budget/adult_submission_2026-11-29.json) and [per-run CSV](results/correction_budget/adult_submission_2026-11-29.csv) include both Trend protocols and measured call counts.
- [Course report](report/main.tex) covers the paper, critical analysis, reproduction and extension. Its [research agenda](report/research_agenda.tex) compares ten directions, shortlists five, and develops the best course-project candidate into a proposal.
- [LaTeX presentation](presentation/presentation.tex) follows sections (a)–(i) and includes a 30-minute allocation.

## Download the saved Adult run

Use the `naveen` branch. Get `tabdiff_complete_results.zip` from the project team, or download it from [GitHub Releases](https://github.com/rider9600/Project_tabdiff/releases) once it has been uploaded there. If the ZIP is already in your project folder, use that copy.

Extract the ZIP into a separate folder. Copy the extracted `ckpt/` and `result/` folders into `baseline_tabdiff/tabdiff/`. The archive also contains Python files, so copy only those two folders.

| Files you need | Expected location |
| --- | --- |
| Saved model and its configuration | `baseline_tabdiff/tabdiff/ckpt/adult/learnable_schedule/model_8000.pt` and `config.pkl` in the same folder |
| Regular model's generated rows | `baseline_tabdiff/tabdiff/result/adult/learnable_schedule/8000/samples.csv` |
| EMA model's generated rows | `baseline_tabdiff/tabdiff/result/adult/learnable_schedule/8000/ema/samples.csv` |

The original ZIP has SHA-256 checksum `a4a1c25abf771b943fe97d715b197bc83ca5a27c40a0ff13ed5251fe3cfad454`.

## Run the evaluation if needed

The saved results are linked above. To evaluate the saved model or the generated rows, follow the [environment setup](baseline_tabdiff/README_ORIGINAL.md#environment-setup) and prepare the real Adult data. Run these commands from the repository root after activating the environment.

```powershell
Push-Location baseline_tabdiff
python -c "from download_dataset import download_from_uci; download_from_uci('adult')"
python process_dataset.py --dataname adult
Pop-Location
```

To run a new sampler comparison and save it separately from the reference results, use

```powershell
python experiments/benchmark_correction.py --samples 2048 --batch-size 2048 --threads 4 --seeds 17 29 43 --output workspace/correction_budget/adult.json
```

To refresh the Adult metrics from the two saved sample files, use

```powershell
python experiments/eval_adult_full.py
```

The benchmark runs full Heun at 50, 38 and 25 steps, Euler at 50 steps, and four 25-corrector policies on the 50-step grid. It saves a JSON manifest and a per-run CSV together, including failed draws. Use a fresh output path for each invocation. The random policy uses one fixed mask chosen independently of the sampling seeds with `--placement-seed`. Trend is reported both with the installed SDMetrics defaults and with pair filtering disabled.

The seeded submission comparison can be rerun on CPU with:

```powershell
python experiments/benchmark_correction.py --samples 2048 --batch-size 2048 --threads 4 --seeds 101 202 303 --placement-seed 1701 --device cpu --output workspace/correction_budget/adult_submission_rerun.json
```

The benchmark accepts `--device cuda:0` for GPU runs. The stored-sample evaluator writes `results/adult_8000/all_results.json`.

## Analyze T-Drive on authorized storage

The cardinality evaluator uses the published validity and Markov functions from an `Abhay` checkout. Run it in the T-Drive environment with access to the private reference and sample files. It writes aggregate metrics and leaves the inputs in place.

```text
python experiments/analyze_tdrive_cardinality.py --roadtx-src path/to/Abhay/src --data-dir path/to/data_clean/tabdiff/tdrive_k300 --samples-dir path/to/out/sample/tdrive_k300/e2000 --output workspace/tdrive_cardinality.json
```

The reference directory must contain `train.csv`, `test.csv`, `transactions.parquet` and `edges.csv`. The sample directory must contain the `default`, `random0.1` and `graph0.1` tables for epoch 750 and seeds 10–12 as CSV or compressed CSV. The evaluator regenerates the Markov reference with its original seeds 0–2. It reports where deletion cannot attain the target cardinality and how much of the held-out reference is covered by each standardized comparison. Follow the [T-Drive data restrictions](https://github.com/rider9600/Project_tabdiff/blob/956c1ec/DATA.md#L3-L13) when sharing any outputs.

## Training on Colab

The [staged notebooks](experiments/stages) and [auto-resume notebook](experiments/TabDiff_Colab_AutoResume.ipynb) use saved model weights to continue training in stages. Each new session starts with a fresh optimizer. The final notebook cells export the run and let you enable a new sampler comparison when you need one.

## Compile the LaTeX deliverables

From `report/`, run `pdflatex -interaction=nonstopmode -halt-on-error main.tex` twice. From `presentation/`, run the same command with `presentation.tex` twice. The sources reference the committed figure and shared experiment table through relative paths.
