"""Summarize the Adult sampling campaign and export its figures."""
import argparse
import json
from pathlib import Path

from run import HERE, frozen_runs
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import kendalltau, pearsonr, spearmanr

METRICS = {
    "sampling_seconds": "Sampling time (s)",
    "shape_error_pct": "Shape error (%)",
    "trend_error_pct": "Default Trend error (%)",
    "all_pair_trend_error_pct": "All-pair Trend error (%)",
    "xgb_auroc": "Downstream AUROC",
}
COLORS = ("#2563a6", "#be5a27", "#087965", "#7151a2", "#9e365e")


def export(fig, name):
    directory = HERE / "plots"
    directory.mkdir(exist_ok=True)
    for extension in ("png", "pdf"):
        fig.savefig(directory / f"{name}.{extension}", dpi=230, bbox_inches="tight")
    plt.close(fig)


def magnitude(traces, schedule, scores, output):
    if not traces:
        return pd.DataFrame()
    angular = scores.angular.to_numpy()
    selections = schedule["placements"]
    records, curves = [], []
    for trace in traces:
        observed = np.asarray(trace["correction_rms"])
        total = np.square(observed)
        best = set(np.argsort(-observed, kind="stable")[:25] + 1)
        correlations = {
            "pearson": float(pearsonr(angular, observed).statistic),
            "spearman": float(spearmanr(angular, observed).statistic),
            "kendall": float(kendalltau(angular, observed).statistic),
        }
        for policy in ("angular", "central", "uniform", "random"):
            indices = selections[policy]
            records.append(dict(seed=trace["seed"], policy=policy, **correlations,
                                top25_overlap=len(best.intersection(indices)),
                                squared_magnitude_fraction=total[np.asarray(indices) - 1].sum() / total.sum(),
                                rows=trace["rows"], nfe_per_batch=trace["nfe_per_batch"], total_nfe=trace["total_nfe"]))
        curves.append(pd.DataFrame({"seed": trace["seed"], "interval": scores.interval,
                                    "angular_score": angular, "observed_rms": observed}))
    frame = pd.DataFrame(records)
    pd.concat(curves).to_csv(output / "correction_magnitude_by_interval.csv", index=False)
    frame.to_csv(output / "correction_magnitude_by_seed.csv", index=False)
    summary = frame.drop(columns=["seed"]).groupby("policy").agg(["mean", "std"])
    summary.columns = ["_".join(column) for column in summary.columns]
    summary.to_csv(output / "correction_magnitude_summary.csv")
    fig, axes = plt.subplots(2, 2, figsize=(10, 6.6), layout="constrained")
    x = scores.interval
    axes[0, 0].plot(x, angular, color=COLORS[0])
    axes[0, 0].set(title="Angular score", xlabel="Interval index", ylabel="Score")
    for curve in curves:
        axes[0, 1].plot(x, curve.observed_rms, label=str(curve.seed.iloc[0]))
        axes[1, 1].scatter(angular, curve.observed_rms, s=12, alpha=0.42)
    axes[0, 1].set(title="Observed Heun correction magnitude", xlabel="Interval index", ylabel="RMS state change")
    axes[0, 1].legend(title="Seed", frameon=False)
    average = np.vstack([curve.observed_rms for curve in curves]).mean(axis=0)
    axes[1, 0].plot(x, angular / angular.max(), label="Angular score", color=COLORS[0])
    axes[1, 0].plot(x, average / average.max(), label="Mean observed RMS", color=COLORS[1])
    selected = np.asarray(selections["angular"])
    axes[1, 0].scatter(selected, (average / average.max())[selected - 1], s=12, color=COLORS[1], label="Selected")
    axes[1, 0].set(title="Peak-normalized curves", xlabel="Interval index", ylabel="Fraction of peak")
    axes[1, 0].legend(frameon=False, fontsize=8)
    axes[1, 1].set(title="Score versus observed correction", xlabel="Angular score", ylabel="RMS state change")
    export(fig, "correction_magnitude")
    return summary


