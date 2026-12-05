# TabDiff supplementary sampler results

## Executive summary

The Adult sweep supports **25 angular-ranked Heun corrections on the 50-step grid** as a practical operating point. It used **75 denoiser calls per batch** and took **28.94 seconds** per 32,561-row draw, versus **99 calls and 35.63 seconds** for Full Heun 50. That represents **24.24% fewer calls** and **18.76% less sampling time**. Shape, default Trend, and all-pair Trend errors increased by **0.004**, **0.018**, and **0.014 percentage points**, respectively. Mean AUROC increased by **0.00030**, with mixed differences across seeds.

The angular score tracked observed numerical correction magnitude. Simple central and crossover-proximity policies produced similar final fidelity. At the same 75-call budget, a 38-step nonuniform grid improved Shape and all-pair Trend, while selective correction gave lower default Trend error and preserved all 50 categorical update opportunities.

## Experimental setup

- **Dataset and checkpoint.** Adult with the regular TabDiff epoch-8000 checkpoint. It has six numerical and nine categorical dimensions including the target. The checkpoint SHA-256 is `764926b277852724a47658e2671d0fdf09eeb2c3a14174581846f5168dfe8ccb`. The experiments reused the existing preprocessing and model weights.
- **Full draw.** 32,561 rows in 16 batches, with a batch size of 2,048 and a final batch of 1,841. Sampling seeds were 401, 502, and 603. The fixed random placement mask used a separate seed, 1701.
- **Environment.** Kaggle Tesla T4, PyTorch `2.11.0+cu130`, NumPy `2.5.3`, pandas `2.3.3`, SDMetrics `0.33.0`, scikit-learn `1.9.0`, XGBoost `3.4.1`, and four CPU threads. The stochastic sampler used the checkpoint's learned feature-wise schedules.
- **Timing and counts.** Sampling time includes generation and transfer to CPU. Checkpoint loading, score setup, warm-up, and metric evaluation are outside the per-draw sampling times. Instrumented runs record trace processing separately and are excluded from the policy runtime comparisons. Forward hooks measured denoiser calls, and all full draws had exactly 16 times the per-batch call count.
- **Metrics.** Shape and Trend errors are 100 × (1 − score), reported in percent. Default Trend evaluates SDMetrics' 13 filtered column pairs, and all-pair Trend evaluates 105. AUROC comes from the same fixed XGBoost probe fitted on synthetic rows and evaluated on the original real holdout. Lower error and higher AUROC are preferable.
- **Execution and reuse.** All five experiments and the nine-draw smoke test completed. The master CSV has 75 entries, including 48 new full-size draws and 27 entries drawn from 18 historical baseline runs. Several controls appear under more than one experiment label. Reused controls match the checkpoint, GPU model, package versions, sample counts, batch sizes, and seeds. Small timing differences can reflect GPU-session effects. There were zero failed full-size draws.
- **Runtime totals.** New full-size runs recorded **1,458.06 s** of GPU sampling. Their runner wall time was **1,718.89 s**. Notebook wall time after setup was **1,810.50 s**, excluding final ZIP packaging.

## 1. Angular score and observed Heun correction

The score estimates how quickly the signal–noise balance changes. For each numerical column, the angle is φ = arctan(σ/σd), where σd = 1 for this checkpoint. For u = log(σ/σd), the angular sensitivity is 1/(2 cosh u). The score takes the root mean square across numerical columns of Δu multiplied by sech at the midpoint in log noise. This approximates twice the RMS angular change.

The instrumented sampler ran Full Heun 50. At each of its 49 eligible intervals we compared the Euler prediction with the Heun result from the same starting sample, stochastic perturbation, and categorical context. We summed the squared numerical differences across rows and batches before taking the root mean square. This is an observed displacement along the Full Heun trajectory. The true integration error remains unknown.

| Seed | Pearson | Spearman | Kendall τ |
|---:|---:|---:|---:|
| 401 | 0.5499 | 0.7742 | 0.6224 |
| 502 | 0.5486 | 0.7722 | 0.6207 |
| 603 | 0.5490 | 0.7703 | 0.6190 |
| **Mean** | **0.5492** | **0.7722** | **0.6207** |

