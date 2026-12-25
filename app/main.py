from pathlib import Path
from datetime import datetime, timezone
import hashlib, hmac, os, secrets, sqlite3, tempfile, re, math

import yaml
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, Response, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.periodic_table import (ELEMENTS, LANTHANIDES, ACTINIDES, ORDER, element_category, LANTHANIDE_NAMES, ACTINIDE_NAMES, ATOMIC_NUMBERS)
from app.experiment_generation import generate_experiments, create_calphad_request
from app.naming import campaign_name as make_campaign_name, process_code as make_process_code, normalize_created_at

BASE = Path(__file__).resolve().parent.parent
CFG_PATH = BASE / "config" / "app_config.yaml"
DEFAULT_CFG = {
    "storage_root": r"\\SDL-SHARED\SDL\Campaign_Manager\campaigns",
    "database_path": str(BASE / "data" / "campaigns.db"),
    "host": "0.0.0.0", "port": 8001, "session_cookie_secure": False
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
    """Resolve a legacy campaign directory keyed by its stable campaign ID."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{2,79}", cid):
        raise ValueError("Invalid campaign ID.")
    return _storage_child(cid)


def campaign_folder_path(name):
    """Resolve a new campaign directory keyed by its descriptive campaign name."""
    if not name or len(name) > 180 or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
        raise ValueError("Generated campaign name is not a safe folder name.")
    if name.endswith((".", " ")):
        raise ValueError("Campaign folder name cannot end with a dot or space.")
    return _storage_child(name)


def _storage_child(component):
    base = Path(STORAGE).expanduser().resolve()
    target = (base / component).resolve()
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

def save_yaml(cid, version, text, folder=None):
    # Existing campaigns keep their recorded storage path. New campaigns pass
    # their descriptive-name folder explicitly.
    folder = Path(folder) if folder is not None else campaign_path(cid)
    version_file = folder / "versions" / f"v{version:03d}" / "experiment_setup.yaml"
    latest_file = folder / "experiment_setup.yaml"
    if version_file.exists():
        raise FileExistsError("That version already exists; reload the campaign.")
    atomic_write(version_file, text)
    atomic_write(latest_file, text)
    return folder, version_file

def form_to_config(f):
    cid=f.get("campaign_id","").strip()
    allowed_elements=set(OPTIONS.get("available_elements") or [x[0] for x in ELEMENTS] + LANTHANIDES + ACTINIDES)
    elements=[x for x in ORDER if x in f.getlist("elements")]
    elements += [x for x in LANTHANIDES+ACTINIDES if x in f.getlist("elements") and x not in elements]
    if not elements: raise ValueError("Select at least one available target element.")
    if any(x not in allowed_elements for x in elements): raise ValueError("One or more selected elements are not available as laboratory targets.")
    def txt(k): return f.get(k,"").strip() or None
    def checked(k): return f.get(k)=="on"
    def approved(k, group, default):
        v=f.get(k,default); allowed={x["value"] for x in OPTIONS[group]}
        if v not in allowed: raise ValueError(f"Invalid selection for {k}.")
        return v
    def number(k,label,required=False):
        raw=f.get(k,"").strip()
        if not raw:
            if required: raise ValueError(f"{label} is required.")
            return None
        try: v=float(raw)
        except ValueError: raise ValueError(f"{label} must be numeric.")
        if not math.isfinite(v) or v<=0: raise ValueError(f"{label} must be positive and finite.")
        return v
    params={}
    def add_parameter(key, label):
        vary=(f.get(f"vary_{key}", "vary") == "vary")
        if vary:
            lo=number(f"{key}_lower",f"{label} lower limit",True); hi=number(f"{key}_upper",f"{label} upper limit",True)
            if lo>hi: raise ValueError(f"{label}: lower limit cannot exceed upper limit.")
            params[key]={"vary":True,"lower":lo,"upper":hi}
        else:
            val=number(f"{key}_value",f"{label} fixed value",True)
            params[key]={"vary":False,"value":val}
    deposition_enabled=checked("deposition_enabled")
    processing_enabled=checked("processing_enabled")
    if deposition_enabled:
        for el in elements: add_parameter(f"stoichiometry_{el}",f"{el} stoichiometry")
        add_parameter("thickness_AD", "Deposition thickness (AD)")
        add_parameter("pressure_mTorr", "Sputtering pressure (mTorr)")
        add_parameter("rate_%", "Deposition rate (%)")
    if processing_enabled:
        add_parameter("gas_pressure_hPa", "RTP gas pressure (hPa)")
        add_parameter("ramp_C_per_min", "RTP ramp rate (°C/min)")
        add_parameter("temperature_c","Processing temperature")
        add_parameter("duration_min","Processing duration")
        add_parameter("cooling_rate_c_per_min","Cooling rate")
        add_parameter("quench_at_percent", "Quench threshold (%)")
    n_raw=f.get("number_of_experiments","20").strip()
    try: n=int(n_raw)
    except ValueError: raise ValueError("Number of experiments must be an integer.")
    if not 1<=n<=10000: raise ValueError("Number of experiments must be between 1 and 10,000.")
    seed_raw=f.get("random_seed","").strip(); seed=int(seed_raw) if seed_raw else None
    methods=[m for m in ["Sulfurization","Oxidation","Annealing"] if m.lower() in [x.lower() for x in f.getlist("processing_methods")]]
    if processing_enabled and not methods: raise ValueError("Select at least one post-processing method.")
    created_raw=f.get("campaign_created_at","").strip()
    created_at=normalize_created_at(created_raw or None).isoformat(timespec="seconds").replace("+00:00","Z")
    process=make_process_code(methods, processing_enabled)
    name=(f.get("campaign_name","").strip() if f.get("preserve_campaign_name")=="true" and f.get("campaign_name","").strip() else make_campaign_name(elements, methods, created_at, processing_enabled))
    # New campaign IDs are readable and derived from the immutable descriptive name.
    # Existing campaign IDs are retained when editing an existing campaign.
    cid = cid or f"CMP_{name}"
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{2,179}", cid):
        raise ValueError("Campaign ID must contain 3–180 letters, numbers, _ or -.")
    if seed is None:
        seed=int(created_at.replace("-","").replace(":","").replace("T","").replace("Z","")[-9:])
    atmos=approved("atmosphere","atmospheres","Sulfur vapour")
    dep_method=approved("deposition_method","deposition_methods","Sputtering")
    substrate=approved("substrate","substrates","Fused silica")
    geometry=approved("sample_geometry","geometries","Circular")
    chars=[]
    if checked("hyperspectral_enabled"): chars.append({"technique":"hyperspectral","enabled":True,"mode":f.get("hyperspectral_mode","reflection_only"),"processing":"default"})
    if checked("rgb_enabled"): chars.append({"technique":"rgb","enabled":True,"mode":f.get("rgb_mode","T"),"processing":"default"})
    if checked("sheet_resistance_enabled"): chars.append({"technique":"sheet_resistance","enabled":True,"condition":f.get("sheet_resistance_condition","both")})
    for k in ["xrd", "raman", "sem_eds", "profilometry", "thorlabs_camera"]:
        if checked(k): chars.append({"technique":k,"enabled":True})
    sampling_method=f.get("sampling_method", "latin_hypercube")
    if sampling_method not in {"latin_hypercube", "linear_grid"}:
        raise ValueError("Select a valid experiment preparation method.")
    cfg={
      "schema_version":"2.0",
      "campaign":{"id":cid,"name":name,"created_at":created_at,"process_code":process,"researcher":txt("researcher"),"objective":txt("objective")},
      "materials":{"elements":elements},
      "experiment_design":{"sampling_method":sampling_method,"number_of_experiments":n,"random_seed":seed,"parameters":params},
      "computational":{"phase_generation":{"enabled":checked("phase_generation_enabled"),"workflow":["Materials Project","MatterSim"]},"calphad":{"enabled":checked("calphad")}},
      "synthesis":{"deposition":{"enabled":deposition_enabled,"method":dep_method if deposition_enabled else None,"substrate":substrate if deposition_enabled else None,"sample_geometry":geometry if deposition_enabled else None,"recipe_reference":txt("deposition_recipe") if deposition_enabled else None,"setpoints":{"combi":checked("deposition_combi")} if deposition_enabled else None},
        "post_processing":{"enabled":processing_enabled,"methods":methods if processing_enabled else [],"atmosphere":atmos if processing_enabled else None,"recipe_reference":txt("processing_recipe") if processing_enabled else None,"setpoints":{"flow":checked("rtp_flow"),"forced_cooling":checked("forced_cooling")} if processing_enabled else None}},
      "characterization":chars,
      "naming":{"campaign_created_at":created_at,"process_code":process,"preserve_campaign_name":f.get("preserve_campaign_name")=="true","parameter_ranking":[],"selected_parameters":[]}}
    def prune(x):
        if isinstance(x,dict): return {k:y for k,v in x.items() if (y:=prune(v)) is not None}
        if isinstance(x,list): return [y for v in x if (y:=prune(v)) is not None]
        return None if x is None or x=="" or x==[] else x
    return prune(cfg)

class ReadableSafeDumper(yaml.SafeDumper):
    """Write independent YAML values without anchors/aliases."""
    def ignore_aliases(self, data):
        return True


def yaml_text(cfg):
    return yaml.dump(cfg, Dumper=ReadableSafeDumper, sort_keys=False, allow_unicode=True)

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
    created_at = now()
    campaign_id = ""
    return render(request,"campaign_form.html",mode="new",campaign=None,data={},selected=[],campaign_id=campaign_id,campaign_created_at=created_at,preserve_campaign_name=False,
                  options=OPTIONS,available_elements=OPTIONS.get("available_elements") or [x[0] for x in ELEMENTS]+LANTHANIDES+ACTINIDES,elements=ELEMENTS,lanthanides=LANTHANIDES,actinides=ACTINIDES,lanthanide_names=LANTHANIDE_NAMES,actinide_names=ACTINIDE_NAMES,atomic_numbers=ATOMIC_NUMBERS,error=None)

@app.post("/campaigns/preview-naming")
async def preview_campaign_naming(request: Request):
    """Preview the deterministic generated names without saving a campaign."""
    login_required(request)
    form = await request.form()
    try:
        cfg = form_to_config(form)
        with tempfile.TemporaryDirectory(prefix="sdl_naming_preview_") as temporary:
            manifest = generate_experiments(
                cfg, Path(temporary),
                int(cfg["experiment_design"]["number_of_experiments"]),
                cfg["experiment_design"].get("random_seed"),
            )
        return JSONResponse({
            "campaign_name": cfg["campaign"]["name"],
            "process_code": cfg["campaign"]["process_code"],
            "created_at": cfg["campaign"]["created_at"],
            "experiment_names": manifest.get("experiment_names", []),
            "parameter_ranking": manifest.get("naming", {}).get("parameter_ranking", []),
            "selected_parameters": manifest.get("naming", {}).get("selected_parameters", []),
            "number_of_experiments": manifest["number_of_experiments"],
        })
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


@app.post("/campaigns/new", response_class=HTMLResponse)
async def create(request: Request):
    login_required(request); f=await request.form()
    try:
        cfg=form_to_config(f); cid=cfg["campaign"]["id"]; name=cfg["campaign"]["name"]
        with db() as c:
            if c.execute("SELECT 1 FROM campaigns WHERE campaign_id=?",(cid,)).fetchone():
                raise ValueError("Campaign ID already exists. Choose a unique ID.")
            if c.execute("SELECT 1 FROM campaigns WHERE campaign_name=?",(name,)).fetchone():
                raise ValueError("A campaign with this generated name already exists. Reload the form to obtain a new UTC timestamp.")
        folder = campaign_folder_path(name)
        if folder.exists():
            raise ValueError("A campaign folder with this descriptive name already exists. Reload the form to obtain a new timestamp.")
        text=yaml_text(cfg); folder, vf=save_yaml(cid,1,text,folder=folder); atomic_write(folder / "campaign_master.yaml", text); timestamp=cfg["campaign"]["created_at"]
        if cfg.get("computational",{}).get("calphad",{}).get("enabled"): create_calphad_request(cfg, folder)
        with db() as c:
            c.execute("INSERT INTO campaigns VALUES(?,?,?,?,?,?,?)",
                      (cid,name,request.session["user"],timestamp,timestamp,1,str(folder)))
            c.execute("INSERT INTO versions(campaign_id,version,created_at,editor,yaml_path) VALUES(?,?,?,?,?)",
                      (cid,1,timestamp,request.session["user"],str(vf)))
        return RedirectResponse(f"/campaigns/{cid}",303)
    except Exception as e:
        return render(request,"campaign_form.html",mode="new",campaign=None,data={},
          selected=f.getlist("elements"),campaign_created_at=f.get("campaign_created_at",now()),options=OPTIONS,available_elements=OPTIONS.get("available_elements") or [x[0] for x in ELEMENTS]+LANTHANIDES+ACTINIDES,elements=ELEMENTS,lanthanides=LANTHANIDES,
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
    calphad_status=None
    status_file=Path(campaign["storage_path"])/"calphad"/"status.json"
    if status_file.exists():
        try: calphad_status=yaml.safe_load(status_file.read_text(encoding="utf-8"))
        except Exception: calphad_status={"status":"unknown"}
    manifest_file=Path(campaign["storage_path"])/"experiments"/"generation_manifest.yaml"
    manifest=yaml.safe_load(manifest_file.read_text(encoding="utf-8")) if manifest_file.exists() else None
    plots_dir=Path(campaign["storage_path"])/"analysis"/"plots"
    plot_files=[
        {"filename": path.name, "title": path.stem.replace("_", " ").replace("-", " ").title()}
        for path in sorted(plots_dir.glob("*.html"), key=lambda item: item.name.lower())
        if path.is_file()
    ] if plots_dir.is_dir() else []
    return render(request,"detail.html",campaign=campaign,versions=versions,yaml_text=text,
                  can_edit=campaign["owner"]==request.session["user"],calphad_status=calphad_status,
                  manifest=manifest,plot_files=plot_files)

@app.get("/campaigns/{cid}/edit", response_class=HTMLResponse)
def edit_page(request: Request,cid:str):
    if not is_logged(request): return RedirectResponse("/login",303)
    with db() as c: campaign=c.execute("SELECT * FROM campaigns WHERE campaign_id=?",(cid,)).fetchone()
    if not campaign: raise HTTPException(404,"Campaign not found.")
    if campaign["owner"] != request.session["user"]: raise HTTPException(403,"Only the owner can edit this campaign.")
    import yaml as y
    data=y.safe_load((Path(campaign["storage_path"])/"experiment_setup.yaml").read_text(encoding="utf-8")) or {}
    return render(request,"campaign_form.html",mode="edit",campaign=campaign,data=data,
      selected=data.get("materials",{}).get("elements",[]),campaign_created_at=data.get("campaign",{}).get("created_at",campaign["created_at"]),preserve_campaign_name=bool(data.get("naming",{}).get("preserve_campaign_name", not data.get("campaign",{}).get("created_at"))),options=OPTIONS,available_elements=OPTIONS.get("available_elements") or [x[0] for x in ELEMENTS]+LANTHANIDES+ACTINIDES,elements=ELEMENTS,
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
        # A campaign's storage directory is its creation-time identity. Keep
        # its descriptive name stable on edits so DB metadata and storage_path
        # cannot drift apart or invalidate orchestration references.
        cfg["campaign"]["name"] = campaign["campaign_name"]
        with db() as c:
            duplicate=c.execute("SELECT 1 FROM campaigns WHERE campaign_name=? AND campaign_id<>?",(cfg["campaign"]["name"],cid)).fetchone()
        if duplicate: raise ValueError("Another campaign already uses this generated name. Keep the current campaign name or use a distinct material/process combination.")
        with db() as c:
            current=c.execute("SELECT latest_version FROM campaigns WHERE campaign_id=?",(cid,)).fetchone()["latest_version"]
        version=int(current)+1; text=yaml_text(cfg); folder,vf=save_yaml(cid,version,text,folder=Path(campaign["storage_path"])); atomic_write(folder / "campaign_master.yaml", text); timestamp=now()
        if cfg.get("computational",{}).get("calphad",{}).get("enabled"): create_calphad_request(cfg, folder)
        with db() as c:
            cur=c.execute("UPDATE campaigns SET campaign_name=?,updated_at=?,latest_version=? WHERE campaign_id=? AND latest_version=?",
              (cfg["campaign"]["name"],timestamp,version,cid,current))
            if cur.rowcount != 1: raise RuntimeError("Another save occurred. Reload and try again.")
            c.execute("INSERT INTO versions(campaign_id,version,created_at,editor,yaml_path) VALUES(?,?,?,?,?)",
              (cid,version,timestamp,request.session["user"],str(vf)))
        return RedirectResponse(f"/campaigns/{cid}",303)
    except Exception as e:
        return render(request,"campaign_form.html",mode="edit",campaign=campaign,data={},
          selected=f.getlist("elements"),campaign_created_at=f.get("campaign_created_at",campaign["created_at"]),preserve_campaign_name=f.get("preserve_campaign_name")=="true",options=OPTIONS,available_elements=OPTIONS.get("available_elements") or [x[0] for x in ELEMENTS]+LANTHANIDES+ACTINIDES,elements=ELEMENTS,lanthanides=LANTHANIDES,
          actinides=ACTINIDES,lanthanide_names=LANTHANIDE_NAMES,actinide_names=ACTINIDE_NAMES,atomic_numbers=ATOMIC_NUMBERS,error=str(e),form=f)

@app.post("/campaigns/{cid}/generate-experiments")
async def generate_campaign_experiments(request: Request, cid: str):
    login_required(request)
    with db() as c: campaign=c.execute("SELECT * FROM campaigns WHERE campaign_id=?",(cid,)).fetchone()
    if not campaign: raise HTTPException(404,"Campaign not found.")
    if campaign["owner"] != request.session["user"]: raise HTTPException(403,"Only the owner can generate experiments.")
    folder=Path(campaign["storage_path"]); master_path=folder/"campaign_master.yaml"
    if not master_path.exists(): master_path=folder/"experiment_setup.yaml"
    master=yaml.safe_load(master_path.read_text(encoding="utf-8")) or {}
    try:
        manifest=generate_experiments(master,folder,int(master.get("experiment_design",{}).get("number_of_experiments",0)),master.get("experiment_design",{}).get("random_seed"))
        master.setdefault("naming", {})["parameter_ranking"] = manifest.get("naming", {}).get("parameter_ranking", [])
        master["naming"]["selected_parameters"] = manifest.get("naming", {}).get("selected_parameters", [])
        master["naming"]["process_code"] = manifest.get("naming", {}).get("process_code", master.get("campaign", {}).get("process_code", "ASDEP"))
        updated_master = yaml_text(master)
        atomic_write(master_path, updated_master)
        atomic_write(folder / "experiment_setup.yaml", updated_master)
    except Exception as exc: raise HTTPException(400,str(exc))
    return RedirectResponse(f"/campaigns/{cid}?generated={manifest['number_of_experiments']}",303)

@app.post("/campaigns/{cid}/run-calphad")
def run_campaign_calphad(request: Request, cid: str):
    login_required(request)
    with db() as c: campaign=c.execute("SELECT * FROM campaigns WHERE campaign_id=?",(cid,)).fetchone()
    if not campaign: raise HTTPException(404,"Campaign not found.")
    if campaign["owner"] != request.session["user"]: raise HTTPException(403,"Only the owner can request CALPHAD.")
    folder=Path(campaign["storage_path"]); master=yaml.safe_load((folder/"campaign_master.yaml").read_text(encoding="utf-8"))
    if not master.get("computational",{}).get("calphad",{}).get("enabled"): raise HTTPException(400,"Enable CALPHAD in the campaign definition first.")
    create_calphad_request(master,folder)
    return RedirectResponse(f"/campaigns/{cid}",303)

@app.get("/campaigns/{cid}/plots/{filename}")
def campaign_plot(request: Request, cid: str, filename: str):
    if not is_logged(request): return RedirectResponse("/login",303)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+\.(?:png|html)", filename): raise HTTPException(404,"Plot not found.")
    with db() as c: campaign=c.execute("SELECT * FROM campaigns WHERE campaign_id=?",(cid,)).fetchone()
    if not campaign: raise HTTPException(404,"Campaign not found.")
    p=Path(campaign["storage_path"])/"analysis"/"plots"/filename
    if not p.exists(): raise HTTPException(404,"Plot not generated yet.")
    if filename.lower().endswith(".html"):
        return Response(p.read_text(encoding="utf-8"), media_type="text/html; charset=utf-8")
    return Response(p.read_bytes(), media_type="image/png")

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
