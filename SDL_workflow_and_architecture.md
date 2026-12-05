# Self-Driving Laboratory (SDL): Workflow and Software Architecture

**Document status:** Working design\
**Purpose:** Consolidate the agreed SDL workflow, shared-folder
organization, campaign setup GUI, execution model, and NOMAD
data-management approach.

------------------------------------------------------------------------

## 1. Overall objective

Develop an end-to-end Self-Driving Laboratory for materials exploration.
A researcher defines a campaign, the system prepares a machine-readable
experiment setup, a central orchestrator coordinates execution,
instrument computers run their existing control software, and the
resulting data is analyzed and uploaded to NOMAD.

The system should reuse existing instrument-control and analysis
software. The campaign manager coordinates these tools; it does not
replace them.

## 2. Agreed infrastructure and operating model

  -----------------------------------------------------------------------
  Component                           Current design
  ----------------------------------- -----------------------------------
  Shared storage                      Windows network share (SMB),
                                      accessible to instrument computers

  Instrument software                 Existing programs are started
                                      independently and read
                                      configuration files

  Campaign setup                      A Python desktop GUI creates and
                                      validates the campaign setup

  Execution                           A separate orchestrator starts and
                                      coordinates the campaign

  Orchestrator location               One central computer

  Instrument computers                Execute tasks for their assigned
                                      instruments

  NOMAD                               A data-management computer
                                      periodically watches, archives and
                                      uploads experiment data
  -----------------------------------------------------------------------

### Responsibilities

-   **Campaign Manager GUI:** Defines the scientific campaign and
    generates its setup files.
-   **Central Orchestrator:** Reads the approved setup, manages task
    order and dependencies, and communicates task instructions through
    the shared folder.
-   **Instrument software:** Reads its assigned configuration, performs
    the measurement or process, saves data and reports completion.
-   **NOMAD Watchdog/uploader:** Monitors experiment folders, creates
    measurement-specific archives, uploads them and verifies the remote
    data.
-   **Analysis software:** Processes raw measurements and saves derived
    data and results without overwriting original data.

The shared folder is the common exchange point. It is not itself the
execution engine.

## 3. Scientific campaign workflow

A campaign follows this broad sequence. Not every characterization
technique must be enabled for every campaign.

``` mermaid
flowchart TD
    A([Create campaign]) --> B[Select elements and define objectives]
    B --> C[Retrieve possible phases from Materials Project]
    C --> D[Retrieve and assess MatterSim potentials]
    D --> E[Generate phase maps using Thermo-Calc / CALPHAD]
    E --> F[Select compositions and candidate conditions]
    F --> G[Design combinatorial thin-film deposition]
    G --> H[Define oxidation / sulfurization / other RTP treatment]
    H --> I[Select characterization measurements]
    I --> J[Review and validate campaign]
    J --> K[Generate campaign setup]
    K --> L[Central orchestrator executes campaign]
    L --> M[Collect and validate experimental data]
    M --> N[Analyze data and generate property maps]
    N --> O[Compare with computational predictions]
    O --> P[ML / optimization recommends next experiment]
    P --> Q{Continue campaign?}
    Q -->|Yes| F
    Q -->|No| R([Campaign completed])
```

### 3.1 Computational planning

1.  Select elements from the periodic table.
2.  Define the target material system and scientific objectives.
3.  Retrieve relevant compounds, structures and phases from Materials
    Project.
4.  Retrieve and evaluate suitable MatterSim potentials.
5.  Generate phase maps using Thermo-Calc and/or CALPHAD.
6.  Select candidate compositions and processing conditions for
    experimental investigation.

Computational predictions should be retained as campaign inputs and
linked to the experiments they motivate.

### 3.2 Experimental preparation

1.  Design the combinatorial deposition using the selected elemental
    source materials.
2.  Define deposition parameters, source configuration and sample
    geometry.
3.  Define post-processing conditions, such as oxidation or
    sulfurization in the rapid thermal processing (RTP) unit.
4.  Define the sample coordinates and measurement parameters for each
    enabled characterization technique.

### 3.3 Characterization

Current and planned techniques include:

-   Hyperspectral reflection spectroscopy.
-   Hyperspectral transmission spectroscopy.
-   Sheet-resistance mapping, with and without illumination.
-   X-ray diffraction (XRD).
-   Raman spectroscopy.
-   Additional techniques as they become available, for example SEM/EDS,
    profilometry or other measurements.

The campaign setup should allow techniques to be enabled or disabled
independently.

### 3.4 Analysis and feedback

