"""Checkpoint diagnostics and an isolated nonuniform-grid adapter."""
from contextlib import contextmanager

import numpy as np
import torch
from tabdiff.models.unified_ctime_diffusion import S_churn, S_min, S_max


def grid(steps, exponent, device):
    return torch.linspace(0, 1, steps, device=device, dtype=torch.float32)[:, None].pow(exponent)


def sample_grid(diffusion, rows, exponent):
    """Reuse edm_update, with both schedules evaluated at the alternate times."""
    t = grid(diffusion.num_timesteps, exponent, diffusion.device)
    num = diffusion.num_schedule.total_noise(t)
    cat = diffusion.cat_schedule.total_noise(t)
    num_next = torch.cat((torch.zeros_like(num[:1]), num[:-1]))
    cat_next = torch.cat((torch.zeros_like(cat[:1]), cat[:-1]))
    gamma = min(S_churn / len(t), np.sqrt(2) - 1) * (S_min <= num) * (num <= S_max)
    num_hat = num + gamma * num
    t_hat = diffusion.num_schedule.inverse_to_t(num_hat).amin(dim=-1, keepdim=True)
    # Preserve the released sampler's global zero-gamma check and endpoint handling.
    zero_gamma = (gamma == 0).any()
    t_hat[zero_gamma] = t[zero_gamma]
    outside = (t_hat > 1).squeeze(-1)
    num_hat[outside] = num[outside]
    t_hat[outside] = t[outside]
    cat_hat = diffusion.cat_schedule.total_noise(t_hat)

    z_num = torch.randn((rows, diffusion.num_numerical_features), device=diffusion.device) * num[-1]
    z_cat = diffusion._sample_masked_prior(rows, len(diffusion.num_classes))
    for i in reversed(range(len(t))):
        z_num, z_cat, _ = diffusion.edm_update(
            z_num, z_cat, i, t[i], t[i - 1] if i else None, t_hat[i],
            num[i], num_next[i], num_hat[i], cat[i], cat_next[i], cat_hat[i],
        )
    if not torch.all(z_cat < diffusion.mask_index):
        raise RuntimeError("Nonuniform sampler returned masked categories")
    return torch.cat((z_num, z_cat), dim=1).cpu()


@contextmanager
def observe_updates(diffusion, capture):
    """Observe the real sampler's two denoiser calls and returned state."""
    original = diffusion.edm_update
    calls = []

    def remember(_model, args, kwargs, output):
        calls.append((args[0], kwargs["sigma"][0], output[0]))

    def update(*args, **kwargs):
        calls.clear()
        result = original(*args, **kwargs)
        i = args[2]
        if i:
            if len(calls) != 2:
                raise RuntimeError(f"Expected two evaluations at interval {i}")
            (perturbed, sigma_hat, first), (euler, sigma_next, second) = calls
            capture(i, args[3], args[5], args[6], args[7], args[8], euler, result[0],
                    (perturbed - first) / sigma_hat, (euler - second) / sigma_next)
        return result

    handle = diffusion._denoise_fn.register_forward_hook(remember, with_kwargs=True)
    diffusion.edm_update = update
    try:
        yield
    finally:
        del diffusion.edm_update
        handle.remove()

