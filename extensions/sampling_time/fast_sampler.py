"""Select numerical corrector steps using the checkpoint's learned noise schedules."""

import torch


@torch.no_grad()
def crossover_correction_steps(diffusion, steps, budget):
    """Return the nonterminal step indices with the highest crossover scores."""
    if not 0 <= budget < steps:
        raise ValueError("The correction budget must be smaller than the step count")
    if diffusion.num_numerical_features == 0:
        raise ValueError("Numerical correction requires numerical features")

    time = torch.linspace(0, 1, steps, device=diffusion.device)[:, None]
    sigma = diffusion.num_schedule.total_noise(time)
    log_sigma = (sigma / diffusion.edm_params["sigma_data"]).log()
    midpoint = (log_sigma[1:] + log_sigma[:-1]) / 2
    crossover_weight = midpoint.cosh().reciprocal()
    score = ((log_sigma.diff(dim=0) * crossover_weight).square().mean(dim=1)).sqrt()
    ranked = score.argsort(descending=True, stable=True).tolist()
    return frozenset(index + 1 for index in ranked[:budget])
