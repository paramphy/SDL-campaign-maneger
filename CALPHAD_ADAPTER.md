# Campaign-level CALPHAD adapter contract

The Campaign Manager creates **one request per campaign-definition content hash** at:

`<campaign>/calphad/request.yaml`

It does not launch one calculation per generated experiment. The request contains
campaign ID, selected elements, stoichiometry/parameter bounds, candidate phases,
and expected outputs (phase list and Gibbs energy by phase).

## Connect the actual thermodynamic engine

Set the environment variable `CALPHAD_COMMAND` on the Campaign Manager host to
an executable adapter command. The Campaign Manager appends:

`--request <absolute path to request.yaml> --output <absolute path to calphad folder>`

The adapter is responsible for reading the request, calling the installed/licensed
thermodynamic package and database, and writing its results to the output folder.
A recommended output contract is:

- `result.json`: `{"phases": [{"name": "...", "gibbs_energy": ..., "unit": "J/mol"}], "solver": "...", "database": "..."}`
- `status.json`: `{"status": "completed", "message": "..."}`

The adapter should update `status.json` to `running`, then `completed` or `error`.
The Campaign Manager currently creates the request and submits the configured
adapter; it does not fabricate phase or Gibbs-energy results. A real Thermo-Calc
or other CALPHAD integration cannot be completed without knowing the selected
solver, thermodynamic database, license/API availability, and the required
composition/temperature calculation conditions.
