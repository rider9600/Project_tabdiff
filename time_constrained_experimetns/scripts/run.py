"""Run the supplementary Adult sampling experiments from the existing checkpoint."""
import argparse
from contextlib import nullcontext
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import pickle
import random
import sys
from time import perf_counter, time_ns

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
os.environ["MPLCONFIGDIR"] = str(HERE / ".cache" / "matplotlib")

from experiments.benchmark_correction import (
    BASELINE, Model, TabDiffDataset, UniModMLP, UnifiedCtimeDiffusion,
    correction_policies, density_errors, downstream_auc, crossover_correction_steps,
    recover_data, split_num_cat_target,
)
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
import torch
from sampler_extensions.diagnostics import grid, observe_updates, sample_grid


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temp.replace(path)


def load_checkpoint(checkpoint, device, expected_hash):
    with checkpoint.open("rb") as stream:
        digest = sha256(stream.read()).hexdigest()
    if digest != expected_hash:
        raise ValueError(f"Unexpected checkpoint SHA-256: {digest}")
    with checkpoint.with_name("config.pkl").open("rb") as stream:
        config = pickle.load(stream)
    state = torch.load(checkpoint, map_location=device, weights_only=True)
    return config, state


def rank(score, count=25):
    return frozenset(i + 1 for i in score.argsort(descending=True, stable=True).tolist()[:count])


def diagnose(config, state, campaign):
    from tabdiff.models.noise_schedule import PowerMeanNoise_PerColumn, LogLinearNoise_PerColumn

    settings = config["diffusion_params"]
    num_state, cat_state = state["num_schedule"], state["cat_schedule"]
    num = PowerMeanNoise_PerColumn(len(num_state["rho_raw"]), **settings["noise_schedule_params"])
    cat = LogLinearNoise_PerColumn(len(cat_state["k_raw"]), **settings["noise_schedule_params"])
    num.load_state_dict(num_state)
    cat.load_state_dict(cat_state)
    sigma_data = settings["edm_params"]["sigma_data"]
    sigma = num.total_noise(grid(50, 1, "cpu"))
    u = (sigma / sigma_data).log()
    delta = u.diff(dim=0)
    weight = ((u[:-1] + u[1:]) / 2).cosh().reciprocal()

    def rms(value):
        return value.square().mean(dim=1).sqrt()

    def midpoint():
        return rms(delta * weight)

    def exact():
        angle = (sigma.double() / sigma_data).atan()
        return 2 * rms(angle.diff(dim=0))

    timing = {}
    for function in (midpoint, exact):
        for _ in range(30):
            function()
        timings = []
        for _ in range(7):
            start = perf_counter()
            for _ in range(2000):
                function()
            timings.append((perf_counter() - start) * 500)
        timing[function.__name__ + "_microseconds"] = float(np.median(timings))

    approx, accurate = midpoint(), exact()
    # Evaluate the mathematical bound with both formulas at the same precision.
    u64 = (sigma.double() / sigma_data).log()
    delta64 = u64.diff(dim=0)
    midpoint64 = rms(delta64 / ((u64[1:] + u64[:-1]) / 2).cosh())
    bound = rms(delta64.abs().pow(3)) / 24
    if not torch.all((accurate - midpoint64).abs() <= bound + 1e-14):
        raise RuntimeError("Unexpected violation of the midpoint bound")
    scores = {"angular": approx, "exact": accurate, "log_change": rms(delta), "proximity": rms(weight)}
    placements = {name: rank(score) for name, score in scores.items()}
    placements.update(
        central=frozenset(range(13, 38)),
        uniform=frozenset(range(1, 50, 2)),
        random=frozenset(random.Random(campaign["placement_seed"]).sample(range(1, 50), 25)),
        first_reverse=frozenset(range(25, 50)),
        last_reverse=frozenset(range(1, 26)),
    )
    data = pd.DataFrame({"interval": np.arange(1, 50), "time": grid(50, 1, "cpu")[1:, 0].numpy(),
                         **{name: score.numpy() for name, score in scores.items()}})
    data["abs_error"] = (accurate - approx).abs().numpy()
    data["relative_error"] = data.abs_error / data.exact
    data["float64_abs_error"] = (accurate - midpoint64).abs().numpy()
    data["midpoint_bound_twice_rms"] = bound.numpy()
    for j in range(sigma.shape[1]):
        data[f"sigma_start_column_{j}"] = sigma[1:, j].numpy()
        data[f"sigma_end_column_{j}"] = sigma[:-1, j].numpy()
    descriptor = {
        "checkpoint_sha256": campaign["checkpoint_sha256"], "sigma_data": sigma_data,
        "numerical_dimensions": len(num_state["rho_raw"]), "categorical_dimensions_including_target": len(cat_state["k_raw"]),
        "rho_raw": num_state["rho_raw"].tolist(), "rho": num.rho().tolist(),
        "k_raw": cat_state["k_raw"].tolist(), "k": cat.k().tolist(),
        "sampler_params": settings["sampler_params"],
        "spearman": float(spearmanr(data.angular, data.exact).statistic),
        "top25_overlap": len(placements["angular"] & placements["exact"]),
        "identical_ranking": torch.equal(approx.argsort(descending=True), accurate.argsort(descending=True)),
        "max_abs_error": float(data.abs_error.max()),
        "max_relative_error": float(data.relative_error.max()),
        "max_theoretical_bound": float(bound.max()), **timing,
        "angular_scores": approx.tolist(),
        "placement_seed": campaign["placement_seed"],
        "placements": {name: sorted(indices) for name, indices in placements.items()},
        "grids": {str(q): {"time": (t := grid(38, q, "cpu"))[:, 0].tolist(),
                           "sigma_numerical": num.total_noise(t).tolist(),
                           "sigma_categorical": cat.total_noise(t).tolist()}
                  for q in campaign["grid_exponents"]},
    }
    aggregate = HERE / "results/aggregate"
    aggregate.mkdir(parents=True, exist_ok=True)
    data.to_csv(aggregate / "exact_vs_approximate_summary.csv", index=False)
    save_json(aggregate / "schedule.json", descriptor)
    overlaps = pd.DataFrame({a: {b: len(x & y) for b, y in placements.items()}
                             for a, x in placements.items()})
    overlaps.to_csv(aggregate / "placement_overlap.csv", index_label="policy")
    return placements, descriptor


