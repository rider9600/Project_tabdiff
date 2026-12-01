# TabDiff study and viva guide

Read Sections 1–4 in order, then answer the questions aloud without consulting the answers. The two derivations worth rehearsing on a board are conditional Tweedie and the angular midpoint remainder. Keep a short version of the Adult and T-Drive findings ready.

## 1. The original paper in logical order

1. **Model one row.** Learn a distribution over numerical and categorical columns. Treat the target as a feature when generating an entire clean row. A fixed schema supplies the number and type of columns. Imputation conditions on known coordinates.
2. **Choose forward kernels by type.** Numerical values retain the clean signal and gain Gaussian variance. Categories either retain their identity or enter an absorbing mask. The kernels factorize given the clean row and time. Averaging over correlated clean rows induces dependence in the noisy joint law.
3. **Learn schedules.** A shared time serves both types. Each numerical feature learns a positive power-mean exponent $\rho_i$. Each categorical feature learns its masking exponent $k_j$. Their endpoints are shared within each type and their rates can differ.
4. **Predict clean quantities jointly.** The released architecture tokenizes columns, encodes them with attention, uses a time-conditioned MLP, and decodes to numerical predictions and categorical logits. Numerical EDM weighting and masked categorical cross-entropy train the shared model and the schedules.
5. **Sample from high noise.** Start near Gaussian noise numerically and from all masks categorically. Each step optionally churns to higher noise, calls the denoiser, advances numbers by Euler (with a Heun correction where enabled), and samples the discrete reverse transition. The target-only guidance model is relevant to the paper's imputation experiments.
6. **Evaluate several aspects.** Shape uses marginal comparisons. Trend uses pairwise statistics. Utility tests how well synthetic training data transfer to a real test set. Proximity and coverage answer narrower questions. The paper reports results on seven datasets, whereas our independent reproduction covers Adult unconditional synthesis.

