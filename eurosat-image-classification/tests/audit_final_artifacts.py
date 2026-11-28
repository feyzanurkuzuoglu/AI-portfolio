"""Read-only checks for the saved EuroSATSpatial Project 02 results.

Usage (Google Colab, Drive mounted):
  !python /content/eurosat-project/tests/audit_final_artifacts.py --results /content/drive/MyDrive/eurosat-results

Does NOT access original imagery, train, infer, or modify results.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import accuracy_score, f1_score, precision_recall_fscore_support

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.models import LogisticRegressionModel, SmallCNN, count_parameters

EXPERIMENTS = [('logistic', 'rgb'), ('logistic', 'grayscale'),
               ('cnn', 'rgb'), ('cnn', 'grayscale')]
EXPECTED_PARAMETERS = {('logistic', 'rgb'): 122890,
                       ('logistic', 'grayscale'): 40970,
                       ('cnn', 'rgb'): 87018,
                       ('cnn', 'grayscale'): 86730}


def load_json(path: Path):
    with path.open(encoding='utf-8') as fh:
        return json.load(fh)


def require(root: Path, relative: str):
    path = root / relative
    assert path.is_file(), f'Missing required file: {path}'
    return path


def approx(a, b, title: str, tol=1e-7):
    assert np.isclose(float(a), float(b), rtol=0, atol=tol), (
        f'Mismatch in {title}: calculated={a}, recorded={b}')


def audit(results: Path):
    assert results.is_dir(), f'Not a folder: {results}'
    stats_path = require(results, 'preprocessing_stats.json')
    stats = load_json(stats_path)
    assert stats['num_training_images'] == 16200
    assert stats['rgb_bands'] == ['B04', 'B03', 'B02']
    assert len(stats['rgb']['mean']) == len(stats['rgb']['std']) == 3
    assert len(stats['grayscale']['mean']) == len(stats['grayscale']['std']) == 1
    assert all(x > 0 for x in stats['rgb']['std'] + stats['grayscale']['std'])
    stats_hash = hashlib.sha256(stats_path.read_bytes()).hexdigest()

    audit_path = results / 'split_audit.json'
    if audit_path.exists():
        split = load_json(audit_path)
        assert split['counts'] == {'train': 16200, 'val': 5400, 'test': 5400}
        assert split['overlap'] == {'train_val': 0, 'train_test': 0, 'val_test': 0}
        print('PASS: Official split manifest counts and distinct filenames')

    val = pd.read_csv(require(results, 'validation_diagnostics/validation_recheck_metrics.csv'))
    chk_audit = pd.read_csv(require(results, 'validation_diagnostics/checkpoint_audit.csv'))
    test_dir = results / 'final_test'
    test_metrics = pd.read_csv(require(test_dir, 'final_test_metrics.csv'))
    preds = pd.read_csv(require(test_dir, 'test_predictions.csv'))
    class_df = pd.read_csv(require(test_dir, 'test_per_class_metrics.csv'))
    effects = load_json(require(test_dir, 'effect_comparisons.json'))
    lock = load_json(require(test_dir, 'locked_model_selection.json'))
    assert lock['stats_sha256'] == stats_hash

    assert len(val) == len(chk_audit) == len(test_metrics) == 4
    assert len(preds) == 4 * 5400
    assert len(class_df) == 4 * 10
    seen_ids = None
    base_y = None
    by_mode = {}
    names = None
    for arch, mode in EXPERIMENTS:
        label = f'{arch}/{mode}'
        channel = 3 if mode == 'rgb' else 1
        model = LogisticRegressionModel(channel) if arch == 'logistic' else SmallCNN(channel)
        assert count_parameters(model) == EXPECTED_PARAMETERS[(arch, mode)]
        cp_path = require(results, f'checkpoints/{arch}_{mode}_best.pt')
        cp_hash = hashlib.sha256(cp_path.read_bytes()).hexdigest()
        assert lock['models'][f'{arch}_{mode}'] == cp_hash, f'Model changed after test lock: {label}'
        cp = torch.load(cp_path, map_location='cpu', weights_only=True)
        assert cp['experiment_info']['stats_sha256'] == stats_hash
        assert cp['experiment_info']['color_mode'] == mode
        assert cp['experiment_info']['training_samples'] == 16200
        assert cp['experiment_info']['validation_samples'] == 5400
        model.load_state_dict(cp['model_state_dict'], strict=True)
        assert all(torch.isfinite(p).all().item() for p in model.parameters())

        history = pd.read_csv(require(results, f'{arch}_{mode}_history.csv'))
        summary = load_json(require(results, f'{arch}_{mode}_summary.json'))
        best_epoch = int(summary['best_epoch'])
        assert best_epoch == int(cp['best_epoch'])
        best_record = history.loc[history['epoch'] == best_epoch]
        assert len(best_record) == 1
        approx(best_record.iloc[0]['val_macro_f1'], summary['best_val_macro_f1'], f'{label} history F1')
        vrow = val[(val.architecture == arch) & (val.color_mode == mode)]
        assert len(vrow) == 1
        approx(vrow.iloc[0]['macro_f1'], summary['best_val_macro_f1'], f'{label} validation F1', 2e-4)
        approx(vrow.iloc[0]['accuracy'], summary['best_val_accuracy'], f'{label} validation accuracy', 2e-4)
        audit_row = chk_audit[(chk_audit.architecture == arch) & (chk_audit.color_mode == mode)]
        assert len(audit_row) == 1
        assert int(audit_row.iloc[0]['best_epoch']) == best_epoch
        assert int(audit_row.iloc[0]['parameters']) == EXPECTED_PARAMETERS[(arch, mode)]

        g = preds[(preds.architecture == arch) & (preds.color_mode == mode)].copy()
        assert len(g) == 5400
        assert g['split'].eq('test').all()
        assert g['image_id'].nunique() == 5400
        assert g.y_true.between(0,9).all() and g.y_pred.between(0,9).all()
        assert g['correct'].astype(str).str.lower().equals(
            (g.y_true == g.y_pred).astype(str).str.lower()), f'Incorrect correctness flags: {label}'
        indexed = g.set_index('image_id').sort_index()
        if seen_ids is None:
            seen_ids = indexed.index
            base_y = indexed.y_true.copy()
        else:
            assert indexed.index.equals(seen_ids), 'Different test image IDs among experiments'
            assert indexed.y_true.equals(base_y), 'Inconsistent true labels for identical test images'

        trow = test_metrics[(test_metrics.architecture == arch) & (test_metrics.color_mode == mode)]
        assert len(trow) == 1
        approx(accuracy_score(g.y_true, g.y_pred), trow.iloc[0]['accuracy'], f'{label} test accuracy')
        approx(f1_score(g.y_true, g.y_pred, labels=list(range(10)), average='macro', zero_division=0),
               trow.iloc[0]['macro_f1'], f'{label} test macro-F1')
        classes = class_df[(class_df.architecture == arch) & (class_df.color_mode == mode)].reset_index(drop=True)
        assert len(classes) == 10 and classes['split'].eq('test').all()
        if names is None:
            names = classes['class'].tolist()
        else:
            assert classes['class'].tolist() == names
        p, r, f, supp = precision_recall_fscore_support(g.y_true, g.y_pred, labels=list(range(10)), zero_division=0)
        for metric, calc in [('precision',p),('recall',r),('f1-score',f),('support',supp)]:
            assert np.allclose(classes[metric].to_numpy(), calc, rtol=0, atol=1e-7), f'{label} per-class {metric}'
        by_mode[(arch, mode)] = float(trow.iloc[0]['macro_f1'])
        print(f'PASS: {label:20s}  epoch={best_epoch:2d}  test acc={float(trow.iloc[0]["accuracy"]):.4f}  test F1={by_mode[(arch, mode)]:.4f}')

    calculations = {
        'CNN_minus_Logistic_RGB_F1': by_mode[('cnn','rgb')] - by_mode[('logistic','rgb')],
        'CNN_minus_Logistic_grayscale_F1': by_mode[('cnn','grayscale')] - by_mode[('logistic','grayscale')],
        'RGB_minus_Gray_Logistic_F1': by_mode[('logistic','rgb')] - by_mode[('logistic','grayscale')],
        'RGB_minus_Gray_CNN_F1': by_mode[('cnn','rgb')] - by_mode[('cnn','grayscale')],
    }
    calculations['color_by_architecture_interaction_F1'] = (calculations['RGB_minus_Gray_CNN_F1'] - calculations['RGB_minus_Gray_Logistic_F1'])
    for k, computed in calculations.items():
        approx(computed, effects[k], k)
    print('PASS: All five effect comparison values')

    errors_path = test_dir / 'error_analysis' / 'class_confusion_pairs.csv'
    if errors_path.is_file():
        recorded = pd.read_csv(errors_path)
        expected = []
        for arch, mode in EXPERIMENTS:
            g = preds[(preds.architecture==arch)&(preds.color_mode==mode)&(preds.y_true!=preds.y_pred)]
            grouped = g.groupby(['y_true','y_pred']).size()
            for (true,pred),n in grouped.items():
                expected.append((arch,mode,names[int(true)],names[int(pred)],int(n)))
        expected_set = set(expected)
        got_set = set((row.architecture,row.color_mode,row.true_class,row.predicted_class,int(row['count']))
                      for _,row in recorded.iterrows())
        assert expected_set == got_set, f'Confusion pairs mismatch: {len(expected_set - got_set)} missing, {len(got_set - expected_set)} extra'
        print('PASS: All nonzero confusion-pair counts match saved predictions')

    print('\nPASS: All saved-artifact checks passed.')
    print('NOTE: Does not independently verify raw GeoTIFF provenance or re-run training.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--results', required=True, type=Path, help='Path to eurosat-results folder')
    args = parser.parse_args()
    audit(args.results)