def configure_model(args, config, state, device):
    info = json.loads((args.data / "info.json").read_text())
    dataset = TabDiffDataset("adult", str(args.data), info, **config["data"])
    settings = config["diffusion_params"]
    model = Model(UniModMLP(**config["unimodmlp_params"]), **settings["edm_params"])
    diffusion = UnifiedCtimeDiffusion(dataset.categories, dataset.d_numerical, model, None,
                                     **settings, device=device).to(device).eval()
    model.load_state_dict(state["denoise_fn"])
    diffusion.num_schedule.load_state_dict(state["num_schedule"])
    diffusion.cat_schedule.load_state_dict(state["cat_schedule"])
    if not all(diffusion.sampler_params[key] for key in ("second_order_correction", "stochastic_sampler")):
        raise ValueError("The supplementary campaign requires stochastic Heun")
    return model, diffusion, dataset, info


def policies_for(diffusion, device, classification, campaign, budgets, experiments):
    base = correction_policies(diffusion, campaign["placement_seed"])
    t = grid(50, 1, device)
    sigma = diffusion.num_schedule.total_noise(t)
    log_sigma = (sigma / diffusion.edm_params["sigma_data"]).log()
    exact = rank(2 * (sigma.double().div(diffusion.edm_params["sigma_data"]).atan()
                      .diff(dim=0).square().mean(dim=1)).sqrt())
    original = base["crossover_50"][1]
    placements = dict(classification)
    change = log_sigma.diff(dim=0)
    cross = ((log_sigma[1:] + log_sigma[:-1]) / 2).cosh().reciprocal()
    placements.update(angular=original, exact=exact, log_change=rank(change.square().mean(1).sqrt()),
                      proximity=rank(cross.square().mean(1).sqrt()))
    methods = {}
    if 1 in experiments:
        methods["heun_trace"] = (50, None, 1, True)
    if 2 in experiments:
        methods.update({f"budget_{b}": (50, crossover_correction_steps(diffusion, 50, b), 1, False)
                        for b in budgets})
    if 3 in experiments:
        methods.update({f"placement_{name}": (50, indices, 1, False)
                        for name, indices in placements.items() if name != "exact"})
    if 4 in experiments:
        methods.update({f"grid_{q:g}": (38, None, q, False) for q in campaign["grid_exponents"]})
        methods.update(grid_full50=(50, None, 1, False), grid_selective=(50, original, 1, False))
    if 5 in experiments and exact != original:
        methods["placement_exact"] = (50, exact, 1, False)
    return methods


