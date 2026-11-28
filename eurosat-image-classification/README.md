# AID202 Project 02 — Architecture and Color Information in Satellite Image Classification

**Team:** Merve Baykan and Feyza Nur Kuzuoğlu  
**Submission type:** reproducible notebook workflow **plus** complete saved results/checkpoints  
**Read this page before running the notebooks.**

## 1. What is being compared?

This is a four-experiment study of land-cover classification with the **TorchGeo `EuroSATSpatial`** dataset. We compare multinomial Logistic Regression and a small two-convolution CNN, each with Sentinel-2 RGB (B04, B03, B02) and a derived one-channel grayscale representation. All four use the same **official longitude-separated train (16,200), validation (5,400), and test (5,400)** manifests. No random resplitting is performed. The test split was held out during model selection.

| Architecture | Input | Saved test accuracy | Saved test macro-F1 |
|---|---|---:|---:|
| Logistic Regression | RGB | 0.2957 | 0.2794 |
| Logistic Regression | Grayscale | 0.3194 | 0.2060 |
| CNN | RGB | 0.7406 | 0.6944 |
| CNN | Grayscale | 0.7398 | 0.6729 |

These are the **submitted checkpoints' recorded results**, not promises of identical accuracy after a fresh retraining on another machine. The original predictions, supporting CSVs, and four checkpoints are included in `results/`.

## 2. Fast inspection for the instructor (NO data download, NO training)

**This is the recommended first evaluation route.** Extract the entire archive. Do **not** upload only five `.ipynb` files: the notebooks require `src/`, `configs/`, and saved `results/`.

1. Open a terminal in the extracted **`eurosat-project/`** folder (the one containing `README.md` and `src/`). Install dependencies (or use a Python environment with PyTorch, NumPy, pandas, scikit-learn, and matplotlib):

   ```bash
   python -m pip install -r requirements.txt
   ```

2. Verify the saved checkpoints, normalization hashes, validation scores, test predictions, per-class scores, and final-test selection lock, **without touching original images**:

   ```bash
   python tests/audit_final_artifacts.py --results results
   ```

   Expected final line: `PASS: All saved-artifact checks passed.` This checks consistency **of the submitted artifacts**; it is not an independent training rerun or geographic-provenance proof.

3. Open `notebooks/05_test_error_analysis.ipynb` in Jupyter (or upload the full ZIP using its first code cell in Colab). Leave `USE_GOOGLE_DRIVE = False`, then choose **Run All**. This notebook reads the submitted `results/final_test/*.csv` and regenerates confusion matrices, paired RGB/grayscale comparisons, and the error-analysis summary under `results/final_test/error_analysis/`. It does **not** need the 2 GB raw dataset, CNN retraining, or a GPU. Optional illustrative satellite thumbnails are omitted when the RGB test cache is unavailable.

4. For already-generated figures, see `results/figures/`, `results/validation_diagnostics/`, and `results/final_test/`.

**The notebook 01–04 sequence is for full scientific reruns, not required for inspecting this submission.** Notebooks 01–04 need the raw dataset or the RGB cache and should not be expected to run offline from the saved archive alone.

## 3. Five-notebook workflow for full reproduction

| Order | Notebook | Output / prerequisite |
|---|---|---|
| 01 | `01_data_exploration.ipynb` | Downloads/loads the original EuroSATSpatial GeoTIFF archive; audits the official geographic manifests; calculates **train-only** normalization in `results/preprocessing_stats.json` |
| 02 | `02_logistic_regression.ipynb` | Requires 01's raw dataset + stats; builds/reuses resumable B04/B03/B02 train/validation RGB cache; trains/reuses both Logistic Regression checkpoints |
| 03 | `03_cnn.ipynb` | Requires 02's cache, stats, and baseline results; trains/reuses two CNN checkpoints; exports `all_validation_metrics.csv` |
| 04 | `04_results_analysis.ipynb` | Checks four saved checkpoints and **re-infers on validation** using the cache; final test only if the explicit gate is enabled |
| 05 | `05_test_error_analysis.ipynb` | Reads the four stored test prediction tables from 04; no model training / inference |

Notebook `04` deliberately defines:

```python
LOCK_SELECTION_AND_RUN_FINAL_TEST = False
```

Leave it `False` while examining validation data. For a **new experiment with no final-test artifacts**, review/lock the model selection and change it to `True` **once**, then run 04's final-test cells. For the **submitted** saved results, the final-test files and lock already exist, so you can inspect them directly using the audit command and notebook 05; enabling the gate is unnecessary. If it is enabled with existing matching locked results, 04 reuses them without regenerating test predictions.

