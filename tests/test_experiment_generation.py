from pathlib import Path

import yaml

from app.experiment_generation import generate_experiments


def test_generated_experiments_keep_sampled_values_and_one_rtp_step(tmp_path: Path):
    master = {
        "campaign": {"id": "test-campaign"},
        "materials": {"elements": ["Cu"]},
        "experiment_design": {
            "sampling_method": "latin_hypercube",
            "parameters": {
                "stoichiometry_Cu": {"vary": False, "value": 1.0},
                "thickness_AD": {"vary": True, "lower": 80.0, "upper": 120.0},
                "pressure_mTorr": {"vary": False, "value": 5.0},
                "rate_%": {"vary": False, "value": 80.0},
                "gas_pressure_hPa": {"vary": False, "value": 1.0},
                "ramp_C_per_min": {"vary": False, "value": 10.0},
                "temperature_c": {"vary": False, "value": 500.0},
                "duration_min": {"vary": False, "value": 30.0},
                "cooling_rate_c_per_min": {"vary": False, "value": 5.0},
                "quench_at_percent": {"vary": False, "value": 90.0},
            },
        },
        "synthesis": {
            "deposition": {
                "enabled": True, "method": "Sputtering",
                "setpoints": {"combi": True},
            },
            "post_processing": {
                "enabled": True, "methods": ["Sulfurization"],
                "atmosphere": "Argon",
                "setpoints": {"flow": True, "forced_cooling": False},
            },
        },
        "characterization": [],
    }

    manifest = generate_experiments(master, tmp_path, n_samples=3, seed=7)

    assert manifest["number_of_experiments"] == 3
    experiment_files = sorted(
        (tmp_path / "experiments").glob("EXP_*/experiment_setup.yaml")
    )
    assert len(experiment_files) == 3

    for experiment_file in experiment_files:
        experiment = yaml.safe_load(experiment_file.read_text(encoding="utf-8"))
        deposition = experiment["synthesis"]["deposition"]["setpoints"]
        assert 80.0 <= deposition["thickness_AD"] <= 120.0
        assert deposition["composition"] == {"Cu": 1.0}
        processing = experiment["synthesis"]["post_processing"]["setpoints"]
        assert len(processing["steps"]) == 1
        step = processing["steps"][0]
        assert step["gas_pressures_hPa"] == {"Argon": 1.0}
        assert step["ramp_C/min"] == 10.0
        assert step["temperature_C"] == 500.0
        assert step["time_min"] == 30.0

    assert (tmp_path / "analysis" / "plots" / "thickness_AD.png").is_file()
