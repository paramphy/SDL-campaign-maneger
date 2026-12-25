from datetime import datetime, timedelta, timezone

import pytest

from app.naming import (
    build_experiment_names,
    campaign_name,
    process_code,
    rank_varying_parameters,
    timestamp_token,
)


def test_campaign_name_uses_utc_and_preserves_original_timestamp():
    original = "2026-12-25T08:45:00Z"
    expected = "Cu-Zn-S_SULF_20261225T084500Z"
    assert campaign_name(["Cu", "Zn", "S"], ["Sulfurization"], original) == expected
    # Reopening/editing uses the same persisted creation timestamp.
    assert campaign_name(["Cu", "Zn", "S"], ["Sulfurization"], original) == expected
    offset_time = datetime(2026, 12, 25, 9, 45, tzinfo=timezone(timedelta(hours=1)))
    assert timestamp_token(offset_time) == "20261225T084500Z"
    assert campaign_name(["Cu", "Zn"], ["Oxidation"], original) == "Cu-Zn-O_OX_20261225T084500Z"
    assert campaign_name(["Cu", "Zn"], ["Sulfurization", "Oxidation"], original) == "Cu-Zn-S-O_SULF-OX_20261225T084500Z"


@pytest.mark.parametrize(
    ("methods", "enabled", "expected"),
    [
        (["Sulfurization"], True, "SULF"),
        (["Oxidation"], True, "OX"),
        (["Sulfurization", "Oxidation"], True, "SULF-OX"),
        (["Oxidation", "Sulfurization"], True, "SULF-OX"),
        ([], False, "ASDEP"),
        (["Annealing"], True, "ANN"),
    ],
)
def test_process_abbreviations(methods, enabled, expected):
    assert process_code(methods, enabled) == expected


def test_relative_spread_ranks_parameters_independent_of_units():
    rows = [
        {"temperature_c": 550, "duration_min": 10, "thickness_AD": 80,
         "pressure_mTorr": 2, "cooling_rate_c_per_min": 5},
        {"temperature_c": 750, "duration_min": 60, "thickness_AD": 120,
         "pressure_mTorr": 10, "cooling_rate_c_per_min": 5},
    ]
    ranked = rank_varying_parameters(rows)
    assert [item["parameter"] for item in ranked[:2]] == ["duration_min", "pressure_mTorr"]
    assert ranked[0]["relative_spread"] == pytest.approx(5 / 6)
    assert ranked[1]["relative_spread"] == pytest.approx(0.8)
    assert "cooling_rate_c_per_min" not in [item["parameter"] for item in ranked]
    assert ranked[0]["abbreviation"] == "t"
    assert ranked[1]["abbreviation"] == "P"


def test_zero_negative_and_fixed_values_are_safe():
    ranked = rank_varying_parameters([
        {"temperature_c": -10, "duration_min": 0, "pressure_mTorr": 5},
        {"temperature_c": 10, "duration_min": 20, "pressure_mTorr": 5},
    ])
    by_key = {item["parameter"]: item for item in ranked}
    assert by_key["temperature_c"]["relative_spread"] == pytest.approx(2.0)
    assert by_key["duration_min"]["relative_spread"] == pytest.approx(1.0)
    assert "pressure_mTorr" not in by_key


def test_only_one_or_no_parameter_varies():
    one_names, one_ranking = build_experiment_names(
        ["Cu"], "ASDEP", [{"temperature_c": 500}, {"temperature_c": 600}]
    )
    assert len(one_ranking) == 1
    assert one_names == ["Cu_ASDEP_T500C_001", "Cu_ASDEP_T600C_002"]

    no_names, no_ranking = build_experiment_names(
        ["Cu"], "ASDEP", [{"temperature_c": 500}, {"temperature_c": 500}]
    )
    assert no_ranking == []
    assert no_names == ["Cu_ASDEP_001", "Cu_ASDEP_002"]


def test_two_most_variable_parameters_define_name_in_rank_order():
    names, ranking = build_experiment_names(
        ["Cu", "Zn", "S"], "SULF",
        [
            {"duration_min": 10, "pressure_mTorr": 2, "temperature_c": 500},
            {"duration_min": 60, "pressure_mTorr": 10, "temperature_c": 600},
        ],
    )
    assert [item["parameter"] for item in ranking[:2]] == ["duration_min", "pressure_mTorr"]
    assert names[0] == "Cu-Zn-S_SULF_t10m_P2mT_001"
    assert names[1] == "Cu-Zn-S_SULF_t60m_P10mT_002"


def test_equal_rounded_values_still_have_unique_sequence_numbers():
    names, _ = build_experiment_names(
        ["Cu", "Zn", "S"], "SULF",
        [{"duration_min": 30.001}, {"duration_min": 30.002}],
    )
    assert names == ["Cu-Zn-S_SULF_t30m_001", "Cu-Zn-S_SULF_t30m_002"]


def test_metadata_booleans_and_identifiers_are_not_ranked():
    ranked = rank_varying_parameters([
        {"temperature_c": 500, "enabled": False, "experiment_id": "EXP_0001"},
        {"temperature_c": 600, "enabled": True, "experiment_id": "EXP_0002"},
    ])
    assert [item["parameter"] for item in ranked] == ["temperature_c"]


def test_experiment_process_code_uses_the_actual_assigned_treatment():
    names, _ = build_experiment_names(
        ["Cu", "Zn", "S"], "SULF-OX",
        [
            {"post_processing_method": "Sulfurization", "duration_min": 10},
            {"post_processing_method": "Oxidation", "duration_min": 20},
        ],
    )
    assert names[0].startswith("Cu-Zn-S_SULF_")
    assert names[1].startswith("Cu-Zn-O_OX_")
