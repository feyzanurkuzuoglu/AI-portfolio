"""Small synthetic sanity tests; does not require the real EuroSAT data."""

from pathlib import Path

import pandas as pd
import pytest
import torch
from torch.utils.data import Dataset, DataLoader

from src.models import LogisticRegressionModel, SmallCNN, count_parameters
from src.preprocessing import convert_to_grayscale, preprocess_image
from src.training import fit_model, load_best_checkpoint, run_one_epoch
from src.evaluation import calculate_metrics, plot_learning_curves, plot_validation_comparison


class TinyDataset(Dataset):
    def __init__(self, mode: str, n=30):
        generator = torch.Generator().manual_seed(100)
        channels = 3 if mode == 'rgb' else 1
        self.images = torch.randn(n, channels, 64, 64, generator=generator)
        self.labels = (torch.arange(n) % 10).long()

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, i):
        return {'image': self.images[i], 'label': self.labels[i]}


def test_model_shapes_and_parameter_count():
    for ch in (1, 3):
        model = LogisticRegressionModel(ch)
        assert model(torch.rand(2, ch, 64, 64)).shape == (2, 10)
        assert count_parameters(model) == ch * 64 * 64 * 10 + 10
        cnn = SmallCNN(ch)
        assert cnn(torch.rand(2, ch, 64, 64)).shape == (2, 10)


def test_preprocess_shapes():
    stats = {'scale_divisor': 10000.,
             'rgb': {'mean': [0., 0., 0.], 'std': [1., 1., 1.]},
             'grayscale': {'mean': [0.], 'std': [1.]}}
    image = torch.ones(3, 64, 64)
    assert preprocess_image(image, 'rgb', stats).shape == (3, 64, 64)
    assert preprocess_image(image, 'grayscale', stats).shape == (1, 64, 64)
    assert torch.allclose(convert_to_grayscale(image), torch.ones(1, 64, 64))


def test_metric_shape_and_absent_classes():
    m = calculate_metrics([0, 0, 1, 1], [0, 0, 0, 1])
    assert m['accuracy'] == pytest.approx(.75)
    assert 0 < m['macro_f1'] < 1


def test_training_checkpoint_and_figures(tmp_path):
    train_loader = DataLoader(TinyDataset('grayscale', n=20), batch_size=10, shuffle=False)
    val_loader = DataLoader(TinyDataset('grayscale', n=10), batch_size=10, shuffle=False)
    model = LogisticRegressionModel(1)
    checkpoint = tmp_path / 'checkpoints' / 'model.pt'
    history, summary = fit_model(
        model, train_loader, val_loader, device=torch.device('cpu'),
        checkpoint_path=checkpoint, experiment_info={'test': 'synthetic'},
        max_epochs=2, patience=2,
    )
    assert checkpoint.exists()
    assert 1 <= summary['best_epoch'] <= 2
    assert len(history) == 2
    fresh = LogisticRegressionModel(1)
    meta = load_best_checkpoint(fresh, checkpoint, torch.device('cpu'))
    assert meta['best_epoch'] == summary['best_epoch']
    assert meta['experiment_info'] == {'test': 'synthetic'}
    fig1 = tmp_path / 'learning.png'
    fig2 = tmp_path / 'comparison.png'
    plot_learning_curves(history, fig1, 'synthetic')
    metrics = pd.DataFrame([{'color_mode': 'rgb', 'val_accuracy': .3, 'val_macro_f1': .25},
                            {'color_mode': 'grayscale', 'val_accuracy': .2, 'val_macro_f1': .17}])
    plot_validation_comparison(metrics, fig2)
    fig3 = tmp_path / 'comparison_custom.png'
    cnn_metrics = metrics.assign(model='Small CNN')
    plot_validation_comparison(cnn_metrics, fig3, title='Small CNN — spatial validation split')
    assert fig1.exists() and fig2.exists() and fig3.exists()