def frozen_runs(campaign):
    aliases = {"euler_50": ["budget_0"], "crossover_50": ["budget_25", "placement_angular", "grid_selective"],
               "original_50": ["budget_49", "grid_full50"], "central_50": ["placement_central"],
               "fewer_38": ["grid_1"], "full_heun_25": ["full_heun_25"]}
    records = []
    for seed in campaign["seeds"]:
        path = ROOT / f"results/adult/gpu/full_seed_{seed}.json"
        manifest = json.loads(path.read_text())
        expected = {"checkpoint_sha256": campaign["checkpoint_sha256"], "samples": campaign["samples"],
                    "batch_size": campaign["batch_size"], "seeds": [seed], "gpu": "Tesla T4",
                    "threads": campaign["threads"], "placement_seed": campaign["placement_seed"]}
        if any(manifest.get(key) != value for key, value in expected.items()):
            raise ValueError(f"Incompatible frozen GPU manifest: {path}")
        for run in manifest["runs"]:
            indices = manifest["policies"][run["policy"]]["correction_indices"]
            expected_nfe = run["steps"] + len(indices)
            batches = (campaign["samples"] + campaign["batch_size"] - 1) // campaign["batch_size"]
            if (run["status"] != "ok" or run["seed"] != seed or run["rows"] != campaign["samples"]
                    or run["correction_indices"] != indices or run["nfe_per_batch"] != expected_nfe
                    or run["total_nfe"] != batches * expected_nfe):
                raise ValueError(f"Invalid frozen GPU run: {path} / {run['policy']}")
            for method in aliases[run["policy"]]:
                records.append(dict(run, method=method, corrections=len(indices), exponent=1,
                                    source=path.relative_to(ROOT).as_posix(), campaign="gpu_full",
                                    checkpoint_sha256=expected["checkpoint_sha256"], gpu=manifest["gpu"],
                                    batch_size=expected["batch_size"], device=manifest["device"],
                                    categorical_transitions=run["steps"]))
    return records


def reseed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def sync(device):
    if device.type == "cuda":
        torch.cuda.synchronize(device)


