"""Latin-hypercube experiment generation and campaign-level CALPHAD request helpers.

CALPHAD execution is delegated to a configured external solver adapter. The
Campaign Manager writes one campaign-level request; it never runs CALPHAD once
per generated experiment.
"""
from __future__ import annotations
import json, math, os, shlex, subprocess
from pathlib import Path
from datetime import datetime, timezone

import yaml
import numpy as np
from scipy.stats import qmc
import plotly.express as px
import pandas as pd

from app.naming import build_experiment_names


class ReadableSafeDumper(yaml.SafeDumper):
    """Avoid YAML anchors for repeated scientific dictionaries."""
    def ignore_aliases(self, data):
        return True


def _utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _linear_grid_samples(varied, n_samples: int):
    """Return exactly n_samples points selected evenly from a balanced grid.

    Each varied dimension receives the same number of evenly spaced levels,
    m = ceil(n_samples ** (1 / dimensions)). The Cartesian grid therefore has
    at least n_samples points. To avoid materialising a potentially enormous
    Cartesian product, choose n_samples evenly distributed flat indices and
    decode them into grid coordinates.
    """
    dimensions = len(varied)
    if dimensions == 0:
        return np.empty((n_samples, 0))
    levels = max(2, math.ceil(n_samples ** (1.0 / dimensions)))
    total = levels ** dimensions  # Python integers avoid overflow.
    if n_samples == 1:
        flat_indices = [total // 2]
    else:
        flat_indices = [(i * (total - 1)) // (n_samples - 1) for i in range(n_samples)]
    unit = np.empty((n_samples, dimensions), dtype=float)
    for row, flat in enumerate(flat_indices):
        value = flat
        digits = [0] * dimensions
        for col in range(dimensions - 1, -1, -1):
            digits[col] = value % levels
            value //= levels
        unit[row, :] = np.asarray(digits, dtype=float) / (levels - 1)
    return unit


def generate_experiments(master: dict, output_dir: Path, n_samples: int, seed: int | None = None):
    if not isinstance(n_samples, int) or not 1 <= n_samples <= 10000:
        raise ValueError("Number of experiments must be between 1 and 10,000.")
    mats = master.get("materials", {})
    elements = mats.get("elements", [])
    ranges = dict(master.get("experiment_design", {}).get("parameters", {}))
    synthesis = master.get("synthesis", {})
    deposition_enabled = bool(synthesis.get("deposition", {}).get("enabled", False))
    processing_enabled = bool(synthesis.get("post_processing", {}).get("enabled", False))
    # Ignore stale/legacy parameter entries belonging to a disabled stage.
    for key in list(ranges):
        if key.startswith("stoichiometry_") and not deposition_enabled:
            ranges.pop(key)
        elif key in {"gas_pressure_hPa", "ramp_C_per_min", "temperature_c", "duration_min", "cooling_rate_c_per_min", "quench_at_percent"} and not processing_enabled:
            ranges.pop(key)
        elif key in {"thickness_AD", "pressure_mTorr", "rate_%"} and not deposition_enabled:
            ranges.pop(key)
    varied, constants = [], {}
    for key, spec in ranges.items():
        if spec.get("vary", False):
            lo, hi = float(spec["lower"]), float(spec["upper"])
            if not (math.isfinite(lo) and math.isfinite(hi) and lo <= hi):
                raise ValueError(f"Invalid bounds for {key}.")
            if lo == hi:
                constants[key] = lo
            else:
                varied.append((key, lo, hi))
        else:
            val = float(spec["value"])
            if not math.isfinite(val):
                raise ValueError(f"Invalid fixed value for {key}.")
            constants[key] = val

    requested_samples = n_samples
    # A campaign with no varying parameters has only one unique definition.
    # Do not create duplicate experiment folders just to satisfy the requested count.
    if not varied:
        n_samples = 1

    sampling_method = master.get("experiment_design", {}).get("sampling_method", "latin_hypercube")
    if sampling_method == "latin_hypercube":
        sampler = qmc.LatinHypercube(d=len(varied), seed=seed) if varied else None
        unit = sampler.random(n=n_samples) if sampler else np.empty((n_samples, 0))
    elif sampling_method == "linear_grid":
        unit = _linear_grid_samples(varied, n_samples)
    else:
        raise ValueError(f"Unsupported experiment sampling method: {sampling_method}")
    sampled = {}
    for j, (key, lo, hi) in enumerate(varied):
        sampled[key] = qmc.scale(unit[:, [j]], [lo], [hi]).ravel()

    proc = synthesis.get("post_processing", {})
    methods = proc.get("methods") or ([proc.get("method")] if proc.get("method") else [])
    methods = [m for m in methods if m]
    if proc.get("enabled") and not methods:
        raise ValueError("Select at least one post-processing method.")
    deposition = synthesis.get("deposition", {})

    out = Path(output_dir)
    exp_root = out / "experiments"
    exp_root.mkdir(parents=True, exist_ok=True)
    existing_experiment_dirs = [path for path in exp_root.iterdir() if path.is_dir()]
    if existing_experiment_dirs:
        raise FileExistsError(
            "Experiment directories already exist. Archive or remove the previous "
            "experiment set before generating a new one."
        )
    rows = []
    experiment_payloads = []
    for i in range(n_samples):
        values = dict(constants)
        values.update({k: float(v[i]) for k, v in sampled.items()})
        composition = {el: values.get(f"stoichiometry_{el}") for el in elements}
        composition = {k: v for k, v in composition.items() if v is not None}
        # Preserve coefficients as user-defined relative stoichiometric ratios.
        proc_setpoints = proc.get("setpoints", {})
        atmosphere = proc.get("atmosphere")
        gas_pressure = values.get("gas_pressure_hPa")
        gas_pressures = ({atmosphere: gas_pressure} if atmosphere and gas_pressure is not None else {})
        post = {
            "enabled": bool(proc.get("enabled", False)),
            "methods": methods if proc.get("enabled", False) else [],
            "method": methods[i % len(methods)] if methods and proc.get("enabled", False) else None,
            "atmosphere": atmosphere,
            "setpoints": {
                "steps": [{
                    "gas_pressures_hPa": gas_pressures,
                    "flow": bool(proc_setpoints.get("flow", False)),
                    "ramp_C/min": values.get("ramp_C_per_min"),
                    "temperature_C": values.get("temperature_c"),
                    "time_min": values.get("duration_min"),
                }],
                "cool_-C/min": values.get("cooling_rate_c_per_min"),
                "quench_at_%": values.get("quench_at_percent"),
                "forced_cooling": bool(proc_setpoints.get("forced_cooling", True)),
            },
            "recipe_reference": proc.get("recipe_reference"),
        }
        dep_setpoints = deposition.get("setpoints", {})
        deposition_output = {
            key: value for key, value in deposition.items() if key != "setpoints"
        }
        if deposition.get("enabled"):
            deposition_output["setpoints"] = {
                "thickness_AD": values.get("thickness_AD"),
                "composition": composition,
                "pressure_mTorr": values.get("pressure_mTorr"),
                "rate_%": values.get("rate_%"),
                "combi": bool(dep_setpoints.get("combi", True)),
            }
        exp = {
            "schema_version": "2.0",
            "campaign_id": master["campaign"]["id"],
            "campaign_name": master.get("campaign", {}).get("name"),
            "experiment_id": f"EXP_{i+1:04d}",
            "generated_at": _utc(),
            "materials": {"elements": elements, "stoichiometry": dict(composition)},
            "synthesis": {"deposition": deposition_output,
                          "post_processing": post},
            "characterization": master.get("characterization", []),
            "campaign_definition": "../../campaign_master.yaml",
        }
        experiment_payloads.append(exp)
        row = {"experiment_id": exp["experiment_id"], **values,
               "post_processing_method": post["method"] or ""}
        rows.append(row)

    process = master.get("campaign", {}).get("process_code")
    if not process:
        from app.naming import process_code
        process = process_code(methods, bool(proc.get("enabled", False)))
    experiment_names, parameter_ranking = build_experiment_names(elements, process, rows)
    experiment_mapping = []
    for index, (row, descriptive_name, experiment_data) in enumerate(
        zip(rows, experiment_names, experiment_payloads), start=1
    ):
        # The descriptive name is the directory name; the stable EXP_xxxx ID
        # remains in YAML and in the manifest for orchestration/task identity.
        if not descriptive_name or len(descriptive_name) > 180 or not all(
            char.isalnum() or char in "-_." for char in descriptive_name
        ) or descriptive_name.endswith((".", " ")):
            raise ValueError(f"Generated experiment name is not a safe folder name: {descriptive_name!r}")
        experiment_dir = exp_root / descriptive_name
        experiment_dir.mkdir(parents=True, exist_ok=False)
        row["experiment_name"] = descriptive_name
        experiment_data["experiment_name"] = descriptive_name
        experiment_data["campaign_name"] = master.get("campaign", {}).get("name")
        experiment_file = experiment_dir / "experiment_setup.yaml"
        experiment_file.write_text(
            yaml.dump(experiment_data, Dumper=ReadableSafeDumper, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
        experiment_mapping.append({
            "experiment_id": row["experiment_id"],
            "experiment_name": descriptive_name,
            "directory": descriptive_name,
            "setup_file": "experiment_setup.yaml",
        })

    # Save machine-readable design table.
    import csv
    keys = list(dict.fromkeys(k for row in rows for k in row))
    (out / "analysis").mkdir(parents=True, exist_ok=True)
    with (out / "analysis" / "parameter_variations.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=keys); writer.writeheader(); writer.writerows(rows)

    plots = out / "analysis" / "plots"
    plots.mkdir(parents=True, exist_ok=True)
    numeric_keys = [k for k in keys if k not in {"experiment_id", "post_processing_method"}
                    and any(isinstance(r.get(k), (int, float)) for r in rows)]
    # Interactive Plotly outputs. HTML files are self-contained with the Plotly
    # JavaScript bundle, so they can be opened directly from the campaign folder.
    frame = pd.DataFrame(rows)
    frame["experiment_id"] = [row["experiment_id"] for row in rows]
    for key in numeric_keys:
        fig = px.scatter(
            frame, x="experiment_id", y=key,
            hover_data=[column for column in numeric_keys if column != key],
            title=f"{key.replace('_', ' ').title()} across generated experiments",
            labels={"experiment_id": "Experiment", key: key.replace("_", " ")},
        )
        fig.update_traces(marker={"size": 9})
        fig.update_layout(template="plotly_white", hovermode="closest")
        fig.write_html(plots / f"{key}.html", include_plotlyjs="cdn", full_html=True)

    if len(numeric_keys) >= 2:
        x_key, y_key = numeric_keys[:2]
        fig = px.scatter(
            frame, x=x_key, y=y_key, color="post_processing_method",
            hover_name="experiment_id", hover_data=numeric_keys,
            title="Sampled experiment space",
            labels={x_key: x_key.replace("_", " "), y_key: y_key.replace("_", " ")},
        )
        fig.update_traces(marker={"size": 10})
        fig.update_layout(template="plotly_white", hovermode="closest")
        fig.write_html(plots / "experiment_space.html", include_plotlyjs="cdn", full_html=True)

        # Plot the generated setpoints directly, without min-max normalization.
        # Plotly gives each dimension its own axis range, so values remain in
        # their original units and can be interpreted as real experimental
        # setpoints (rather than relative 0–1 coordinates).
        parameter_space = frame[numeric_keys].astype(float).copy()
        parameter_space.insert(0, "experiment_id", frame["experiment_id"])
        fig = px.parallel_coordinates(
            parameter_space,
            dimensions=numeric_keys,
            color=numeric_keys[0],
            labels={key: key.replace("_", " ") for key in numeric_keys},
            title=f"Parallel coordinates — {len(rows)} experiments",
        )
        fig.update_layout(
            template="plotly_white",
            height=650,
            coloraxis_colorbar_title_text=numeric_keys[0].replace("_", " "),
        )
        fig.write_html(plots / "parallel_coordinates.html", include_plotlyjs="cdn", full_html=True)

    # Composition-space plots use only stoichiometry coefficients that were
    # actually varied in the campaign. Convert relative coefficients to atomic
    # fractions for meaningful binary/ternary/quaternary composition diagrams.
    varied_stoichiometry = [
        key for key, _, _ in varied if key.startswith("stoichiometry_")
    ]
    if len(varied_stoichiometry) in {2, 3, 4}:
        composition = frame[varied_stoichiometry].astype(float).copy()
        totals = composition.sum(axis=1)
        if (totals > 0).all() and (composition >= 0).all().all():
            fractions = composition.div(totals, axis=0)
            element_labels = {
                key: key.removeprefix("stoichiometry_")
                for key in varied_stoichiometry
            }
            composition_plot = fractions.copy()
            composition_plot["experiment_id"] = frame["experiment_id"]
            for key in varied_stoichiometry:
                composition_plot[f"{element_labels[key]} coefficient"] = frame[key]
            if len(varied_stoichiometry) == 2:
                first, second = varied_stoichiometry
                fig = px.scatter(
                    composition_plot,
                    x=first,
                    y=second,
                    hover_data=[f"{element_labels[key]} coefficient" for key in varied_stoichiometry],
                    hover_name="experiment_id",
                    labels={
                        first: f"{element_labels[first]} atomic fraction",
                        second: f"{element_labels[second]} atomic fraction",
                    },
                    title="Binary composition space",
                )
                fig.update_layout(template="plotly_white", xaxis_range=[0, 1], yaxis_range=[0, 1])
                fig.write_html(plots / "stoichiometry_binary.html", include_plotlyjs="cdn", full_html=True)
            elif len(varied_stoichiometry) == 3:
                a, b, c = varied_stoichiometry
                fig = px.scatter_ternary(
                    composition_plot,
                    a=a, b=b, c=c,
                    hover_name="experiment_id",
                    hover_data=[f"{element_labels[key]} coefficient" for key in varied_stoichiometry],
                    labels={key: element_labels[key] for key in varied_stoichiometry},
                    title="Ternary composition space",
                )
                fig.update_layout(template="plotly_white")
                fig.write_html(plots / "stoichiometry_ternary.html", include_plotlyjs="cdn", full_html=True)
            else:
                # Project four-component fractions into tetrahedral Cartesian
                # coordinates for an interactive 3D quaternary composition plot.
                a, b, c, d = varied_stoichiometry
                root3 = math.sqrt(3.0)
                root23 = math.sqrt(2.0 / 3.0)
                x = fractions[b] + 0.5 * fractions[c] + 0.5 * fractions[d]
                y = (root3 / 2.0) * fractions[c] + (root3 / 6.0) * fractions[d]
                z = root23 * fractions[d]
                tetrahedral_plot = pd.DataFrame({
                    "x": x, "y": y, "z": z,
                    "experiment_id": composition_plot["experiment_id"],
                })
                for key in varied_stoichiometry:
                    tetrahedral_plot[f"{element_labels[key]} atomic fraction"] = fractions[key]
                    tetrahedral_plot[f"{element_labels[key]} coefficient"] = frame[key]
                fig = px.scatter_3d(
                    tetrahedral_plot,
                    x="x", y="y", z="z",
                    color=f"{element_labels[d]} atomic fraction",
                    hover_name="experiment_id",
                    hover_data=[
                        f"{element_labels[key]} atomic fraction"
                        for key in varied_stoichiometry
                    ] + [
                        f"{element_labels[key]} coefficient"
                        for key in varied_stoichiometry
                    ],
                    labels={"x": "Tetrahedral X", "y": "Tetrahedral Y", "z": "Tetrahedral Z",
                            f"{element_labels[d]} atomic fraction": f"{element_labels[d]} atomic fraction"},
                    title="Quaternary composition space",
                )
                fig.update_layout(template="plotly_white")
                fig.write_html(plots / "stoichiometry_quaternary.html", include_plotlyjs="cdn", full_html=True)

    manifest = {"campaign_id": master["campaign"]["id"],
                "campaign_name": master.get("campaign", {}).get("name"),
                "number_of_experiments": n_samples,
                "experiments": experiment_mapping,
                "requested_number_of_experiments": requested_samples,
                "generation_note": ("No varying parameters were defined; generated one unique experiment." if not varied else None),
                "sampling_method": sampling_method, "seed": seed,
                "generated_at": _utc(), "experiment_ids": [r["experiment_id"] for r in rows],
                "experiment_names": experiment_names,
                "naming": {"process_code": process, "selected_parameters": parameter_ranking[:2],
                           "parameter_ranking": parameter_ranking}}
    (out / "experiments" / "generation_manifest.yaml").write_text(
        yaml.dump(manifest, Dumper=ReadableSafeDumper, sort_keys=False), encoding="utf-8")
    return manifest


def create_calphad_request(master: dict, campaign_dir: Path):
    """Create exactly one request per campaign-definition version hash."""
    import hashlib
    definition = yaml.safe_dump(master, sort_keys=True).encode("utf-8")
    digest = hashlib.sha256(definition).hexdigest()
    folder = Path(campaign_dir) / "calphad"
    folder.mkdir(parents=True, exist_ok=True)
    status_path = folder / "status.json"
    if status_path.exists():
        try:
            old = json.loads(status_path.read_text(encoding="utf-8"))
            if old.get("definition_sha256") == digest:
                return old
        except Exception:
            pass
    request = {
        "request_id": f"CALPHAD_{master['campaign']['id']}_{digest[:12]}",
        "campaign_id": master["campaign"]["id"], "definition_sha256": digest,
        "elements": master.get("materials", {}).get("elements", []),
        "stoichiometry_ranges": master.get("experiment_design", {}).get("parameters", {}),
        "phase_generation": master.get("computational", {}).get("phase_generation", {"enabled": False}),
        "phase_list_source": "campaign-level Materials Project + MatterSim workflow",
        "calphad": master.get("computational", {}).get("calphad", {}),
        "requested_at": _utc(),
        "scope": "campaign_definition_only; not per experiment",
        "expected_outputs": ["phase list", "Gibbs energy by phase", "solver metadata"],
    }
    (folder / "request.yaml").write_text(yaml.safe_dump(request, sort_keys=False), encoding="utf-8")
    status = {"status": "queued", "definition_sha256": digest, "request_id": request["request_id"],
              "message": "Request written. Configure CALPHAD_COMMAND to execute a solver adapter."}
    status_path.write_text(json.dumps(status, indent=2), encoding="utf-8")
    command = os.getenv("CALPHAD_COMMAND", "").strip()
    if command:
        args = shlex.split(command) + ["--request", str(folder / "request.yaml"), "--output", str(folder)]
        try:
            subprocess.Popen(args, cwd=str(Path(campaign_dir)))
            status["status"] = "submitted"
            status["message"] = "Submitted to configured CALPHAD adapter. Check solver output/status."
        except Exception as exc:
            status["status"] = "error"; status["message"] = str(exc)
        status_path.write_text(json.dumps(status, indent=2), encoding="utf-8")
    return status