Primary sources: [TabDiff](https://arxiv.org/abs/2410.20626), [EDM](https://arxiv.org/abs/2206.00364), [masked diffusion](https://proceedings.neurips.cc/paper_files/paper/2024/hash/eb0b13cc515724ab8015bc978fdde0ad-Abstract.html), and [Tweedie's formula](https://doi.org/10.1198/jasa.2011.tm11181).

## 2. Derivations to rehearse

### VE corruption and schedules

For numerical coordinate $i$, write $Y_{t,i}=X_{0,i}+\sigma_i(t)\epsilon_i$. A zero-drift SDE $dY_i=g_i(t)dW_i$ accumulates variance $\int g_i^2\,dt$. Choosing $g_i^2=(\sigma_i^2)'$ gives the increasing variance schedule. A nonzero $\sigma_{\min}$ is a small initial perturbation. The power-mean schedule interpolates between $\sigma_{\min}^{1/\rho_i}$ and $\sigma_{\max}^{1/\rho_i}$ before raising to $\rho_i$.

Let $\alpha_j(t)$ be categorical survival. The ideal schedule is $1-t^{k_j}$. The code bounds the mask probability near both endpoints. If $\tau$ is absorption time, already masked at $t$ means $\tau\le t$. Revealed at the earlier $s$ means $s<\tau\le t$. Their probability ratio is
\[
r_j(s,t)=\frac{\alpha_j(s)-\alpha_j(t)}{1-\alpha_j(t)}.
\]
The complement stays masked. Replacing the unknown clean class with its learned conditional probabilities yields the sampled reverse kernel. With $s=t-\Delta$, the coefficient of $\Delta$ is $-\alpha'_j/(1-\alpha_j)$, the time weight in the masked loss.

### Conditional Tweedie and probability flow

At fixed noisy categorical state $c$, the numerical density is
\[
p_t(y\mid c)=\int \mathcal{N}(y;x,\Sigma_t)\,p_t(x\mid c)\,dx.
\]
Here $x$ is the clean numerical row. Differentiate the Gaussian with respect to $y$. Divide by $p_t(y\mid c)$ to convert the integral into a posterior conditional expectation:
\[
\nabla_y\log p_t(y\mid c)=\Sigma_t^{-1}(\mathbb E[X_0^n\mid y,c]-y).
\]
VE probability flow for the numerical part is $-\dot\Sigma_t\nabla_y\log p_t/2$. Using $(\sigma_i^2)'=2\sigma_i\dot\sigma_i$ for the derivative of the variance gives $\dot y_i=\dot\sigma_i(y_i-D_i)/\sigma_i$. This derivation conditions on noisy categories and provides the numerical drift used within the mixed update. The categorical process still evolves by discrete transitions.

### EDM and Euler–Heun

Under reference variance $\sigma_d^2$ and independent noise variance $\sigma^2$, the input has variance $v=\sigma_d^2+\sigma^2$. Thus $c_{\rm in}=1/\sqrt{v}$. The least-squares linear skip coefficient is $\operatorname{Cov}(X_0,Y)/\operatorname{Var}(Y)=\sigma_d^2/v$. The residual standard deviation is $c_{\rm out}=\sigma\sigma_d/\sqrt{v}$. Predicting a normalized residual is equivalent to clean-space MSE with weight $c_{\rm out}^{-2}$. The variance assumption motivates scaling coefficients. Actual noise-conditioned regressions can be nonlinear.

After churn, compute $d_i=(\hat y_i-D_i)/\hat\sigma_i$. With $\Delta\sigma_i=\sigma_i(s)-\hat\sigma_i$, Euler returns $y_i^E=\hat y_i+\Delta\sigma_i d_i$. Heun computes the slope at $y^E$ and averages the slopes. The second model call reuses the pre-unmask categorical context from the first call. At the terminal zero-noise destination, use Euler. The first call supplies categorical probabilities on every step.

### The project's angular bound

Normalize by the EDM input scale. With $\phi=\arctan(\sigma/\sigma_d)$, the normalized signal and noise coefficients are $\cos\phi$ and $\sin\phi$. Set $u=\log(\sigma/\sigma_d)$ to get
\[
\phi'(u)=\frac{e^u}{1+e^{2u}}=\tfrac12\operatorname{sech}u.
\]
For endpoints $a,b$, set $m=(a+b)/2$. Integrate the Taylor expansion of $\phi'(m+v)$ over the interval. The linear term integrates to zero. Since $\phi'''(u)=\operatorname{sech}(u)(1-2\operatorname{sech}^2(u))/2$ and $|\phi'''|\le1/2$,
\[
\left|\phi(b)-\phi(a)-\phi'(m)(b-a)\right|\le |b-a|^3/48.
\]
The implemented RMS score is twice the midpoint estimate across columns. The bound is for angular approximation. A deterministic local Heun correction depends on $\partial_t F+J_FF$ along the state path, and the stochastic mixed sampler has more sources of error. Quality preservation and global solver order remain open.

## 3. What our implementation changes

- **Adult extension.** The gate in the baseline sampler enables the second numerical call at selected nonterminal indices from [the schedule rule](../extensions/fast_sampler.py). It retains numerical Euler updates and categorical unmasking opportunities on every grid point. Churn stays enabled. Changed numerical states can still change later categorical draws.
- **NFE accounting.** For $T$ predictor steps and $b$ optional corrections, one batch uses $T+b$ calls. Full Heun at 25, 38 and 50 steps uses 49, 75 and 99. Euler 50 uses 50. A budgeted 50-step draw uses 75. A 32,561-row table uses 16 batches of at most 2,048 rows, so the corresponding totals are 784, 800, 1,200 and 1,584.
- **T-Drive extension.** Map-matched road segments become 300 binary categorical columns. Counts from outgoing and incoming incidence matrices flag branches, component boundaries, and candidate bridges. A baseline remask probability $m_e$ becomes $m_e+(1-m_e)\lambda F_e$. The trained denoiser can revisit those values. This modification has no balance or exact-distribution guarantee. Read [Abhay's report](https://github.com/rider9600/Project_tabdiff/blob/Abhay/docs/report/main.tex) and [published aggregates](../results/tdrive_k300/published_aggregates.json).
- **Established theory and project contributions.** The forward kernels, Tweedie identity, EDM and Euler–Heun predate this project. The project's contributions are the correction gate and ranking, a bound for its angular surrogate, the Adult comparisons, and the road representation with graph-aware remasking and its evaluation.

## 4. Interpret the evidence

| Evidence | What to say |
| --- | --- |
| Published Adult and local reproduction | The paper reports 0.63% Shape, 1.49% Trend and 0.912 AUROC at 50 steps. Our archived regular run gives 0.76%, 1.46% and 0.9135. Local coverage and DCR protocols differ. |
| CPU, 24 draws | Eight policies, seeds 101/202/303, 2,048 rows each. Schedule has lower mean Shape and both Trend errors than uniform and random placement. Mean runtime is 36.62 s versus 41.87 s for Full Heun 50. The random placement mask is fixed across the three draws. |
| GPU, 18 draws | Six policies, seeds 401/502/603, 32,561 rows each. Same regular epoch-8000 checkpoint. Schedule takes 28.94 s versus 35.63 s for Full Heun 50, an 18.8% reduction. The NFE reduction is 24.24%. Both Trend errors rise by less than 0.02 percentage points in the mean. |
| GPU, 49-call control | Full Heun 25 takes 17.66 s. Schedule lowers default Trend by 0.218 percentage points on average and on all three seeds, with higher Shape error and 11.29 s additional time. All-pair Trend and AUROC differences have mixed signs. |
| GPU, 75-call controls | Versus central, schedule improves Shape and all-pair Trend on all three seeds, by small amounts. Full Heun 38 is faster and has the best mean all-pair Trend and AUROC. Schedule has better mean default Trend than Full Heun 38. Changing grid length also changes numerical discretization and churn. |
| Published T-Drive | Graph remask 87.00%, random 62.60%, default 61.03% drivable. Graph mean length falls from 3.858 to 2.566 segments and road-use Spearman from 0.814 to 0.519. Markov reaches 100% validity and 92.75% exact training copies. Raw validity alone cannot isolate connectivity improvement. |

Study the [CPU manifest](../results/correction_budget/adult_submission_2026-11-29.json) and [GPU paired summary](../results/correction_budget/adult_gpu_2026-12-01/aggregate/summary.json). The GPU files record CUDA synchronization around sampling. AUROC uses the fixed classifier trained on generated data and evaluated on 16,281 real test rows. Shape and Trend use the real training reference. The three seeds estimate sampling variation for one frozen model. Twenty-three Adult test rows exactly match training rows, a property of the supplied split shared by all policies.

## 5. Viva questions and answers

### 1. What distribution does TabDiff learn?

A joint law over all numerical and categorical columns of a row. There is a common continuous corruption time. Generation draws the entire row, and imputation conditions on an observed subset.

### 2. Why does conditional independence of corruption preserve possible cross-type information?

The forward kernels factorize for a fixed clean row. Integrating their product over a correlated clean distribution gives a mixture of products, which generally does not factorize. Consequently noisy categories can help predict clean numerical values, and conversely.

### 3. How does VE differ from VP corruption?

VE adds noise while leaving the signal coefficient equal to one. A VP formulation also scales the signal and uses a drift to maintain a prescribed variance evolution. It changes the score and sampling equations.

### 4. Why is the numerical variance derivative required in the SDE?

The variance of an Itô integral with deterministic integrand $g_i$ is $\int g_i^2$. Setting $g_i^2=(\sigma_i^2)'$ produces the desired noise variance increments.

### 5. What do the feature-wise exponents learn?

They change how quickly each feature traverses its corruption levels at a common time. Numerical $\rho_i$ changes interpolation curvature and categorical $k_j$ changes survival. The model learns them jointly with the denoiser while keeping the same endpoints within each family.

### 6. Derive the categorical reverse reveal probability.

If a mask is visible at $t$, then absorption happened by $t$, with probability $1-\alpha(t)$. The event that the feature was revealed at earlier $s$ and masked at $t$ has probability $\alpha(s)-\alpha(t)$. Divide the two.

### 7. Why does the categorical cross-entropy use a time weight?

For a small reverse step of size $\Delta$, reveal probability is $[-\alpha'(t)/(1-\alpha(t))]\Delta+O(\Delta^2)$. The continuous-time objective integrates this rate times the masked cross-entropy.

### 8. What quantity does conditional Tweedie estimate?

It relates the noisy numerical score conditioned on the noisy categorical context to the posterior mean of the clean numerical row. Differentiate the Gaussian mixture and divide by its noisy density to obtain the identity.

### 9. Why is the numerical score divided by $\sigma_i^2$?

A Gaussian density with variance $\sigma_i^2$ has log derivative $(x_i-y_i)/\sigma_i^2$. Averaging this derivative with posterior weights yields the same variance factor and a clean posterior mean.

### 10. Where do the EDM coefficients come from?

Normalize the input by its reference standard deviation. The best linear skip coefficient is signal variance divided by total variance. Scale the residual by its standard deviation. The weighted loss has factor $1/c_{\rm out}^2$.

### 11. What does Heun add to Euler?

A second slope evaluation at the predicted endpoint. It replaces the initial slope with the average of initial and predicted endpoint slopes. For a smooth deterministic ODE this achieves local error $O(h^3)$ under standard assumptions.

### 12. Why is the final step Euler?

The endpoint at zero noise would make the predicted-endpoint slope formula divide by zero. This removes one corrector call from full Heun.

### 13. What is churn doing in the original sampler?

It briefly moves to a noisier level, adds the corresponding independent Gaussian increment, and can re-mask decided categories. The sampler then traverses toward the next cleaner state. Its realized trajectory depends on the grid and random draws.

### 14. How can the original TabDiff model perform imputation?

A conditional sampling step refreshes observed context at its corresponding noise level and updates missing columns. Classifier-free guidance combines a joint conditional prediction with an unconditional target-only prediction. The Adult benchmark here generates the entire row.

### 15. Why measure both Trend protocols?

The default report filters pairs using reference thresholds and keeps 13 in these runs. The all-pair report evaluates 105. A method can improve the strongest reference relationships while changing its ranking across all pairs.

### 16. Why is 75 versus 99 NFE not an exact runtime prediction?

NFEs count joint network forward calls. Runtime also includes churn, categorical sampling, tensor preparation, and output transfer. Batch size, hardware and implementation affect the relationship. We compare timings within the same campaign.

### 17. How do you obtain the angular score?

The EDM normalized coefficients have a trigonometric representation with $\phi=\arctan(\sigma/\sigma_d)$. In log ratio $u$, $\phi'=\tfrac12\mathrm{sech}(u)$. Approximate $\Delta\phi$ by interval width times the midpoint derivative, take an RMS across columns, and select the 25 largest intervals.

### 18. Prove the cubic midpoint remainder.

Integrate a first-order Taylor expansion of $\phi'$ about the midpoint. The odd term cancels. The residual is bounded by $\tfrac12\sup|\phi'''|\int_{-|h|/2}^{|h|/2}v^2dv=|h|^3\sup|\phi'''|/24$. The derivative is bounded by $1/2$, yielding $|h|^3/48$.

### 19. What does the angular bound leave open?

It describes approximation of a schedule-derived angle. Local solver error also depends on the learned drift, its derivatives, the realized state and categorical context. The bound alone gives no global stability, trajectory-error, or sample-quality result.

### 20. Is Schedule 50 the best practical Adult policy?

The answer depends on the metric and budget. Relative to Full Heun 50 it saves calls and measured time with small fidelity differences. Full Heun 25 is faster. Full Heun 38 at 75 calls has the highest mean AUROC and best all-pair Trend in the GPU campaign. Schedule has the best mean default Trend among the 75-call GPU policies.

### 21. What does the central comparison establish?

Holding the 50-step grid and 75-call budget fixed isolates the tested placement choice. Schedule has slightly better Shape and all-pair Trend on all three GPU draws. Timing, default Trend and AUROC signs vary, and the selected window is close to central. Three draws from one checkpoint leave transfer uncertain.

### 22. Why is an exact training copy rate different from a formal privacy guarantee?

Exact copies are one overlap statistic. Rare patterns, approximate matches and membership inference are different risks. Sparse binary transactions can collide even across real splits. Differential privacy would require a defined mechanism and quantitative guarantee.

### 23. How is the graph-aware mask computed?

Outgoing and incoming incidence products count decided active edges touching each node. The rule flags branches, boundaries of disconnected pieces and candidate bridges. It adds an extra probability $\lambda$ of remasking a flagged decided entry when it otherwise would remain visible.

### 24. Does 87% validity prove that connectivity improved at comparable path length?

No. Raw validity is $\sum_k P(V\mid K=k)P(K=k)$. The graph sampler changes mean length and we lack the cardinality histograms and conditional rates. Evaluate $K\ge2$, stratify by $K$, standardize with common weights, and compare with length-matched random deletion when permitted.

### 25. What does your sample SD quantify, and what evidence would generalize the claims?

It describes variability across three draws from the same checkpoint. Independent training runs, multiple datasets and hardware, and more paired sampling seeds would address generalization and timing variability. Equivalence would require a justified margin and an appropriate design. T-Drive separately needs an authorized cardinality-controlled analysis.

Use the [slide notes](../presentation/speaker-notes.md) for timing, and the [report source](../report/main.tex) for citations and derivations.
