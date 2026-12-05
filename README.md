# TabDiff course project

TabDiff generates tables with both numerical and categorical columns. We reproduced Adult income synthesis to study the quality and computation trade-off in mixed diffusion. We also studied whether a road graph can improve the validity of generated T-Drive road-segment sets. [Original TabDiff paper, ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/file/5c882988ce5fac487974ee4f415b96a9-Paper-Conference.pdf)

## Where the work is

| Workstream | Report, slides, and evidence |
| --- | --- |
| Course project | [Final report](report/main.pdf), [combined presentation](combined_presenta.pdf), and [presentation source](combined_presenta.tex) |
| Adult reproduction and selective Heun correction | [Adult slides](final.pdf), [reproduction results](results/adult/reproduction/), [CPU and GPU benchmarks](results/adult/), [supplementary experiments](time_constrained_experimetns/results.md), [sampler implementation](extensions/fast_sampler.py), and [reproduction guide](docs/reproduce-adult.md) |
| T-Drive road transactions and graph-aware sampling | [Abhay's slides](abhay_presentation.pdf), [T-Drive report](docs/report/main.tex), [PowerPoint slides](docs/presentations/Final_Presentation.pptx), [road transaction code](src/roadtx/), and [evaluation](docs/results_tdrive.md) |

The supplementary Adult experiments include [aggregate tables](time_constrained_experimetns/published/results/aggregate/) and [plots](time_constrained_experimetns/published/plots/). The [full supplementary ZIP](https://github.com/rider9600/Project_tabdiff/releases/download/course-submission/tabdiff-supplementary-outputs.zip) contains the per-run records and numerical sampler traces (427 MB).

## Research contributions

1. **Selective numerical correction.** Our policy ranks intervals by the angular change implied by the learned noise schedules. It retains 50 categorical update opportunities and applies the numerical Heun corrector on 25 steps. The report derives the approximation bound and discusses its scope. [Implementation](extensions/fast_sampler.py)
2. **Graph-aware remasking.** The T-Drive workstream uses road topology to decide which generated segment indicators the categorical model should revisit. [Published T-Drive aggregates](results/tdrive_k300/published_aggregates.json)

## Final evidence

| Experiment | Findings |
| --- | --- |
| [Adult reproduction](results/adult/reproduction/all_results.json) | The regular epoch-8000 checkpoint achieved **0.76% Shape error**, **1.46% Trend error**, and **0.9135 AUROC**. |
| [Adult CPU benchmark](results/adult/cpu/runs.json) | **24 draws**, 2,048 rows per draw. Schedule 50 had lower mean Shape and both Trend errors than uniform and random placement. [Summary CSV](results/adult/cpu/summary.csv) |
| [Adult GPU benchmark](results/adult/gpu/aggregate/summary.json) | **18 Tesla T4 draws**, 32,561 rows per draw. Schedule 50 used **24.24% fewer denoiser calls** and **18.8% less mean sampling time** than Full Heun 50 (28.94 vs. 35.63 s). Both mean Trend errors rose by less than 0.02 percentage points. [Quality](results/adult/gpu/aggregate/quality_vs_nfe.png) and [runtime](results/adult/gpu/aggregate/sampling_runtime.png) plots |
| [T-Drive](results/tdrive_k300/published_aggregates.json) | Raw validity rose from **61.03% to 87.00%** while mean segments per row fell from **3.858 to 2.566**. The published aggregates leave validity at equal cardinality unresolved. |

Full Heun 25 was faster than Schedule 50 and had higher GPU default Trend error on all three seeds. At 75 NFE, Full Heun 38 was faster and had higher mean AUROC, while Schedule 50 and Central 50 had close quality results. The Adult comparisons use one checkpoint and three sampling seeds per campaign. The paper and the local reproduction use different DCR and coverage protocols.

## Repository map

| Location | Purpose |
| --- | --- |
| [baseline_tabdiff/](baseline_tabdiff) | Vendored upstream source, including the documented local integration patches. See the [upstream README](baseline_tabdiff/README_ORIGINAL.md). |
| [extensions/](extensions) | Project correction policy. |
| [experiments/](experiments) | Benchmark, evaluation and plotting entry points, with cloud notebooks and training provenance in subfolders. |
| [requirements/](requirements) | Hash-pinned Windows CPU environment. |
| [results/](results) | Frozen Adult reproduction, CPU and GPU evidence, plus published T-Drive aggregates. |
| [report/](report) and [presentation/](presentation) | Final LaTeX sources and compiled PDFs. |
| [docs/](docs) and [archive/](archive) | Setup instructions, study material, and historical work. |

Local private archives and build outputs live under `workspace/`, which is Git-ignored.

## Quick start

1. **Read the submission.** Open the [report](report/main.pdf) and [combined presentation](combined_presenta.pdf). The [earlier Beamer deck](presentation/presentation.pdf), [speaker notes](presentation/speaker-notes.md), and [viva guide](docs/study-guide.md) provide additional context.
2. **Reproduce Adult.** Follow the [checkpoint, data and environment setup](docs/reproduce-adult.md). The [Kaggle notebook](experiments/notebooks/Adult_Full_Table_Kaggle_GPU.ipynb) is the verified GPU workflow. It uses the private offline bundle and runs the GPU smoke test, then seeds 401, 502, and 603. The Windows instructions cover the CPU comparison.
3. **Inspect or build.** Read the raw manifests in [results/](results) or follow the [LaTeX build instructions](docs/build.md). The [T-Drive data and provenance notes](docs/tdrive.md) document the separate authorized workflow.

## Team contributions

The Adult workstream reproduced the trained run, developed schedule-based correction, and verified the CPU and GPU comparisons. Abhay's workstream developed the T-Drive transaction representation, graph-aware categorical remasking, and the published evaluation. The [training record](docs/training-provenance.md) documents how the Adult checkpoint was produced.
