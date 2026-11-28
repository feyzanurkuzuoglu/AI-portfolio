"""Controlled RGB/grayscale transforms and training-only normalization.

Sentinel-2 GeoTIFF pixels are not ordinary 0..255 photos. We scale reflectance
values by a single documented constant and do NOT clip model inputs. The
separate display helper clips values for plots only.
"""

from __future__ import annotations

from typing import Any

import torch
from torch import Tensor
from torch.utils.data import DataLoader, Dataset

RGB_BANDS = ("B04", "B03", "B02")
SCALE_DIVISOR = 10_000.0
GRAY_WEIGHTS = (0.299, 0.587, 0.114)


def scale_image(image: Tensor, divisor: float = SCALE_DIVISOR) -> Tensor:
    """Convert raw Sentinel-2 intensity values to a shared floating-point scale."""
    if divisor <= 0:
        raise ValueError("divisor must be positive")
    return image.to(torch.float32) / divisor


def convert_to_grayscale(rgb: Tensor) -> Tensor:
    """Convert RGB tensor (3,H,W) or (B,3,H,W) to a 1-channel tensor."""
    if rgb.ndim not in (3, 4) or rgb.shape[-3] != 3:
        raise ValueError(f"Expected (...,3,H,W), got {tuple(rgb.shape)}")
    weights = rgb.new_tensor(GRAY_WEIGHTS)
    weights = weights.view(*([1] * (rgb.ndim - 3)), 3, 1, 1)
    return (rgb * weights).sum(dim=-3, keepdim=True)


def _moments(dataset: Dataset, batch_size: int, num_workers: int, divisor: float) -> dict[str, Any]:
    """Compute exact channel moments on train split in ONE streaming pass."""
    loader = DataLoader(dataset, batch_size=batch_size, shuffle=False, num_workers=num_workers)
    sum_values = {"rgb": torch.zeros(3, dtype=torch.float64),
                  "grayscale": torch.zeros(1, dtype=torch.float64)}
    sum_squares = {"rgb": torch.zeros(3, dtype=torch.float64),
                   "grayscale": torch.zeros(1, dtype=torch.float64)}
    pixel_count = 0
    image_count = 0

    for batch in loader:
        rgb = scale_image(batch["image"], divisor=divisor)
        if rgb.ndim != 4 or rgb.shape[1] != 3:
            raise ValueError(f"Expected RGB batch (B,3,H,W), got {tuple(rgb.shape)}")
        if not torch.isfinite(rgb).all().item():
            raise ValueError("Non-finite image values in training data")
        gray = convert_to_grayscale(rgb)
        for name, images in (("rgb", rgb), ("grayscale", gray)):
            images64 = images.to(torch.float64)
            sum_values[name] += images64.sum(dim=(0, 2, 3))
            sum_squares[name] += (images64 ** 2).sum(dim=(0, 2, 3))
        pixel_count += rgb.shape[0] * rgb.shape[2] * rgb.shape[3]
        image_count += rgb.shape[0]

    if pixel_count == 0:
        raise ValueError("Training dataset is empty")
    stats: dict[str, Any] = {
        "scale_divisor": float(divisor),
        "rgb_bands": list(RGB_BANDS),
        "grayscale_weights": list(GRAY_WEIGHTS),
        "num_training_images": image_count,
        "note": "Stats computed on train split only; no clipping of model inputs.",
    }
    for name in ("rgb", "grayscale"):
        mean = sum_values[name] / pixel_count
        variance = torch.clamp(sum_squares[name] / pixel_count - mean**2, min=0)
        std = torch.sqrt(variance)
        if (std < 1e-12).any().item():
            raise ValueError(f"One or more {name} channels have near-zero variance")
        stats[name] = {"mean": mean.tolist(), "std": std.tolist()}
    return stats


def compute_train_statistics(
    train_dataset: Dataset,
    batch_size: int = 64,
    num_workers: int = 0,
    divisor: float = SCALE_DIVISOR,
) -> dict[str, Any]:
    """Use only the TRAIN dataset; returns RGB and grayscale normalization stats."""
    return _moments(train_dataset, batch_size, num_workers, divisor)


def normalize_image(image: Tensor, mean: list[float], std: list[float]) -> Tensor:
    """Normalize a single image (C,H,W); preserves spatial dimensions."""
    if image.ndim != 3 or image.shape[0] != len(mean) or len(std) != len(mean):
        raise ValueError("Image channels, mean, and std must have matching lengths")
    mu = image.new_tensor(mean).view(-1, 1, 1)
    sigma = image.new_tensor(std).view(-1, 1, 1)
    if (sigma <= 0).any().item():
        raise ValueError("Standard deviation must be positive")
    return (image - mu) / sigma


def preprocess_image(image: Tensor, mode: str, stats: dict[str, Any]) -> Tensor:
    """Scale, optionally convert to grayscale, then normalize with TRAIN stats."""
    if mode not in ("rgb", "grayscale"):
        raise ValueError("mode must be 'rgb' or 'grayscale'")
    image = scale_image(image, stats["scale_divisor"])
    if image.ndim != 3 or image.shape[0] != 3:
        raise ValueError(f"Expected raw RGB (3,H,W), got {tuple(image.shape)}")
    if mode == "grayscale":
        image = convert_to_grayscale(image)
    return normalize_image(image, **stats[mode])


def to_display_image(image: Tensor, mode: str = "rgb") -> Any:
    """Return an (H,W,3) or (H,W) NumPy array for visualization ONLY."""
    if image.ndim != 3 or image.shape[0] != 3:
        raise ValueError("Expected raw 3-channel RGB tensor")
    image = (image.to(torch.float32) / 3000.0).clamp(0, 1)
    if mode == "rgb":
        return image.permute(1, 2, 0).cpu().numpy()
    if mode == "grayscale":
        return convert_to_grayscale(image).squeeze(0).cpu().numpy()
    raise ValueError("mode must be 'rgb' or 'grayscale'")
