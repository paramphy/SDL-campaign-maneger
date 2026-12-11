from pathlib import Path
from datetime import datetime, timezone
import hashlib, hmac, os, secrets, sqlite3, tempfile, re, math

import yaml
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.periodic_table import (ELEMENTS, LANTHANIDES, ACTINIDES, ORDER, element_category, LANTHANIDE_NAMES, ACTINIDE_NAMES, ATOMIC_NUMBERS)

BASE = Path(__file__).resolve().parent.parent
CFG_PATH = BASE / "config" / "app_config.yaml"
DEFAULT_CFG = {
    "storage_root": r"\\SDL-SHARED\SDL\Campaign_Manager\campaigns",
    "database_path": str(BASE / "data" / "campaigns.db"),
    "host": "0.0.0.0", "port": 8000, "session_cookie_secure": False
}
if not CFG_PATH.exists():
    CFG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CFG_PATH.write_text(yaml.safe_dump(DEFAULT_CFG, sort_keys=False), encoding="utf-8")
CFG = {**DEFAULT_CFG, **(yaml.safe_load(CFG_PATH.read_text(encoding="utf-8")) or {})}
DB = str(CFG["database_path"])
STORAGE = str(CFG["storage_root"])
OPTIONS_PATH = BASE / "config" / "options.yaml"
OPTIONS = yaml.safe_load(OPTIONS_PATH.read_text(encoding="utf-8"))


USERNAME = os.getenv("SDL_USERNAME", "SDL")
PASSWORD = os.getenv("SDL_PASSWORD", "SDL")
salt = secrets.token_bytes(16)
PASSWORD_HASH = hashlib.pbkdf2_hmac("sha256", PASSWORD.encode(), salt, 310000)

def verify_password(candidate):
    digest = hashlib.pbkdf2_hmac("sha256", candidate.encode(), salt, 310000)
    return hmac.compare_digest(digest, PASSWORD_HASH)

def session_secret():
    env = os.getenv("SDL_SESSION_SECRET")
    if env:
        return env
    p = BASE / "data" / "session_secret.txt"
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        p.write_text(secrets.token_urlsafe(48), encoding="utf-8")
    return p.read_text(encoding="utf-8").strip()

def db():
    Path(DB).parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    return c

with db() as c:
    c.execute("""CREATE TABLE IF NOT EXISTS campaigns(
      campaign_id TEXT PRIMARY KEY, campaign_name TEXT NOT NULL, owner TEXT NOT NULL,
      created_at TEXT NOT NULL, updated_at TEXT NOT NULL, latest_version INTEGER NOT NULL,
      storage_path TEXT NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS versions(
      id INTEGER PRIMARY KEY AUTOINCREMENT, campaign_id TEXT NOT NULL,
      version INTEGER NOT NULL, created_at TEXT NOT NULL, editor TEXT NOT NULL,
      yaml_path TEXT NOT NULL, UNIQUE(campaign_id, version))""")

app = FastAPI(title="SDL Campaign Manager", version="1.0")
app.mount("/static", StaticFiles(directory=str(BASE / "app" / "static")), name="static")
app.add_middleware(SessionMiddleware, secret_key=session_secret(),
                   same_site="lax", https_only=bool(CFG.get("session_cookie_secure", False)))
templates = Jinja2Templates(directory=str(BASE / "app" / "templates"))
templates.env.globals["element_category"] = element_category

def is_logged(request):
    return request.session.get("user") == USERNAME

def login_required(request):
    if not is_logged(request):
        raise HTTPException(401, "Please log in.")

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def campaign_path(cid):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{2,79}", cid):
        raise ValueError("Invalid campaign ID.")
    base = Path(STORAGE).expanduser().resolve()
    target = (base / cid).resolve()
    if base != target and base not in target.parents:
        raise ValueError("Invalid campaign path.")
    return target

def atomic_write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".tmp_", dir=str(path.parent), text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text); f.flush(); os.fsync(f.fileno())
        os.replace(temp, path)
    except Exception:
        try: os.unlink(temp)
        except OSError: pass
        raise

