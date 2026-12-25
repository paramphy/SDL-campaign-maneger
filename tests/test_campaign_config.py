from starlette.datastructures import FormData

from app.main import form_to_config


def test_valid_form_builds_schema_v2_campaign():
    fields = [
        ("campaign_id", "test-campaign"),
        ("campaign_created_at", "2026-12-25T08:45:00Z"),
        ("campaign_name", "Test campaign"),
        ("researcher", "Test researcher"),
        ("elements", "Cu"),
        ("deposition_enabled", "on"),
        ("processing_enabled", "on"),
        ("processing_methods", "Sulfurization"),
        ("number_of_experiments", "3"),
        ("sampling_method", "latin_hypercube"),
    ]
    fixed_parameters = {
        "stoichiometry_Cu": "1.0", "thickness_AD": "100",
        "pressure_mTorr": "5", "rate_%": "80",
        "gas_pressure_hPa": "1.0", "ramp_C_per_min": "10",
        "temperature_c": "500", "duration_min": "30",
        "cooling_rate_c_per_min": "5", "quench_at_percent": "90",
    }
    for key, value in fixed_parameters.items():
        fields.extend([(f"vary_{key}", "fixed"), (f"{key}_value", value)])

    config = form_to_config(FormData(fields))

    assert config["schema_version"] == "2.0"
    assert config["campaign"]["id"] == "test-campaign"
    assert config["campaign"]["name"] == "Cu_SULF_20261225T084500Z"
    assert config["campaign"]["created_at"] == "2026-12-25T08:45:00Z"
    assert config["materials"]["elements"] == ["Cu"]
    assert config["experiment_design"]["number_of_experiments"] == 3
    assert config["experiment_design"]["parameters"]["thickness_AD"] == {
        "vary": False, "value": 100.0
    }
    assert config["synthesis"]["deposition"]["enabled"] is True
    assert config["synthesis"]["post_processing"]["methods"] == ["Sulfurization"]
