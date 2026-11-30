# TabDiff course project

This project reproduces one Adult unconditional synthesis run using [TabDiff (ICLR 2025)](https://proceedings.iclr.cc/paper_files/paper/2025/file/5c882988ce5fac487974ee4f415b96a9-Paper-Conference.pdf) and tests an inference-only extension that budgets numerical corrector calls. The original implementation is documented in [the upstream README](baseline_tabdiff/README_ORIGINAL.md).

## Results and deliverables

- [Adult 8,000-epoch results](results/adult_8000/all_results.json) contain the regular and EMA checkpoint metrics. The regular model reaches 0.76% Shape error, 1.46% Trend error, and 0.9135 XGBoost AUROC. The local DCR and custom alpha/beta results use different evaluation protocols from the paper.
- [Corrector-budget experiment](report/correction_experiment.tex) reduces denoiser calls from 99 to 75 on a three-seed Adult CPU pilot. Mean Shape error is 1.62% for both policies, and Trend error is 3.43% for the extension versus 3.39% for the original. [Raw runs and summaries](results/correction_budget/adult.json) include both matched-call controls, configuration, software versions, checkpoint hash, and timings.
- The submission comparison adds the 49-call baseline, Euler, central-window and random controls across 24 Adult CPU draws. [Run manifest and summaries](results/correction_budget/adult_submission_2026-11-29.json) and [per-run CSV](results/correction_budget/adult_submission_2026-11-29.csv) include both Trend protocols and measured call counts.
- [Course report](report/main.tex) covers the paper, critical analysis, reproduction and extension. Its [research agenda](report/research_agenda.tex) compares ten directions, shortlists five, and develops the best course-project candidate into a proposal.
- [LaTeX presentation](presentation/presentation.tex) follows sections (a)–(i) and includes a 30-minute allocation.

## Reproduce the Adult CPU comparison

### Checkout and environment

Use **Windows x64 and CPython 3.12.10**. The [CPU dependency lock](requirements-adult-cpu-win.txt) pins the experiment dependencies and their wheel hashes, including PyTorch 2.14.1+cpu and SDMetrics 0.33.0. Run the following in PowerShell once the submission branch is published:

```powershell
git clone --branch submission-ready --single-branch https://github.com/rider9600/Project_tabdiff.git TabDiff
Set-Location TabDiff
py -3.12 -m venv .venv
$tabdiffPython = (Resolve-Path .venv/Scripts/python.exe).Path
& $tabdiffPython --version
& $tabdiffPython -m pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements-adult-cpu-win.txt
& $tabdiffPython -m pip check
```

Check that the version command reports `Python 3.12.10`. If you have an offline directory of the locked wheels, pass `--no-index --find-links <wheel-directory>` in place of `--extra-index-url https://download.pytorch.org/whl/cpu`.

### Verify and extract the checkpoint archive

Request `tabdiff_complete_results.zip` from the project team through the course handoff. The archive is held separately from Git. From the checkout root, set the archive path and check its SHA-256 before extracting the checkpoint and its adjacent pickle configuration.

```powershell
$tabdiffArchive = 'C:\path\to\tabdiff_complete_results.zip'
$tabdiffExpected = 'a4a1c25abf771b943fe97d715b197bc83ca5a27c40a0ff13ed5251fe3cfad454'
if ((Get-FileHash -LiteralPath $tabdiffArchive -Algorithm SHA256).Hash -ne $tabdiffExpected) {
    throw 'Adult archive SHA-256 mismatch.'
}
$tabdiffExtract = 'workspace/adult-archive'
Expand-Archive -LiteralPath $tabdiffArchive -DestinationPath $tabdiffExtract -ErrorAction Stop
Copy-Item -LiteralPath "$tabdiffExtract/ckpt", "$tabdiffExtract/result" -Destination baseline_tabdiff/tabdiff -Recurse -ErrorAction Stop
```

| Artifact | Expected location |
| --- | --- |
| Checkpoint and configuration | `baseline_tabdiff/tabdiff/ckpt/adult/learnable_schedule/{model_8000.pt,config.pkl}` |
| Archived regular samples | `baseline_tabdiff/tabdiff/result/adult/learnable_schedule/8000/samples.csv` |
| Archived EMA samples | `baseline_tabdiff/tabdiff/result/adult/learnable_schedule/8000/ema/samples.csv` |

The sampler benchmark uses the checkpoint and configuration. The archived samples support inspection of the earlier epoch-8,000 results. Keep the checked-out Python source when restoring the archive.

### Prepare the Adult data and run the benchmark

On a fresh checkout, download the supplied UCI train and test files using the upstream downloader, then preprocess them:

```powershell
Push-Location baseline_tabdiff
& $tabdiffPython -c "from download_dataset import download_from_uci; download_from_uci('adult')"
& $tabdiffPython process_dataset.py --dataname adult
Pop-Location
```

For offline setup, extract the [UCI Adult ZIP](https://archive.ics.uci.edu/static/public/2/adult.zip) into `baseline_tabdiff/data/adult/` so `adult.data` and `adult.test` are directly in that folder. Then run the preprocessing command above from `baseline_tabdiff`.

Run the smoke command first and check for eight successful rows with matching expected and observed NFE counts. The second command reproduces the recorded comparison. Each invocation requires a fresh output path and writes both JSON and CSV, including any failed draws.

```powershell
$env:TQDM_DISABLE = '1'
& $tabdiffPython experiments/benchmark_correction.py --samples 64 --batch-size 64 --threads 4 --seeds 101 --placement-seed 1701 --device cpu --output workspace/correction_budget/adult_smoke.json
& $tabdiffPython experiments/benchmark_correction.py --samples 2048 --batch-size 2048 --threads 4 --seeds 101 202 303 --placement-seed 1701 --device cpu --output workspace/correction_budget/adult_submission_rerun.json
```

### How to interpret the results

All 24 draws use one regular Adult checkpoint and three sampling seeds. The random control uses a single mask selected with a separate seed. Shape and Trend use the supplied Adult training reference. Default Trend retains 13 pairs in these runs, while all-pair Trend scores 105. XGBoost fits on synthetic rows and scores on the supplied real test split, where 23 rows have exact matches in the supplied training split.

At 75 versus 99 calls, the schedule policy saves 24.24% of denoiser calls and had 12.54% lower mean sampling time in this CPU experiment. The timer covers generation and output transfer, ending before inverse transforms and evaluation. The 49-call baseline took less time and had slightly lower mean Shape error. The schedule policy had lower mean Trend errors. Shorter grids also change the numerical discretization and stochastic churn. Isolating the categorical grid's effect, establishing quality equivalence, and generalizing speed or quality across hardware and checkpoints require separate tests.

## Run the full-table Adult benchmark on a GPU

Open [the Colab notebook](experiments/Adult_Full_Table_GPU.ipynb). From the local `submission-ready` checkout, package the tracked source with the following PowerShell command. This works before the branch is published.

```powershell
New-Item -ItemType Directory -Force workspace | Out-Null
git archive --format=zip --output=workspace/tabdiff-adult-gpu-source.zip HEAD experiments/benchmark_correction.py experiments/plot_adult_gpu_benchmark.py extensions/fast_sampler.py baseline_tabdiff
```

1. In Google Drive, put the source ZIP and the project team's verified `tabdiff_complete_results.zip` in `MyDrive/TabDiff/adult_gpu/inputs`. The notebook checks the archive and extracts only the Adult model and its configuration. It downloads [UCI Adult](https://archive.ics.uci.edu/static/public/2/adult.zip) and checks its hash. An existing copy of `adult.zip` in the inputs folder also works.
2. In Colab, use **File → Upload notebook** and select the notebook. Select **Runtime → Change runtime type → GPU**. Run setup and authorize the Drive mount. Setup records the CUDA build, GPU, driver, package versions and input hashes.
3. Run the GPU smoke cell, then the seed 401 cell. Each of the six policies generates 32,561 rows. The benchmark saves each draw's metrics, synchronized sampling time and measured NFE to JSON and CSV in `MyDrive/TabDiff/adult_gpu/runs/adult-epoch8000-full-v1`. After a disconnect, repeat the setup and the run cell with the same campaign ID and matching configuration to resume.
4. Run the aggregate cell to write the quality-versus-NFE plot, runtime plot and paired comparisons to the campaign's `aggregate/` folder. If resources permit, set `RUN_REMAINING_SEEDS = True` and run seeds 502 and 603 before refreshing the aggregate.

The 49, 50, 75 and 99 NFE budgets are per batch. At batch size 2,048 they correspond to 784, 800, 1,200 and 1,584 calls per full table. Runtime includes generation and transfer to CPU. It excludes warm-up, decoding and metric computation. One seed gives no across-seed standard deviation. Interpret quality and runtime within this checkpoint, dataset and GPU setup, using the paired comparisons against both Full Heun 25 and the central window.

## Analyze T-Drive on authorized storage

Use the T-Drive validity and Markov functions from [the audited Abhay commit `956c1ec`](https://github.com/rider9600/Project_tabdiff/tree/956c1ecfcada96d5f080a8efdf7d544d735fdd6a). In a separate checkout with that Git object available, detach at the full SHA and verify the revision before running the analyzer.

```powershell
$tdriveRevision = '956c1ecfcada96d5f080a8efdf7d544d735fdd6a'
$tdriveCheckout = 'path/to/Abhay'
git -C $tdriveCheckout switch --detach $tdriveRevision
if ((git -C $tdriveCheckout rev-parse HEAD) -ne $tdriveRevision) {
    throw 'T-Drive checkout is at the wrong revision.'
}
if (git -C $tdriveCheckout status --porcelain -- src/roadtx) {
    throw 'The pinned T-Drive source has local changes.'
}
python experiments/analyze_tdrive_cardinality.py --roadtx-src "$tdriveCheckout/src" --data-dir path/to/data_clean/tabdiff/tdrive_k300 --samples-dir path/to/out/sample/tdrive_k300/e2000 --output workspace/tdrive_cardinality.json
```

Run this in the authorized T-Drive environment. The reference directory must contain `train.csv`, `test.csv`, `transactions.parquet` and `edges.csv`. The sample directory must contain the `default`, `random0.1` and `graph0.1` tables for epoch 750 and seeds 10–12 as CSV or compressed CSV. The evaluator regenerates the Markov reference with its original seeds 0–2 and writes aggregate metrics. Follow the [T-Drive data restrictions](https://github.com/rider9600/Project_tabdiff/blob/956c1ecfcada96d5f080a8efdf7d544d735fdd6a/DATA.md#L3-L13) when sharing any outputs.

## Training on Colab

The [staged notebooks](experiments/stages) and [auto-resume notebook](experiments/TabDiff_Colab_AutoResume.ipynb) use saved model weights to continue training in stages. Each new session starts with a fresh optimizer. The final notebook cells export the run and let you enable a new sampler comparison when you need one.

## Compile the LaTeX deliverables

From `report/`, run `pdflatex -interaction=nonstopmode -halt-on-error main.tex` twice. From `presentation/`, run the same command with `presentation.tex` twice. The sources reference the committed figure and shared experiment table through relative paths.