def save_yaml(cid, version, text):
    folder = campaign_path(cid)
    version_file = folder / "versions" / f"v{version:03d}" / "experiment_setup.yaml"
    latest_file = folder / "experiment_setup.yaml"
    if version_file.exists():
        raise FileExistsError("That version already exists; reload the campaign.")
    atomic_write(version_file, text)
    atomic_write(latest_file, text)
    return folder, version_file

def form_to_config(f):
    """Validate form input against the controlled options before building YAML."""
    cid = f.get("campaign_id", "").strip()
    name = f.get("campaign_name", "").strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{2,79}", cid):
        raise ValueError("Campaign ID must be 3–80 characters: letters, numbers, _ or -.")
    if not name:
        raise ValueError("Campaign name is required.")

    elements = [s for s in ORDER if s in f.getlist("elements")]
    if not elements:
        raise ValueError("Select at least one element from the periodic table.")

    def txt(k):
        v = f.get(k, "").strip()
        return v or None

    def comma(k):
        return [x.strip() for x in f.get(k, "").split(",") if x.strip()]

    def checked(k):
        return f.get(k) == "on"

    def approved(k, option_key, label, default=None):
        value = f.get(k, default)
        allowed = {item["value"] for item in OPTIONS[option_key]}
        if value not in allowed:
            raise ValueError(f"Select an approved {label}.")
        return value

    def positive_number(k, label):
        raw = f.get(k, "").strip()
        if not raw:
            return None
        try:
            value = float(raw)
        except ValueError:
            raise ValueError(f"{label} must be a number.")
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{label} must be greater than zero.")
        return value

    def coordinates(k):
        result = []
        seen = set()
        for line_no, raw in enumerate(f.get(k, "").splitlines(), start=1):
            raw = raw.strip()
            if not raw:
                continue
            parts = [part.strip() for part in raw.split(",")]
            if len(parts) != 2:
                raise ValueError(
                    f"Coordinate line {line_no} must contain exactly X,Y in millimetres, "
                    "for example: 5, 10."
                )
            try:
                x, y = (float(part) for part in parts)
            except ValueError:
                raise ValueError(f"Coordinate line {line_no} must contain numeric X and Y values.")
            if not math.isfinite(x) or not math.isfinite(y):
                raise ValueError(f"Coordinate line {line_no} must contain finite numbers.")
            pair = (x, y)
            if pair in seen:
                raise ValueError(f"Coordinate line {line_no} duplicates an earlier position.")
            seen.add(pair)
            result.append(f"{x:g}, {y:g}")
        return result

    deposition_enabled = checked("deposition_enabled")
    processing_enabled = checked("processing_enabled")

    deposition_method = approved(
        "deposition_method", "deposition_methods", "deposition method", "Sputtering"
    )
    substrate = approved("substrate", "substrates", "substrate material")
    geometry = approved("sample_geometry", "geometries", "substrate geometry")
    processing_method = approved(
        "processing_method", "processing_methods", "post-processing method", "Sulfurization"
    )
    atmosphere = approved("atmosphere", "atmospheres", "RTP atmosphere")

    # Element-wise stoichiometric coefficients are optional, but if supplied
    # must be positive finite numbers and must belong to selected elements.
    stoichiometry = {}
    for symbol in elements:
        raw = f.get(f"stoichiometry_{symbol}", "").strip()
        if raw:
            try:
                coefficient = float(raw)
            except ValueError:
                raise ValueError(f"Stoichiometry for {symbol} must be a number.")
            if not math.isfinite(coefficient) or coefficient <= 0:
                raise ValueError(f"Stoichiometry for {symbol} must be greater than zero.")
            stoichiometry[symbol] = coefficient

    areal_density = positive_number("areal_density_value", "Areal density")
    areal_density_unit = f.get("areal_density_unit", "atoms/cm2")
    if areal_density_unit not in {"atoms/cm2", "mg/cm2"}:
        raise ValueError("Select a valid areal-density unit.")

    # Recipe references remain optional. They are references, not required fields.
    temperature = positive_number("temperature", "RTP temperature")
    duration = positive_number("duration", "RTP duration")
    cooling_rate = positive_number("cooling_rate", "RTP cooling rate")

    hyperspectral_enabled = checked("hyperspectral_enabled")
    hyperspectral_mode = f.get("hyperspectral_mode", "reflection_and_transmission")
    if hyperspectral_mode not in {"reflection_only", "reflection_and_transmission"}:
        raise ValueError("Select a valid hyperspectral acquisition mode.")

    sheet_resistance_enabled = checked("sheet_resistance_enabled")
    sheet_resistance_condition = f.get("sheet_resistance_condition", "both")
    if sheet_resistance_condition not in {"dark_only", "illuminated_only", "both"}:
        raise ValueError("Select a valid sheet-resistance measurement condition.")

    other_chars = ["xrd", "raman", "sem_eds", "profilometry"]

    cfg = {
        "schema_version": "1.0",
        "campaign": {
            "id": cid, "name": name, "researcher": txt("researcher"),
            "objective": txt("objective"), "notes": txt("campaign_notes")
        },
        "materials": {
            "elements": elements,
            "stoichiometry": stoichiometry,
            "areal_density": (
                {"value": areal_density, "unit": areal_density_unit}
                if areal_density is not None else None
            ),
            "material_system": txt("material_system"),
            "candidate_phases": comma("candidate_phases"),
            "candidate_compositions": [
                line.strip() for line in f.get("candidate_compositions", "").splitlines()
                if line.strip()
            ]
        },
        "computational": {
            "materials_project": {"enabled": checked("materials_project")},
            "mattersim": {"enabled": checked("mattersim")},
            "calphad": {"enabled": checked("calphad")},
            "notes": txt("computational_notes")
        },
        "synthesis": {
            "deposition": {
                "enabled": deposition_enabled,
                "method": deposition_method,
                "source_materials": comma("source_materials"),
                "substrate": substrate,
                "sample_geometry": geometry,
                "recipe_reference": txt("deposition_recipe"),
                "notes": txt("deposition_notes")
            },
            "post_processing": {
                "enabled": processing_enabled,
                "method": processing_method,
                "atmosphere": atmosphere,
                "target_temperature_c": temperature,
                "duration_min": duration,
                "cooling_rate_c_per_min": cooling_rate,
                "recipe_reference": txt("processing_recipe"),
                "notes": txt("processing_notes")
            }
        },
        "characterization": (
            ([{
                "technique": "hyperspectral",
                "enabled": True,
                "mode": hyperspectral_mode
            }] if hyperspectral_enabled else [])
            + ([{
                "technique": "sheet_resistance",
                "enabled": True,
                "condition": sheet_resistance_condition
            }] if sheet_resistance_enabled else [])
            + [{"technique": key, "enabled": True} for key in other_chars if checked(key)]
        ),
        "measurement_coordinates": coordinates("measurement_coordinates"),
        "characterization_notes": txt("characterization_notes")
    }

    def prune(value):
        if isinstance(value, dict):
            return {key: cleaned for key, item in value.items()
                    if (cleaned := prune(item)) is not None}
        if isinstance(value, list):
            return [cleaned for item in value if (cleaned := prune(item)) is not None]
        if value is None or value == "" or value == []:
            return None
        return value

    return prune(cfg)

