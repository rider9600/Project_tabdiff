# TabDiff: tabular synthesis and two sampler extensions

**DFMGAI course project · Naveen Kumar and Abhay Sharma**

TabDiff uses one denoiser for numerical and categorical columns, with a learned noise schedule for each feature. We reproduced its Adult income experiment, then studied two inference changes. Selective Heun correction reduces the number of numerical denoiser calls on Adult. Graph-aware remasking uses road connectivity to revise generated segment sets on T-Drive. Both extensions reuse trained checkpoints. [Original TabDiff paper](docs/paper/TabDiff_ICLR2025.pdf)

**Submission** [Combined report](report/main.pdf) · [Combined slides](combined_presenta.pdf) · [Repository guide](docs/README.md) · [Build instructions](docs/build.md)

## Results at a glance

| Experiment | Main result | Scope or trade-off |
| --- | --- | --- |
| Adult reproduction | The regular epoch-8,000 run achieved **0.76% Shape error**, **1.46% Trend error**, and **0.9135 downstream AUROC**. | The reproduction has its own evaluation table. Local DCR and coverage protocols differ from the paper's. |
| Adult selective Heun | **99 to 75** denoiser calls per batch and **35.63 to 28.94 s** per 32,561-row draw on a Tesla T4 (**18.8% less sampling time**). | All 50 categorical update opportunities were retained. Default Trend error rose by **0.018 percentage points**. |
| T-Drive graph-aware remasking | Raw drivable-set validity increased from **61.03% to 87.00%**. | Mean segments per row fell from **3.858 to 2.566** and busy-road Spearman correlation fell from **0.814 to 0.519**. |

## Adult reproduction and selective Heun correction

### What we reproduced

Adult combines numerical fields, categorical attributes, and an income label. We used the UCI split of 32,561 training and 16,281 test rows. Training ran for 8,000 epochs in staged Google Colab sessions. We evaluated archived samples from the regular and EMA checkpoints and used the regular checkpoint for the sampler experiments. [Reproduction metrics](results/adult/reproduction/all_results.json) · [Training notebook and checkpoint provenance](docs/training-provenance.md)

### Extension 1: Where to spend the Heun corrections

Full Heun on a 50-step grid calls the joint denoiser once per step and once more at each of the 49 nonterminal steps. The second call refines the numerical update. We rank intervals by how much the learned schedules change the balance between signal and noise, then apply the second call at the top 25 intervals. The other intervals use the Euler predictor. The categorical transition still runs at every step, and later draws can change when numerical states change. [Ranking policy](extensions/sampling_time/fast_sampler.py) · [Sampler integration](baseline_tabdiff/tabdiff/models/unified_ctime_diffusion.py)

### How we ran it

| Campaign | Setup | Evidence |
| --- | --- | --- |
| CPU benchmark | Eight policies, three seeds (101, 202, 303), and 2,048 generated rows per draw. | [Benchmark script](experiments/benchmark_correction.py) · [24 run records](results/adult/cpu/runs.json) |
| Base GPU benchmark | Six policies on a Kaggle Tesla T4, three seeds (401, 502, 603), and 32,561 generated rows per draw in 16 batches. | [Kaggle notebook](experiments/notebooks/Adult_Full_Table_Kaggle_GPU.ipynb) · [18 runs and summaries](results/adult/gpu/) |
| Supplementary GPU campaign | Same checkpoint, T4, draw size, and seeds. Added 48 full-size draws and reused matching controls from the base benchmark. | [Kaggle notebook](time_constrained_experimetns/TabDiff_Supplementary_Kaggle_GPU.ipynb) · [Results and protocol](time_constrained_experimetns/results.md) |

