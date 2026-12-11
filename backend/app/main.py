"""MedAssist FastAPI application entrypoint."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .database import init_db
from .exercises import DATASET_DIR, MEDIA_URL_PREFIX
from .routes import analysis, cases, chat, documents, exercises, reports


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(title="MedAssist API", version="0.1.0", lifespan=lifespan)

# Allow the Next.js dev server on any localhost port (it falls back to 3001,
# 3002, … when 3000 is taken). Local-first app, so localhost-only is the bound.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(cases.router)
app.include_router(documents.router)
app.include_router(analysis.router)
app.include_router(chat.router)
app.include_router(reports.router)
app.include_router(exercises.router)

# Exercise thumbnails/GIFs (public fitness dataset, not PHI). check_dir=False:
# the media folders are gitignored (~187 MB), so CI/tests run without them
# and simply get 404s for media.
for _sub in ("images", "videos"):
    app.mount(
        f"{MEDIA_URL_PREFIX}/{_sub}",
        StaticFiles(directory=DATASET_DIR / _sub, check_dir=False),
        name=f"exercise-{_sub}",
    )


@app.get("/", include_in_schema=False)
async def root():
    """The API root is not the app; point browsers at the right places."""
    return {
        "service": "MedAssist API",
        "app": "http://localhost:3000",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
async def health():
    return {"status": "ok"}
