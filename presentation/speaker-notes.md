# TabDiff presentation speaker notes

The 22 core slides take 30 minutes. Keep the six backup slides for discussion. Times include transitions.

| Segment | Time |
| --- | ---: |
| Opening | 0:40 |
| (a) Motivation | 1:10 |
| (b) Gaps | 1:10 |
| (c) Formulation | 4:15 |
| (d) Algorithm | 2:50 |
| (e) Theory | 3:20 |
| (f) Original and reproduction results | 2:20 |
| (g) Completed extensions | 2:25 |
| (h) New theory and algorithms | 4:40 |
| (i) New experiments and conclusion | 7:10 |
| **Total** | **30:00** |

## 1. TabDiff · 0:40

Introduce the paper and the two project workstreams. Say that Adult tests how to spend denoiser calls, while T-Drive tests whether a road graph can help revise categorical decisions. State that both sampling changes reuse trained weights.

## 2. Two demands on a tabular generator · 1:10

Use Adult income and education as an example of a categorical relationship linked with numerical values. Then illustrate a disconnected road set. Individual road frequencies can look plausible while a particular trip has gaps. Connect those two evaluation questions to the two sampler changes.

## 3. Approaches to mixed-type diffusion · 1:10

Explain the representation choices in the table. TabDDPM works with separate forward kernels on a discrete grid. CoDi connects type-specific models. TabSyn first learns a continuous latent representation. TabDiff keeps explicit feature types with a shared reverse network. The paper's step ablation also changes how often the categorical sampler runs. The road task adds a constraint absent from an ordinary mixed table. Cite Shi et al. and the comparative references in the report.

## 4. Mixed rows and common time · 1:15

Read the product space once. Say what is conditioned on when the forward kernel factorizes. Integrating over a correlated clean row leaves correlations among noisy columns, so the reverse model can use information across types. Distinguish unconditional synthesis from conditioning on observed coordinates.

## 5. Numerical variance-exploding diffusion · 1:30

Start from additive noise. Differentiate the variance to get the squared diffusion coefficient. A common time indexes all columns, with separate learned exponents. Explain the endpoints and why the large-noise Gaussian is an approximation. Mention that numerical preprocessing precedes diffusion.

## 6. Categorical absorbing-mask diffusion · 1:30

Draw a line from time zero to time $t$. A clean category survives up to a random absorption time. Condition on absorption by $t$ and compute the chance it occurred after $s$. That event means the category was still revealed at $s$. The denoiser supplies probabilities over the possible clean values.

## 7. Joint training algorithm · 1:15

Follow the arrows through tokens, encoder, time-conditioned MLP, decoder and heads. Clean rows generate supervised targets for all columns. Both schedule families are learned along with the denoiser. Point out that corruptions differ by type even though the network is shared.

## 8. Stochastic Euler–Heun sampling · 1:35

Describe churn as moving briefly to a noisier state. The first prediction gives both the numerical slope and categorical logits. Euler takes a single slope, and Heun averages that slope with a slope at the Euler prediction. The correction uses the same pre-unmask categorical context. The final step avoids dividing by zero. This is where the extra network call enters.

## 9. Conditional Tweedie identity · 1:45

Fix the noisy categorical state before differentiating. Differentiating the Gaussian gives the factor $\Sigma^{-1}(x-y)$. Divide by the density, identify the conditional posterior with Bayes' rule, then substitute into $\dot y=-\dot\Sigma\nabla\log p/2$. Explain why conditioning is on a noisy category rather than a clean label.

## 10. EDM preconditioning and loss · 1:35

Under a reference signal variance $\sigma_d^2$, divide the input by its standard deviation. The skip coefficient is the best linear estimator in this reference model. Explain residual scaling and why $c_{\rm out}^{-2}$ appears in the weighted error. For categories, the reveal rate weights the masked cross-entropy. Separate reference scaling from the actual empirical variance of a column.

## 11. Published Adult reference and reproduction · 1:15

Quote the paper and regular-checkpoint row first. Mention the EMA row as a stored comparison. The original paper's 25-step Adult result is already close to its 50-step result, so it is important to include a shorter-grid control. Name the metric protocol differences before discussing privacy or coverage.

## 12. Adult benchmark design · 1:05