-   Validate raw data and metadata.
-   Run the relevant analysis packages.
-   Extract properties and generate composition/property maps.
-   Compare experimental observations with computational predictions.
-   Use machine-learning models and uncertainty estimates to recommend
    further experiments.
-   Require researcher approval for new experiments initially;
    autonomous selection can be introduced later.

## 4. Simplified shared-folder structure

Keep the folder organization close to the existing NOMAD Watchdog
convention. Use one folder per campaign/experiment, with metadata files
at the top level and measurement-specific subfolders beneath it.

``` text
SDL/
│
├── Experimental_Data/
│   │
│   ├── CAM_2027_001_CuS_ZnS/
│   │   ├── experiment_setup.yaml
│   │   ├── experiment_details.json
│   │   ├── experiment_manifest.json
│   │   │
│   │   ├── Deposition/
│   │   ├── RTP/
│   │   ├── Sulfurization/
│   │   ├── Hyperspectral/
│   │   ├── Sheet_Resistance/
│   │
│   └── CAM_2027_002_Another_System/
│       └── ...
│
├── archive_cache/
│   └── CAM_2027_001_CuS_ZnS/
│       ├── CAM_2027_001_CuS_ZnS.Deposition.zip
│       ├── CAM_2027_001_CuS_ZnS.RTP.zip
│       ├── CAM_2027_001_CuS_ZnS.Hyperspectral.zip
│       ├── CAM_2027_001_CuS_ZnS.Sheet_Resistance.zip
│       └── ...
│
└── system_config/
    ├── instrument_registry.yaml
    └── machine_config.yaml
```

### Folder conventions

-   `Experimental_Data/<campaign_id>/` is the authoritative location for
    the campaign's original data and metadata.
-   `experiment_setup.yaml` contains the approved scientific and
    experimental configuration generated by the GUI.
-   `experiment_details.json` contains campaign identity and descriptive
    metadata.
-   `experiment_manifest.json` records expected measurements, task
    states, output locations and execution progress.
-   Measurement folders contain the files produced by their respective
    instrument software.
-   `Analysis/` contains derived data, plots, maps and reports. Raw data
    is not overwritten.
-   `archive_cache/` follows the existing Watchdog approach: one archive
    per measurement type, grouped under the campaign ID.
-   `system_config/` contains shared instrument and machine
    configuration, not campaign-specific recipes.

The measurement folders are created only when relevant to a campaign.
For example, a campaign without Raman measurements does not need a Raman
folder.

## 5. Campaign setup GUI

Develop a Python desktop application, preferably using PyQt6, called
**SDL Campaign Manager**.

Its job is to create, validate and save the campaign configuration. It
is not responsible for directly controlling instruments.

### Proposed GUI sections

  -----------------------------------------------------------------------
  Section                             Information to configure
  ----------------------------------- -----------------------------------
  Campaign                            Campaign ID, name, researcher,
                                      objective and description

  Materials                           Selected elements, material system
                                      and candidate phases

  Computational                       Materials Project results,
                                      MatterSim potentials and
                                      CALPHAD/phase-map references

  Deposition                          Source materials, composition
                                      gradients, sample geometry and
                                      deposition recipe

  RTP                                 Processing method, temperature
                                      profile, duration and atmosphere

  Characterization                    Enabled techniques, instrument
                                      assignments, coordinates and
                                      measurement parameters

  Execution                           Task order, dependencies and
                                      required approvals

  Data management                     Shared campaign folder and NOMAD
                                      upload settings

  Review                              Validate configuration, preview
                                      workflow and generate setup
  -----------------------------------------------------------------------

The GUI should support saving a draft, reopening an existing campaign,
editing it before approval and validating required fields before
generating an executable setup.

## 6. Configuration and runtime files

Keep the responsibilities of the files distinct.

### `experiment_setup.yaml`

The authoritative campaign configuration. It describes what the
researcher wants to execute:

-   Campaign identity and objective.
-   Selected elements and material system.
-   Computational references and candidate compositions.
-   Deposition and RTP recipes or references to them.
-   Enabled characterization techniques.
-   Measurement coordinates and parameters.
-   Instrument assignments.
-   Data-management settings.

### `experiment_details.json`

Descriptive metadata for the experiment, following the existing Watchdog
convention. It should include stable campaign identity and information
needed by the archive/uploader.

### `experiment_manifest.json`

The runtime record of the campaign. It should identify expected tasks
and their status, output locations, timestamps and relevant errors. The
orchestrator and instrument software update the appropriate task states.