def execute(args, campaign, config, state, classification, metadata, device, loading_seconds):
    load_start = perf_counter()
    model, diffusion, dataset, info = configure_model(args, config, state, device)
    load_seconds = loading_seconds + perf_counter() - load_start
    score_start = perf_counter()
    methods = policies_for(diffusion, device, classification, campaign, args.budgets, args.experiments)
    sync(device)
    score_seconds = perf_counter() - score_start
    actual_mask = crossover_correction_steps(diffusion, 50, 25)
    if actual_mask != classification["angular"]:
        raise ValueError("CPU and runtime schedule placements differ")
    real = pd.read_csv(args.reference / "real.csv")
    test = pd.read_csv(args.reference / "test.csv")
    device_info = torch.cuda.get_device_name(device) if device.type == "cuda" else None
    versions = {p: version(p) for p in ("torch", "numpy", "pandas", "sdmetrics", "scikit-learn", "xgboost")}
    reuse = (args.label == "gpu_full" and device_info == "Tesla T4" and
             args.samples == campaign["samples"] and args.batch_size == campaign["batch_size"])
    if args.label == "gpu_full":
        reference_manifest = json.loads((ROOT / "results/adult/gpu/full_seed_401.json").read_text())
        if not reuse or versions != reference_manifest["versions"] or args.threads != campaign["threads"]:
            raise ValueError("gpu_full requires matching Tesla T4, rows, batches, threads and package versions")
        if not set(args.seeds).issubset(campaign["seeds"]):
            raise ValueError("gpu_full requires the frozen campaign seeds")
    frozen = {(item["seed"], item["method"]): item for item in frozen_runs(campaign)} if reuse else {}
    raw = HERE / "results/raw" / args.label
    metadata.update(device=str(device), gpu=device_info, versions=versions, threads=args.threads,
                    checkpoint_load_seconds=load_seconds, score_computation_seconds=score_seconds)
    save_json(raw / "environment.json", metadata)

    # Confirm the alternate-grid adapter exactly reproduces the released uniform sampler.
    diffusion.num_timesteps = 38
    reseed(17)
    reference = diffusion.sample(8)
    reseed(17)
    if not torch.equal(reference, sample_grid(diffusion, 8, 1)):
        raise RuntimeError("Uniform-grid parity check failed")
    diffusion.num_timesteps = 50
    for size in sorted({min(args.samples, args.batch_size), args.samples % args.batch_size} - {0}):
        diffusion.sample(size)

    total_calls = 0
    def count_call(*_):
        nonlocal total_calls
        total_calls += 1


    spent_sampling = 0.0
    failed = 0
    hook = model.register_forward_hook(count_call)
    try:
        for seed in args.seeds:
            order = list(methods)
            random.Random(seed).shuffle(order)
            for name in order:
                steps, correction, exponent, trace = methods[name]
                indices = sorted(correction) if correction is not None else list(range(1, steps))
                path = raw / f"{seed}-{name}.json"
                expected = dict(campaign=args.label, method=name, seed=seed, steps=steps, exponent=exponent,
                                rows=args.samples, batch_size=args.batch_size, corrections=len(indices),
                                correction_indices=indices, categorical_transitions=steps, gpu=device_info,
                                device=str(device), threads=args.threads, versions=versions,
                                checkpoint_sha256=campaign["checkpoint_sha256"],
                                selection_seed=campaign["placement_seed"] if name == "placement_random" else None)
                if path.exists():
                    previous = json.loads(path.read_text())
                    if any(previous.get(key) != val for key, val in expected.items()):
                        raise ValueError(f"Existing run settings differ: {path}")
                    if previous["status"] == "ok":
                        continue
                if (seed, name) in frozen and frozen[(seed, name)]["correction_indices"] == indices:
                    continue
                print(f"{args.label}: seed {seed}, {name}", flush=True)
                record = dict(expected, status="running", source="new", expected_nfe_per_batch=steps + len(indices),
                              checkpoint_load_seconds=load_seconds, score_computation_seconds=score_seconds)
                save_json(path, record)
                try:
                    diffusion.num_timesteps = steps
                    reseed(seed)
                    batches, batch_trace = [], []
                    sums = np.zeros((50, dataset.d_numerical), dtype=np.float64)

                    def capture(i, t, th, num, nxt, hat, euler, heun, first, second):
                        batch_trace.append((i, t, th, num, nxt, hat, euler, heun, first, second))

                    total_calls = 0
                    sampling_seconds = 0.0
                    instrumentation_seconds = 0.0
                    observer = observe_updates(diffusion, capture) if trace else nullcontext()
                    with observer:
                        for batch, offset in enumerate(range(0, args.samples, args.batch_size)):
                            size = min(args.batch_size, args.samples - offset)
                            before = total_calls
                            sync(device)
                            start = perf_counter()
                            sampled = (diffusion.sample(size, correction_steps=correction) if exponent == 1 else
                                       sample_grid(diffusion, size, exponent))
                            sync(device)
                            sampling_seconds += perf_counter() - start
                            if total_calls - before != record["expected_nfe_per_batch"]:
                                raise RuntimeError("Measured NFE does not match the sampling policy")
                            if trace:
                                trace_start = perf_counter()
                                keys = ("time", "time_churn", "sigma_current", "sigma_next", "sigma_churn",
                                        "euler", "heun", "first_derivative", "second_derivative")
                                values = {key: torch.stack([row[j] for row in batch_trace]).cpu().numpy()
                                          for j, key in enumerate(keys, start=1)}
                                step_indices = np.array([row[0] for row in batch_trace])
                                difference = values["heun"].astype(np.float64) - values["euler"]
                                sums[step_indices] += np.square(difference).sum(axis=1)
                                np.savez_compressed(raw / f"{seed}-trace-batch-{batch:02d}.npz",
                                                    interval=step_indices,
                                                    angular_score=np.asarray(metadata["angular_scores"])[step_indices - 1],
                                                    **values)
                                batch_trace.clear()
                                instrumentation_seconds += perf_counter() - trace_start
                            batches.append(sampled)
                    spent_sampling += sampling_seconds
                    sample = torch.cat(batches)
                    if len(sample) != args.samples or not torch.isfinite(sample).all():
                        raise RuntimeError("Wrong sample count or non-finite generated value")
                    record.update(nfe_per_batch=record["expected_nfe_per_batch"], total_nfe=total_calls)
                    if trace:
                        record.update(instrumented_sampling_seconds=sampling_seconds,
                                      trace_io_seconds=instrumentation_seconds,
                                      correction_rms=np.sqrt(sums[1:].mean(axis=1) / args.samples).tolist(),
                                      feature_correction_rms=np.sqrt(sums[1:] / args.samples).tolist())
                    else:
                        start = perf_counter()
                        num, cat, target = split_num_cat_target(
                            sample, info, dataset.num_inverse, dataset.int_inverse, dataset.cat_inverse)
                        table = recover_data(num, cat, target, info)
                        table.rename(columns={int(k): v for k, v in info["idx_name_mapping"].items()}, inplace=True)
                        metrics = density_errors(real, table, info)
                        metrics["xgb_auroc"] = downstream_auc(table, test, info, args.threads)
                        record.update(metrics, sampling_seconds=sampling_seconds, evaluation_seconds=perf_counter() - start)
                    record["status"] = "ok"
                except Exception as error:
                    failed += 1
                    record.update(status="failed", error=f"{type(error).__name__}: {error}")
                    print(record["error"], file=sys.stderr, flush=True)
                save_json(path, record)
    finally:
        hook.remove()
        log = HERE / "logs" / f"{args.label}-{time_ns()}.json"
        save_json(log, dict(metadata, new_sampling_seconds=spent_sampling,
                            new_gpu_sampling_seconds=spent_sampling if device.type == "cuda" else 0.0,
                            wall_seconds=perf_counter() - args.start))
    if failed:
        raise SystemExit(f"{failed} draw(s) failed; inspect the raw results and rerun to retry")