def yaml_text(cfg):
    return yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True)

def render(request, name, status_code=200, **ctx):
    return templates.TemplateResponse(
        request=request,
        name=name,
        context={
            "request": request,
            "user": request.session.get("user"),
            **ctx
        },
        status_code=status_code,
    )

@app.get("/health")
def health():
    return {"status":"ok"}

@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    if is_logged(request): return RedirectResponse("/", 303)
    return render(request,"login.html",error=None)

@app.post("/login", response_class=HTMLResponse)
async def login(request: Request):
    f = await request.form()
    if f.get("username") == USERNAME and verify_password(str(f.get("password",""))):
        request.session.clear(); request.session["user"] = USERNAME
        return RedirectResponse("/",303)
    return render(request,"login.html",error="Incorrect username or password.",status_code=401)

@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login",303)

@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    if not is_logged(request): return RedirectResponse("/login",303)
    with db() as c: campaigns = c.execute("SELECT * FROM campaigns ORDER BY updated_at DESC").fetchall()
    return render(request,"dashboard.html",campaigns=campaigns)

@app.get("/campaigns/new", response_class=HTMLResponse)
def new_page(request: Request):
    if not is_logged(request): return RedirectResponse("/login",303)
    return render(request,"campaign_form.html",mode="new",campaign=None,data={},selected=[],
                  options=OPTIONS,elements=ELEMENTS,lanthanides=LANTHANIDES,actinides=ACTINIDES,lanthanide_names=LANTHANIDE_NAMES,actinide_names=ACTINIDE_NAMES,atomic_numbers=ATOMIC_NUMBERS,error=None)

