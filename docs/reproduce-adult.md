# Reproduce the Adult experiments

Run commands from the repository root on `main`. The published submission artifacts are in [results/adult](../results/adult). Write reruns and new figures under `workspace/`. The evaluation commands reject output paths inside `results/` and `archive/`.

## Private inputs

Request the original archives through the project handoff. Keep them in the ignored `workspace/artifacts/` folder and verify their hashes before extracting or uploading. The Kaggle bundle contains the benchmark source at commit `d48e2ff`, the regular checkpoint and its configuration, the original public UCI Adult files, and 34 package wheels. The older `tabdiff-adult-kaggle-input.zip` is part of the run history.

| Archive | Use | SHA-256 |
| --- | --- | --- |
| `tabdiff_complete_results.zip` | CPU and Colab checkpoint handoff with archived regular and EMA samples | `a4a1c25abf771b943fe97d715b197bc83ca5a27c40a0ff13ed5251fe3cfad454` |
| `tabdiff-adult-kaggle-offline.zip` | Verified Tesla T4 input bundle | `324ba002684a25a9cb41830cde48153972ad5201686cd0f6934b1b5f53480304` |

The regular checkpoint file `model_8000.pt` has SHA-256 `764926b277852724a47658e2671d0fdf09eeb2c3a14174581846f5168dfe8ccb`. Load `config.pkl` only from the verified project handoff. The tracked folders hold the curated metrics, configuration, and figures. The [supplementary results](../time_constrained_experimetns/results.md) link to the full supplementary output archive.

## Windows CPU setup

On a clean checkout, use **Windows x64 and CPython 3.12.10**. The [CPU lock](../requirements/adult-cpu-win.txt) pins the experiment dependencies and wheel hashes, including PyTorch 2.14.1+cpu and SDMetrics 0.33.0.

```powershell
py -3.12 -m venv .venv
$tabdiffPython = (Resolve-Path .venv/Scripts/python.exe).Path
& $tabdiffPython --version
& $tabdiffPython -m pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements/adult-cpu-win.txt
& $tabdiffPython -m pip check
```

Check that the version is `Python 3.12.10`. With access to the locked offline wheels, replace `--extra-index-url https://download.pytorch.org/whl/cpu` with `--no-index --find-links <wheel-directory>`.

### Restore the checkpoint and prepare UCI Adult

The following restores inputs on a fresh checkout or in a scratch copy. The benchmark reads the installed checkpoint and configuration from `baseline_tabdiff/tabdiff/ckpt/adult/learnable_schedule/`.

```powershell
$tabdiffArchive = 'workspace/artifacts/tabdiff_complete_results.zip'
$tabdiffExpected = 'a4a1c25abf771b943fe97d715b197bc83ca5a27c40a0ff13ed5251fe3cfad454'
if ((Get-FileHash -LiteralPath $tabdiffArchive -Algorithm SHA256).Hash -ne $tabdiffExpected) {
    throw 'Adult archive SHA-256 mismatch.'
}
$tabdiffExtract = 'workspace/adult-archive'
Expand-Archive -LiteralPath $tabdiffArchive -DestinationPath $tabdiffExtract -ErrorAction Stop
Copy-Item -LiteralPath "$tabdiffExtract/ckpt", "$tabdiffExtract/result" -Destination baseline_tabdiff/tabdiff -Recurse -ErrorAction Stop

Push-Location baseline_tabdiff
& $tabdiffPython -c "from download_dataset import download_from_uci; download_from_uci('adult')"
& $tabdiffPython process_dataset.py --dataname adult
Pop-Location
```