**Do not try to retrain over the submitted checkpoints and then reuse its existing final-test lock.** Use a separate clean results directory for any new training experiment. The lock intentionally rejects changed checkpoints.

### 3A. Local Jupyter, one persistent folder

1. Extract the complete ZIP and open a shell in `eurosat-project/`.
2. Install `requirements.txt`. Start Jupyter using `jupyter lab` (or launch the notebooks from your IDE).
3. Keep this identical setting in each notebook's setup cell:

   ```python
   USE_GOOGLE_DRIVE = False
   DRIVE_RESULTS_FOLDER = "eurosat-results"  # ignored outside Drive mode
   ```

4. Run **01 → 02 → 03 → 04 → 05** in that order, each with **Run All**, changing the final-test gate in 04 only as described above. **The same extracted directory must be retained between sessions.** Raw data resides in `data/`, chunked RGB cache in `cache/`, and outputs in `results/`.

A clean rerun must not overwrite the submitted archive's `results/`. **Copy the whole project to a new folder**, remove or rename `results/` **in that new copy only**, and run 01–05 there. Keep the originally supplied ZIP unchanged for result verification and comparison.

### 3B. Google Colab (single session OR with persistence across restarts)

- Open any notebook in Colab and execute its package-installation and setup cells. If asked, **upload the complete project ZIP**; any ZIP name works, provided it contains the top-level `eurosat-project/` directory. You do **not** have to upload each `.py` file or `.ipynb` separately. Once extracted into `/content/eurosat-project`, the same Colab runtime can open any other notebook from that extracted folder.
- **For quick inspection of submitted results**, keep `USE_GOOGLE_DRIVE = False`. The full ZIP includes all results. This uses `/content/eurosat-project/results`, and notebook 05 works from that location. Remember that Colab `/content` files disappear when its runtime resets.
- **For multi-session training / long jobs**, set `USE_GOOGLE_DRIVE = True` **in ALL five notebook setup cells**. They will mount the **runner's own** Drive and all use the same persistent locations:

  | Data type | Drive path |
  |---|---|
  | Raw GeoTIFF dataset + split manifests | `MyDrive/eurosat-data/` |
  | Verified, resumable RGB cache chunks | `MyDrive/eurosat-rgb-cache/` |
  | Normalization, checkpoints, metrics, test outputs | `MyDrive/eurosat-results/` |

  The source ZIP stays in `/content/eurosat-project/`; it can be uploaded again at the start of a later Colab runtime. **The ZIP results and the Drive results folder are separate**: in Drive mode, 01 writes preprocessing stats into the Drive results folder before 02 starts. Existing Drive files are **not overwritten or silently imported from the ZIP** by the setup cell. You do not need access to the team's Drive.
- On an entirely new full training run, give a different, consistent folder name in all five notebooks, e.g. `DRIVE_RESULTS_FOLDER = "eurosat-results-rerun1"`. This separates new checkpoints and normalization from the submitted selection lock and original results; the raw-data and cache folders are shared. If that folder already contains partially trained artifacts, inspect them before proceeding.
- **Do not switch `USE_GOOGLE_DRIVE` or `DRIVE_RESULTS_FOLDER` between 01 and 05.** The notebooks will otherwise look in different places and report apparently missing files.

The GeoTIFF download/extraction and 27,000-image cache creation require substantial disk space and time. A CUDA GPU is recommended for 02/03 training. If Colab disconnects during cache creation, rerun notebook 02: committed `.npz` chunks are checked and reused. Download availability and resource constraints are outside this archive's guarantees.

## 4. Reproducibility and experimental integrity

