# TabDiff sampling extensions

Both extensions change inference and reuse a trained checkpoint.

| Extension | Implementation | How we ran it |
| --- | --- | --- |
| [Sampling-time reduction](sampling_time/) | [Selective Heun policy](sampling_time/fast_sampler.py) ranks intervals by the learned noise schedules and selects which numerical updates receive a corrector call. | [Adult benchmark](../experiments/benchmark_correction.py), [reproduction guide](../docs/reproduce-adult.md), and [supplementary experiments](../time_constrained_experimetns/results.md) |
| [T-Drive graph-aware remasking](tdrive/) | [Graph sampler](tdrive/graph_sampler.py) flags road-segment indicators for remasking and implements the random control. | [TabDiff runner](../scripts/run_tabdiff.py), [T-Drive evaluation](../docs/results_tdrive.md), and [data access notes](../docs/tdrive.md) |
