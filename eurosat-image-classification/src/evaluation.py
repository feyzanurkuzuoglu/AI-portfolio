"""Evaluation helpers. Phase 2 uses validation ONLY; test is reserved."""

from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix


def calculate_metrics(y_true, y_pred) -> dict[str, float]:
    """Accuracy and macro-F1 over ALL ten classes, including missing ones.

    zero_division=0 avoids NaN when a model predicts no samples from a class.
    """
    y_true = np.asarray(y_true, dtype=np.int64)
    y_pred = np.asarray(y_pred, dtype=np.int64)
    if y_true.size == 0 or y_true.shape != y_pred.shape:
        raise ValueError("Labels and predictions must have matching, nonempty shapes")
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_f1": float(f1_score(y_true, y_pred, labels=list(range(10)),
                                   average="macro", zero_division=0)),
    }


def plot_learning_curves(history: pd.DataFrame, path, title: str) -> None:
    """Make a validation-only learning curve plot (no test data)."""
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    axes[0].plot(history["epoch"], history["train_loss"], label="Train")
    axes[0].plot(history["epoch"], history["val_loss"], label="Validation")
    axes[0].set(xlabel="Epoch", ylabel="Cross-entropy loss", title="Loss")
    axes[0].legend()
    axes[1].plot(history["epoch"], history["val_macro_f1"], label="Validation macro-F1")
    axes[1].set(xlabel="Epoch", ylabel="Macro-F1", title="Validation macro-F1", ylim=(0, 1))
    axes[1].legend()
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def plot_validation_comparison(
    metrics_df: pd.DataFrame,
    path,
    title: str | None = None,
) -> None:
    """Compare RGB vs. grayscale validation metrics without touching test labels."""
    if title is None:
        if "model" in metrics_df.columns and metrics_df["model"].nunique() == 1:
            title = f"{metrics_df['model'].iloc[0]} — spatial validation split"
        else:
            title = "Validation comparison — spatial validation split"
    fig, ax = plt.subplots(figsize=(7, 4))
    names = metrics_df["color_mode"].map({"rgb": "RGB", "grayscale": "Grayscale"})
    x = np.arange(len(names))
    w = .34
    ax.bar(x - w/2, metrics_df["val_accuracy"], w, label="Val accuracy")
    ax.bar(x + w/2, metrics_df["val_macro_f1"], w, label="Val macro-F1")
    ax.set(xticks=x, xticklabels=list(names), ylabel="Score", ylim=(0, 1),
           title=title)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)