def schedule_plots(scores, schedule):
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.5), layout="constrained")
    axes[0].plot(scores.interval, scores.exact, label="Exact", color=COLORS[0])
    axes[0].plot(scores.interval, scores.angular, "--", label="Midpoint", color=COLORS[1])
    axes[0].set(xlabel="Interval index", ylabel="Angular score")
    axes[0].legend(frameon=False)
    axes[1].semilogy(scores.interval, scores.float64_abs_error, label="Observed error", color=COLORS[1])
    axes[1].semilogy(scores.interval, scores.midpoint_bound_twice_rms, label="Bound", color=COLORS[0])
    axes[1].set(xlabel="Interval index", ylabel="Absolute score error")
    axes[1].legend(frameon=False)
    export(fig, "exact_vs_midpoint")

    fig, ax = plt.subplots(figsize=(9, 4), layout="constrained")
    for row, (policy, intervals) in enumerate(schedule["placements"].items()):
        ax.scatter(intervals, [row] * len(intervals), marker="|", s=95, color=COLORS[row % len(COLORS)])
    ax.set(yticks=range(len(schedule["placements"])), yticklabels=list(schedule["placements"]),
           xlabel="Schedule index (reverse sampling runs from right to left)", xlim=(0, 50))
    ax.invert_yaxis()
    export(fig, "correction_placement")

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8), layout="constrained")
    for color, (exponent, grid) in zip(COLORS, schedule["grids"].items()):
        axes[0].plot(grid["time"][::-1], label=exponent, color=color)
        for column in np.asarray(grid["sigma_numerical"]).T:
            axes[1].semilogy(column[::-1], color=color, alpha=0.5)
    axes[0].set(ylabel="Time", xlabel="Reverse step")
    axes[1].set(ylabel="Numerical noise scale", xlabel="Reverse step")
    axes[0].legend(title="Grid exponent", frameon=False)
    export(fig, "time_and_noise_grids")


