# T-Drive provenance and authorized reuse

The submission uses [published aggregate metrics from commit 1285b9f](https://github.com/rider9600/Project_tabdiff/blob/1285b9f4aa73476ca4e10bc5e202422da9f41009/results/tdrive_k300/evaluation.json). The [T-Drive result folder](../results/tdrive_k300) contains the aggregate summary and LaTeX table. Building the report and slides requires only those published results.

## Authorized cardinality analysis

The analyzer uses the validity and Markov functions from the [audited Abhay commit 956c1ec](https://github.com/rider9600/Project_tabdiff/tree/956c1ecfcada96d5f080a8efdf7d544d735fdd6a). Use a separate authorized checkout at that revision. The analysis reads `train.csv`, `test.csv`, `transactions.parquet`, and `edges.csv`. Sample inputs are the `default`, `random0.1`, and `graph0.1` tables from epoch 750 and seeds 10–12, in CSV or compressed CSV format. Parquet reading requires a pandas-compatible engine such as PyArrow.

```powershell
$tdriveRevision = '956c1ecfcada96d5f080a8efdf7d544d735fdd6a'
$tdriveCheckout = 'path/to/authorized-checkout'
if ((git -C $tdriveCheckout rev-parse HEAD) -ne $tdriveRevision) {
    throw 'The authorized checkout must already be at the pinned revision.'
}
if (git -C $tdriveCheckout status --porcelain -- src/roadtx) {
    throw 'The pinned T-Drive source has local changes.'
}
python experiments/analyze_tdrive_cardinality.py --roadtx-src "$tdriveCheckout/src" --data-dir path/to/data_clean/tabdiff/tdrive_k300 --samples-dir path/to/out/sample/tdrive_k300/e2000 --output workspace/tdrive_cardinality.json
```

The analyzer regenerates the Markov reference with seeds 0–2 and writes aggregate statistics. Keep the row-level inputs and their derivatives in the authorized environment. [T-Drive data policy](https://github.com/rider9600/Project_tabdiff/blob/956c1ecfcada96d5f080a8efdf7d544d735fdd6a/DATA.md#L3-L13)
