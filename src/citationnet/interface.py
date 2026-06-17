"""The interface for querying and displaying citationnets."""

from pathlib import Path
from typing import Annotated

import uvicorn
from fastapi import FastAPI, Form, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from citationnet.config import load_config, save_config
from citationnet.network import GetRecords

app = FastAPI()

BASE_PATH = Path(__file__).resolve().parent
DATA_PATH = BASE_PATH / "static" / "data"
app.mount("/static", StaticFiles(directory=str(BASE_PATH / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_PATH / "templates"))

nav_menu = [
    {"caption": "Create or select", "href": "/"},
    {"caption": "Settings", "href": "/settings/"},
    {"caption": "Read more", "href": "https://modelsen.gea.mpg.de"},
]


def _get_local_backend(db_path: str):
    """Return a LocalGetRecords instance if db_path is valid, else None."""
    if not db_path:
        return None
    p = Path(db_path)
    if not p.exists():
        return None
    try:
        from citationnet.network_local import LocalGetRecords
        return LocalGetRecords(db_path=p, outpath=DATA_PATH)
    except Exception:
        return None


def _db_active(cfg: dict) -> bool:
    db_path = cfg.get("db_path", "")
    if not db_path:
        return False
    return Path(db_path).exists()


@app.get("/")
async def index(request: Request) -> str:
    """Display entry page."""
    currentfiles = [x.name for x in sorted(DATA_PATH.glob("*.json"))]
    cfg = load_config(DATA_PATH)
    return templates.TemplateResponse(
        request,
        "startpage.html",
        context={
            "navigation": nav_menu,
            "files": currentfiles,
            "db_active": _db_active(cfg),
        },
    )


@app.post("/createdata/")
async def get_data(
    request: Request,
    publication: Annotated[str, Form()],
    citationlimit: Annotated[int, Form()],
    email: Annotated[str, Form()] = "vogl@gea.mpg.de",
) -> None:
    """Retrieve the network for a seed publication."""
    cfg = load_config(DATA_PATH)
    backend = _get_local_backend(cfg.get("db_path", ""))
    if backend is None:
        backend = GetRecords(email=email, outpath=DATA_PATH)

    filepath = backend.getNetwork(doi=publication.strip(), citationlimit=citationlimit)
    currentfiles = [x.name for x in sorted(DATA_PATH.glob("*.json"))]

    if isinstance(filepath, tuple):
        messagetext = (
            f"Failed to get new data for {publication}. "
            f"It is cited {filepath[1]} times. "
            "Consider increasing the limit!"
        )
        return templates.TemplateResponse(
            request,
            "startpage.html",
            context={
                "navigation": nav_menu,
                "message": {"level": "warning", "text": messagetext},
                "files": currentfiles,
                "db_active": _db_active(cfg),
            },
        )

    return templates.TemplateResponse(
        request,
        "startpage.html",
        context={
            "navigation": nav_menu,
            "message": {
                "level": "success",
                "text": f"Finished loading data for {filepath.name}. You can now select the file for displaying.",
            },
            "files": currentfiles,
            "db_active": _db_active(cfg),
        },
    )


@app.post("/drawnetwork/")
async def draw_citationnet(
    request: Request,
    filename: Annotated[str, Form()],
) -> None:
    """Draw the citationnet for the given filename."""
    return templates.TemplateResponse(
        request,
        "drawnetwork.html",
        context={
            "navigation": nav_menu,
            "filename": filename,
        },
    )


@app.get("/settings/")
async def settings_get(request: Request) -> None:
    """Display the settings page."""
    cfg = load_config(DATA_PATH)
    db_path = cfg.get("db_path", "")
    return templates.TemplateResponse(
        request,
        "settings.html",
        context={
            "navigation": nav_menu,
            "db_path": db_path,
            "db_active": _db_active(cfg),
        },
    )


@app.post("/settings/")
async def settings_post(
    request: Request,
    db_path: Annotated[str, Form()] = "",
) -> None:
    """Save the DuckDB path after validation."""
    db_path = db_path.strip()
    cfg = load_config(DATA_PATH)

    if not db_path:
        cfg["db_path"] = ""
        save_config(DATA_PATH, cfg)
        return templates.TemplateResponse(
            request,
            "settings.html",
            context={
                "navigation": nav_menu,
                "db_path": "",
                "db_active": False,
                "message": {"level": "info", "text": "Database path cleared. Using OpenAlex API."},
            },
        )

    p = Path(db_path)
    if not p.exists():
        return templates.TemplateResponse(
            request,
            "settings.html",
            context={
                "navigation": nav_menu,
                "db_path": cfg.get("db_path", ""),
                "db_active": _db_active(cfg),
                "message": {"level": "danger", "text": f"File not found: {db_path}"},
            },
        )

    try:
        from oasnap_reader.lookup import LookupDB
        with LookupDB(db_path=p) as db:
            db.query("SELECT count(*) FROM works")
    except Exception as exc:
        return templates.TemplateResponse(
            request,
            "settings.html",
            context={
                "navigation": nav_menu,
                "db_path": cfg.get("db_path", ""),
                "db_active": _db_active(cfg),
                "message": {"level": "danger", "text": f"Could not open database: {exc}"},
            },
        )

    cfg["db_path"] = db_path
    save_config(DATA_PATH, cfg)
    return templates.TemplateResponse(
        request,
        "settings.html",
        context={
            "navigation": nav_menu,
            "db_path": db_path,
            "db_active": True,
            "message": {"level": "success", "text": "Database configured. Local backend is active."},
        },
    )


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
