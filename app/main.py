import os
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

load_dotenv()
from app.api.routes import router

BASE_DIR = Path(__file__).resolve().parent
app = FastAPI(title="Конспект видео — ДЗ", version="2.0.0")
app.include_router(router)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

@app.get("/", include_in_schema=False)
def index():
    return FileResponse(BASE_DIR / "templates" / "index.html", headers={"Cache-Control": "no-cache"})

@app.get("/health")
def health():
    return {"status": "ok", "configured": bool(os.getenv("OPENAI_API_KEY"))}
