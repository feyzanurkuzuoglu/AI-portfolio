"""Resumable, lossless RGB cache for TorchGeo EuroSATSpatial.

Read each original GeoTIFF at most once after a successful chunk commit.
Store only selected B04/B03/B02 bands as exact uint16 values. Keep the
original split memberships, labels, filenames, and train-only normalizer.
"""
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch.utils.data import Dataset

RGB_BANDS = ("B04", "B03", "B02")
CHUNK_SIZE = 512


def chunk_spec(dataset: Dataset, split: str, chunk_size: int = CHUNK_SIZE):
    if chunk_size < 1:
        raise ValueError("chunk_size must be >= 1")
    for start in range(0, len(dataset), chunk_size):
        end = min(start + chunk_size, len(dataset))
        yield start, end, f"{split}_{start:06d}_{end:06d}.npz"


def pending_chunks(dataset: Dataset, split: str, cache_root: str | Path,
                   chunk_size: int = CHUNK_SIZE) -> list[str]:
    root = Path(cache_root)
    return [fn for _, _, fn in chunk_spec(dataset, split, chunk_size)
            if not (root / fn).is_file()]


def _verify_chunk(path: Path, dataset: Dataset, start: int, end: int):
    """Read every array (also checks ZIP CRC) and compare file identities."""
    expected_samples = dataset.samples[start:end]
    expected_names = [Path(p).name for p, _ in expected_samples]
    expected_labels = np.asarray([int(y) for _, y in expected_samples], dtype=np.int64)
    with np.load(path, allow_pickle=False) as chunk:
        if set(chunk.files) != {"images", "labels", "names"}:
            raise ValueError(f"Bad cache keys: {path}")
        images, labels, names = (chunk["images"], chunk["labels"], chunk["names"])
        if images.shape != (end - start, 3, 64, 64) or images.dtype != np.uint16:
            raise ValueError(f"Bad cache image format: {path}")
        if labels.shape != (end - start,) or not np.array_equal(labels, expected_labels):
            raise ValueError(f"Cache labels differ from official split: {path}")
        if names.tolist() != expected_names:
            raise ValueError(f"Cache image names differ from official split: {path}")
    return end - start


def make_cache(dataset: Dataset, split: str, cache_root: str | Path,
               chunk_size: int = CHUNK_SIZE, verbose: bool = True) -> dict[str, Any]:
    """Build only missing cache chunks; safe to rerun after Colab disconnects."""
    if tuple(dataset.bands) != RGB_BANDS:
        raise ValueError(f"Expected bands {RGB_BANDS}, found {dataset.bands}")
    if len(dataset.samples) != len(dataset):
        raise ValueError("Dataset samples/length mismatch")
    cache_root = Path(cache_root)
    cache_root.mkdir(parents=True, exist_ok=True)
    totals = {"split": split, "samples": len(dataset), "chunks_created": 0,
              "chunks_reused": 0, "cache_root": str(cache_root)}
    specs = list(chunk_spec(dataset, split, chunk_size))
    for index, (start, end, filename) in enumerate(specs, 1):
        target = cache_root / filename
        if target.exists():
            try:
                _verify_chunk(target, dataset, start, end)
            except Exception as e:
                raise RuntimeError(f"Existing cache chunk invalid: {target} ({e}). "
                                   f"Do not use it; inspect or rename this one file.") from e
            totals["chunks_reused"] += 1
            if verbose:
                print(f"[{split} {index}/{len(specs)}] Already saved: {filename}", flush=True)
            continue

        images = np.empty((end - start, 3, 64, 64), dtype=np.uint16)
        labels = np.empty((end - start,), dtype=np.int64)
        names: list[str] = []
        for i in range(start, end):
            sample = dataset[i]
            raw = sample["image"]
            if tuple(raw.shape) != (3, 64, 64):
                raise ValueError(f"Unexpected image shape {tuple(raw.shape)} at index {i}")
            arr = raw.detach().cpu().numpy()
            if not np.isfinite(arr).all() or arr.min() < 0 or arr.max() > 65535:
                raise ValueError(f"Image outside valid uint16 range at index {i}")
            if not np.array_equal(arr, np.round(arr)):
                raise ValueError(f"Image has non-integer pixels at index {i}; aborting lossless cache")
            images[i - start] = arr.astype(np.uint16)
            label = int(sample["label"])
            manifest_name, manifest_label = dataset.samples[i]
            if label != int(manifest_label):
                raise ValueError(f"Label mismatch at index {i}")
            labels[i - start] = label
            names.append(Path(manifest_name).name)

        # Build a valid chunk locally before copying one file to Google Drive.
        with tempfile.TemporaryDirectory(prefix="eurosat_cache_") as td:
            local_file = Path(td) / filename
            np.savez_compressed(local_file, images=images, labels=labels,
                                names=np.asarray(names, dtype="U80"))
            _verify_chunk(local_file, dataset, start, end)
            partial = cache_root / (filename + ".partial")
            shutil.copyfile(local_file, partial)
            partial.replace(target)
        totals["chunks_created"] += 1
        if verbose:
            print(f"[{split} {index}/{len(specs)}] SAVED {filename}: "
                  f"{end-start} images; total ready: "
                  f"{totals['chunks_created'] + totals['chunks_reused']}/{len(specs)}", flush=True)

    totals["complete"] = totals["chunks_created"] + totals["chunks_reused"] == len(specs)
    return totals


class CachedEuroSAT(Dataset):
    """TorchGeo-compatible wrapper that keeps raw uint16 RGB pixels in RAM."""

    def __init__(self, dataset: Dataset, split: str, cache_root: str | Path,
                 chunk_size: int = CHUNK_SIZE):
        self.bands = RGB_BANDS
        arrays, labels, names = [], [], []
        self.samples = []
        for start, end, filename in chunk_spec(dataset, split, chunk_size):
            path = Path(cache_root) / filename
            if not path.is_file():
                raise FileNotFoundError(f"Missing {path}; run make_cache first")
            _verify_chunk(path, dataset, start, end)
            with np.load(path, allow_pickle=False) as chunk:
                arrays.append(chunk["images"].copy())
                labels.append(chunk["labels"].copy())
                names.extend(chunk["names"].tolist())
        self.images = np.concatenate(arrays, axis=0)
        self.labels = np.concatenate(labels, axis=0)
        self.samples = [(str(Path(cache_root) / split / fn), int(label))
                        for fn, label in zip(names, self.labels)]
        if len(self.samples) != len(dataset):
            raise ValueError(f"Cache length mismatch for {split}")
        if self.images.shape != (len(dataset), 3, 64, 64):
            raise ValueError("Cache shape mismatch")

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, index: int):
        # Return RAW reflectance values. Existing preprocess_image() applies
        # the EXACT SAME scale, grayscale and train-only normalization.
        return {"image": torch.from_numpy(self.images[index].copy()),
                "label": torch.tensor(int(self.labels[index]), dtype=torch.long)}
