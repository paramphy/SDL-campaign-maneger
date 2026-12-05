# SDL Campaign Manager Web Application

Internal browser-based application for creating, viewing, versioning and downloading campaign YAML files.

It does not control instruments, orchestrate experiments, monitor instrument status or upload data to NOMAD.

## Default prototype login

- Username: `SDL`
- Password: `SDL`

The prototype uses one shared login. Everyone signs in as `SDL`, so the application cannot distinguish individual researchers. The owner-only edit rule is implemented in the data model, but with one shared account every campaign is owned by `SDL` and every signed-in user is effectively that same owner. Individual researcher ownership requires individual accounts in a later version.

Change the credentials before wider deployment by setting environment variables:

PowerShell:
```powershell
$env:SDL_USERNAME = "SDL"
$env:SDL_PASSWORD = "choose-a-strong-password"
$env:SDL_SESSION_SECRET = "a-long-random-secret"
```

## Configure SMB storage

Edit `config/app_config.yaml`. Use the real UNC path, for example:

```yaml
storage_root: '\\\\FILESERVER\SDL\Campaign_Manager\campaigns'
database_path: 'data/campaigns.db'
host: '0.0.0.0'
port: 8000
session_cookie_secure: false
```

The Windows account running the app must have read/write permissions to the SMB share. Use a UNC path, not a mapped drive letter. If hosted on Linux, mount the SMB share and set `storage_root` to its mount point.

## Run on Windows

Install Python 3.11+ and run `run_windows.bat`, or:

```powershell
py -3 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Find the host IP with `ipconfig`. Other permitted computers on the lab LAN can open `http://SERVER-IP:8000`. Allow inbound TCP 8000 in Windows Firewall for the laboratory private network only.

Health check: `http://SERVER-IP:8000/health`

## Storage layout

```text
Campaign_Manager/
└── campaigns/
    └── CAM_2027_001_CuS_ZnS/
        ├── experiment_setup.yaml       # latest saved YAML
        └── versions/
            ├── v001/experiment_setup.yaml
            └── v002/experiment_setup.yaml
```

Every save creates a new immutable version. The root YAML is atomically updated to the latest version. SQLite is stored locally on the web-server machine and indexes campaigns and versions.

## Prototype limitations and safety

- One shared account only; not suitable for enforcing separate researcher ownership.
- No registration or password reset.
- Intended for a trusted laboratory LAN, not direct public-internet exposure.
- Use HTTPS and stronger credentials before wider deployment.
- The configured SMB path must be reachable and writable by the application process.
- RTP bounds (0–1500 °C and 0–600 min) are provisional UI limits, not verified equipment safety limits.
- YAML schema v1 is a starting point and should be agreed with the orchestration software before use in production.

## YAML storage location

By default, YAML files are saved locally under the application directory:

```text
Campaign_Manager/
  campaigns/
    CAMPAIGN_ID/
      experiment_setup.yaml
      versions/
        v001/experiment_setup.yaml
```

This makes local testing predictable. For the shared lab deployment, edit
`config/app_config.yaml` and set `storage_root` to the actual SMB share UNC path,
for example `\\FILESERVER\SDL\Campaign_Manager\campaigns`. Use exactly two
leading backslashes and single backslashes between folder names. The Windows
account running Uvicorn must have read/write permissions on that share. SQLite
remains local in `data/campaigns.db`.

The application verifies that both the versioned YAML and the latest YAML can
be read back before reporting that a save succeeded. If storage is unavailable,
the form displays the error instead of silently reporting success.


## Controlled campaign inputs

Approved substrate materials, geometries, deposition methods, post-processing
methods and RTP atmospheres are defined in `config/options.yaml`. The browser
uses these values for dropdowns and the backend validates submitted values
against the same file. Edit this configuration only when an option has been
approved for the laboratory workflow.

Recipe references remain optional. Numeric RTP values, when supplied, must be
finite and greater than zero; no unverified equipment maximum is assumed.
Measurement coordinates use X,Y pairs in millimetres, one pair per line.