The five supplementary experiments checked whether the ranking tracks the size of the Euler-to-Heun update, how many corrections to allocate, where to place them, how shorter time grids compare at equal cost, and whether exact angular scoring changes the ranking. At 75 calls per batch, uniform Full Heun 38 was fastest at 26.96 s. The nonuniform 38-step grid with q = 0.5 had better Shape and all-pair Trend than Selective 50. Selective 50 had better default Trend than both shorter grids. The exact and midpoint scores selected the same intervals on this checkpoint. [Aggregate tables](time_constrained_experimetns/published/results/aggregate/) · [Plots](time_constrained_experimetns/published/plots/) · [Full output archive (427 MB)](https://github.com/rider9600/Project_tabdiff/releases/download/course-submission/tabdiff-supplementary-outputs.zip)

Shape measures column distributions. Trend measures relationships between columns, using 13 filtered pairs by default or all 105 pairs in the all-pair variant. For downstream utility, XGBoost trains on each synthetic draw and is scored on the real holdout. The GPU timer includes generation and transfer to CPU. Decoding and metric calculation run outside the timer. The three sampling seeds measure variation for a single trained checkpoint. [Detailed reproduction instructions](docs/reproduce-adult.md)

## T-Drive and graph-aware remasking

### What we modeled

We map-matched Beijing taxi GPS points to a directed road graph, then encoded each trip as a binary set of 300 frequently used directed segments in a 4 km window. The 42,705 transactions were split by taxi into 29,378 training, 4,566 validation, and 8,761 test rows. In the validity check, a drivable set is a nonempty simple directed path. [Data card and access rules](DATA.md) · [Transaction code](src/roadtx/transactions.py)

### Extension 2: Let the road graph guide remasking

The sampler flags decided segment indicators at branches, disconnected endpoints, or possible gaps. It returns flagged indicators to the mask state with a configurable probability so that the categorical denoiser can revisit them. We compared this rule with default sampling and random remasking at the same reported strength. The measured remasking rates differed, and the graph-aware sampler generated shorter sets. Raw validity at the observed lengths is the measured gain. Validity at equal segment counts remains open. [Graph sampler](extensions/tdrive/graph_sampler.py) · [T-Drive report source](docs/report/main.tex)

### How we ran it

1. Prepared the OpenStreetMap graph, cleaned the taxi traces, map-matched the points, and built road transactions. [Data preparation scripts](scripts/) · [Processing record](DATA.md#cleaning)
2. Trained TabDiff for 2,000 epochs on Ada with an RTX 2080 Ti. Used validation results to select epoch 750 and graph-remask strength 0.1. [Ada job scripts](ada/) · [Validation results](docs/results_tdrive.md#choosing-the-checkpoint-and-the-sampler-validation)
3. Generated 8,761 rows per test draw with seeds 10–12. Compared validity, segment counts, road-use rank agreement, frequent itemsets, and exact training matches. Reference methods include independent sampling, a Markov chain, and DiffTraj. [Test results](docs/results_tdrive.md#test-results) · [Published aggregates](results/tdrive_k300/)

T-Drive sharing is limited to evaluation summaries, figures, and analysis code. Per-trip tables generated by TabDiff and DiffTraj, along with T-Drive inputs, stay in authorized storage under the project data policy. [Data card](DATA.md) · [Provenance and authorized reuse](docs/tdrive.md)

## Reproduce or rebuild

- **Review the submission with the published evidence.** Open the [report](report/main.pdf), [slides](combined_presenta.pdf), and [result directories](results/).
- **Rerun Adult.** Obtain the checkpoint or verified offline bundle through the project handoff, then follow the Windows CPU or Kaggle GPU steps. Use the supplementary notebook for the five follow-up experiments. [Adult setup and commands](docs/reproduce-adult.md)
- **Rerun T-Drive.** Use the [data-access protocol](docs/tdrive.md), the [Ada environment job](ada/env.sbatch), and the [road transaction scripts](scripts/). The [evaluation notes](docs/results_tdrive.md) document checkpoint selection and test comparisons.
- **Build locally.** The [PowerShell build guide](docs/build.md) lists the LaTeX entry points. The builds use tracked figures and tables.

## Repository layout

| Path | Contents |
| --- | --- |
| [report/](report/) and [combined presentation](combined_presenta.pdf) | Final submission report, slides, and editable LaTeX sources. |
| [extensions/](extensions/) | Implementations for [sampling-time reduction](extensions/sampling_time/) and [T-Drive graph-aware remasking](extensions/tdrive/). |
| [baseline_tabdiff/](baseline_tabdiff/) and [experiments/](experiments/) | Vendored TabDiff, Adult benchmark and evaluation scripts, and notebooks. |
| [src/roadtx/](src/roadtx/), [scripts/](scripts/), [ada/](ada/), [tests/](tests/) | T-Drive implementation, preparation and cluster workflows, and tests. |
| [requirements/](requirements/) and [external/](external/) | Adult and T-Drive environments and the vendored DiffTraj comparison. |
| [results/](results/) and [supplementary experiments](time_constrained_experimetns/) | Reproduction, sampler benchmarks, T-Drive aggregate results, and five supplementary studies. |
| [docs/](docs/) and [archive/](archive/) | Reproduction guides, workstream reports and slides, and earlier plans, runs, and notes. |

The [repository guide](docs/README.md) links to individual files. Use the [archived research agenda](archive/reports/research_agenda.tex) for proposals beyond the two implemented extensions.