@app.post("/campaigns/new", response_class=HTMLResponse)
async def create(request: Request):
    login_required(request); f=await request.form()
    try:
        cfg=form_to_config(f); cid=cfg["campaign"]["id"]; name=cfg["campaign"]["name"]
        with db() as c:
            if c.execute("SELECT 1 FROM campaigns WHERE campaign_id=?",(cid,)).fetchone():
                raise ValueError("Campaign ID already exists. Choose a unique ID.")
        text=yaml_text(cfg); folder, vf=save_yaml(cid,1,text); timestamp=now()
        with db() as c:
            c.execute("INSERT INTO campaigns VALUES(?,?,?,?,?,?,?)",
                      (cid,name,request.session["user"],timestamp,timestamp,1,str(folder)))
            c.execute("INSERT INTO versions(campaign_id,version,created_at,editor,yaml_path) VALUES(?,?,?,?,?)",
                      (cid,1,timestamp,request.session["user"],str(vf)))
        return RedirectResponse(f"/campaigns/{cid}",303)
    except Exception as e:
        return render(request,"campaign_form.html",mode="new",campaign=None,data={},
          selected=f.getlist("elements"),options=OPTIONS,elements=ELEMENTS,lanthanides=LANTHANIDES,
          actinides=ACTINIDES,lanthanide_names=LANTHANIDE_NAMES,actinide_names=ACTINIDE_NAMES,atomic_numbers=ATOMIC_NUMBERS,error=str(e),form=f)

@app.get("/campaigns/{cid}", response_class=HTMLResponse)
def detail(request: Request,cid:str):
    if not is_logged(request): return RedirectResponse("/login",303)
    with db() as c:
        campaign=c.execute("SELECT * FROM campaigns WHERE campaign_id=?",(cid,)).fetchone()
        versions=c.execute("SELECT * FROM versions WHERE campaign_id=? ORDER BY version DESC",(cid,)).fetchall()
    if not campaign: raise HTTPException(404,"Campaign not found.")
    p=Path(campaign["storage_path"])/"experiment_setup.yaml"
    text=p.read_text(encoding="utf-8") if p.exists() else "YAML file missing from SMB storage."
    return render(request,"detail.html",campaign=campaign,versions=versions,yaml_text=text,
                  can_edit=campaign["owner"]==request.session["user"])

