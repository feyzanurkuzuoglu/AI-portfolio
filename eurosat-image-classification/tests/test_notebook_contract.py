"""Offline contract checks for all five delivered notebooks and path policy."""
from pathlib import Path
import ast
import json
import pytest

from src.runtime import configure_workspace

ROOT = Path(__file__).resolve().parents[1]
NAMES = [
    "01_data_exploration.ipynb", "02_logistic_regression.ipynb",
    "03_cnn.ipynb", "04_results_analysis.ipynb", "05_test_error_analysis.ipynb",
]


def code_cells(nb):
    return ["".join(cell["source"]) for cell in nb["cells"] if cell["cell_type"] == "code"]


def test_notebook_setup_identical_and_python_parseable():
    setups = []
    for name in NAMES:
        data = json.loads((ROOT / "notebooks" / name).read_text(encoding="utf-8"))
        assert data["nbformat"] == 4
        assert len(data["cells"]) >= 10
        cells = code_cells(data)
        setup = next(s for s in cells if "USE_GOOGLE_DRIVE = False" in s)
        common = setup.split("\n(OUTPUT_ROOT / ")[0].split("\nVAL_OUT = ")[0]
        if name.startswith("05"):
            common = setup.split("\nfrom pathlib import Path\nimport json")[0]
        setups.append(common)
        for src in cells:
            if src.startswith("%pip "):
                continue  # IPython magic is valid inside the notebook, not Python AST
            ast.parse(src, filename=name)
        assert "from src.runtime import configure_workspace" in setup
        assert 'DRIVE_RESULTS_FOLDER = "eurosat-results"' in setup
    assert len(set(setups)) == 1, "All notebooks must share exactly one common setup policy"


def test_no_second_data_root_assignment_and_test_gate():
    for name in NAMES:
        cells = code_cells(json.loads((ROOT / "notebooks" / name).read_text(encoding="utf-8")))
        matches = [line for cell in cells for line in cell.splitlines()
                   if line.strip().startswith("DATA_ROOT = ")]
        assert matches == ['DATA_ROOT = _workspace["DATA_ROOT"]'], (name, matches)
        assert "DRIVE_DATA_ROOT" not in "\n".join(cells)
    fourth = "\n".join(code_cells(json.loads((ROOT / "notebooks" / NAMES[3]).read_text())))
    assert "LOCK_SELECTION_AND_RUN_FINAL_TEST = False" in fourth


def test_local_workspace_is_consistent(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "models.py").touch()
    (tmp_path / "configs").mkdir()
    (tmp_path / "configs" / "experiment_config.json").write_text("{}")
    paths = configure_workspace(tmp_path, use_google_drive=False)
    assert paths["OUTPUT_ROOT"] == tmp_path / "results"
    assert paths["DATA_ROOT"] == tmp_path / "data"
    assert paths["CACHE_ROOT"] == tmp_path / "cache"
    assert all(paths[k].is_dir() for k in ("DATA_ROOT", "CACHE_ROOT", "OUTPUT_ROOT"))
    with pytest.raises(ValueError):
        configure_workspace(tmp_path, drive_results_folder="../bad")