Avoid maintaining two independent task plans. The orchestrator can
derive its task queue from the approved setup and record execution
progress in the manifest.

## 7. Execution and communication

The central orchestrator runs on one computer and coordinates the
campaign through the SMB shared folder.

``` mermaid
flowchart TD
    A[Campaign Manager creates setup] --> B[Save campaign folder]
    B --> C[Researcher approves campaign]
    C --> D[Central orchestrator reads setup]
    D --> E[Validate configuration and dependencies]
    E --> F{Required instruments ready?}
    F -->|No| G[Report issue and wait for resolution]
    G --> F
    F -->|Yes| H[Publish task instructions]
    H --> I[Instrument computer reads its configuration]
    I --> J[Instrument performs task]
    J --> K[Save raw data and execution log]
    K --> L[Update task status in manifest]
    L --> M{More tasks ready?}
    M -->|Yes| H
    M -->|No| N[Campaign measurement stage complete]
```

### Task-state convention

Use a small, consistent set of states:

-   `pending`
-   `ready`
-   `running`
-   `completed`
-   `failed`
-   `skipped`

A task should not be marked `completed` until its output files have been
saved and the instrument software has reported successful completion.

For safe communication over SMB:

-   Write configuration/status updates to a temporary file first, then
    rename into place.
-   Do not let multiple programs independently overwrite the entire
    manifest.
-   Assign clear ownership of each status field or use a single
    orchestrator to consolidate updates.
-   Use unique task IDs and timestamps.
-   Include timeouts, error messages and a way to retry failed tasks.
-   Keep instrument-specific safety checks inside the instrument-control
    software.

## 8. NOMAD Watchdog integration

Reuse the existing Watchdog and uploader design rather than creating a
second data-management system.

The intended flow is:

1.  The orchestrator and instrument software create/update the campaign
    folder under `Experimental_Data`.
2.  The Watchdog monitors immediate experiment/campaign folders under
    `Experimental_Data`.
3.  It reads `experiment_details.json` and `experiment_manifest.json`.
4.  It detects completed or changed measurement folders.
5.  It creates one ZIP archive per measurement type in
    `archive_cache/<campaign_id>/`.
6.  It records archive fingerprints, checksums, generation state and
    upload state in the existing SQLite database.
7.  The uploader creates or reuses one NOMAD upload for the campaign.
8.  It uploads the measurement archives into the appropriate measurement
    directories.
9.  It verifies remote file existence and size, and records success or
    failure.
10. Failed operations can be retried without modifying the original
    experimental data.

The existing database concepts remain applicable:

-   `experiments`: campaign/experiment UUID, local path, NOMAD upload ID
    and overall status.
-   `archive_state`: measurement archive fingerprint, checksum,
    generation status, upload status, errors and timestamps.

The Watchdog should not archive a measurement while the instrument is
still writing it. The manifest should provide a clear completion signal;
the Watchdog should also use its existing stability/fingerprint checks
before packaging data.

## 9. Recommended development order

1.  Finalize the campaign workflow and task dependencies.
2.  Finalize the three metadata/configuration files and their schemas.
3.  Finalize the simplified shared-folder convention.
4.  Implement the Campaign Manager GUI to generate and validate these
    files.
5.  Implement the central orchestrator to read the setup and manage task
    states.
6.  Adapt one instrument program as a proof of concept.
7.  Connect the remaining instrument programs incrementally.
8.  Integrate the existing NOMAD Watchdog and uploader.
9.  Add analysis pipelines and the machine-learning feedback loop.

## 10. Decisions still to finalize

These are design details to settle before implementation:

-   Whether the campaign ID and sample ID are separate identifiers. They
    should be: one campaign can contain multiple samples.
-   The exact fields and schema for `experiment_setup.yaml`,
    `experiment_details.json` and `experiment_manifest.json`.
-   The task dependency rules, including whether some measurements can
    run in parallel.
-   The exact hand-off protocol between the orchestrator and each
    instrument program.
-   How the Watchdog determines that a measurement folder is complete
    and safe to archive.
-   Whether NOMAD upload is triggered by each completed measurement or
    by a periodic scan, retaining the existing periodic Watchdog
    behavior unless there is a reason to change it.

------------------------------------------------------------------------

## Core design principle

**The Campaign Manager defines what should happen. The central
orchestrator decides when each task should run. Instrument computers
determine how to execute their tasks safely. The NOMAD Watchdog
packages, uploads and verifies the resulting data.**

Keep the existing experiment-folder and archive conventions wherever
possible. Add only the files and coordination mechanisms needed to
support campaign-level planning and execution.
