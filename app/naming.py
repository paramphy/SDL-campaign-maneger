"""Human-readable campaign and experiment naming helpers."""
from __future__ import annotations

from datetime import datetime, timezone
import math

PROCESS_CODES = {"Sulfurization": "SULF", "Oxidation": "OX", "Annealing": "ANN"}
PARAMETER_FORMATS = {
    "temperature_c": ("T", "C", "RTP temperature"),
    "duration_min": ("t", "m", "RTP duration"),
    "thickness_AD": ("D", "nm", "Deposition thickness"),
    "pressure_mTorr": ("P", "mT", "Sputtering pressure"),
    "rate_%": ("R", "%", "Deposition rate"),
    "gas_pressure_hPa": ("GP", "hPa", "RTP gas pressure"),
    "ramp_C_per_min": ("RR", "Cpm", "RTP ramp rate"),
    "cooling_rate_c_per_min": ("CR", "Cpm", "Cooling rate"),
    "quench_at_percent": ("Q", "%", "Quench threshold"),
}


def normalize_created_at(value=None):
    if value is None:
        parsed = datetime.now(timezone.utc)
    elif isinstance(value, str):
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    else:
        parsed = value
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).replace(microsecond=0)


def timestamp_token(value=None):
    return normalize_created_at(value).strftime("%Y%m%dT%H%M%SZ")


def process_code(methods=None, enabled=True):
    if not enabled:
        return "ASDEP"
    ordered = [name for name in ("Sulfurization", "Oxidation", "Annealing") if name in (methods or [])]
    return "-".join(PROCESS_CODES[name] for name in ordered) or "ASDEP"


def elements_token(elements, code=None):
    # Selected elements are sputtering targets. Sulfur and oxygen are included
    # in the descriptive material-system token when those treatments are used.
    ordered = list(elements)
    if code and "SULF" in code.split("-") and "S" not in ordered:
        ordered.append("S")
    if code and "OX" in code.split("-") and "O" not in ordered:
        ordered.append("O")
    return "-".join(str(element) for element in ordered)


def campaign_name(elements, methods, created_at, processing_enabled=True):
    code = process_code(methods, processing_enabled)
    return f"{elements_token(elements, code)}_{code}_{timestamp_token(created_at)}"


def _is_scientific_number(key, value):
    return (
        (key in PARAMETER_FORMATS or key.startswith("stoichiometry_"))
        and isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def rank_varying_parameters(rows):
    """Rank genuinely varying scientific parameters by normalized range."""
    if not rows:
        return []
    keys = list(dict.fromkeys(key for row in rows for key in row))
    ranking = []
    for key in keys:
        values = [row.get(key) for row in rows]
        if not values or any(not _is_scientific_number(key, value) for value in values):
            continue
        values = [float(value) for value in values]
        minimum, maximum = min(values), max(values)
        if minimum == maximum:
            continue
        denominator = max(abs(minimum), abs(maximum))
        score = (maximum - minimum) / denominator if denominator else 0.0
        if key.startswith("stoichiometry_"):
            element = key.removeprefix("stoichiometry_")
            abbreviation, unit, label = f"X{element}", "", f"{element} stoichiometry"
        else:
            abbreviation, unit, label = PARAMETER_FORMATS[key]
        ranking.append({
            "parameter": key, "label": label, "abbreviation": abbreviation,
            "unit": unit, "minimum": minimum, "maximum": maximum,
            "relative_spread": score,
        })
    ranking.sort(key=lambda item: (-item["relative_spread"], item["parameter"]))
    for index, item in enumerate(ranking, 1):
        item["rank"] = index
    return ranking


def _format_value(value):
    return f"{float(value):.4g}".replace("-", "m").replace(".", "p").replace("+", "")


def build_experiment_names(elements, code, rows):
    """Use the two most variable parameters, followed by a stable sequence."""
    ranking = rank_varying_parameters(rows)
    selected = ranking[:2]
    names = []
    for index, row in enumerate(rows, 1):
        row_method = row.get("post_processing_method")
        row_code = process_code([row_method], True) if row_method else code
        parts = [elements_token(elements, row_code), row_code]
        for parameter in selected:
            parts.append(
                f"{parameter['abbreviation']}{_format_value(row[parameter['parameter']])}{parameter['unit']}"
            )
        parts.append(f"{index:03d}")
        names.append("_".join(parts))
    return names, ranking
