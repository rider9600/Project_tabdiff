"""Benchmark where TabDiff spends numerical corrector calls at inference."""

import argparse
import csv
from contextlib import redirect_stdout
from copy import deepcopy
from hashlib import sha256
from importlib.metadata import version
import io
import json
from pathlib import Path
import pickle
import platform
import random
from statistics import mean, stdev
import sys
from time import perf_counter

import numpy as np
import pandas as pd
from sdmetrics.reports.single_table import QualityReport
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import OneHotEncoder
import torch
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "baseline_tabdiff"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(BASELINE))

from extensions.sampling_time.fast_sampler import crossover_correction_steps
from tabdiff.metrics import reorder
from tabdiff.models.unified_ctime_diffusion import UnifiedCtimeDiffusion
from tabdiff.modules.main_modules import Model, UniModMLP
from tabdiff.trainer import recover_data, split_num_cat_target
from utils_train import TabDiffDataset


METRICS = (
    "sampling_seconds", "shape_error_pct", "trend_error_pct",
    "all_pair_trend_error_pct", "xgb_auroc",
)
POLICY_NAMES = (
    "original_50", "fewer_38", "full_heun_25", "euler_50",
    "uniform_50", "central_50", "random_50", "crossover_50",
)


def correction_policies(diffusion, placement_seed):
    """Use a fixed, separately seeded random mask across sampling seeds."""
    return {
        "original_50": (50, None),
        "fewer_38": (38, None),
        "full_heun_25": (25, None),
        "euler_50": (50, frozenset()),
        "uniform_50": (50, frozenset(range(1, 50, 2))),
        "central_50": (50, frozenset(range(13, 38))),
        "random_50": (50, frozenset(random.Random(placement_seed).sample(range(1, 50), 25))),
        "crossover_50": (50, crossover_correction_steps(diffusion, 50, 25)),
    }


def density_errors(real, synthetic, info):
    """Evaluate both SDMetrics Trend protocols against the same Adult training data."""
    real = real.set_axis(range(real.shape[1]), axis=1)
    synthetic = synthetic.set_axis(range(synthetic.shape[1]), axis=1)
    info = deepcopy(info)
    columns = info["metadata"]["columns"]
    info["metadata"]["columns"] = {int(key): value for key, value in columns.items()}
    real, synthetic, metadata = reorder(real, synthetic, info)

    def evaluate(all_pairs):
        report = QualityReport()
        if all_pairs:
            report.real_correlation_threshold = 0
            report.real_association_threshold = 0
        report.generate(real, synthetic, metadata, verbose=False)
        scores = report.get_properties().set_index("Property")["Score"]
        details = report.get_details("Column Pair Trends")
        pairs = details["Score"].notna()
        if "Meets Threshold?" in details:
            pairs &= details["Meets Threshold?"].eq(True)
        return scores["Column Shapes"], scores["Column Pair Trends"], int(pairs.sum())

    shape, trend, default_pairs = evaluate(all_pairs=False)
    _, all_pair_trend, all_pairs = evaluate(all_pairs=True)
    return {
        "shape_error_pct": 100 * (1 - shape),
        "trend_error_pct": 100 * (1 - trend),
        "all_pair_trend_error_pct": 100 * (1 - all_pair_trend),
        "default_trend_pairs": default_pairs,
        "all_trend_pairs": all_pairs,
    }


