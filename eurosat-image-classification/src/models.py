"""Model definitions for the AID202 EuroSAT color × architecture experiment."""

from __future__ import annotations

import torch
from torch import nn


class LogisticRegressionModel(nn.Module):
    """Multinomial logistic regression on flattened normalized image pixels.

    Input: (B, in_channels, 64, 64). Output: 10 *logits*, not probabilities.
    CrossEntropyLoss applies the required log-softmax internally.
    """

    def __init__(self, in_channels: int, num_classes: int = 10, image_size: int = 64):
        super().__init__()
        if in_channels not in (1, 3):
            raise ValueError("Expected in_channels=1 (grayscale) or 3 (RGB)")
        self.layers = nn.Sequential(
            nn.Flatten(),
            nn.Linear(in_channels * image_size * image_size, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.layers(x)


class SmallCNN(nn.Module):
    """Two-convolution CNN for phase 3. No pretrained weights or augmentation."""

    def __init__(self, in_channels: int, num_classes: int = 10):
        super().__init__()
        if in_channels not in (1, 3):
            raise ValueError("Expected in_channels=1 (grayscale) or 3 (RGB)")
        self.features = nn.Sequential(
            nn.Conv2d(in_channels, 16, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(16, 32, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2),
        )
        self.classifier = nn.Sequential(nn.Flatten(), nn.Linear(32 * 16 * 16, num_classes))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.classifier(self.features(x))


def count_parameters(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters() if p.requires_grad)