| Placement | Overlap with largest 25 on each seed | Mean share of squared displacement |
|---|---:|---:|
| Angular | 20 / 25 | 90.64% |
| Central | 22 / 25 | 96.11% |
| Uniform | 12 / 25 | 49.82% |
| Random | 13 / 25 | 65.05% |

Angular ranking tracks correction magnitude, but central placement captured more squared displacement on every seed. As Experiment 3 shows, capturing more displacement did not translate to better final Shape and all-pair Trend on these draws.

## 2. Correction budget on the 50-step grid

Each policy corrects the intervals with the highest angular scores. All budgets retain 50 categorical update opportunities. Full Heun uses 49 corrections because the final step has no corrector.

Values are mean ± sample SD across three seeds.

| Method or budget | Steps | Corrections | Calls per batch | Sampling (s) | Shape error (%) | Default Trend error (%) | All-pair Trend error (%) | AUROC |
|---|---|---|---|---|---|---|---|---|
| 0 | 50 | 0 | 50 | 22.56 ± 0.04 | 1.3333 ± 0.0529 | 1.9068 ± 0.0137 | 2.2499 ± 0.1140 | 0.91288 ± 0.00030 |
| 10 | 50 | 10 | 60 | 25.87 ± 0.12 | 1.0645 ± 0.0473 | 1.6941 ± 0.0044 | 1.8520 ± 0.0410 | 0.91330 ± 0.00111 |
| 15 | 50 | 15 | 65 | 27.45 ± 0.06 | 1.0073 ± 0.0364 | 1.6353 ± 0.0187 | 1.7588 ± 0.0356 | 0.91345 ± 0.00046 |
| 20 | 50 | 20 | 70 | 29.00 ± 0.07 | 0.9638 ± 0.0248 | 1.5595 ± 0.0286 | 1.6806 ± 0.0325 | 0.91288 ± 0.00002 |
| 25 | 50 | 25 | 75 | 28.94 ± 0.53 | 0.9499 ± 0.0211 | 1.5114 ± 0.0384 | 1.6421 ± 0.0343 | 0.91351 ± 0.00057 |
| 30 | 50 | 30 | 80 | 32.11 ± 0.05 | 0.9472 ± 0.0198 | 1.4988 ± 0.0444 | 1.6347 ± 0.0340 | 0.91342 ± 0.00083 |
| 40 | 50 | 40 | 90 | 35.25 ± 0.48 | 0.9465 ± 0.0197 | 1.4927 ± 0.0447 | 1.6282 ± 0.0341 | 0.91343 ± 0.00059 |
| 49 | 50 | 49 | 99 | 35.63 ± 0.11 | 0.9460 ± 0.0202 | 1.4931 ± 0.0427 | 1.6283 ± 0.0339 | 0.91322 ± 0.00085 |

At 20 corrections, all three seeds had worse default and all-pair Trend than at 25, while the mean sampling times were nearly identical. Increasing the budget from 25 to 30 cost **3.17 s** on average for a **0.0126-point** improvement in default Trend. At 40 corrections the runtime approached Full Heun 50. Budgets 10 and 15 gave lower latency with higher fidelity errors. The project chose the 25-correction budget before the sweep, and the sweep now provides an empirical basis for retaining it on this checkpoint.

## 3. Placement at 75 calls per batch

All policies in this comparison use 50 steps and 25 corrections. Schedule indices ascend from low to high noise. The reverse sampler visits higher indices first.

Values are mean ± sample SD across three seeds.

