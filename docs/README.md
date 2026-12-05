# Repository guide

## Submission files

| File | Purpose |
| --- | --- |
| [report/main.pdf](../report/main.pdf) and [source](../report/main.tex) | Combined written report covering Adult and T-Drive. [correction_experiment.tex](../report/correction_experiment.tex) contains the Adult sampler method, benchmark, and supplementary results. |
| [combined_presenta.pdf](../combined_presenta.pdf) and [source](../combined_presenta.tex) | Combined presentation. The deck opens with TabDiff, then covers the Adult extension and T-Drive work. |
| [final.pdf](../final.pdf) and [source](../final.tex) | Standalone Adult and project overview slides. |
| [abhay_presentation.pdf](../abhay_presentation.pdf) and [source](../abhay_presentation.tex) | Standalone T-Drive presentation. |
| [presentation/](../presentation/) | Earlier joint Beamer deck and its [speaker notes](../presentation/speaker-notes.md). |
| [docs/report/](report/) and [docs/presentations/](presentations/) | T-Drive report, figures, PowerPoint materials, and Beamer source from Abhay's workstream. |

## Adult reproduction and sampler experiments

| Location | Contents |
| --- | --- |
| [baseline_tabdiff/](../baseline_tabdiff/) | Vendored TabDiff implementation with team patches, including the numerical corrector gate. [Training provenance and patch list](training-provenance.md) |
| [extensions/](../extensions/) | Angular ranking policy for selecting numerical Heun correction steps. |
| [experiments/](../experiments/) | Adult evaluation, sampler benchmark, plotting scripts, cloud notebooks, and training workflow. This folder also contains the [T-Drive cardinality analyzer](../experiments/analyze_tdrive_cardinality.py). |
| [results/adult/](../results/adult/) | Archived epoch-8,000 reproduction in [reproduction/](../results/adult/reproduction/), base CPU campaign in [cpu/](../results/adult/cpu/), and base GPU campaign in [gpu/](../results/adult/gpu/). |
| [time_constrained_experimetns/](../time_constrained_experimetns/) | Supplementary Adult experiment scripts, notebook, setup and smoke records, and [full-size GPU analysis](../time_constrained_experimetns/results.md). The [published folder](../time_constrained_experimetns/published/) contains the result tables and figures from the completed campaign. |
| [requirements/](../requirements/) | Pinned Windows CPU requirements. See the [Adult reproduction guide](reproduce-adult.md) for checkpoint setup and the CPU and Kaggle workflows. |

## T-Drive road transaction experiments

| Location | Contents |
| --- | --- |
| [src/roadtx/](../src/roadtx/) | Road transaction construction, graph-aware remasking, baselines, and evaluation. |
| [scripts/](../scripts/) and [ada/](../ada/) | Data preparation, model and evaluation commands, and Ada cluster job scripts. |
| [external/DiffTraj/](../external/DiffTraj/) | Vendored DiffTraj baseline. |
| [tests/](../tests/) | Road transaction, graph sampler, and evaluation tests. |
| [results/tdrive_k300/](../results/tdrive_k300/) | Published aggregate results and the table used in the combined report. [Detailed evaluation](results_tdrive.md) |
| [Data card](../DATA.md), [project plan](project_plan.md), and [provenance](tdrive.md) | Dataset, split, experiments, and access restrictions for row-level T-Drive data. |

## Historical material and build files

- [archive/](../archive/) contains earlier Adult training notebooks, the pilot comparison, preliminary outputs, and the research agenda. The [supplementary experiment plan](../archive/notes/adult-supplementary-experiment-plan.txt) records the original design.
- The root [T-Drive work log](../WORKLOG.md), [engineering notes](../ENGINEERING.md), [compute log](../compute_log.md), [resume notes](../RESUME.md), [challenges](../challenges.md), [initial plan](../Plan.md), and [hypotheses](../HYPOTHESES.md) document the workstream's development.
- [paper/](paper/) holds the original TabDiff paper. The [study guide](study-guide.md) helps prepare for questions about the project.
- The [build guide](build.md) lists each LaTeX entry point and its working directory. Build output and local experiment inputs use the ignored directories documented in the [reproduction guide](reproduce-adult.md) and [T-Drive provenance notes](tdrive.md).
