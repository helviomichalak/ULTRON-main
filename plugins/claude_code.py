"""
Claude Code, driven by voice.

Say "pede pro Claude Code corrigir o menu do site no projeto hm-site" and this
plugin runs Claude Code headless (`claude -p`) inside that project folder, then
reads back what it did. Ask "e aí, o Claude Code terminou?" to hear the result
of a long job.

HOW IT RUNS
    `claude -p --output-format json` with the request on stdin, in the project
    folder. A job that finishes within a few seconds is answered at once; a
    longer one keeps running on a thread (AGENTS.md: run() returns quickly) and,
    when it ends, its result goes to the log and the content panel through
    `player`, and is kept for "o Claude Code terminou?".

    Follow-ups continue the same Claude Code conversation: the session id of the
    last job in each project is stored and passed to `--resume`. (`--continue`
    cannot be used — it skips sessions created with `-p`.)

PERMISSIONS
    Headless Claude Code cannot stop to ask, so anything not allowed up front is
    refused. PERMISSION MODE in the settings decides what it may do alone:
      acceptEdits        edit files in the project; shell commands only if
                         listed in ALLOWED TOOLS (the default)
      plan               read and plan only — changes nothing
      default            ask-first tools are refused
      bypassPermissions  anything, including any shell command. Use with care.

REQUIREMENTS
    Claude Code installed and signed in on this computer (`claude` on PATH, or
    the native installer's %USERPROFILE%\\.local\\bin\\claude.exe).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

PLUGIN = {
    "name": "claude_code",
    "description": (
        "Send a programming task or question to Claude Code (Anthropic's coding "
        "agent) inside one of the user's project folders, or check on a job sent "
        "earlier. Use ONLY when the user explicitly mentions Claude Code (e.g. "
        "'pede pro Claude Code...', 'manda o Claude Code...', 'ask Claude Code "
        "to...', 'o Claude Code terminou?'). Pass the request in the user's own "
        "words as `task`, and the project folder name or path as `project` if "
        "they said one. Use action='status' when they ask whether Claude Code "
        "finished or what it answered. Set new_conversation=true only when they "
        "ask to start over; otherwise the project's previous Claude Code "
        "conversation is continued."
    ),
    "brief": "Run a task in Claude Code in a project folder, or check its status.",
    "tier": "extra",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING",
                       "description": "'run' (default) to send a task, 'status' to hear the last job's result"},
            "task": {"type": "STRING",
                     "description": "What Claude Code should do, in the user's words"},
            "project": {"type": "STRING",
                        "description": "Project folder name or full path; empty = the default project"},
            "new_conversation": {"type": "BOOLEAN",
                                 "description": "Start a fresh Claude Code conversation instead of continuing"},
        },
        "required": [],
    },
}

_NS = "claude_code"

PLUGIN_SETTINGS = {
    "namespace": _NS,
    "title": "Claude Code",
    "fields": [
        {"key": "projects_root", "label": "Projects folder", "type": "text",
         "placeholder": str(Path.home()),
         "default": str(Path.home())},
        {"key": "default_project", "label": "Default project (name or path)",
         "type": "text", "placeholder": "e.g. hm-site", "default": ""},
        {"key": "permission_mode", "label": "Permission mode", "type": "choice",
         "options": ["acceptEdits", "plan", "default", "bypassPermissions"],
         "default": "acceptEdits"},
        {"key": "allowed_tools", "label": "Allowed tools (comma separated)",
         "type": "text", "placeholder": "Bash(git status),Bash(npm run build)",
         "default": ""},
        {"key": "model", "label": "Model (empty = Claude Code default)",
         "type": "text", "placeholder": "sonnet, opus, haiku…", "default": ""},
        {"key": "wait_seconds", "label": "Seconds to wait before answering (max 8)",
         "type": "text", "default": "6"},
        {"key": "timeout_minutes", "label": "Give up after (minutes)",
         "type": "text", "default": "30"},
        {"key": "claude_path", "label": "claude executable (empty = find it)",
         "type": "text", "default": ""},
    ],
}

# ── state shared between the voice turn and the background job ───────────────
_lock = threading.Lock()
_job: dict = {}            # the current / last job: project, task, started, done, result…


def _cfg() -> dict:
    try:
        from memory.config_manager import get_plugin_config
        return get_plugin_config(_NS)
    except Exception:
        return {}


def _save(values: dict) -> None:
    try:
        from memory.config_manager import save_plugin_config
        save_plugin_config(_NS, values)
    except Exception:
        pass


def _num(value, default: float) -> float:
    try:
        n = float(str(value).strip())
        return n if n > 0 else default
    except (TypeError, ValueError):
        return default


def _find_claude(cfg: dict) -> str:
    custom = str(cfg.get("claude_path") or "").strip().strip('"')
    if custom and Path(custom).exists():
        return custom
    found = shutil.which("claude")
    if found:
        return found
    home = Path.home()
    candidates = [home / ".local" / "bin" / ("claude.exe" if os.name == "nt" else "claude")]
    if os.name == "nt":
        appdata = os.environ.get("APPDATA", "")
        if appdata:
            candidates.append(Path(appdata) / "npm" / "claude.cmd")
    for c in candidates:
        if c.exists():
            return str(c)
    return ""


def _resolve_project(name: str, cfg: dict) -> Path | None:
    name = (name or "").strip().strip('"') or str(cfg.get("default_project") or "").strip()
    if not name:
        return None
    p = Path(os.path.expandvars(os.path.expanduser(name)))
    if p.is_absolute() and p.is_dir():
        return p
    root = Path(os.path.expanduser(str(cfg.get("projects_root") or Path.home())))
    wanted = name.lower().replace(" ", "").replace("-", "").replace("_", "")
    places = [root, Path.home(), Path.home() / "Desktop", Path.home() / "Documents"]
    seen: set = set()
    for base in places:
        if not base.is_dir() or base in seen:
            continue
        seen.add(base)
        direct = base / name
        if direct.is_dir():
            return direct
        try:
            level1 = [d for d in base.iterdir() if d.is_dir() and not d.name.startswith(".")]
        except OSError:
            continue
        for d in level1:
            if d.name.lower().replace(" ", "").replace("-", "").replace("_", "") == wanted:
                return d
        for d in level1[:200]:
            try:
                for sub in d.iterdir():
                    if sub.is_dir() and sub.name.lower().replace(" ", "").replace(
                            "-", "").replace("_", "") == wanted:
                        return sub
            except OSError:
                continue
    return None


def _log(player, text: str) -> None:
    if player:
        try:
            player.write_log(text)
        except Exception:
            pass


def _short(text: str, limit: int = 700) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def _work(job: dict, cmd: list[str], cwd: Path, timeout_s: float, player) -> None:
    """Run Claude Code and store the outcome on `job`. Never raises."""
    flags = 0
    if os.name == "nt":
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        r = subprocess.run(cmd, cwd=str(cwd), input=job["task"].encode("utf-8"),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=timeout_s, creationflags=flags)
        out = r.stdout.decode("utf-8", "replace").strip()
        err = r.stderr.decode("utf-8", "replace").strip()
        data = None
        if out:
            try:
                data = json.loads(out.splitlines()[-1] if not out.startswith("{") else out)
            except Exception:
                data = None
        if isinstance(data, dict):
            result = str(data.get("result") or "").strip()
            failed = bool(data.get("is_error")) or r.returncode != 0
            sid = str(data.get("session_id") or "")
            if sid:
                sessions = dict(_cfg().get("sessions") or {})
                sessions[str(cwd)] = sid
                _save({"sessions": sessions})
            cost = data.get("total_cost_usd")
            job.update(result=result or "(Claude Code não devolveu texto)",
                       failed=failed, cost=cost, turns=data.get("num_turns"))
        else:
            job.update(result=_short(err or out or f"saiu com código {r.returncode}", 400),
                       failed=True)
    except subprocess.TimeoutExpired:
        job.update(result=f"passou do limite de {int(timeout_s // 60)} minutos e foi interrompido",
                   failed=True)
    except Exception as e:
        job.update(result=f"{type(e).__name__}: {e}", failed=True)
    finally:
        job["done"] = True
        job["finished"] = time.time()
        _log(player, f"CLAUDE CODE ({job['project_name']}): "
                     f"{'falhou — ' if job.get('failed') else 'terminou — '}{_short(job.get('result', ''), 1500)}")
        if player:
            try:
                player.show_content(f"Claude Code — {job['project_name']}",
                                    job.get("result", ""))
            except Exception:
                pass


def _report(job: dict) -> str:
    took = int((job.get("finished") or time.time()) - job["started"])
    where = job["project_name"]
    if job.get("failed"):
        return f"O Claude Code teve um problema no projeto {where}: {_short(job.get('result', ''), 400)}"
    extra = ""
    if isinstance(job.get("cost"), (int, float)):
        extra = f" (custo aproximado US$ {job['cost']:.2f})"
    return (f"O Claude Code terminou no projeto {where} em {took} segundos{extra}. "
            f"Resposta dele: {_short(job.get('result', ''))}")


def run(parameters: dict, player=None, session_memory=None) -> str:
    action = str(parameters.get("action") or "run").strip().lower()

    if action == "status":
        with _lock:
            job = dict(_job)
        if not job:
            return "Ainda não mandei nenhuma tarefa para o Claude Code nesta sessão."
        if not job.get("done"):
            secs = int(time.time() - job["started"])
            return (f"O Claude Code ainda está trabalhando no projeto {job['project_name']} "
                    f"há {secs} segundos.")
        return _report(job)

    task = str(parameters.get("task") or "").strip()
    if not task:
        return "O que você quer que o Claude Code faça?"

    with _lock:
        if _job and not _job.get("done"):
            return (f"O Claude Code ainda está ocupado com a tarefa anterior no projeto "
                    f"{_job['project_name']}. Pergunte o status ou espere terminar.")

    cfg = _cfg()
    exe = _find_claude(cfg)
    if not exe:
        return ("Não encontrei o Claude Code neste computador. Instale e faça login nele "
                "(comando claude), ou informe o caminho em Plugin Settings, Claude Code.")

    project = _resolve_project(str(parameters.get("project") or ""), cfg)
    if project is None:
        asked = str(parameters.get("project") or "").strip()
        if asked:
            return (f"Não achei a pasta do projeto '{asked}'. Diga o nome exato da pasta ou "
                    f"configure a pasta de projetos em Plugin Settings, Claude Code.")
        return ("Em qual projeto? Diga o nome da pasta, ou defina um projeto padrão em "
                "Plugin Settings, Claude Code.")

    cmd = [exe, "-p", "--output-format", "json"]
    mode = str(cfg.get("permission_mode") or "acceptEdits").strip()
    if mode in ("acceptEdits", "plan", "default", "bypassPermissions"):
        cmd += ["--permission-mode", mode]
    tools = str(cfg.get("allowed_tools") or "").strip()
    if tools:
        cmd += ["--allowedTools", tools]
    model = str(cfg.get("model") or "").strip()
    if model:
        cmd += ["--model", model]
    if not parameters.get("new_conversation"):
        sid = (cfg.get("sessions") or {}).get(str(project))
        if sid:
            cmd += ["--resume", str(sid)]

    job = {"task": task, "project": str(project), "project_name": project.name,
           "started": time.time(), "done": False}
    with _lock:
        _job.clear()
        _job.update(job)
        job = _job

    _log(player, f"CLAUDE CODE ({project.name}): enviando — {_short(task, 200)}")
    timeout_s = _num(cfg.get("timeout_minutes"), 30) * 60
    t = threading.Thread(target=_work, args=(job, cmd, project, timeout_s, player), daemon=True)
    t.start()
    t.join(min(_num(cfg.get("wait_seconds"), 6), 8))

    if job.get("done"):
        return _report(job)
    return (f"Mandei para o Claude Code no projeto {project.name}. É uma tarefa mais longa, "
            f"ele continua em segundo plano. Pergunte 'o Claude Code terminou?' quando quiser "
            f"o resultado.")
