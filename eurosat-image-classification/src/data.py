"""Loading and auditing the official geographically separated EuroSAT splits."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import torch
from torch.utils.data import DataLoader, Dataset

from .preprocessing import RGB_BANDS, preprocess_image

SPLITS = ("train", "val", "test")


def load_eurosat_splits(
    root: str | Path,
    download: bool = True,
    checksum: bool = True,
) -> dict[str, Dataset]:
    """Load official EuroSATSpatial splits, reading B04, B03, B02 ONLY.

    A multi-band archive is still downloaded by TorchGeo. No random split is
    made here and the split manifests must not be changed.
    """
    from torchgeo.datasets import EuroSATSpatial

    root = Path(root).expanduser()
    root.mkdir(parents=True, exist_ok=True)
    datasets: dict[str, Dataset] = {}
    for split in SPLITS:
        datasets[split] = EuroSATSpatial(
            root=str(root), split=split, bands=RGB_BANDS,
            download=download, checksum=checksum,
        )
    return datasets


def _get_samples(dataset: Dataset) -> list[tuple[str, int]]:
    samples = getattr(dataset, "samples", None)
    if samples is None:
        raise AttributeError("Expected TorchGeo/ImageFolder .samples for split audit")
    return [(str(path), int(label)) for path, label in samples]


def get_class_distribution(dataset: Dataset) -> dict[int, int]:
    """Count labels from filenames/metadata without reading image pixels."""
    counts = Counter(label for _, label in _get_samples(dataset))
    return dict(sorted(counts.items()))


def check_split_overlap(datasets: dict[str, Dataset]) -> dict[str, Any]:
    """Verify the three official filename lists do not share image identities."""
    names: dict[str, set[str]] = {}
    for split in SPLITS:
        samples = _get_samples(datasets[split])
        identities = [Path(path).name for path, _ in samples]
        if len(set(identities)) != len(identities):
            raise AssertionError(f"Duplicate filename inside {split} split")
        names[split] = set(identities)
    overlap = {
        "train_val": len(names["train"] & names["val"]),
        "train_test": len(names["train"] & names["test"]),
        "val_test": len(names["val"] & names["test"]),
    }
    if any(overlap.values()):
        raise AssertionError(f"Overlapping image filenames across splits: {overlap}")
    return {
        "counts": {split: len(names[split]) for split in SPLITS},
        "total_unique_images": len(set.union(*names.values())),
        "overlap": overlap,
        "split_method": "TorchGeo EuroSATSpatial official longitude-based manifests",
    }


def inspect_dataset(dataset: Dataset, probe_count: int = 8) -> dict[str, Any]:
    """Inspect representative samples for shape, dtype, labels, and NaNs."""
    if len(dataset) == 0:
        raise ValueError("Empty dataset")
    n = min(probe_count, len(dataset))
    indices = torch.linspace(0, len(dataset) - 1, steps=n).long().tolist()
    first_image = None
    observed_min, observed_max = float("inf"), -float("inf")
    observed_labels: set[int] = set()
    for index in indices:
        sample = dataset[index]
        image = sample["image"]
        label = int(sample["label"])
        if image.ndim != 3 or tuple(image.shape) != (3, 64, 64):
            raise AssertionError(f"Unexpected image shape: {tuple(image.shape)}")
        if not torch.isfinite(image).all().item():
            raise AssertionError(f"Non-finite image data at index {index}")
        if not (0 <= label < 10):
            raise AssertionError(f"Unexpected label: {label}")
        first_image = image
        observed_min = min(observed_min, float(image.min()))
        observed_max = max(observed_max, float(image.max()))
        observed_labels.add(label)
    return {
        "total_images": len(dataset),
        "sampled_images_checked": len(indices),
        "image_shape": list(first_image.shape),
        "image_dtype": str(first_image.dtype),
        "observed_min": observed_min,
        "observed_max": observed_max,
        "observed_labels": sorted(observed_labels),
    }


class PreprocessedDataset(Dataset):
    """Read raw RGB from TorchGeo, apply the SAME train-derived stats to a split."""

    def __init__(self, base: Dataset, color_mode: str, stats: dict[str, Any]):
        self.base, self.color_mode, self.stats = base, color_mode, stats

    def __len__(self) -> int:
        return len(self.base)

    def __getitem__(self, index: int) -> dict[str, torch.Tensor]:
        sample = self.base[index]
        image = preprocess_image(sample["image"], self.color_mode, self.stats)
        return {"image": image, "label": sample["label"]}


def create_dataloaders(
    datasets: dict[str, Dataset],
    stats: dict[str, Any],
    color_mode: str,
    batch_size: int = 64,
    num_workers: int = 0,
    seed: int = 42,
) -> dict[str, DataLoader]:
    """Shuffle TRAIN only; keep the validation/test order stable."""
    g = torch.Generator().manual_seed(seed)
    return {
        split: DataLoader(
            PreprocessedDataset(datasets[split], color_mode, stats),
            batch_size=batch_size,
            shuffle=(split == "train"),
            num_workers=num_workers,
            generator=g if split == "train" else None,
            pin_memory=torch.cuda.is_available(),
        )
        for split in SPLITS
    }
