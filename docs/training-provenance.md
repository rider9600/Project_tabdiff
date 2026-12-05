# Adult training provenance and baseline patches

The final experiments use the regular epoch-8000 checkpoint for inference. The exact checkpoint and archived regular and EMA samples are available through the [private handoff](reproduce-adult.md#private-inputs).

The [AutoResume notebook](../experiments/training/TabDiff_Colab_AutoResume.ipynb) records the staged Google Colab training approach. It resumes model weights from Drive and starts a fresh optimizer in each session. The eight [stage notebooks](../archive/training/stages) and the [initial Colab workflow](../archive/training/TabDiff_Colab_Reproduction.ipynb) document earlier entry points. Their `naveen` references are historical; the local head at the time of cleanup was `1dae81420d4cf7a8216c58713240800cbccc4150`. The training notebooks and their checkpoint conventions are preserved as evidence.

## Code origins

[baseline_tabdiff/](../baseline_tabdiff) contains the vendored [TabDiff code](https://github.com/MinkaiXu/TabDiff) and [upstream notes](../baseline_tabdiff/README_ORIGINAL.md). The local import is commit `d0a0f34`. Team patches inside the vendor tree support local density-plot evaluation, training CLI options and progress, weight continuation, and the optional numerical Heun gate in `unified_ctime_diffusion.py`. Git records the changes with `git diff d0a0f34 -- baseline_tabdiff`.

The correction ranking itself lives in [extensions/sampling_time/fast_sampler.py](../extensions/sampling_time/fast_sampler.py). The [benchmark entry point](../experiments/benchmark_correction.py) loads the baseline model and supplies the selected indices. The verified offline notebook bundles retain the source layout of their pinned commits.