def compare(frame, output):
    for group in ("budget", "placement", "grid"):
        entries = frame[frame.method.str.startswith(group + "_")]
        fields = ["nfe_per_batch", "total_nfe", "categorical_transitions", *METRICS]
        if entries.empty:
            pd.DataFrame(columns=["method", "completed", *fields]).to_csv(
                output / f"{group}_{'comparison' if group == 'grid' else 'ablation'}_summary.csv", index=False)
            continue
        summary = entries.groupby("method")[fields].agg(["mean", "std"])
        summary.columns = ["_".join(column) for column in summary.columns]
        summary.insert(0, "completed", entries.groupby("method").size())
        summary.to_csv(output / f"{group}_{'comparison' if group == 'grid' else 'ablation'}_summary.csv")
        reference = {"budget": "budget_25", "placement": "placement_angular", "grid": "grid_selective"}[group]
        control = entries[entries.method.eq(reference)][["seed", *METRICS]].set_index("seed")
        paired = entries[["method", "seed"]].copy()
        for key in METRICS:
            paired[key + "_minus_reference"] = entries[key] - entries.seed.map(control[key])
        paired.to_csv(output / f"{group}_paired_differences.csv", index=False)
        if group == "budget":
            labels = sorted(summary.index, key=lambda method: int(method.split("_")[1]))
            x = [int(method.split("_")[1]) for method in labels]
        else:
            labels = list(summary.index)
            x = range(len(labels))
        fig, axes = plt.subplots(2, 3, figsize=(12.5, 7.2), layout="constrained")
        for ax, (key, title) in zip(axes.flat, METRICS.items()):
            points = summary.loc[labels]
            ax.errorbar(x, points[key + "_mean"], yerr=points[key + "_std"].fillna(0),
                        fmt="o-" if group == "budget" else "o", capsize=3, color=COLORS[0])
            ax.set_ylabel(title)
            if group == "budget":
                ax.set_xlabel("Heun corrections")
                ax.axvline(25, ls="--", alpha=0.45, color=COLORS[1])
            else:
                ax.set_xticks(list(x), [value.removeprefix(group + "_") for value in labels],
                              rotation=30, ha="right")
        axes.flat[-1].set_visible(False)
        export(fig, f"{group}_quality")
        if group == "budget":
            points = summary.loc[labels]
            fig, axes = plt.subplots(2, 2, figsize=(9, 6), layout="constrained")
            for ax, xkey, ykey in zip(axes.flat,
                    ["sampling_seconds", "sampling_seconds", "nfe_per_batch", "nfe_per_batch"],
                    ["trend_error_pct", "xgb_auroc", "trend_error_pct", "xgb_auroc"]):
                xx, yy = points[xkey + "_mean"], points[ykey + "_mean"]
                ax.plot(xx, yy, "o-", color=COLORS[0])
                if "budget_25" in points.index:
                    ax.scatter(xx["budget_25"], yy["budget_25"], color=COLORS[1], label="25 corrections", zorder=3)
                    ax.legend(frameon=False, fontsize=8)
                ax.set_xlabel("NFE per batch" if xkey == "nfe_per_batch" else METRICS[xkey])
                ax.set_ylabel(METRICS[ykey])
            export(fig, "budget_tradeoffs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", required=True)
    args = parser.parse_args()
    output = HERE / "results/aggregate"
    campaign = json.loads((HERE / "configs/campaign.json").read_text())
    schedule = json.loads((output / "schedule.json").read_text())
    scores = pd.read_csv(output / "exact_vs_approximate_summary.csv")
    raw = HERE / "results/raw" / args.label
    new = [json.loads(path.read_text()) for path in sorted(raw.glob("[0-9]*.json"))]
    historical = frozen_runs(campaign) if args.label == "gpu_full" else []
    records = {(row["seed"], row["method"]): row for row in historical}
    records.update({(row["seed"], row["method"]): row for row in new})
    master = pd.DataFrame(records.values())
    if master.empty:
        master = pd.DataFrame(columns=["campaign", "method", "seed", "status", "source", *METRICS])
    master.to_csv(output / "master_comparison.csv", index=False)
    good = master[master.status.eq("ok") & master.method.ne("heun_trace")]
    if not good.empty:
        for key in METRICS:
            if key not in good:
                good = good.assign(**{key: np.nan})
    traces = [row for row in new if row["method"] == "heun_trace" and row["status"] == "ok"]
    correction = magnitude(traces, schedule, scores, output)
    if correction.empty:
        pd.DataFrame(columns=["policy", "pearson_mean", "spearman_mean", "kendall_mean",
                              "top25_overlap_mean", "squared_magnitude_fraction_mean"]).to_csv(
            output / "correction_magnitude_summary.csv", index=False)
    compare(good, output)
    schedule_plots(scores, schedule)

    good_counts = master[master.status.eq("ok")].groupby("method").size().to_dict()
    expected = {"heun_trace", *(f"budget_{n}" for n in campaign["budgets"]),
                *(f"placement_{name}" for name in schedule["placements"] if name != "exact"),
                *(f"grid_{q:g}" for q in campaign["grid_exponents"]), "grid_full50", "grid_selective"}
    if schedule["top25_overlap"] != 25:
        expected.add("placement_exact")
    pending = sorted(method for method in expected if good_counts.get(method, 0) < len(campaign["seeds"]))
    logs = [json.loads(path.read_text()) for path in (HERE / "logs").glob(f"{args.label}-*.json")]
    gpu_seconds = sum(x["new_gpu_sampling_seconds"] for x in logs)
    wall_seconds = sum(x["wall_seconds"] for x in logs)
    lines = [
        "# Supplementary TabDiff sampler experiments", "",
        f"Campaign `{args.label}`, Adult regular epoch-8000 checkpoint, {schedule['numerical_dimensions']} numerical "
        f"and {schedule['categorical_dimensions_including_target']} categorical dimensions including target.", "",
        f"Full configuration uses {campaign['samples']:,} rows per seed, batches of {campaign['batch_size']:,}, "
        f"and seeds {campaign['seeds']}. The master CSV records the actual configuration for each draw.", "",
        "## Exact versus midpoint angle", "",
        f"Top-25 overlap is {schedule['top25_overlap']}/25. "
        f"Identical full ranking is {schedule['identical_ranking']}. "
        f"Spearman correlation is {schedule['spearman']:.8f}. "
        f"Maximum absolute error on the score scale is {schedule['max_abs_error']:.8g}. "
        f"Maximum theoretical bound is {schedule['max_theoretical_bound']:.8g}.", "",
        "The score estimates signal–noise angle change. The observed Euler–Heun displacement is a correction magnitude.", "",
        "## Observed correction magnitude", "",
    ]
    if correction.empty:
        lines.extend(["No completed instrumented draws.", ""])
    else:
        angular = correction.loc["angular"]
        lines.extend([f"Mean Pearson correlation {angular.pearson_mean:.4f}, Spearman {angular.spearman_mean:.4f}, "
                      f"and Kendall {angular.kendall_mean:.4f}. Angular placement captured "
                      f"{angular.squared_magnitude_fraction_mean:.1%} of summed squared displacement. "
                      "The per-seed CSV includes the other placements.", ""])
    sections = [
        ("Budget", "budget_", "budget_25"),
        ("Placement", "placement_", "placement_angular"),
        ("Grid", "grid_", "grid_selective"),
    ]
    for title, prefix, reference in sections:
        lines.extend([f"## {title} comparison", ""])
        entries = good[good.method.str.startswith(prefix)]
        if entries.empty:
            lines.extend(["No completed draws.", ""])
            continue
        means = entries.groupby("method")[list(METRICS)].mean()
        lines.extend(["| Method | Seeds | Seconds | Shape error | Default Trend | All-pair Trend | AUROC |",
                      "|---|---:|---:|---:|---:|---:|---:|"])
        for method, row in means.iterrows():
            lines.append(f"| {method} | {good_counts[method]} | " +
                         " | ".join(f"{row[key]:.4f}" for key in METRICS) + " |")
        lines.extend(["", f"Paired CSV differences use `{reference}` as the reference. "
                      "Read timing together with fidelity and downstream utility. Three seeds on one checkpoint "
                      "provide a checkpoint-specific comparison.", ""])
    lines.extend(["## Execution status", "",
                  f"New GPU sampling time {gpu_seconds:.2f} s. Runner wall time {wall_seconds:.2f} s "
                  "includes loading, warm-up, and evaluation across completed invocations.", "",
                  f"Methods with incomplete seed coverage are {', '.join(pending) or 'none'}.",
                  f"Failed or interrupted draws total {(master.status != 'ok').sum()}.",
                  "", "Rerun the notebook with the same campaign directory to resume completed results.", ""])
    (HERE / "EXPERIMENT_REPORT.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()

