# Run SDL Campaign Manager in the Windows background

This guide runs the Campaign Manager as a hidden Python/Uvicorn process and uses Windows Task Scheduler to start it automatically when the designated Windows account signs in. No extra Windows service software or administrator installation is required in the normal setup.

## 1. Choose a permanent application folder

1. Extract the application to a permanent local folder, for example `C:\SDL\CampaignManager`.
2. Do not run it from Downloads, a temporary folder, or directly from inside the ZIP.
3. The Windows account that runs the app must have read/write access to this folder and to the campaign SMB share.

Keep the application on a local disk. Store campaign files on the SMB share using a UNC path.

## 2. Install Python dependencies once

1. Install Python 3.11 or newer and make sure the Windows `py` launcher is available.
2. Double-click `install_windows.bat`.
3. Wait for pip to finish. This creates `.venv` inside the application folder and installs the required packages.
4. If your lab computer has no internet access, install dependencies from an approved local package cache/wheelhouse instead; do not repeatedly run the installer and expect it to work offline.

You normally only need to repeat this step when application dependencies change.

## 3. Configure the application

Open `config\app_config.yaml` in a text editor. Preserve your actual lab share path. Use a UNC path, not a mapped drive letter. Example:

```yaml
storage_root: \\\\SDL-SHARED\\SDL\\Campaign_Manager\\campaigns
database_path: data/campaigns.db
host: 0.0.0.0
port: 8001
session_cookie_secure: false
```

- Replace the example `storage_root` with the real UNC path used in your lab.
- `database_path: data/campaigns.db` keeps the SQLite database in the application's local `data` folder. Back up this folder regularly.
- The launch scripts in this package use port `8001`. If you change the port, also change `$Port` in `start_background.ps1` and the URL in this guide.

Then edit `config\options.yaml`. Set `available_elements` to the symbols of targets that are physically available. Keep your existing configuration values if already configured.

**Important:** The app must run under a Windows account that has permission to access the SMB share. A mapped drive such as `Z:` may not exist in a scheduled/background session. Prefer the UNC path (`\\server\share\folder`).

## 4. Test the hidden background launcher manually

1. Open PowerShell in the application folder.
2. If script execution is restricted for the current session, run:

   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   ```

3. Start the app:

   ```powershell
   .\start_background.ps1
   ```

4. Open `http://localhost:8001/` in a browser on the host computer.
5. Confirm that the login page appears and that you can sign in.
6. To stop it, run:

   ```powershell
   .\stop_background.ps1
   ```

The application runs without an open terminal window. Standard output and errors are written to `logs\stdout.log` and `logs\stderr.log`.

You can also double-click `start_background_hidden.vbs` to start it without displaying a PowerShell window. The VBS launcher does not replace Task Scheduler; it is a convenience for manual startup.

## 5. Configure automatic startup with Task Scheduler

Use the same Windows account that has access to the campaign share.

1. Press `Win + R`, enter `taskschd.msc`, and press Enter.
2. Select **Create Task** (not Create Basic Task).
3. On **General**:
   - Name: `SDL Campaign Manager`
   - Select **Run only when user is logged on**. This is the recommended starting point when the application needs access to an SMB share using the user's existing Windows session.
   - Do not select **Run with highest privileges** unless your IT administrator specifically requires it.
4. On **Triggers**, select **New...**:
   - Begin the task: **At log on**
   - Select the specific Windows account that owns the SMB permissions.
   - Optionally add a short delay (for example, 30 seconds) so the network is available after sign-in.
5. On **Actions**, select **New...**:
   - Action: **Start a program**
   - Program/script: `powershell.exe`
   - Add arguments:

     ```text
     -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "C:\SDL\CampaignManager\start_background.ps1"
     ```

   - Start in: `C:\SDL\CampaignManager`

   Replace the example path with the actual folder.
6. On **Conditions**, consider clearing **Start the task only if the computer is on AC power** if this is a desktop/lab workstation and that restriction is not wanted.
7. Save the task. If Windows asks for credentials, follow your institution's policy.
8. Right-click the task and choose **Run** for a test. Then open `http://localhost:8001/`.

After this, the Campaign Manager starts automatically when that Windows account logs in. The process remains hidden; the user does not need to keep a terminal open.

### Why use “Run only when user is logged on” initially?

It reuses the signed-in user's network credentials and is usually the least troublesome option for SMB access. Running while no user is logged on can work, but requires the scheduled-task account to have explicit share and NTFS permissions, and mapped drives are not reliable in that session. If unattended startup before login is essential, coordinate a dedicated service account and permissions with your IT administrator before selecting that mode.

## 6. How to use it after startup

- On the host PC: `http://localhost:8001/`
- From another computer on the same permitted lab network: `http://<HOST-COMPUTER-NAME>:8001/`
- The host firewall must allow inbound TCP port 8001 from the intended lab network. Ask IT to create a restricted rule if you do not have permission.
- Do not expose this prototype directly to the public internet. It uses HTTP and should remain on a trusted/restricted lab network unless authentication, TLS and deployment security are upgraded.

## 7. Stop, restart and inspect logs

**Stop:** Run `stop_background.ps1` from PowerShell in the application folder.

**Restart:** Stop the process, then run `start_background.ps1` again. Task Scheduler can also be used to start the task again.

**Logs:** Open the `logs` folder:

- `stdout.log` — normal server output
- `stderr.log` — startup/runtime errors
- `campaign_manager.pid` — process ID used by the stop script

The logs can grow over time. Archive or clear old logs when the server is stopped. Do not delete the SQLite database or campaign folders when cleaning logs.

## 8. Troubleshooting

| Symptom | What to check |
|---|---|
| Page does not open | Confirm the scheduled task is running; inspect `logs\stderr.log`; check port 8001. |
| Port 8001 is already in use | Stop the older Campaign Manager process or choose another port consistently in the launcher and URL. |
| App starts but cannot save campaigns | Check the UNC `storage_root`, share permissions and NTFS permissions for the scheduled-task account. |
| Works in terminal but not from Task Scheduler | Check the task's Windows account, **Start in** folder, Python virtual environment and SMB permissions. |
| Periodic table/configuration error | Confirm `config\options.yaml` exists and is valid YAML. |
| Python packages missing | Run `install_windows.bat` as the same Windows user, then start again. |
| Task says it ran but server is unavailable | Inspect both log files; confirm that the task action points to the correct application folder. |

## 9. Backups and maintenance

Back up these separately:

- `data\campaigns.db` — campaign metadata and application records.
- `data\session_secret.txt` — preserves existing login sessions/signing key behaviour.
- `config\app_config.yaml` and `config\options.yaml` — application and target configuration.
- The campaign directory on the SMB share — master YAMLs, generated experiments, plots and CALPHAD request/results.

Before updating the application code, stop the background process and make a backup. Do not replace the local database, session secret or lab-specific configuration with files from a source-code ZIP.
