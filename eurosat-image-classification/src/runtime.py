"""A single workspace/path policy used by all five notebooks.

The project source must be available locally (extracted ZIP or local clone).
With Google Drive enabled, the raw dataset, RGB cache and results live in
three persistent folders under the runner's own MyDrive. The notebook source
may stay in /content. The caller chooses the same settings in every notebook.
"""
from __future__ import annotations
import re
from pathlib import Path


def configure_workspace(project_root: str | Path, *, use_google_drive: bool = False,
                        drive_results_folder: str = "eurosat-results") -> dict[str, Path]:
    project_root = Path(project_root).expanduser().resolve()
    required = [project_root / "src" / "models.py",
                project_root / "configs" / "experiment_config.json"]
    if not all(x.is_file() for x in required):
        raise FileNotFoundError(f"Not a complete project directory: {project_root}")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", drive_results_folder):
        raise ValueError("drive_results_folder must be a single, simple folder name")
    if use_google_drive:
        try:
            from google.colab import drive
        except ImportError as exc:
            raise RuntimeError("Google Drive mode is supported inside Google Colab only") from exc
        drive.mount("/content/drive")
        my_drive = Path("/content/drive/MyDrive")
        if not my_drive.is_dir():
            raise FileNotFoundError(f"Google Drive was not mounted: {my_drive}")
        data_root = my_drive / "eurosat-data"
        cache_root = my_drive / "eurosat-rgb-cache"
        output_root = my_drive / drive_results_folder
    else:
        data_root = project_root / "data"
        cache_root = project_root / "cache"
        output_root = project_root / "results"
    for folder in [data_root, cache_root, output_root]:
        folder.mkdir(parents=True, exist_ok=True)
    print("Source:", project_root)
    print("Raw EuroSAT data:", data_root)
    print("RGB cache:", cache_root)
    print("Model/results:", output_root)
    print("Persistence:", "MyDrive" if use_google_drive else "local / Colab temporary")
    if use_google_drive:
        print("Note: the submitted ZIP's results/ and the Drive results folder are DIFFERENT."
              " Start notebook 01 if the selected Drive results folder is empty.")
    return {"PROJECT_ROOT": project_root, "DATA_ROOT": data_root,
            "CACHE_ROOT": cache_root, "OUTPUT_ROOT": output_root}
