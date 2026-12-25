from pathlib import Path

import yaml

from app.experiment_generation import generate_experiments


def test_generation_adds_descriptive_names_without_changing_internal_ids_or_paths(tmp_path: Path):
    master = {
        "campaign": {"id": "test-campaign", "process_code": "SULF"},
        "materials": {"elements": ["Cu"]},
        "experiment_design": {
            "sampling_method": "latin_hypercube",
            "parameters": {
                "thickness_AD": {"vary": True, "lower": 80.0, "upper": 120.0},
                "pressure_mTorr": {"vary": True, "lower": 2.0, "upper": 10.0},
                "duration_min": {"vary": False, "value": 30.0},
            },
        },
        "synthesis": {
            "deposition": {"enabled": True, "method": "Sputtering", "setpoints": {"combi": True}},
            "post_processing": {
                "enabled": True, "methods": ["Sulfurization"], "atmosphere": "Argon",
                "setpoints": {"flow": True, "forced_cooling": False},
            },
        },
        "characterization": [],
    }
    manifest = generate_experiments(master, tmp_path, n_samples=3, seed=7)
    experiment_root = tmp_path / "experiments"
    assert manifest["number_of_experiments"] == 3
    assert manifest["naming"]["selected_parameters"][0]["parameter"] in {
        "thickness_AD", "pressure_mTorr"
    }
    assert [p["rank"] for p in manifest["naming"]["parameter_ranking"]] == [1, 2]

    for index in range(1, 4):
        folder = experiment_root / f"EXP_{index:04d}"
        setup = folder / "experiment_setup.yaml"
        assert folder.is_dir()
        assert setup.is_file()
        data = yaml.safe_load(setup.read_text(encoding="utf-8"))
        assert data["experiment_id"] == f"EXP_{index:04d}"
        assert data["experiment_name"] == manifest["experiment_names"][index - 1]
        assert data["experiment_name"].endswith(f"_{index:03d}")
    assert not any(path.name.startswith("Cu_") for path in experiment_root.iterdir())
    assert (experiment_root / "generation_manifest.yaml").is_file()