@app.get("/campaigns/{cid}/edit", response_class=HTMLResponse)
def edit_page(request: Request,cid:str):
    if not is_logged(request): return RedirectResponse("/login",303)
    with db() as c: campaign=c.execute("SELECT * FROM campaigns WHERE campaign_id=?",(cid,)).fetchone()
    if not campaign: raise HTTPException(404,"Campaign not found.")
    if campaign["owner"] != request.session["user"]: raise HTTPException(403,"Only the owner can edit this campaign.")
    import yaml as y
    data=y.safe_load((Path(campaign["storage_path"])/"experiment_setup.yaml").read_text(encoding="utf-8")) or {}
    return render(request,"campaign_form.html",mode="edit",campaign=campaign,data=data,
      selected=data.get("materials",{}).get("elements",[]),options=OPTIONS,elements=ELEMENTS,
      lanthanides=LANTHANIDES,actinides=ACTINIDES,lanthanide_names=LANTHANIDE_NAMES,actinide_names=ACTINIDE_NAMES,atomic_numbers=ATOMIC_NUMBERS,error=None)

@app.post("/campaigns/{cid}/edit", response_class=HTMLResponse)
async def edit(request: Request,cid:str):
    login_required(request); f=await request.form()
    with db() as c: campaign=c.execute("SELECT * FROM campaigns WHERE campaign_id=?",(cid,)).fetchone()
    if not campaign: raise HTTPException(404,"Campaign not found.")
    if campaign["owner"] != request.session["user"]: raise HTTPException(403,"Only the owner can edit this campaign.")
    try:
        cfg=form_to_config(f)
        if cfg["campaign"]["id"] != cid: raise ValueError("Campaign ID cannot be changed.")
        with db() as c:
            current=c.execute("SELECT latest_version FROM campaigns WHERE campaign_id=?",(cid,)).fetchone()["latest_version"]
        version=int(current)+1; text=yaml_text(cfg); folder,vf=save_yaml(cid,version,text); timestamp=now()
        with db() as c:
            cur=c.execute("UPDATE campaigns SET campaign_name=?,updated_at=?,latest_version=? WHERE campaign_id=? AND latest_version=?",
              (cfg["campaign"]["name"],timestamp,version,cid,current))
            if cur.rowcount != 1: raise RuntimeError("Another save occurred. Reload and try again.")
            c.execute("INSERT INTO versions(campaign_id,version,created_at,editor,yaml_path) VALUES(?,?,?,?,?)",
              (cid,version,timestamp,request.session["user"],str(vf)))
        return RedirectResponse(f"/campaigns/{cid}",303)
    except Exception as e:
        return render(request,"campaign_form.html",mode="edit",campaign=campaign,data={},
          selected=f.getlist("elements"),options=OPTIONS,elements=ELEMENTS,lanthanides=LANTHANIDES,
          actinides=ACTINIDES,lanthanide_names=LANTHANIDE_NAMES,actinide_names=ACTINIDE_NAMES,atomic_numbers=ATOMIC_NUMBERS,error=str(e),form=f)

@app.get("/campaigns/{cid}/download")
def download_latest(request: Request,cid:str):
    if not is_logged(request): return RedirectResponse("/login",303)
    with db() as c: campaign=c.execute("SELECT * FROM campaigns WHERE campaign_id=?",(cid,)).fetchone()
    if not campaign: raise HTTPException(404,"Campaign not found.")
    p=Path(campaign["storage_path"])/"experiment_setup.yaml"
    if not p.exists(): raise HTTPException(404,"YAML not found on SMB share.")
    return Response(p.read_text(encoding="utf-8"),media_type="application/yaml",
      headers={"Content-Disposition":f'attachment; filename="{cid}_experiment_setup.yaml"'})

@app.get("/campaigns/{cid}/versions/{version}/download")
def download_version(request: Request,cid:str,version:int):
    if not is_logged(request): return RedirectResponse("/login",303)
    with db() as c: row=c.execute("SELECT yaml_path FROM versions WHERE campaign_id=? AND version=?",(cid,version)).fetchone()
    if not row: raise HTTPException(404,"Version not found.")
    p=Path(row["yaml_path"])
    if not p.exists(): raise HTTPException(404,"Version file missing from SMB share.")
    return Response(p.read_text(encoding="utf-8"),media_type="application/yaml",
      headers={"Content-Disposition":f'attachment; filename="{cid}_v{version:03d}.yaml"'})
