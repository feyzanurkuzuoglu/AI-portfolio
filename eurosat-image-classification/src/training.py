"""Shared PyTorch training/validation loop for Logistic Regression and CNN.

Never use the held-out spatial *test* loader for training, epoch choice or tuning.
"""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import f1_score
from torch import nn


def run_one_epoch(model: nn.Module, loader, criterion, device: torch.device,
                  optimizer=None) -> dict[str, float]:
    """One full epoch. optimizer=None means evaluate without parameter updates."""
    training = optimizer is not None
    model.train(training)
    total_loss = 0.0
    total_correct = 0
    total_examples = 0
    ground_truth = []
    predictions = []

    context = torch.enable_grad() if training else torch.inference_mode()
    with context:
        for batch in loader:
            images = batch["image"].to(device, non_blocking=True)
            labels = batch["label"].long().to(device, non_blocking=True)
            if training:
                optimizer.zero_grad(set_to_none=True)
            logits = model(images)
            loss = criterion(logits, labels)
            if training:
                loss.backward()
                optimizer.step()

            count = int(labels.size(0))
            total_loss += float(loss.item()) * count
            predicted = logits.argmax(dim=1)
            total_correct += int((predicted == labels).sum().item())
            total_examples += count
            ground_truth.extend(labels.detach().cpu().tolist())
            predictions.extend(predicted.detach().cpu().tolist())

    if total_examples == 0:
        raise ValueError("Empty data loader")
    macro_f1 = f1_score(ground_truth, predictions, labels=list(range(10)),
                        average="macro", zero_division=0)
    return {
        "loss": total_loss / total_examples,
        "accuracy": total_correct / total_examples,
        "macro_f1": float(macro_f1),
        "samples": total_examples,
    }


def fit_model(
    model: nn.Module,
    train_loader,
    val_loader,
    *,
    device: torch.device,
    checkpoint_path: str | Path,
    experiment_info: dict,
    learning_rate: float = 1e-3,
    weight_decay: float = 1e-4,
    max_epochs: int = 25,
    patience: int = 5,
    min_delta: float = 1e-5,
) -> tuple[pd.DataFrame, dict]:
    """Fit model, select best checkpoint by VALIDATION macro-F1.

    Returns (history_df, summary). A `.pt` with state_dict and metadata is
    saved to `checkpoint_path` whenever validation macro-F1 improves.
    """
    checkpoint_path = Path(checkpoint_path)
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    model = model.to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.Adam(
        model.parameters(), lr=learning_rate, weight_decay=weight_decay,
    )
    history = []
    best_score = -float("inf")
    best_epoch = 0
    best_metrics = {}
    stagnant_epochs = 0
    started = time.perf_counter()

    for epoch in range(1, max_epochs + 1):
        start_epoch = time.perf_counter()
        tr = run_one_epoch(model, train_loader, criterion, device, optimizer=optimizer)
        va = run_one_epoch(model, val_loader, criterion, device)
        row = {
            "epoch": epoch,
            "train_loss": tr["loss"],
            "train_accuracy": tr["accuracy"],
            "train_macro_f1": tr["macro_f1"],
            "val_loss": va["loss"],
            "val_accuracy": va["accuracy"],
            "val_macro_f1": va["macro_f1"],
            "epoch_seconds": time.perf_counter() - start_epoch,
        }
        history.append(row)
        print(f"Epoch {epoch:02}/{max_epochs} | train loss {tr['loss']:.4f} | "
              f"val loss {va['loss']:.4f} | val acc {va['accuracy']:.4f} | "
              f"val macro-F1 {va['macro_f1']:.4f} | "
              f"{row['epoch_seconds']:.1f}s")
        if va["macro_f1"] > best_score + min_delta:
            best_score = va["macro_f1"]
            best_epoch = epoch
            best_metrics = va
            stagnant_epochs = 0
            torch.save({
                "model_state_dict": model.state_dict(),
                "best_epoch": best_epoch,
                "best_val_metrics": best_metrics,
                "experiment_info": experiment_info,
                "optimizer": "Adam",
                "learning_rate": learning_rate,
                "weight_decay": weight_decay,
            }, checkpoint_path)
        else:
            stagnant_epochs += 1
            if stagnant_epochs >= patience:
                print(f"Early stopping: validation macro-F1 did not improve "
                      f"for {patience} epochs.")
                break

    return pd.DataFrame(history), {
        "best_epoch": best_epoch,
        "best_val_accuracy": best_metrics["accuracy"],
        "best_val_macro_f1": best_metrics["macro_f1"],
        "best_val_loss": best_metrics["loss"],
        "epochs_run": len(history),
        "training_seconds": time.perf_counter() - started,
        "checkpoint": str(checkpoint_path),
    }


def load_best_checkpoint(model: nn.Module, path: str | Path, device: torch.device) -> dict:
    """Safe load of a checkpoint created by this project (weights_only=True)."""
    metadata = torch.load(path, map_location="cpu", weights_only=True)
    model.load_state_dict(metadata["model_state_dict"])
    model.to(device).eval()
    return metadata
