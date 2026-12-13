# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller build for Sahrah (this ULTRON fork) on Windows.

Run through "Compilar Sahrah.bat", which uses the project's own .venv so every
dependency the app already runs with is the one that gets bundled.

WHY contents_directory="."
    The code finds its files two ways: some modules use the executable's folder
    when frozen (main.py, gui/theme.py, most actions), others always use the
    folder of their own .py file (memory/config_manager.py, dashboard, core/cloud,
    gui/human_avatar ...). In PyInstaller 6's default layout those are two
    different folders (the exe's, and _internal), and config would be read from
    one place and written to another. With everything beside the exe they are
    the same folder, so both kinds of path agree without touching that code.

WHY THE SOURCE FOLDERS ARE ALSO COPIED AS DATA
    actions/*.py and plugins/*.py are loaded from disk by path
    (core/action_loader.py, core/plugin_loader.py), and prompt.txt, the face
    model, icons, avatar clips and the dashboard's static files are read by path
    too. So the project folders are copied next to the exe as they are, besides
    being compiled into the archive.

Two executables share one folder:
    Sahrah.exe              the app, no console window
    Sahrah-diagnostico.exe  the same app with a console, to read errors
"""
import os
from PyInstaller.utils.hooks import collect_all, collect_submodules

ROOT = os.path.abspath(SPECPATH)
APP = "Sahrah"
ICON = os.path.join(ROOT, "config", "sahrah.ico")

SKIP_DIRS = {"__pycache__", ".git", ".venv", ".venv-avatar", ".ort-directml", "_work",
             "build", "dist", ".jarvis_backup", "_backup_agente_2257", "tests", "voice_tests",
             "ULTRON LOCAL"}
SKIP_FILES = {".pyc", ".pyo", ".log"}

def tree(folder, only=None):
    """(source, dest_dir) pairs for every file under ROOT/folder, skipping caches,
    virtualenvs and build output. `only`: keep only these sub-paths."""
    out = []
    base = os.path.join(ROOT, folder)
    if not os.path.exists(base):
        return out
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        rel_dir = os.path.relpath(dirpath, ROOT)
        for f in filenames:
            if os.path.splitext(f)[1].lower() in SKIP_FILES:
                continue
            rel = os.path.join(rel_dir, f)
            if only and not any(rel.replace("\\", "/").startswith(o) for o in only):
                continue
            out.append((os.path.join(dirpath, f), rel_dir))
    return out

datas = []
for folder in ("core", "gui", "providers", "actions", "memory", "dashboard", "plugins",
               "config", "agents", "public"):
    datas += tree(folder)
datas += tree("avatar", only=("avatar/clips/", "avatar/rosto_1024"))
datas.append((os.path.join(ROOT, "main.py"), "."))
datas.append((os.path.join(ROOT, "ui.py"), "."))

binaries = []
hiddenimports = []
for pkg in ("core", "gui", "providers", "actions", "memory", "dashboard", "plugins", "config"):
    hiddenimports += collect_submodules(pkg)
# Imported by name at run time (core/lazyimport.py, providers/tts_ultron_reference.py).
hiddenimports += ["cv2", "psutil", "pyautogui", "pyperclip", "edge_tts", "miniaudio",
                  "pedalboard", "ui", "uvicorn.logging", "uvicorn.loops.auto",
                  "uvicorn.protocols.http.auto", "uvicorn.protocols.websockets.auto",
                  "uvicorn.lifespan.on"]

# Packages that carry data files or native helpers of their own.
for pkg in ("playwright", "certifi", "edge_tts", "faster_whisper", "ctranslate2",
            "openwakeword", "sounddevice", "miniaudio", "pedalboard", "pycaw", "comtypes",
            "google.genai", "qrcode", "mss", "pygetwindow", "pywinauto", "win10toast"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception as e:          # not installed on this machine: skip it
        print(f"[Sahrah.spec] skipping {pkg}: {e}")

a = Analysis(
    [os.path.join(ROOT, "main.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "torch", "tensorflow", "matplotlib", "IPython", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

def make_exe(name, console):
    return EXE(
        pyz, a.scripts, [],
        exclude_binaries=True,
        name=name,
        icon=ICON if os.path.exists(ICON) else None,
        console=console,
        contents_directory=".",
        upx=False,
    )

app = make_exe(APP, console=False)
diag = make_exe(APP + "-diagnostico", console=True)

coll = COLLECT(app, diag, a.binaries, a.datas, name=APP, upx=False)
