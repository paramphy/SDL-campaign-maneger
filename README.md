# SDL Campaign Manager

A web application for defining, preparing, and organizing combinatorial thin-film experiments. Researchers configure campaign-level scientific objectives and synthesis/characterization settings; the application stores the campaign definition as YAML and generates individual experiment setup files.

The Campaign Manager is a preparation and configuration tool. It does not directly control instruments. Experiment execution is handled by the separate SDL orchestration and instrument-agent software.

## What the application does

- Builds campaign definitions using the configured periodic-table target list.
- Lets the researcher specify relative stoichiometric coefficients for selected deposition targets.
- Configures deposition and post-processing stages independently.
- Supports fixed values and lower/upper ranges for scientific parameters.
- Generates experiment designs using Latin hypercube sampling or a linear-range grid.
- Writes one YAML setup file for each generated experiment.
- Produces a CSV table and interactive Plotly HTML plots describing the generated design.
- Stores campaign versions and keeps campaign metadata in the application database.
- Can write a campaign-level CALPHAD request for an externally configured solver adapter.

## Installation and launch (Windows)

1. Back up the existing `config/app_config.yaml`, `data/`, and campaign storage folder.
2. Deploy the application source, including the `app/` directory.
3. Merge the supplied `config/options.yaml` settings while preserving the existing `config/app_config.yaml`.
4. Edit `config/options.yaml` and set `available_elements` to the symbols of the sputtering targets physically available in the lab. For example, `['Cu', 'Zn', 'S']`. An empty list enables all elements.
5. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

