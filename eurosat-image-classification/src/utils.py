"""Project-wide reproducibility and file utilities."""

from __future__ import annotations

import importlib.metadata
import json
import platform
import random
from pathlib import Path
from typing import Any

import numpy as np
import torch


def set_seed(seed: int = 42) -> None:
    """Seed Python, NumPy and PyTorch for reproducible experiments."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    if hasattr(torch.backends, "cudnn"):
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False


def get_device() -> torch.device:
    """Use CUDA when it is available; otherwise use CPU."""
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def load_config(path: str | Path) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as handle:
        return json.load(handle)


def save_json(data: dict[str, Any], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)


def record_environment(path: str | Path | None = None) -> dict[str, Any]:
    """Capture package versions and hardware, without installing anything."""
    packages = ("torch", "torchgeo", "numpy", "pandas", "matplotlib", "scikit-learn", "rasterio")
    versions: dict[str, str] = {}
    for package in packages:
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = "not installed"

    details: dict[str, Any] = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "device": str(get_device()),
        "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "packages": versions,
    }
    if path is not None:
        save_json(details, path)
    return details