| Method or budget | Steps | Corrections | Calls per batch | Sampling (s) | Shape error (%) | Default Trend error (%) | All-pair Trend error (%) | AUROC |
|---|---|---|---|---|---|---|---|---|
| Angular | 50 | 25 | 75 | 28.94 ± 0.53 | 0.9499 ± 0.0211 | 1.5114 ± 0.0384 | 1.6421 ± 0.0343 | 0.91351 ± 0.00057 |
| Central | 50 | 25 | 75 | 29.31 ± 0.11 | 0.9577 ± 0.0211 | 1.5254 ± 0.0489 | 1.6563 ± 0.0376 | 0.91312 ± 0.00069 |
| Crossover proximity | 50 | 25 | 75 | 30.75 ± 0.26 | 0.9540 ± 0.0211 | 1.5145 ± 0.0481 | 1.6480 ± 0.0372 | 0.91317 ± 0.00074 |
| Log-noise change | 50 | 25 | 75 | 30.77 ± 0.07 | 1.1096 ± 0.0525 | 1.6790 ± 0.0127 | 1.8407 ± 0.0528 | 0.91265 ± 0.00054 |
| Uniform | 50 | 25 | 75 | 31.04 ± 0.34 | 1.1002 ± 0.0497 | 1.6823 ± 0.0253 | 1.8750 ± 0.0648 | 0.91308 ± 0.00036 |
| Random | 50 | 25 | 75 | 30.54 ± 0.13 | 1.1037 ± 0.0429 | 1.6580 ± 0.0181 | 1.8816 ± 0.0660 | 0.91325 ± 0.00041 |
| First 25 in reverse order | 50 | 25 | 75 | 30.67 ± 0.19 | 1.1094 ± 0.0426 | 1.6769 ± 0.0473 | 1.8996 ± 0.0616 | 0.91259 ± 0.00058 |
| Last 25 in reverse order | 50 | 25 | 75 | 30.62 ± 0.12 | 1.1096 ± 0.0525 | 1.6790 ± 0.0127 | 1.8407 ± 0.0528 | 0.91265 ± 0.00054 |

### Selected correction intervals

| Policy | Selected intervals, ascending indices | Overlap with angular |
|---|---|---|
| angular | 11–35 | 25 |
| exact | 11–35 | 25 |
| log_change | 1–25 | 15 |
| proximity | 12–36 | 24 |
| central | 13–37 | 23 |
| uniform | 1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25, 27, 29, 31, 33, 35, 37, 39, 41, 43, 45, 47, 49 | 13 |
| random | 4, 6–7, 11–12, 14, 16, 18–21, 25, 28, 30–33, 36, 38, 41–45, 48 | 14 |
| first_reverse | 25–49 | 11 |
| last_reverse | 1–25 | 15 |

Angular placement lowered mean Shape and all-pair Trend errors versus central by **0.0078** and **0.0142 percentage points**, respectively, with improvements on all three seeds. Default Trend favored angular on two seeds and AUROC was mixed. Central shares 23 of the 25 choices. Crossover proximity alone shares 24 and produced similar fidelity. Log-noise change alone chose the same mask as the last 25 eligible intervals in reverse sampling order, so their fidelity values coincide. Its poorer Trend results support using crossover information on Adult. The random comparison covers one fixed mask.

## 4. EDM-inspired inference grids

The 38-step variants evaluate the checkpoint's numerical and categorical schedules at shared time points given by tᵢ = (1 − i/(N − 1))ᑫ in reverse sampling order. A run with q = 1 uses a uniform time grid. Each 38-step policy uses 37 corrections and has 38 categorical update opportunities. The 50-step selective policy has the same 75-call budget and 50 categorical update opportunities. The runner checked its uniform-grid adapter against the released sampler before sampling.

Values are mean ± sample SD across three seeds.

| Method or budget | Steps | Corrections | Calls per batch | Sampling (s) | Shape error (%) | Default Trend error (%) | All-pair Trend error (%) | AUROC |
|---|---|---|---|---|---|---|---|---|
| Full Heun 50 | 50 | 49 | 99 | 35.63 ± 0.11 | 0.9460 ± 0.0202 | 1.4931 ± 0.0427 | 1.6283 ± 0.0339 | 0.91322 ± 0.00085 |
| Selective 50 | 50 | 25 | 75 | 28.94 ± 0.53 | 0.9499 ± 0.0211 | 1.5114 ± 0.0384 | 1.6421 ± 0.0343 | 0.91351 ± 0.00057 |
| Full Heun 38, q = 0.5 | 38 | 37 | 75 | 28.42 ± 0.22 | 0.8395 ± 0.0264 | 1.5880 ± 0.0696 | 1.5482 ± 0.0950 | 0.91404 ± 0.00032 |
| Full Heun 38, q = 0.75 | 38 | 37 | 75 | 28.66 ± 0.25 | 0.9063 ± 0.0728 | 1.6248 ± 0.1337 | 1.5733 ± 0.0701 | 0.91427 ± 0.00048 |
| Full Heun 38, q = 1 | 38 | 37 | 75 | 26.96 ± 0.25 | 0.9183 ± 0.0739 | 1.5863 ± 0.1024 | 1.5887 ± 0.1233 | 0.91409 ± 0.00047 |
| Full Heun 38, q = 1.5 | 38 | 37 | 75 | 29.04 ± 0.35 | 0.9185 ± 0.0185 | 1.6554 ± 0.0444 | 1.6233 ± 0.0192 | 0.91402 ± 0.00068 |
| Full Heun 38, q = 2 | 38 | 37 | 75 | 28.90 ± 0.16 | 0.9493 ± 0.0431 | 1.7723 ± 0.1206 | 1.6793 ± 0.0508 | 0.91431 ± 0.00057 |