6. Run `run_windows.bat` and open [http://localhost:8001/](http://localhost:8001/).

For a hidden background process and automatic startup at Windows sign-in, see [WINDOWS_BACKGROUND_TUTORIAL.md](WINDOWS_BACKGROUND_TUTORIAL.md).

## Creating a campaign

1. Open **New campaign**.
2. Select the available deposition target elements in the periodic table.
3. Enter the researcher/group name and the scientific objective.
4. Enable or disable deposition and post-processing as appropriate.
5. Configure each active scientific parameter as either:
   - **Fixed** — one value is used for every experiment.
   - **Vary** — lower and upper bounds are sampled to create the experiment set.
6. Choose the experiment preparation method and requested number of experiments.
7. Select the required characterization techniques and save the campaign.
8. Generate the experiment set from the campaign detail page.

The form has one deposition-thickness control, represented internally by the `thickness_AD` parameter. It can be fixed or varied like the other numeric deposition parameters. The unused `materials.areal_density` field is not copied into generated experiment YAML.

### Deposition and post-processing

Deposition parameters can include:

- Target-element stoichiometry coefficients.
- Thickness / areal density (`thickness_AD`).
- Sputtering pressure (`pressure_mTorr`).
- Deposition rate (`rate_%`).
- The combinatorial-deposition flag.

Post-processing supports the configured methods Sulfurization, Oxidation, and Annealing. Its numeric setpoints include:

- RTP temperature (`temperature_c`).
- Treatment duration (`duration_min`).
- Gas pressure (`gas_pressure_hPa`).
- Ramp rate (`ramp_C_per_min`).
- Cooling rate (`cooling_rate_c_per_min`).
- Quench threshold (`quench_at_percent`).

Only parameters belonging to enabled stages are used for newly generated experiments. Stale parameters for disabled stages in older campaign definitions are ignored during generation.

The RTP setup contains one treatment step. The generated experiment YAML stores its setpoints under `synthesis.post_processing.setpoints.steps[0]`.

### Experiment preparation methods

**Latin hypercube sampling**

Creates a space-filling design by stratifying each varying parameter range. The random seed is recorded in the campaign definition so that the design can be reproduced.

**Linear-range grid**

Assigns evenly spaced levels to each varying parameter. The number of levels per dimension is selected from the requested experiment count, and exactly the requested number of points is selected from the implicit grid. The full Cartesian product is not materialized. This method is deterministic and does not use the random seed.

If all active parameters are fixed, the application generates one unique experiment, even if a larger experiment count was requested. The generation manifest records the requested and actual counts.

## Naming and orchestration compatibility

The naming scheme deliberately separates **stable machine identifiers** from **human-readable descriptive names**.

### Stable identifiers — do not change

The following identifiers and paths are part of the file-system contract used by downstream orchestration and instrument agents:

- Campaign ID, for example `CMP_Cu-Zn-S_SULF_20261225T084500Z`, remains the database/API identity. New IDs are derived from the immutable descriptive campaign name; existing IDs are never rewritten.
- Experiment ID, for example `EXP_0001`, remains the stable orchestration/task identity.
- Experiment setup filename remains `experiment_setup.yaml`.

New campaign folders and experiment folders use descriptive names. The stable IDs remain in the YAML and generation manifest. Orchestration must resolve experiment IDs to directories through `experiments/generation_manifest.yaml`; it must not assume that an experiment directory is named `EXP_xxxx`.

### Descriptive campaign name

The campaign name is generated from the selected target elements, process code, and campaign creation time:

```text
<ELEMENTS>_<PROCESS>_<UTC_TIMESTAMP>
```

Example:

```text
Cu-Zn-S_SULF_20261225T084500Z
```

The selected target elements retain their selection order. Sulfur (`S`) and oxygen (`O`) are appended to the descriptive material token when sulfurization or oxidation is selected and the element is not already present. Process codes are:

| Process | Code |
|---|---|
| Sulfurization | `SULF` |
| Oxidation | `OX` |
| Annealing | `ANN` |
| Sulfurization + Oxidation | `SULF-OX` |
| No post-processing | `ASDEP` |

The UTC creation timestamp is persisted in the campaign YAML and reused when the campaign is reopened or edited. The campaign ID is a readable `CMP_<campaign-name>` identifier. A campaign folder name is fixed at creation; editing the campaign does not rename its folder or change its descriptive campaign identity. Existing campaigns continue using the storage path already recorded in the database.

### Descriptive experiment name

Each generated experiment YAML contains an additional `experiment_name` field. Its format is:

```text
<ELEMENTS>_<PROCESS>_<PARAMETER1><VALUE1>_<PARAMETER2><VALUE2>_<SEQUENCE>
```

For example:

```text
Cu-Zn-S_SULF_t30m_P5mT_001
```

The application ranks genuinely varying scientific numeric parameters using their normalized range:

```text
(maximum - minimum) / max(abs(minimum), abs(maximum))
```

The two parameters with the largest normalized ranges are included in the descriptive name. Fixed parameters, metadata, booleans, and internal identifiers are excluded. If only one scientific parameter varies, only that parameter is included. If none vary, the name contains the material token, process code, and sequence number.

Parameter abbreviations include `T` (temperature), `t` (duration), `D` (deposition thickness / AD), `P` (sputtering pressure), and `X<Element>` (stoichiometry coefficient). Values are formatted compactly for use in names. The `D...nm` label is a descriptive naming convention; it does not convert or change the stored `thickness_AD` value or its units. Experiment YAML is written without YAML anchors/aliases, so repeated dictionaries are serialized independently.

The final three-digit sequence component keeps descriptive names unique when rounded parameter values coincide. The complete parameter ranking is saved in the generation manifest and campaign naming metadata.

**Important:** `experiment_name` is both the descriptive name and the new experiment-directory name. It does not replace `experiment_id`. Orchestration should continue using the stable `experiment_id` as its identity and resolve its folder using the manifest mapping.

## Generated files

A campaign storage directory has the following general structure:

```text
<ELEMENTS>_<PROCESS>_<UTC_TIMESTAMP>/
  campaign_master.yaml
  experiment_setup.yaml
  versions/
    v001/
      experiment_setup.yaml
  experiments/
    generation_manifest.yaml
    <descriptive-experiment-name>/
      experiment_setup.yaml
    <descriptive-experiment-name>/
      experiment_setup.yaml
  analysis/
    parameter_variations.csv
    plots/
      <parameter>.html
      experiment_space.html
      parallel_coordinates.html
  calphad/
    request.yaml
    status.json
    result.json
```

- `campaign_master.yaml` is the current campaign definition used for experiment generation.
- `experiment_setup.yaml` at the campaign root is the compatibility copy of the latest campaign definition.
- `versions/` stores saved campaign-definition versions.
- Each `experiments/<experiment_name>/experiment_setup.yaml` contains the sampled values, stable `experiment_id`, descriptive `experiment_name`, and descriptive `campaign_name`.
- `generation_manifest.yaml` maps each stable `experiment_id` to its descriptive name, directory, and setup filename, in addition to generation and parameter-ranking metadata.
- `analysis/` contains the sampled parameter table and plots. Each sampled numeric parameter has its own plot; an experiment-space plot is also produced when at least two numeric parameters are available.

Do not generate a second experiment set in the same campaign folder without first archiving or removing the previous experiment folders. Generation stops if any experiment directories are already present, including folders from the previous `EXP_xxxx` layout. Existing experiment folders are deliberately not overwritten. Existing campaigns retain the storage path already recorded in the database; only newly created campaigns use descriptive campaign-folder names.

## Characterization options

The campaign form can configure the available characterization techniques, including:

- Hyperspectral imaging in reflection-only or reflection-and-transmission mode.
- RGB imaging in transmission mode.
- Sheet-resistance measurement.
- XRD, Raman, SEM/EDS, optical profilometry, and the Thorlabs camera.

The selected characterization configuration is copied into each generated experiment setup.

## CALPHAD integration

When CALPHAD is enabled and a campaign definition is saved, the Campaign Manager writes one campaign-level CALPHAD request. It does not run a separate CALPHAD calculation for every experiment.

Actual phase or Gibbs-energy calculations require an external solver adapter configured through `CALPHAD_COMMAND`. See [CALPHAD_ADAPTER.md](CALPHAD_ADAPTER.md). This repository does not itself provide a thermodynamic database, solver licence, or solver-specific adapter.

## Background execution on Windows

See [WINDOWS_BACKGROUND_TUTORIAL.md](WINDOWS_BACKGROUND_TUTORIAL.md). The documented setup uses `install_windows.bat` and Windows Task Scheduler to run `start_background.ps1`. Logs are written to `logs/`; use `stop_background.ps1` to stop the background process.

## Tests

Install development dependencies and run the regression suite:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
```

Tests cover campaign serialization, experiment generation, naming metadata, and the compatibility requirement that descriptive experiment names do not alter internal experiment IDs, folder names, or setup filenames.
