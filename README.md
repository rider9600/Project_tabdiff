# TabDiff course project

We reproduced TabDiff on UCI Adult and evaluated two sampling extensions. Naveen Kumar studied how to reduce numerical denoiser calls on mixed-type tables. Abhay Sharma used a road graph to revise categorical road-segment samples on T-Drive. [Original TabDiff paper](docs/paper/TabDiff_ICLR2025.pdf)

## Start here

- [Combined project report](report/main.pdf) and [combined presentation](combined_presenta.pdf)
- [Repository guide](docs/README.md) for the source code, notebooks, results, and historical files
- [Build instructions](docs/build.md) for the report and presentation sources

## Workstreams and results

| Workstream | Main result | Where to look |
| --- | --- | --- |
| Adult reproduction | The regular epoch-8,000 run reached 0.76% Shape error, 1.46% Trend error, and 0.9135 downstream AUROC. | [Reproduction metrics](results/adult/reproduction/all_results.json), [training record](docs/training-provenance.md), [reproduction guide](docs/reproduce-adult.md) |
| Adult selective Heun correction | On a Tesla T4, 25 selected corrections retained all 50 categorical update opportunities. Denoiser calls fell from 99 to 75 per batch and mean sampling time fell from 35.63 to 28.94 s per 32,561-row draw (18.8%). Default Trend error rose by 0.018 percentage points. | [Sampler policy](extensions/fast_sampler.py), [CPU results](results/adult/cpu/), [GPU results](results/adult/gpu/), [Adult slides](final.pdf) |
| T-Drive graph-aware remasking | Raw drivable-set validity rose from 61.03% to 87.00%. Mean segment count fell from 3.858 to 2.566, and busy-road rank agreement fell from 0.814 to 0.519. | [Road transaction code](src/roadtx/), [published aggregates](results/tdrive_k300/), [evaluation](docs/results_tdrive.md), [T-Drive slides](abhay_presentation.pdf) |

### Adult supplementary GPU experiments

Five experiments studied correction magnitude, correction budget, correction placement, inference grids, and exact versus midpoint angular scoring. At 75 calls per batch, uniform Full Heun 38 was fastest at 26.96 s. A nonuniform 38-step grid with q = 0.5 had lower Shape and all-pair Trend errors. Selective 50 had lower default Trend error than both grids and retained 12 more categorical update opportunities.

The Adult sampler evidence uses one trained checkpoint. Each full-size policy uses three sampling seeds. The supplementary analysis reuses some original GPU controls. The Adult reproduction and the sampler benchmark have separate result tables. [Supplementary results](time_constrained_experimetns/results.md), [tables](time_constrained_experimetns/published/results/aggregate/), [plots](time_constrained_experimetns/published/plots/), [full experiment archive (427 MB)](https://github.com/rider9600/Project_tabdiff/releases/download/course-submission/tabdiff-supplementary-outputs.zip)

### T-Drive evaluation scope

The evaluation uses the epoch-750 checkpoint and three sampling seeds. Shorter sets could explain part of the raw validity gain. Validity at equal segment counts remains unresolved. The repository includes the published aggregates and the data access protocol. [T-Drive report source](docs/report/main.tex), [provenance and data restrictions](docs/tdrive.md)
