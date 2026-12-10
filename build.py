"""Build SEOwizard desktop (onefile) and portable (onedir zip) releases.

Usage:
    python build.py            # build both
    python build.py desktop    # just the desktop EXE
    python build.py portable   # just the portable ZIP

Outputs (in releases/):
    SEOwizard-Desktop-v<version>.exe    PyInstaller --onefile, windowed
    SEOwizard-Portable-v<version>.zip   PyInstaller --onedir folder, zipped (USB-friendly)

Version is read from app/version.py (single source of truth).
"""

import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read_version() -> str:
    text = (ROOT / "app" / "version.py").read_text(encoding="utf-8")
    m = re.search(r'__version__\s*=\s*"([^"]+)"', text)
    return m.group(1) if m else "0.0.0"


def pyinstaller_args(name: str, onefile: bool, version: str) -> list:
    args = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--windowed",
        "--name", name,
        "--icon", str(ROOT / "seo_wizard.ico"),
        "--add-data", f"{ROOT / 'static'};static",
        "--add-data", f"{ROOT / 'app'};app",
        "--hidden-import", "uvicorn.protocols.http.auto",
        "--hidden-import", "uvicorn.protocols.websockets.auto",
        "--hidden-import", "uvicorn.loops.auto",
        "--hidden-import", "uvicorn.lifespan.on",
        "--collect-submodules", "uvicorn",
    ]
    if onefile:
        args.append("--onefile")
    else:
        args.append("--onedir")
    args.append(str(ROOT / "launch.py"))
    return args


def build_desktop(version: str) -> Path:
    name = f"SEOwizard-Desktop-v{version}"
    print(f"Building desktop (onefile): {name}.exe ...", flush=True)
    subprocess.run(pyinstaller_args(name, True, version), cwd=str(ROOT), check=True)
    src = ROOT / "dist" / f"{name}.exe"
    out_dir = ROOT / "releases"
    out_dir.mkdir(exist_ok=True)
    dst = out_dir / src.name
    shutil.copy2(src, dst)
    print(f"  -> {dst} ({dst.stat().st_size / 1e6:.1f} MB)")
    return dst


def build_portable(version: str) -> Path:
    name = f"SEOwizard-Portable-v{version}"
    print(f"Building portable (onedir): {name}.zip ...", flush=True)
    subprocess.run(pyinstaller_args(name, False, version), cwd=str(ROOT), check=True)
    folder = ROOT / "dist" / name
    out_dir = ROOT / "releases"
    out_dir.mkdir(exist_ok=True)
    dst = out_dir / f"{name}.zip"
    if dst.exists():
        dst.unlink()
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in sorted(folder.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(folder.parent))
    print(f"  -> {dst} ({dst.stat().st_size / 1e6:.1f} MB)")
    return dst


def main() -> None:
    which = (sys.argv[1] if len(sys.argv) > 1 else "both").lower()
    version = read_version()
    print(f"SEOwizard v{version}")
    if which in ("both", "desktop"):
        build_desktop(version)
    if which in ("both", "portable"):
        build_portable(version)
    print("Done.")


if __name__ == "__main__":
    main()