- **Dataset:** TorchGeo `EuroSATSpatial` v0.10.1 API; official latitude/longitude-based *longitude separation* manifests (not a random split). All 27,000 filenames are checked for overlaps across splits.
- **Input:** Original Sentinel-2 B04/B03/B02 16-bit values, converted to RGB only (no 13-channel model). Download still comes from the much larger original multispectral archive; the supplied ZIP does **not** contain raw imagery.
- **Grayscale:** `0.299 R + 0.587 G + 0.114 B`, calculated from scaled RGB; 1 channel versus 3 input channels. This means input dimensionality also changes, so the result is not a pure causal isolation of color.
- **Scaling:** divide raw RGB by `10000`; **no clipping** for training. `/3000` and clipping are used **only** for image display. Normalization mean/std is derived from the **training split only** and saved in `preprocessing_stats.json`.
- **Training:** project seed `42`, Adam with the saved settings (`configs/experiment_config.json`), early stopping and best epoch chosen by **validation macro-F1**. See the `*_summary.json`, `*_history.csv`, and checkpoint metadata for exact parameters.
- **Training-time caveat:** Look at `results/environment_phase2.json` and `results/environment_phase3.json`: in the submitted run, Phase 2 (Logistic Regression) ran on **CPU** whereas Phase 3 (Small CNN) ran on a **Tesla T4 GPU**. Do not compare those recorded `training_seconds` values directly as same-hardware speed benchmarks; for an apples-to-apples timing comparison, re-run notebooks `02` and `03` on the same device.
- **Test:** 04 locks four checkpoint SHA-256 hashes and the preprocessing file SHA-256 before evaluating the held-out test set. 05 is strictly descriptive post-hoc analysis.
- **Exact re-check vs retrain:** Given the same submitted CSV predictions, notebook 05 and `tests/audit_final_artifacts.py` reproduce the **same test metrics**. Fresh training is **not guaranteed bit-for-bit identical** across hardware, CUDA kernels, library versions, or random operation order, even with seed 42. Compare metrics with documented tolerances and retain the supplied original checkpoints for exact verification.
- The saved `results/environment*.json` files document the software/hardware used in the original runs. The new ZIP's static tests do **not** independently verify geographic provenance from the raw rasters or perform a full 27,000-image / 25-epoch retrain.

## 5. Project tree

```text
eurosat-project/
├── README.md                         ← these instructions
├── requirements.txt
├── configs/experiment_config.json
├── src/                              ← shared code and uniform path setup
│   ├── runtime.py                    ← workspace/Drive path policy
│   ├── data.py, cache.py, preprocessing.py
│   └── models.py, training.py, evaluation.py, utils.py
├── notebooks/
│   ├── 01_data_exploration.ipynb
│   ├── 02_logistic_regression.ipynb
│   ├── 03_cnn.ipynb
│   ├── 04_results_analysis.ipynb
│   └── 05_test_error_analysis.ipynb
├── results/
│   ├── preprocessing_stats.json, split_audit.json, ...
│   ├── checkpoints/                  ← 4 saved best models
│   ├── figures/                      ← exploratory + learning curves
│   ├── validation_diagnostics/       ← 4-model validation inference
│   └── final_test/                   ← prediction CSV, test metrics, lock
│       └── error_analysis/          ← regenerable without training
├── tests/
│   ├── audit_final_artifacts.py      ← original-result integrity audit
│   ├── test_phase2.py               ← synthetic model/training tests
│   └── test_notebook_contract.py     ← consistency and syntax tests
└── data/                             ← original imagery NOT supplied
```

Optional developer validation, **no data download**:

```bash
python -m pytest -q tests
```

## 6. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `FileNotFoundError: Project not found` | Extract the **complete** ZIP and run Jupyter from its project folder; in Colab upload the ZIP at the setup cell, not only the notebook. The ZIP must contain `eurosat-project/src/runtime.py`. |
| `preprocessing_stats.json` missing in 02/03 | Notebook 01 must run in the **same result location** as 02/03; check `USE_GOOGLE_DRIVE` and `DRIVE_RESULTS_FOLDER`. |
| `EuroSATSpatial` raw images missing | Run 01 for initial download. The provided ZIP contains results and model checkpoints, **not** GeoTIFFs. |
| Cache chunk missing in 03/04 | Run 02 to build train/validation RGB chunks (or rebuild missing chunks). |
| 04 reports changed checkpoint after final-test lock | Do not mix submitted results and a retrained checkpoint; use a **new output folder** for a new run. |
| 04 prints `FINAL TEST DISABLED` | Deliberate safeguard. Original test artifacts are already included. For a clean **new** run only, explicitly enable the lock/test gate after model selection. |
| 05 skips example images | The optional `test_*.npz` RGB cache isn't supplied; all numerical error-analysis tables/plots still run. |
| Results disappear after reopening Colab | `/content` is temporary. Use `USE_GOOGLE_DRIVE = True` consistently for multi-session training. |


## References

- Helber, P., Bischke, B., Dengel, A., & Borth, D. (2019). *EuroSAT: A Novel Dataset and Deep Learning Benchmark for Land Use and Land Cover Classification.* IEEE JSTARS. https://doi.org/10.1109/JSTARS.2019.2918242
- Castelluccio, M., Poggi, G., Sansone, C., & Verdoliva, L. (2015). *Land Use Classification in Remote Sensing Images by Convolutional Neural Networks.* https://arxiv.org/abs/1508.00092
- TorchGeo documentation: https://docs.torchgeo.org/en/stable/api/datasets/eurosat.html