State 24 CPU draws and 18 GPU draws. Keep dataset, checkpoint, and evaluation fixed within a campaign. The runtime excludes decoding and metric computation. Explain the different Trend pair sets and why AUROC is measured on real test data after training on synthetic rows. The seeds change sampling only.

## 13. Selective numerical correction · 1:15

Point to the gate on the second call. State that retaining 50 steps retains opportunities for categorical updates. Numerical drift changes can still alter later categorical outcomes. Read the selected window and compare it with the central control. Count 50 predictors plus 25 optional corrections.

## 14. T-Drive road transactions · 1:10

Explain how map-matched directed segments become 300 binary categorical features. The taxi-level split keeps taxis disjoint across train and test. A transaction drops traversal order and repeated visits. A single edge is valid, which matters for interpreting the graph sampler.

## 15. Signal–noise angle and step score · 1:35

Divide by the EDM scale and identify cosine and sine weights. Change variable to log noise ratio. Compute $e^u/(1+e^{2u})=1/(2\cosh u)$ on the board or aloud. Show how midpoint derivative times log-noise interval gives a per-column angular change. RMS aggregates features and the factor two has no effect on ranking.

## 16. What the angular bound establishes · 1:35

Integrate the derivative about the midpoint. The odd term cancels and the integrated quadratic term supplies the factor $1/24$. The global derivative bound supplies another factor $1/2$. State exactly what this proves. Heun error depends on the drift and the state, so an angular approximation bound cannot certify sample quality.

## 17. Graph-aware remasking · 1:30

Use the incidence products to count active incoming and outgoing segments. Explain a branch, a boundary of disconnected pieces, and a potential bridge. Interpret the formula as adding a second chance to remask the flagged decided value. At low segment prevalence, a revised value can become off. There is no proof that this preserves the original model distribution or guarantees a path.

## 18. Small-table CPU placement controls · 1:05

Point out that the same-budget uniform and random arms have higher mean Shape and both Trend errors than schedule-based correction on this CPU benchmark. The random mask uses one independent placement seed, reused for all draws. These controls were evaluated only in the small-table campaign.

## 19. Full-table quality versus NFE · 1:25

Start with the default Trend panel. Schedule improves default Trend over Full Heun 25 on all three seeds. Then compare the all-pair panel, where Full Heun 38 has the lowest mean error. Central and schedule sit very close. Error bars are sample SDs across draws. The report gives the corresponding Shape and AUROC plots.

## 20. Full-table T4 sampling time · 1:30

Read the schedule and Full Heun 50 means, 28.94 versus 35.63 seconds. Explain the distinction between 24.24% fewer calls and 18.8% lower sampling time. Full Heun 25 takes 17.66 seconds and has a different quality profile. At 75 NFE, Full Heun 38 takes 26.96 seconds and changes the time grid.

## 21. Published T-Drive test results · 1:40

Give raw validity, then mean cardinality and road-use agreement. Include the Markov copy share and its by-construction path validity. The graph versus random comparison has different realized remasking intensity and different cardinality. Removing empty rows still leaves a gap, but singletons are included. Explain that we need a comparison at equal cardinality before attributing the gain to connectivity.

## 22. What the experiments support · 1:30

Summarize the genuine efficiency result against full 50-step correction and name the competing 75-call control. Summarize the raw validity versus fidelity trade-off in T-Drive. State the one-checkpoint and three-sampling-seed limits. Give credit to both workstreams and finish with the two open scientific questions: transfer of the correction ranking and length-adjusted validity.

## Backup slide notes

| Slide | Topic | Explanation |
| ---: | --- | --- |
| 23 | Absorbing-mask probabilities | Introduce the random mask time, then take a small backward interval to get the reveal rate. |
| 24 | Midpoint remainder | Write the integration limits at $\pm|h|/2$ and integrate $v^2/2$ to get $|h|^3/24$. |
| 25 | Deterministic Heun correction | Expand the endpoint slope in both time and state. Separate the local correction from any claim about the full stochastic sampler. |
| 26 | Measured denoiser calls | Count the terminal Euler step and the 16 batches. Show why fewer than two calls at the final step matter. |
| 27 | Comparing at equal length | Define cardinality strata and explain reweighting on common support. Contrast this with merely removing empty rows. |
| 28 | Viva and references | Keep the cited paper, EDM derivation, and published T-Drive evidence ready. Answer the question first, then name the assumption that limits it. |
