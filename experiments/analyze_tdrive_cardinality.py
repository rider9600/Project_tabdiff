"""Evaluate T-Drive path validity at matched cardinality without exporting rows."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd


def read_edges(path, columns):
    frame = pd.read_csv(path, usecols=columns, dtype=str)[columns]
    binary = frame.apply(lambda column: column.str.strip().map({
        "0": False, "0.0": False, "False": False,
        "1": True, "1.0": True, "True": True,
    }))
    if binary.empty or binary.isna().any().any():
        raise ValueError(f"Empty table or missing/non-binary road segment values in {path.name}")
    return binary.to_numpy(dtype=bool)


def summarize(rows, endpoints, classify):
    lengths = rows.sum(axis=1)
    valid = np.array([
        classify([endpoints[j] for j in np.flatnonzero(row)]) == "valid"
        for row in rows
    ], dtype=bool)
    counts = np.bincount(lengths)
    valid_counts = np.bincount(lengths[valid], minlength=len(counts))
    long_rows = lengths >= 2
    return {
        "rows": len(rows),
        "valid_rate": float(valid.mean()),
        "empty_rate": float((lengths == 0).mean()),
        "single_edge_rate": float((lengths == 1).mean()),
        "mean_edges": float(lengths.mean()),
        "valid_and_at_least_two_rate": float((valid & long_rows).mean()),
        "valid_given_at_least_two_rate": float(valid[long_rows].mean()) if long_rows.any() else None,
        "by_cardinality": {
            int(k): {"rows": int(counts[k]), "valid": int(valid_counts[k]),
                     "valid_rate": float(valid_counts[k] / counts[k])}
            for k in np.flatnonzero(counts)
        },
    }


def standardized(reference, left, right):
    """Compare two arms under held-out-length weights on their joint support."""
    ref, a, b = (summary["by_cardinality"] for summary in (reference, left, right))
    support = sorted(ref.keys() & a.keys() & b.keys())
    ref_rows = sum(ref[k]["rows"] for k in support)
    if not ref_rows:
        return {"support": [], "reference_share": 0.0, "left_rate": None,
                "right_rate": None, "left_minus_right": None}
    left_rate = sum(ref[k]["rows"] * a[k]["valid_rate"] for k in support) / ref_rows
    right_rate = sum(ref[k]["rows"] * b[k]["valid_rate"] for k in support) / ref_rows
    return {"support": support, "reference_share": ref_rows / reference["rows"],
            "left_rate": left_rate, "right_rate": right_rate,
            "left_minus_right": left_rate - right_rate}


def random_deletion(default, graph, rng):
    """Match ordered length ranks and sample only deletions, reporting any shortfall."""
    if len(default) != len(graph):
        raise ValueError("Default and graph tables must have the same number of rows")
    lengths = default.sum(axis=1)
    tie_order = rng.permutation(len(default))
    order = tie_order[np.argsort(lengths[tie_order], kind="stable")]
    targets = np.sort(graph.sum(axis=1))
    new_rows = np.zeros_like(default)
    for row, target in zip(order, targets):
        on = np.flatnonzero(default[row])
        kept = rng.choice(on, size=min(len(on), target), replace=False)
        new_rows[row, kept] = True
    return new_rows, int((lengths[order] < targets).sum())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roadtx-src", type=Path, required=True, help="Abhay checkout's src directory")
    parser.add_argument("--data-dir", type=Path, required=True, help="Authorized tdrive_k300 reference directory")
    parser.add_argument("--samples-dir", type=Path, required=True, help="Authorized epoch-750 sample directory")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if any(args.output.resolve().is_relative_to((root / folder).resolve()) for folder in ("results", "archive")):
        parser.error("--output must be outside results/ and archive/ to protect recorded evidence")
    if args.output.exists():
        parser.error("--output must be a new file")
    sys.path.insert(0, str(args.roadtx_src.resolve()))
    from roadtx.baselines import markov
    from roadtx.transactions import classify

    edges = pd.read_csv(args.data_dir / "edges.csv")
    columns = edges["column"].to_list()
    endpoints = list(zip(edges["u"], edges["v"]))
    references = {
        split: summarize(read_edges(args.data_dir / f"{split}.csv", columns), endpoints, classify)
        for split in ("train", "test")
    }
    transactions = pd.read_parquet(args.data_dir / "transactions.parquet", columns=["split", "edges"])
    training_paths = [list(path) for path in transactions.loc[transactions["split"] == "train", "edges"]]
    runs = []
    for seed in (10, 11, 12):
        tables = {}
        for arm in ("default", "graph0.1", "random0.1"):
            path = args.samples_dir / f"{arm}_e750_s{seed}.csv"
            tables[arm] = read_edges(path if path.exists() else path.with_suffix(".csv.gz"), columns)
            if len(tables[arm]) != references["test"]["rows"]:
                raise ValueError(f"{arm} seed {seed} does not match held-out table size")
        deletion_seed = 1000 + seed
        tables["random_deletion"], clipped = random_deletion(
            tables["default"], tables["graph0.1"], np.random.default_rng(deletion_seed)
        )
        markov_seed = seed - 10  # The published evaluator uses Markov seeds 0, 1, 2.
        markov_rows = markov(training_paths, edges, references["test"]["rows"], markov_seed)
        tables["markov"] = markov_rows[columns].eq("1").to_numpy()
        metrics = {arm: summarize(rows, endpoints, classify) for arm, rows in tables.items()}
        runs.append({
            "tabdiff_seed": seed, "markov_seed": markov_seed, "deletion_seed": deletion_seed,
            "random_deletion_rows_short_of_target": clipped,
            "methods": metrics,
            "graph_vs_other_at_held_out_lengths": {
                arm: standardized(references["test"], metrics["graph0.1"], metrics[arm])
                for arm in ("default", "random0.1", "random_deletion", "markov")
            },
        })
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump({"references": references, "runs": runs}, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
