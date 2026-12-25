# SDL Campaign Manager

## What changed

- Periodic-table elements can be disabled by configuring `available_elements` in `config/options.yaml`.
- Manual candidate-composition entry has been removed.
- Each selected element has a parameter control: vary between lower/upper stoichiometry limits or keep a fixed coefficient.
- Processing methods are clickable multi-select options: Sulfurization, Oxidation, Annealing.
- Processing temperature, duration and cooling rate can independently vary or remain fixed.
- User specifies the exact number of experiments (1–10,000) and chooses either Latin hypercube sampling or a linear-range grid.
- Linear-range grid mode calculates a balanced number of evenly spaced levels per varying dimension from the requested experiment count, then selects exactly that many evenly distributed grid points without materialising the full Cartesian product.
- Each experiment gets its own `experiments/EXP_xxxx/experiment_setup.yaml`.
- Campaign-level CSV and plots are saved in `analysis/` and displayed on the campaign detail page.
- Materials Project and MatterSim are represented by one campaign-level candidate-phase generation option. The resulting phase list belongs to the campaign definition, not individual experiment files.
- CALPHAD is requested once from the campaign definition content, not from individual experiment files.
- Removed unused free-text notes, material-system and candidate-phase inputs, deposition source-material input, and characterization measurement-coordinate input.

## Install / run (Windows)

1. Back up the existing `config/app_config.yaml`, `data/`, and campaign storage folder.
2. Replace the application source with the supplied `app/` folder; merge `config/options.yaml` and preserve your `config/app_config.yaml`.
3. Edit `config/options.yaml` and set `available_elements` to the symbols of targets physically available in the lab, e.g. `['Cu', 'Zn', 'S']` only if those are genuinely available. Empty list means all elements are enabled.
4. Grey periodic-table elements are unavailable targets. Configure `available_elements` with the exact symbols that are physically available; elements not in this list are grey and cannot be selected. An empty list intentionally keeps all elements enabled.
5. Install dependencies: `pip install -r requirements.txt`.
6. Run `run_windows.bat`, then open `http://localhost:8001/`.

## Generated campaign structure

```text
CAMPAIGN_ID/
  campaign_master.yaml
  experiment_setup.yaml              # compatibility copy of latest master
  versions/v001/experiment_setup.yaml
  experiments/
    generation_manifest.yaml
    EXP_0001/experiment_setup.yaml
    EXP_0002/experiment_setup.yaml
  analysis/
    parameter_variations.csv
    plots/*.png
  calphad/
    request.yaml
    status.json
    result.json                      # written by configured CALPHAD adapter
```

The generated coefficients are preserved as relative stoichiometric ratios and are
not automatically normalized. This avoids silently changing user-defined ratios.

## CALPHAD limitation

The Campaign Manager writes one idempotent campaign-level CALPHAD request when a
campaign definition is saved with CALPHAD enabled. To perform actual phase/Gibbs
energy calculations, configure `CALPHAD_COMMAND` to a solver adapter. See
`CALPHAD_ADAPTER.md`. The current package does not contain a thermodynamic database,
solver license, or a solver-specific adapter, so it does not claim to calculate
Gibbs energies by itself.

## Important operational note

Do not generate a second experiment set in the same campaign folder without
archiving/removing the previous `experiments/EXP_xxxx` folders. Existing experiment
folders are deliberately not overwritten.

## Experiment preparation methods

- **Latin hypercube sampling**: space-filling stratified sampling across the selected varying parameters.
- **Linear range grid**: each varying parameter is assigned evenly spaced levels. The number of levels per dimension is chosen from the requested experiment count (`ceil(N ** (1 / D))`, with at least two levels where possible); exactly N grid points are then selected evenly across the implicit Cartesian grid. Fixed parameters are unchanged.

The linear grid mode is a deterministic grid design (it does not use the random seed). For high-dimensional designs, the grid may have relatively few levels per parameter because the requested total number of experiments is fixed.

## Run in the Windows background

For a hidden background process and automatic startup at Windows sign-in, follow
[`WINDOWS_BACKGROUND_TUTORIAL.md`](WINDOWS_BACKGROUND_TUTORIAL.md). Use
`install_windows.bat` once, then configure Task Scheduler to run
`start_background.ps1`. The app writes logs to `logs/` and can be stopped with
`stop_background.ps1`.

