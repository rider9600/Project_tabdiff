"""Summarize completed Adult draws and plot measured quality and sampling time."""

import argparse
import json
from math import ceil
from pathlib import Path
from statistics import mean, stdev

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


LABELS = {
    "full_heun_25": "Full Heun 25",
    "euler_50": "Full Euler 50",
    "fewer_38": "Full Heun 38",
    "central_50": "Central 50",
    "crossover_50": "Schedule 50",
    "original_50": "Full Heun 50",
}
QUALITY = {
    "shape_error_pct": "Shape error (%)",
    "trend_error_pct": "Default Trend error (%)",
    "all_pair_trend_error_pct": "All-pair Trend error (%)",
    "xgb_auroc": "XGBoost AUROC",
}
METRICS = ("sampling_seconds", *QUALITY)


def stats(values):
    return {"mean": mean(values), "sd": stdev(values) if len(values) > 1 else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, nargs="+", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if any(args.output_dir.resolve().is_relative_to((root / folder).resolve()) for folder in ("results", "archive")):
        parser.error("--output-dir must be outside results/ and archive/ to protect recorded evidence")

    config = None
    planned = set()
    completed = {}
    for path in args.input:
        data = json.loads(path.read_text(encoding="utf-8"))
        settings = {key: value for key, value in data.items() if key not in ("seeds", "runs", "summary")}
        if config is None:
            config = settings
        if settings != config:
            parser.error(f"Benchmark configuration differs in {path}")
        planned.update((seed, policy) for seed in data["seeds"] for policy in data["policies"])
        for run in data["runs"]:
            if run["status"] != "ok":
                continue
            policy = run["policy"]
            key = (run["seed"], policy)
            definition = data["policies"][policy]
            expected = definition["steps"] + len(definition["correction_indices"])
            batches = ceil(data["samples"] / data["batch_size"])
            if (policy not in LABELS or key in completed or run["seed"] not in data["seeds"]
                    or run["rows"] != data["samples"] or run["nfe_per_batch"] != expected
                    or run["total_nfe"] != batches * expected):
                parser.error(f"Inconsistent or duplicate completed run {key} in {path}")
            completed[key] = run
    if not completed:
        parser.error("No completed runs to summarize")

    summary = {}
    for policy in LABELS:
        seeds = sorted(seed for seed, name in completed if name == policy)
        if seeds:
            runs = [completed[seed, policy] for seed in seeds]
            summary[policy] = {
                "seeds": seeds, "nfe_per_batch": runs[0]["nfe_per_batch"],
                "total_nfe": runs[0]["total_nfe"],
                **{metric: stats([run[metric] for run in runs]) for metric in METRICS},
            }

    paired = {}
    for control in ("full_heun_25", "central_50"):
        seeds = sorted(seed for seed, policy in completed
                       if policy == control and (seed, "crossover_50") in completed)
        if seeds:
            deltas = {
                str(seed): {
                    metric: completed[seed, "crossover_50"][metric] - completed[seed, control][metric]
                    for metric in METRICS
                }
                for seed in seeds
            }
            paired[control] = {
                "schedule_minus_control_by_seed": deltas,
                "summary": {metric: stats([row[metric] for row in deltas.values()]) for metric in METRICS},
            }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "configuration": config, "manifests": [path.name for path in args.input],
        "incomplete_seed_policy_pairs": sorted(planned - completed.keys()),
        "policy_summary": summary, "paired_differences": paired,
    }
    output = args.output_dir / "summary.json"
    temp = output.with_suffix(".json.tmp")
    temp.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(output)

    title = f"{config['samples']:,} rows per draw · {config['gpu'] or config['device']}"
    if any(len(row["seeds"]) > 1 for row in summary.values()):
        title += " · mean ± sample SD where available"
    fig, axes = plt.subplots(2, 2, figsize=(9, 7), sharex=True, layout="constrained")
    markers = ("o", "s", "^", "D", "X", "v")
    for axis, (metric, label) in zip(axes.flat, QUALITY.items()):
        for (policy, row), marker in zip(summary.items(), markers):
            result = row[metric]
            axis.errorbar(row["nfe_per_batch"], result["mean"], yerr=result["sd"],
                          marker=marker, linestyle="none", capsize=3,
                          label=f"{LABELS[policy]} ({row['nfe_per_batch']} NFE)")
        axis.set_ylabel(label)
        ticks = {row["nfe_per_batch"] for row in summary.values()}
        if {49, 50} <= ticks:
            ticks.remove(50)
        axis.set_xticks(sorted(ticks))
        axis.grid(alpha=0.25)
    for axis in axes[-1]:
        axis.set_xlabel("Measured denoiser calls per batch")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncols=3)
    fig.suptitle(title)
    fig.savefig(args.output_dir / "quality_vs_nfe.png", dpi=180)
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(8, 4), layout="constrained")
    labels = [LABELS[policy] for policy in summary]
    times = [row["sampling_seconds"] for row in summary.values()]
    axis.barh(labels, [result["mean"] for result in times])
    for index, result in enumerate(times):
        if result["sd"] is not None:
            axis.errorbar(result["mean"], index, xerr=result["sd"], color="black", capsize=3)
    axis.invert_yaxis()
    axis.set_xlabel("Sampling time per table (s)")
    axis.set_title(title)
    fig.savefig(args.output_dir / "sampling_runtime.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