For offline preprocessing, extract the [UCI Adult ZIP](https://archive.ics.uci.edu/static/public/2/adult.zip) into `baseline_tabdiff/data/adult/` so `adult.data` and `adult.test` are directly in that folder, then run the preprocessing step. The benchmark reads the prepared training and holdout CSVs under `baseline_tabdiff/synthetic/adult/`. Use the repository source when restoring the checkpoint archive.

### Run the CPU comparison or evaluate archived samples

Run the smoke command first. It should record eight successful rows with matching expected and observed NFE counts. The second command reproduces the 24-draw comparison.

```powershell
$env:TQDM_DISABLE = '1'
& $tabdiffPython experiments/benchmark_correction.py --samples 64 --batch-size 64 --threads 4 --seeds 101 --placement-seed 1701 --device cpu --output workspace/cpu-rerun/adult_smoke.json
& $tabdiffPython experiments/benchmark_correction.py --samples 2048 --batch-size 2048 --threads 4 --seeds 101 202 303 --placement-seed 1701 --device cpu --output workspace/cpu-rerun/adult_full.json
```

The comparison writes JSON and CSV, including failed draws. Use a new output path or explicitly resume a matching scratch run. The separate archived-sample evaluation reads the original regular and EMA samples in `baseline_tabdiff/tabdiff/result/adult/learnable_schedule/8000/`.

```powershell
& $tabdiffPython experiments/eval_adult_full.py --output workspace/adult-reproduction-rerun/metrics.json
```

The archived-sample evaluation uses local DCR and coverage protocols that differ from the paper. For the correction benchmark, Shape and Trend use the real training reference. Default Trend retains 13 column pairs, and the all-pair score uses 105. The XGBoost probe trains on synthetic data and scores the unchanged 16,281-row real holdout. Twenty-three holdout rows have exact matches in the supplied training set. The independent random placement seed controls one mask reused across CPU draws.

## Verified GPU workflow on Kaggle

1. Verify the private offline ZIP. Compare the following result with the SHA-256 above.

   ```powershell
   Get-FileHash -LiteralPath 'workspace/artifacts/tabdiff-adult-kaggle-offline.zip' -Algorithm SHA256
   ```

2. Create a **private Kaggle dataset** from that ZIP. Import the [Kaggle notebook](../experiments/notebooks/Adult_Full_Table_Kaggle_GPU.ipynb) and attach the offline dataset via **Add Input**. Use a Tesla T4 Linux x86-64 runtime with CPython 3.13 and leave Internet off.
3. Select **Save Version → Save & Run All**. The notebook verifies the source, model, data, and package hashes. The six-policy GPU smoke test runs before seeds 401, 502, and 603. Save the `adult-epoch8000-full-v1` output folder after completion.

Each full table has 32,561 rows over 16 batches of at most 2,048. The 49, 50, 75 and 99 NFE budgets therefore correspond to 784, 800, 1,200 and 1,584 calls per table. Timings include generation and transfer to CPU. Decoding and metric computation happen outside the timer. Compare runtime within a campaign using a common device and batch size.

## Colab fallback

The [Colab notebook](../experiments/notebooks/Adult_Full_Table_Colab_GPU.ipynb) uses Google Drive and the same benchmark entry point. On a GPU runtime, put `tabdiff-adult-gpu-source.zip` and the verified `tabdiff_complete_results.zip` into `MyDrive/TabDiff/adult_gpu/inputs`. Use the source ZIP supplied in the handoff, or recreate it from the recorded source commit in a scratch path:

```powershell
New-Item -ItemType Directory -Force workspace/colab | Out-Null
git archive --format=zip --output=workspace/colab/tabdiff-adult-gpu-source.zip d48e2ff154bbf89789c72865dc39f357f40df5bc experiments/benchmark_correction.py experiments/plot_adult_gpu_benchmark.py extensions/fast_sampler.py baseline_tabdiff
```

Run setup and approve the Drive mount. An optional `adult.zip` in `inputs` supplies the UCI input. Run the GPU smoke test, then seed 401. Set `RUN_REMAINING_SEEDS = True` for seeds 502 and 603. The aggregation cell reads completed runs in `MyDrive/TabDiff/adult_gpu/runs/adult-epoch8000-full-v1`.

## Regenerate plots from saved manifests

Use the verified Kaggle environment, or a Python environment with Matplotlib 3.11.1, to regenerate the aggregate JSON and standard comparison plots from the frozen manifests. The Windows CPU benchmark lock covers sampling and evaluation. This plotting step has a separate Matplotlib dependency.

```powershell
python experiments/plot_adult_gpu_benchmark.py --input results/adult/gpu/full_seed_401.json results/adult/gpu/full_seed_502.json results/adult/gpu/full_seed_603.json --output-dir workspace/adult-gpu-replot
```

The [tracked aggregate directory](../results/adult/gpu/aggregate) also preserves the CSV, LaTeX table, and slide-specific Trend plot used for the submission.