## Preparation-stage controls and single-experiment behaviour

The campaign form now has independent enable controls for the sputtering/deposition stage and the sulfurization/post-processing stage. Sputtering composition limits are shown only when deposition is enabled. Processing temperature, duration, and cooling-rate controls are shown only when post-processing is enabled. Disabled-stage parameters are omitted from newly saved campaign definitions and ignored by experiment generation if they remain in an older definition.

The requested experiment count is used whenever at least one parameter has a genuine varying lower/upper range. If every parameter is fixed, or no preparation-stage parameters are active, the generator creates exactly one experiment folder and one `experiment_setup.yaml`, even if a larger requested count is stored in the campaign master file. The generation manifest records both the requested and actual experiment counts.


## Sputtering and single-step RTP setpoints

The campaign YAML remains schema version 2.0. Sputtering and RTP numeric values are
stored in the existing `experiment_design.parameters` mapping as fixed values or
lower/upper ranges, so the existing Latin-hypercube and linear-grid samplers handle
them consistently.

- Sputtering: thickness (AD), pressure (mTorr), rate (%), composition, and the
  combinatorial-deposition flag.
- RTP: one treatment step only, with gas pressure (hPa), gas-flow flag, ramp rate,
  temperature, and duration. Cooling rate, quench threshold, and forced-cooling
  flag are process-level setpoints.
- Characterization: hyperspectral imaging retains reflection-only or
  reflection-and-transmission modes; RGB imaging is added in transmission mode.
- The existing analysis output is retained. Every sampled numeric parameter gets
  its own plot under `analysis/plots/`, alongside the sampled experiment-space
  plot when at least two numeric parameters are present.

The generated experiment YAML places sampled values into
`synthesis.deposition.setpoints` and
`synthesis.post_processing.setpoints.steps[0]`. No retry counters or runtime
execution fields are added to the campaign definition.


## Tests

Install the development dependencies and run the regression tests:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
```

The tests cover campaign form serialization to schema version 2.0 and experiment
generation, including the single-step RTP setpoint structure. Runtime databases,
session secrets, logs, Python bytecode, and generated test campaigns are local
files and are excluded from version control.


## Automatic naming

Campaign names are generated as `ELEMENTS_PROCESS_UTC-TIMESTAMP`, for example
`Cu-Zn-S_SULF_20261225T084500Z`. The selected target elements retain the
periodic-table selection order; sulfur (`S`) and oxygen (`O`) are appended to
the descriptive material token for sulfurization and oxidation, respectively.
The creation timestamp is persisted in the campaign YAML and reused when the
campaign is reopened or edited. Supported process labels include `SULF`, `OX`,
`SULF-OX`, `ANN`, and `ASDEP`.

Experiment names follow `ELEMENTS_PROCESS_PARAMETER1VALUE1_PARAMETER2VALUE2_NUMBER`,
for example `Cu-Zn-S_SULF_t30m_P5mT_001`. After sampling, the Campaign Manager
ranks varying scientific numerical parameters using the normalized range
`(maximum - minimum) / max(abs(minimum), abs(maximum))`. The two highest-ranked
parameters are included in each name, in descending order, using concise
abbreviations and units (for example `T600C`, `t30m`, `D100nm`, `P5mT`).
Fixed parameters, metadata, booleans and identifiers are excluded. If only one
parameter varies, only that parameter is included; if none vary, the name
contains only the material, process and sequence number. A three-digit sequence
number preserves uniqueness when rounded parameter values coincide.

The complete parameter ranking is stored in the generation manifest and
campaign naming metadata. Descriptive names are stored separately in each
experiment YAML; stable `EXP_xxxx` IDs, folder names and instrument communication
filenames are unchanged. Existing analysis plots are retained; no additional
plots are introduced by the naming feature.


## Campaign form fields and deposition loading

The campaign identifier is generated internally and retained as the stable campaign
ID; it is not a researcher-entered name. The human-readable campaign and experiment
names are generated automatically. The form therefore asks the researcher only for
the researcher/group name and scientific objective in the campaign-information
section.

Areal density / deposition thickness is configured once in the deposition
parameter controls. It can either be varied between lower and upper limits or
kept constant. The separate optional areal-density field has been removed to avoid
two competing inputs for the same sample-loading quantity.
