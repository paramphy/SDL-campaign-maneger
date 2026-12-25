from pathlib import Path

import yaml

from app.experiment_generation import generate_experiments


def test_generation_uses_descriptive_directories_and_preserves_stable_ids(tmp_path: Path):
    master = {
        "campaign": {"id": "test-campaign", "name": "Cu_SULF_20261225T084500Z", "process_code": "SULF"},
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
        descriptive_name = manifest["experiment_names"][index - 1]
        folder = experiment_root / descriptive_name
        setup = folder / "experiment_setup.yaml"
        assert folder.is_dir()
        assert setup.is_file()
        raw_yaml = setup.read_text(encoding="utf-8")
        data = yaml.safe_load(raw_yaml)
        assert "&id" not in raw_yaml and "*id" not in raw_yaml
        assert "areal_density" not in data["materials"]
        assert data["experiment_id"] == f"EXP_{index:04d}"
        assert data["experiment_name"] == descriptive_name
        assert data["campaign_id"] == "test-campaign"
        assert data["campaign_name"] == "Cu_SULF_20261225T084500Z"
        assert data["campaign_definition"] == "../../campaign_master.yaml"
        assert descriptive_name.endswith(f"_{index:03d}")
        mapping = manifest["experiments"][index - 1]
        assert mapping["experiment_id"] == f"EXP_{index:04d}"
        assert mapping["directory"] == descriptive_name
        assert mapping["setup_file"] == "experiment_setup.yaml"
    assert not any(path.name.startswith("EXP_") for path in experiment_root.iterdir())
    assert (experiment_root / "generation_manifest.yaml").is_file()
    plots = tmp_path / "analysis" / "plots"
    assert (plots / "experiment_space.html").is_file()
    assert (plots / "parallel_coordinates.html").is_file()
    assert list(plots.glob("*.html"))


def test_generation_creates_composition_plots_for_two_three_and_four_varied_elements(tmp_path: Path):
    import pytest

    for count, expected_plot in (
        (2, "stoichiometry_binary.html"),
        (3, "stoichiometry_ternary.html"),
        (4, "stoichiometry_quaternary.html"),
    ):
        campaign_dir = tmp_path / f"campaign_{count}"
        elements = ["Cu", "Zn", "Sn", "S"][:count]
        parameters = {
            f"stoichiometry_{element}": {
                "vary": True,
                "lower": 0.2,
                "upper": 1.0,
            }
            for element in elements
        }
        parameters["thickness_AD"] = {"vary": True, "lower": 80.0, "upper": 120.0}
        master = {
            "campaign": {"id": f"composition-{count}", "name": f"composition-{count}", "process_code": "SULF"},
            "materials": {"elements": elements},
            "experiment_design": {
                "sampling_method": "latin_hypercube",
                "parameters": parameters,
            },
            "synthesis": {
                "deposition": {"enabled": True, "setpoints": {"combi": True}},
                "post_processing": {"enabled": False},
            },
            "characterization": [],
        }

        generate_experiments(master, campaign_dir, n_samples=5, seed=11)

        plots = campaign_dir / "analysis" / "plots"
        assert (plots / expected_plot).is_file()
