"""Package only the current source, never local media, secrets or saved results."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib

ROOT = Path(__file__).resolve().parents[1]
FILES = [".env.example", ".gitignore", ".vercelignore", ".python-version", "vercel.json", "package.json", "requirements.txt", "run.py", "README.md", "DEPLOYMENT.md", "PRO_CHECKLIST.md"]
SOURCES = [ROOT / name for name in FILES]
for directory in ("app", "scripts", "tests", ".github"):
    SOURCES.extend(p for p in (ROOT / directory).rglob("*") if p.is_file() and p.suffix in {".py", ".js", ".mjs", ".css", ".html", ".yml", ".sh", ".example"} and "__pycache__" not in p.parts)
SOURCES = sorted(SOURCES)
output = ROOT / "release"
output.mkdir(exist_ok=True)
with ZipFile(output / "dz-video-notes-pro-source.zip", "w", ZIP_DEFLATED) as archive:
    for source in SOURCES:
        archive.write(source, source.relative_to(ROOT).as_posix())
manifest = "\n".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT).as_posix()}" for p in SOURCES)
(output / "SHA256SUMS.txt").write_text(manifest + "\n", encoding="utf-8")
archive_path = output / "dz-video-notes-pro-source.zip"
archive_path.with_suffix(".zip.sha256").write_text(hashlib.sha256(archive_path.read_bytes()).hexdigest() + "  " + archive_path.name + "\n", encoding="utf-8")
print(f"Prepared {len(SOURCES)} source files; no credentials, media, archive or results included.")