@torch.inference_mode()
def main():
    start = perf_counter()
    campaign = json.loads((HERE / "configs/campaign.json").read_text())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--label", default="cpu_pilot")
    parser.add_argument("--experiments", nargs="+", type=int, choices=range(1, 6), default=[1, 2, 3, 4, 5])
    parser.add_argument("--seeds", nargs="+", type=int, default=campaign["seeds"])
    parser.add_argument("--budgets", nargs="+", type=int, choices=range(50), default=campaign["budgets"])
    parser.add_argument("--samples", type=int, default=campaign["samples"])
    parser.add_argument("--batch-size", type=int, default=campaign["batch_size"])
    parser.add_argument("--threads", type=int, default=campaign["threads"])
    parser.add_argument("--checkpoint", type=Path, default=BASELINE / "tabdiff/ckpt/adult/learnable_schedule/model_8000.pt")
    parser.add_argument("--data", type=Path, default=BASELINE / "data/adult")
    parser.add_argument("--reference", type=Path, default=BASELINE / "synthetic/adult")
    parser.add_argument("--schedule-only", action="store_true")
    args = parser.parse_args()
    args.start = start
    if not args.label.replace("_", "").replace("-", "").isalnum():
        parser.error("Use a simple output label")
    if min(args.samples, args.batch_size, args.threads) < 1 or len(set(args.seeds)) != len(args.seeds):
        parser.error("Counts must be positive, and seeds must be distinct")
    device = torch.device(args.device)
    if device.type == "cuda" and not torch.cuda.is_available():
        parser.error("CUDA is unavailable in this Python runtime")
    torch.set_num_threads(args.threads)
    load_start = perf_counter()
    config, state = load_checkpoint(args.checkpoint, "cpu", campaign["checkpoint_sha256"])
    elapsed = perf_counter() - load_start
    placements, metadata = diagnose(config, state, campaign)
    print(f"Exact/midpoint top-25 overlap: {metadata['top25_overlap']}/25", flush=True)
    if not args.schedule_only:
        execute(args, campaign, config, state, placements, metadata, device, elapsed)


if __name__ == "__main__":
    main()