def save_progress(output, artifact):
    """Keep completed and failed draws on disk if a later draw fails."""
    artifact["summary"] = {}
    for policy in artifact["policies"]:
        matching = [run for run in artifact["runs"] if run["policy"] == policy]
        summary = {"completed": sum(run["status"] == "ok" for run in matching),
                   "failed": sum(run["status"] == "failed" for run in matching)}
        for metric in METRICS:
            values = [run[metric] for run in matching if run["status"] == "ok"]
            summary[metric] = {"mean": mean(values) if values else None,
                               "sd": stdev(values) if len(values) > 1 else None}
        artifact["summary"][policy] = summary
    json_tmp = output.with_suffix(".json.tmp")
    json_tmp.write_text(json.dumps(artifact, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    json_tmp.replace(output)
    csv_path = output.with_suffix(".csv")
    csv_tmp = csv_path.with_suffix(".csv.tmp")
    fields = ("seed", "policy", "execution_position", "steps", "correction_indices",
              "status", "expected_nfe_per_batch", "nfe_per_batch", "total_nfe", "rows",
              *METRICS, "default_trend_pairs", "all_trend_pairs", "error")
    with csv_tmp.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(artifact["runs"])
    csv_tmp.replace(csv_path)


def downstream_auc(synthetic, test, info, threads):
    columns = info["column_names"]
    numeric = [columns[i] for i in info["num_col_idx"]]
    categorical = [columns[i] for i in info["cat_col_idx"]]
    target = columns[info["target_col_idx"][0]]
    encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    encoder.fit(synthetic[categorical].astype(str))

    def features(frame):
        return np.column_stack((frame[numeric], encoder.transform(frame[categorical].astype(str))))

    classes = sorted(synthetic[target].unique())
    if len(classes) != 2 or set(test[target].unique()) != set(classes):
        raise ValueError("Synthetic and test data must contain the same two target classes")
    classifier = XGBClassifier(
        n_estimators=200, max_depth=4, learning_rate=0.1, tree_method="hist",
        n_jobs=threads, random_state=0,
    )
    # This is a fixed downstream probe with no tuning on test labels.
    classifier.fit(features(synthetic), synthetic[target] == classes[1])
    return roc_auc_score(test[target] == classes[1], classifier.predict_proba(features(test))[:, 1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, default=BASELINE / "tabdiff/ckpt/adult/learnable_schedule/model_8000.pt")
    parser.add_argument("--samples", type=int, default=4096)
    parser.add_argument("--batch-size", type=int, default=1024)
    parser.add_argument("--seeds", type=int, nargs="+", default=[17, 29, 43])
    parser.add_argument("--policies", nargs="+", choices=POLICY_NAMES, default=POLICY_NAMES)
    parser.add_argument("--placement-seed", type=int, default=1701,
                        help="Independent seed for a fixed random correction mask")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--output", type=Path, required=True, help="New JSON path, with a sibling CSV")
    parser.add_argument("--resume", action="store_true",
                        help="Resume the same configuration in an existing output JSON")
    args = parser.parse_args()
    if any(args.output.resolve().is_relative_to((ROOT / folder).resolve()) for folder in ("results", "archive")):
        parser.error("--output must be outside results/ and archive/ to protect recorded evidence")
    if min(args.samples, args.batch_size, args.threads) < 1 or len(set(args.seeds)) != len(args.seeds):
        parser.error("sample, batch, and thread counts must be positive and seeds must be distinct")
    if args.output.suffix.lower() != ".json":
        parser.error("--output must end in .json")
    if len(set(args.policies)) != len(args.policies):
        parser.error("--policies must be distinct")
    if args.resume and not args.output.is_file():
        parser.error("--resume requires an existing output JSON")
    if not args.resume and (args.output.exists() or args.output.with_suffix(".csv").exists()):
        parser.error("--output and its sibling CSV must be new files")
    device = torch.device(args.device)
    torch.set_num_threads(args.threads)
    data = BASELINE / "data/adult"
    info = json.loads((data / "info.json").read_text())
    # The adjacent config belongs to the trusted local project checkpoint.
    with args.checkpoint.with_name("config.pkl").open("rb") as stream:
        config = pickle.load(stream)
    dataset = TabDiffDataset("adult", str(data), info, **config["data"])
    settings = config["diffusion_params"]
    model = Model(UniModMLP(**config["unimodmlp_params"]), **settings["edm_params"])
    diffusion = UnifiedCtimeDiffusion(
        dataset.categories, dataset.d_numerical, model, None, **settings, device=device
    ).to(device).eval()
    state = torch.load(args.checkpoint, map_location=device, weights_only=True)
    model.load_state_dict(state["denoise_fn"])
    diffusion.num_schedule.load_state_dict(state["num_schedule"])
    diffusion.cat_schedule.load_state_dict(state["cat_schedule"])
    if not diffusion.sampler_params["second_order_correction"] or not diffusion.sampler_params["stochastic_sampler"]:
        raise ValueError("The benchmark requires the original stochastic sampler with second-order correction")
    available = correction_policies(diffusion, args.placement_seed)
    policies = {name: available[name] for name in args.policies}
    real_path = BASELINE / "synthetic/adult/real.csv"
    test_path = BASELINE / "synthetic/adult/test.csv"
    real = pd.read_csv(real_path)
    test = pd.read_csv(test_path)
    digest = sha256()
    with args.checkpoint.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    default_report = QualityReport()
    artifact = {
        "checkpoint": args.checkpoint.name, "checkpoint_sha256": digest.hexdigest(),
        "samples": args.samples, "batch_size": args.batch_size, "seeds": args.seeds,
        "placement_seed": args.placement_seed,
        "device": str(device), "threads": args.threads, "platform": platform.platform(),
        "processor": platform.processor(), "python": platform.python_version(),
        "gpu": torch.cuda.get_device_name(device) if device.type == "cuda" else None,
        "cuda_runtime": torch.version.cuda if device.type == "cuda" else None,
        "policy_order": list(policies),
        "versions": {package: version(package) for package in ("torch", "numpy", "pandas", "sdmetrics", "scikit-learn", "xgboost")},
        "trend_thresholds": {
            "default": {"correlation": default_report.real_correlation_threshold,
                        "association": default_report.real_association_threshold},
            "all_pairs": {"correlation": 0, "association": 0},
        },
        "policies": {
            name: {"steps": steps,
                   "correction_indices": sorted(indices) if indices is not None else list(range(1, steps))}
            for name, (steps, indices) in policies.items()
        },
        "runs": [],
    }
    if args.resume:
        saved = json.loads(args.output.read_text(encoding="utf-8"))
        mismatched = [key for key in artifact if key != "runs" and saved.get(key) != artifact[key]]
        if mismatched:
            parser.error(f"Cannot resume with changed parameters: {', '.join(mismatched)}")
        artifact["runs"] = saved["runs"]
        for run in artifact["runs"]:
            if run["status"] == "running":
                run.update(status="failed", error="Interrupted before the result was saved")
    complete = {(run["seed"], run["policy"]) for run in artifact["runs"] if run["status"] == "ok"}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    save_progress(args.output, artifact)
    calls = []
    hook = model.register_forward_hook(lambda *_: calls.append(1))
    try:
        model_sample = diffusion.sample
        with redirect_stdout(io.StringIO()):
            model_sample(min(args.batch_size, args.samples))
            tail = args.samples % args.batch_size
            if device.type == "cuda" and args.samples > args.batch_size and tail:
                model_sample(tail)
        for seed in args.seeds:
            order = list(policies)
            random.Random(seed).shuffle(order)
            for position, policy in enumerate(order, start=1):
                if (seed, policy) in complete:
                    continue
                steps, correction = policies[policy]
                indices = artifact["policies"][policy]["correction_indices"]
                expected_nfe = steps + len(indices)
                diffusion.num_timesteps = steps
                torch.manual_seed(seed)
                calls.clear()
                run = {
                    "seed": seed, "policy": policy, "execution_position": position,
                    "steps": steps, "correction_indices": indices,
                    "expected_nfe_per_batch": expected_nfe, "status": "running",
                }
                artifact["runs"].append(run)
                save_progress(args.output, artifact)
                try:
                    batches = []
                    if device.type == "cuda":
                        torch.cuda.synchronize(device)
                    start = perf_counter()
                    for offset in range(0, args.samples, args.batch_size):
                        size = min(args.batch_size, args.samples - offset)
                        before = len(calls)
                        batches.append(model_sample(size, correction_steps=correction))
                        observed = len(calls) - before
                        run["nfe_per_batch"] = observed
                        if observed != expected_nfe:
                            raise RuntimeError(f"Expected {expected_nfe} denoiser calls, observed {observed}")
                    if device.type == "cuda":
                        torch.cuda.synchronize(device)
                    run["sampling_seconds"] = perf_counter() - start
                    sample = torch.cat(batches)
                    run["rows"] = len(sample)
                    if len(sample) != args.samples or not torch.isfinite(sample).all():
                        raise RuntimeError("Sampler generated an incorrect number of rows or non-finite data")
                    num, cat, target = split_num_cat_target(
                        sample, info, dataset.num_inverse, dataset.int_inverse, dataset.cat_inverse
                    )
                    synthetic = recover_data(num, cat, target, info)
                    synthetic.rename(columns={int(k): v for k, v in info["idx_name_mapping"].items()}, inplace=True)
                    scores = density_errors(real, synthetic, info)
                    scores["xgb_auroc"] = downstream_auc(synthetic, test, info, args.threads)
                    if not all(np.isfinite(scores[metric]) for metric in METRICS[1:]):
                        raise RuntimeError("At least one evaluation metric is non-finite")
                    run.update(scores, status="ok")
                    complete.add((seed, policy))
                except (Exception, KeyboardInterrupt) as exc:
                    run.update(status="failed", error=f"{type(exc).__name__}: {exc}")
                    if isinstance(exc, KeyboardInterrupt):
                        raise
                finally:
                    run["total_nfe"] = len(calls)
                    save_progress(args.output, artifact)
                print(json.dumps(run), flush=True)
    finally:
        hook.remove()
    if len(complete) != len(policies) * len(args.seeds):
        raise SystemExit("Some draws failed. See the JSON and CSV for their recorded errors.")


if __name__ == "__main__":
    main()