- **Uniform Full Heun 38** was fastest among the 75-call grid methods at **26.96 s**, versus **28.94 s** for selective correction.
- **Full Heun 38, q = 0.5** improved Shape by **0.1105 points** and all-pair Trend by **0.0939 points** on average versus selective correction. It also had higher AUROC and slightly lower measured runtime on all three seeds. Its default Trend error was **0.0766 points higher**, and it had 12 fewer categorical update opportunities.
- **Selective 50** had the lowest mean default Trend error among the 75-call grid methods. Full Heun 50 recorded a lower default Trend error at 99 calls.
- Among the five 38-step grids, **q = 0.5** had the best mean Shape and all-pair Trend. **q = 2** had the highest mean AUROC, narrowly ahead of q = 0.75.

## 5. Exact versus midpoint angular score

The exact score is twice the RMS difference of the endpoint angles. On the saved numerical schedules, the exact and midpoint scores produced **the same ranking across all 49 eligible intervals** and selected **indices 11–35**. The maximum absolute difference was **0.0003293**, and the maximum relative difference was **1.29%**. The largest theoretical absolute bound on the score scale was **0.0052244**. The interval-specific bounds held in the float64 check.

The CPU microbenchmark measured about **15.8 μs** for the midpoint formula and **64.2 μs** for the float64 exact formula after common setup. The timing includes a precision difference. Both costs are small relative to a roughly 29-second draw. Since the two methods chose the same mask, the experiment finished with the schedule-only check.

## Presentation conclusions and limitations

- **Recommended operating point.** Use 25 angular-ranked corrections for this Adult checkpoint when retaining the 50-step categorical grid matters. At the same call budget, q = 0.5 is an alternative when Shape and all-pair Trend matter more, and uniform Full Heun 38 gives the lowest observed time.
- **What to say.** “We use the learned per-column schedules to decide where to spend extra numerical Heun calls. On Adult, 25 corrections kept the 50-step categorical grid, reduced sampling time by 18.8%, and increased default Trend error by 0.018 percentage points versus Full Heun 50. At matched calls, grid redistribution offered a different fidelity trade-off.”
- **Scope.** The campaign covers one dataset, one trained checkpoint, and three sampling seeds on a Tesla T4. The measured time reduction is for inference. The sweep tests eight discrete budgets, and the correction-magnitude analysis is conditional on the Full Heun trajectory. Cross-checkpoint gains, optimal correction placement, and statistical equivalence remain open. Preserving categorical update opportunities still permits different categorical draws.

## Reproduction and evidence

Import [the supplementary Kaggle notebook](TabDiff_Supplementary_Kaggle_GPU.ipynb), attach the existing private Adult offline dataset, select Tesla T4 with Internet off, and run all cells. Download the [full experiment archive](https://github.com/rider9600/Project_tabdiff/releases/download/course-submission/tabdiff-supplementary-outputs.zip) (427 MB), including per-run records and numerical sampler traces. The [aggregate tables](published/results/aggregate/), [per-seed master comparison](published/results/aggregate/master_comparison.csv), and [plots](published/plots/) are available in this repository.

| Path inside the ZIP | Contents |
|---|---|
| `logs/notebook-status.json`, `logs/kaggle-environment.json` | Phase status, timing, and environment |
| `logs/gpu_full-*.json` | Full-run timing and configuration |
| `results/aggregate/master_comparison.csv` | All comparison entries at full recorded precision |
| `results/aggregate/correction_magnitude_*.csv` | Per-interval and per-seed diagnostics |
| `results/aggregate/budget_*`, `placement_*`, `grid_*` | Summaries, paired differences, and mask overlap |
| `results/aggregate/exact_vs_approximate_summary.csv`, `schedule.json` | Scores, error bounds, timings, and learned schedules |
| `results/raw/gpu_full/` | Per-run JSON and per-batch NumPy traces |
| `plots/` | Eight figures each in PNG and PDF |
| `EXPERIMENT_REPORT.md` | Notebook-generated report |

## Appendix. Individual seed results

Times and scores are rounded here. Consult the master CSV for full precision. The traces used 99 calls per batch and 1,584 per draw and are covered separately in Experiment 1. Frozen draws can appear in several experiment tables where they serve as controls.

### Budget sweep and 25-step Full Heun reference

| Method or budget | Seed | Calls per batch | Calls per draw | Sampling (s) | Shape error (%) | Default Trend error (%) | All-pair Trend error (%) | AUROC | Source |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 401 | 50 | 800 | 22.61 | 1.3777 | 1.8956 | 2.1313 | 0.91274 | Frozen |
| 0 | 502 | 50 | 800 | 22.54 | 1.3474 | 1.9221 | 2.2599 | 0.91322 | Frozen |
| 0 | 603 | 50 | 800 | 22.53 | 1.2747 | 1.9027 | 2.3586 | 0.91268 | Frozen |
| 10 | 401 | 60 | 960 | 25.74 | 1.1097 | 1.6891 | 1.8060 | 0.91296 | New |
| 10 | 502 | 60 | 960 | 25.97 | 1.0686 | 1.6976 | 1.8848 | 0.91455 | New |
| 10 | 603 | 60 | 960 | 25.90 | 1.0153 | 1.6955 | 1.8653 | 0.91240 | New |
| 15 | 401 | 65 | 1040 | 27.39 | 1.0462 | 1.6339 | 1.7176 | 0.91303 | New |
| 15 | 502 | 65 | 1040 | 27.47 | 1.0016 | 1.6173 | 1.7785 | 0.91395 | New |
| 15 | 603 | 65 | 1040 | 27.49 | 0.9742 | 1.6546 | 1.7801 | 0.91338 | New |
| 20 | 401 | 70 | 1120 | 29.02 | 0.9924 | 1.5597 | 1.6511 | 0.91287 | New |
| 20 | 502 | 70 | 1120 | 29.06 | 0.9514 | 1.5309 | 1.6752 | 0.91286 | New |
| 20 | 603 | 70 | 1120 | 28.92 | 0.9476 | 1.5880 | 1.7154 | 0.91290 | New |
| 25 | 401 | 75 | 1200 | 28.33 | 0.9738 | 1.5084 | 1.6142 | 0.91304 | Frozen |
| 25 | 502 | 75 | 1200 | 29.22 | 0.9334 | 1.4746 | 1.6317 | 0.91414 | Frozen |
| 25 | 603 | 75 | 1200 | 29.28 | 0.9426 | 1.5512 | 1.6804 | 0.91335 | Frozen |
| 30 | 401 | 80 | 1280 | 32.18 | 0.9695 | 1.5068 | 1.6062 | 0.91285 | New |
| 30 | 502 | 80 | 1280 | 32.08 | 0.9316 | 1.4510 | 1.6255 | 0.91303 | New |
| 30 | 603 | 80 | 1280 | 32.08 | 0.9406 | 1.5387 | 1.6724 | 0.91438 | New |
| 40 | 401 | 90 | 1440 | 35.80 | 0.9682 | 1.5049 | 1.6003 | 0.91284 | New |
| 40 | 502 | 90 | 1440 | 34.88 | 0.9297 | 1.4432 | 1.6180 | 0.91341 | New |
| 40 | 603 | 90 | 1440 | 35.08 | 0.9414 | 1.5301 | 1.6662 | 0.91403 | New |
| 49 | 401 | 99 | 1584 | 35.64 | 0.9684 | 1.5060 | 1.6007 | 0.91268 | Frozen |
| 49 | 502 | 99 | 1584 | 35.51 | 0.9293 | 1.4453 | 1.6181 | 0.91277 | Frozen |
| 49 | 603 | 99 | 1584 | 35.73 | 0.9402 | 1.5278 | 1.6662 | 0.91420 | Frozen |
| 25-step Full Heun reference | 401 | 49 | 784 | 17.65 | 0.9580 | 1.8647 | 1.7162 | 0.91248 | Frozen |
| 25-step Full Heun reference | 502 | 49 | 784 | 17.59 | 0.8992 | 1.7380 | 1.6607 | 0.91382 | Frozen |
| 25-step Full Heun reference | 603 | 49 | 784 | 17.72 | 0.8853 | 1.5866 | 1.5946 | 0.91400 | Frozen |

### Placement

| Method or budget | Seed | Calls per batch | Calls per draw | Sampling (s) | Shape error (%) | Default Trend error (%) | All-pair Trend error (%) | AUROC | Source |
|---|---|---|---|---|---|---|---|---|---|
| Angular | 401 | 75 | 1200 | 28.33 | 0.9738 | 1.5084 | 1.6142 | 0.91304 | Frozen |
| Angular | 502 | 75 | 1200 | 29.22 | 0.9334 | 1.4746 | 1.6317 | 0.91414 | Frozen |
| Angular | 603 | 75 | 1200 | 29.28 | 0.9426 | 1.5512 | 1.6804 | 0.91335 | Frozen |
| Central | 401 | 75 | 1200 | 29.31 | 0.9801 | 1.5323 | 1.6270 | 0.91247 | Frozen |
| Central | 502 | 75 | 1200 | 29.42 | 0.9381 | 1.4734 | 1.6432 | 0.91304 | Frozen |
| Central | 603 | 75 | 1200 | 29.20 | 0.9549 | 1.5705 | 1.6987 | 0.91384 | Frozen |
| Crossover proximity | 401 | 75 | 1200 | 31.04 | 0.9768 | 1.5169 | 1.6188 | 0.91236 | New |
| Crossover proximity | 502 | 75 | 1200 | 30.65 | 0.9353 | 1.4652 | 1.6354 | 0.91381 | New |
| Crossover proximity | 603 | 75 | 1200 | 30.56 | 0.9498 | 1.5613 | 1.6898 | 0.91334 | New |
| Log-noise change | 401 | 75 | 1200 | 30.84 | 1.1560 | 1.6648 | 1.7852 | 0.91254 | New |
| Log-noise change | 502 | 75 | 1200 | 30.73 | 1.1204 | 1.6830 | 1.8468 | 0.91323 | New |
| Log-noise change | 603 | 75 | 1200 | 30.72 | 1.0526 | 1.6891 | 1.8901 | 0.91218 | New |
| Uniform | 401 | 75 | 1200 | 30.75 | 1.1517 | 1.6589 | 1.8121 | 0.91268 | New |
| Uniform | 502 | 75 | 1200 | 31.41 | 1.0962 | 1.6787 | 1.8714 | 0.91340 | New |
| Uniform | 603 | 75 | 1200 | 30.95 | 1.0526 | 1.7092 | 1.9416 | 0.91315 | New |
| Random | 401 | 75 | 1200 | 30.45 | 1.1492 | 1.6443 | 1.8217 | 0.91279 | New |
| Random | 502 | 75 | 1200 | 30.48 | 1.0978 | 1.6513 | 1.8708 | 0.91359 | New |
| Random | 603 | 75 | 1200 | 30.69 | 1.0641 | 1.6785 | 1.9523 | 0.91336 | New |
| First 25 in reverse order | 401 | 75 | 1200 | 30.88 | 1.1568 | 1.6948 | 1.8434 | 0.91195 | New |
| First 25 in reverse order | 502 | 75 | 1200 | 30.62 | 1.0968 | 1.6232 | 1.8899 | 0.91306 | New |
| First 25 in reverse order | 603 | 75 | 1200 | 30.51 | 1.0745 | 1.7125 | 1.9654 | 0.91278 | New |
| Last 25 in reverse order | 401 | 75 | 1200 | 30.74 | 1.1560 | 1.6648 | 1.7852 | 0.91254 | New |
| Last 25 in reverse order | 502 | 75 | 1200 | 30.61 | 1.1204 | 1.6830 | 1.8468 | 0.91323 | New |
| Last 25 in reverse order | 603 | 75 | 1200 | 30.51 | 1.0526 | 1.6891 | 1.8901 | 0.91218 | New |

### Grid

| Method or budget | Seed | Calls per batch | Calls per draw | Sampling (s) | Shape error (%) | Default Trend error (%) | All-pair Trend error (%) | AUROC | Source |
|---|---|---|---|---|---|---|---|---|---|
| Full Heun 50 | 401 | 99 | 1584 | 35.64 | 0.9684 | 1.5060 | 1.6007 | 0.91268 | Frozen |
| Full Heun 50 | 502 | 99 | 1584 | 35.51 | 0.9293 | 1.4453 | 1.6181 | 0.91277 | Frozen |
| Full Heun 50 | 603 | 99 | 1584 | 35.73 | 0.9402 | 1.5278 | 1.6662 | 0.91420 | Frozen |
| Selective 50 | 401 | 75 | 1200 | 28.33 | 0.9738 | 1.5084 | 1.6142 | 0.91304 | Frozen |
| Selective 50 | 502 | 75 | 1200 | 29.22 | 0.9334 | 1.4746 | 1.6317 | 0.91414 | Frozen |
| Selective 50 | 603 | 75 | 1200 | 29.28 | 0.9426 | 1.5512 | 1.6804 | 0.91335 | Frozen |
| Full Heun 38, q = 0.5 | 401 | 75 | 1200 | 28.30 | 0.8288 | 1.6218 | 1.5026 | 0.91409 | New |
| Full Heun 38, q = 0.5 | 502 | 75 | 1200 | 28.28 | 0.8200 | 1.5079 | 1.4847 | 0.91433 | New |
| Full Heun 38, q = 0.5 | 603 | 75 | 1200 | 28.67 | 0.8695 | 1.6343 | 1.6575 | 0.91369 | New |
| Full Heun 38, q = 0.75 | 401 | 75 | 1200 | 28.85 | 0.9203 | 1.6896 | 1.5770 | 0.91408 | New |
| Full Heun 38, q = 0.75 | 502 | 75 | 1200 | 28.37 | 0.8276 | 1.4711 | 1.5015 | 0.91482 | New |
| Full Heun 38, q = 0.75 | 603 | 75 | 1200 | 28.75 | 0.9711 | 1.7137 | 1.6415 | 0.91392 | New |
| Full Heun 38, q = 1 | 401 | 75 | 1200 | 26.67 | 0.9576 | 1.6447 | 1.6485 | 0.91358 | Frozen |
| Full Heun 38, q = 1 | 502 | 75 | 1200 | 27.13 | 0.8331 | 1.4680 | 1.4468 | 0.91451 | Frozen |
| Full Heun 38, q = 1 | 603 | 75 | 1200 | 27.07 | 0.9643 | 1.6461 | 1.6707 | 0.91417 | Frozen |
| Full Heun 38, q = 1.5 | 401 | 75 | 1200 | 29.21 | 0.9398 | 1.6081 | 1.6351 | 0.91437 | New |
| Full Heun 38, q = 1.5 | 502 | 75 | 1200 | 29.26 | 0.9101 | 1.6620 | 1.6011 | 0.91323 | New |
| Full Heun 38, q = 1.5 | 603 | 75 | 1200 | 28.63 | 0.9058 | 1.6962 | 1.6337 | 0.91445 | New |
| Full Heun 38, q = 2 | 401 | 75 | 1200 | 29.05 | 0.9926 | 1.8373 | 1.6942 | 0.91368 | New |
| Full Heun 38, q = 2 | 502 | 75 | 1200 | 28.93 | 0.9064 | 1.6331 | 1.6227 | 0.91480 | New |
| Full Heun 38, q = 2 | 603 | 75 | 1200 | 28.73 | 0.9488 | 1.8465 | 1.7210 | 0.91445 | New |
