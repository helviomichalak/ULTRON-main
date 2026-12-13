"""
Talk to the Claude app (or claude.ai in a browser) that is open on this PC.

"Manda pro Claude: resume o projeto ULTRON"  -> types it into the open Claude
chat and presses Enter.
"O que o Claude respondeu?"                   -> reads the Claude window and
says the latest answer.

WHY UI AUTOMATION
    A claude.ai conversation has no API a local program can post into. The only
    way to drive the chat the user already has open — with its history, its
    connectors and its access to this computer — is the same way a person does:
    focus the window, paste into the message box, press Enter, and read the
    screen. That is what this plugin does, and it is as reliable as the window
    is visible: a minimised Claude is restored first; a Claude covered by a
    full-screen game is not readable.

    For coding work with real feedback, the claude_code plugin is the better
    tool: it talks to Claude Code programmatically and gets the text back
    exactly.

WHAT IT TOUCHES
    The keyboard, the mouse (one click in the message box) and, for a moment,
    the clipboard — restored afterwards. Nothing else.
"""
from __future__ import annotations

import io
import threading
import time

PLUGIN = {
    "name": "claude_chat",
    "description": (
        "Send a message to the Claude chat open on this computer (the Claude "
        "desktop app or claude.ai), or read Claude's latest reply from the "
        "screen. Use ONLY when the user speaks about 'o Claude' / 'the Claude "
        "chat' and NOT Claude Code (for Claude Code use the claude_code tool). "
        "action='send' with `message` in the user's words for 'manda pro "
        "Claude...', 'pergunta pro Claude...', 'diz pro Claude...'. "
        "action='read' for 'o que o Claude respondeu?', 'lê a resposta do "
        "Claude'."
    ),
    "brief": "Send a message to the open Claude chat, or read its latest reply.",
    "tier": "extra",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "'send' or 'read'"},
            "message": {"type": "STRING",
                        "description": "For send: the message, in the user's words"},
        },
        "required": ["action"],
    },
}

_NS = "claude_chat"

PLUGIN_SETTINGS = {
    "namespace": _NS,
    "title": "Claude chat",
    "fields": [
        {"key": "window_title", "label": "Window title to look for",
         "type": "text", "default": "Claude", "placeholder": "Claude"},
        {"key": "prefix", "label": "Start messages with (empty = nothing)",
         "type": "text", "default": "[via ULTRON] "},
        {"key": "box_from_bottom", "label": "Message box: pixels above the window's bottom",
         "type": "text", "default": "80"},
    ],
}

_last_read: dict = {}


def _cfg() -> dict:
    try:
        from memory.config_manager import get_plugin_config
        return get_plugin_config(_NS)
    except Exception:
        return {}


def _int(v, d: int) -> int:
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return d


def _find_window(title: str):
    """The Claude window: an exact 'Claude' title first (the desktop app), then
    any window whose title contains it (a claude.ai tab in a browser)."""
    import pygetwindow as gw
    wins = [w for w in gw.getWindowsWithTitle(title) if w.width > 300 and w.height > 300]
    if not wins:
        return None
    exact = [w for w in wins if w.title.strip().lower() == title.lower()]
    return (exact or wins)[0]


def _focus(win) -> None:
    try:
        if win.isMinimized:
            win.restore()
            time.sleep(0.4)
        win.activate()
    except Exception:
        # Windows refuses activate() from a background process now and then;
        # a click on the window still brings it forward.
        pass
    time.sleep(0.5)


def _send(message: str, cfg: dict) -> str:
    import pyautogui
    import pyperclip

    title = str(cfg.get("window_title") or "Claude").strip() or "Claude"
    win = _find_window(title)
    if win is None:
        return "Não achei a janela do Claude aberta. Abra o app do Claude e tente de novo."

    text = f"{cfg.get('prefix', '[via ULTRON] ')}{message}".strip()
    try:
        old_clip = pyperclip.paste()
    except Exception:
        old_clip = None

    _focus(win)
    # The message box is at the bottom of the chat column. With a side panel
    # open the chat column is the left part of a wide window.
    x = win.left + int(win.width * (0.33 if win.width > 1200 else 0.5))
    y = win.top + win.height - _int(cfg.get("box_from_bottom"), 80)
    pyautogui.click(x, y)
    time.sleep(0.3)
    pyperclip.copy(text)
    pyautogui.hotkey("ctrl", "v")
    time.sleep(0.3)
    pyautogui.press("enter")
    time.sleep(0.3)
    if old_clip is not None:
        try:
            pyperclip.copy(old_clip)
        except Exception:
            pass
    return (f"Mandei para o Claude: {message[:120]}. Ele costuma levar um tempo para "
            f"responder; pergunte 'o que o Claude respondeu?' quando quiser.")


def _capture(win) -> tuple[bytes, str]:
    import mss
    import mss.tools
    from PIL import Image

    with mss.mss() as sct:
        shot = sct.grab({"left": max(win.left, 0), "top": max(win.top, 0),
                         "width": win.width, "height": win.height})
        png = mss.tools.to_png(shot.rgb, shot.size)
    img = Image.open(io.BytesIO(png)).convert("RGB")
    img.thumbnail((1600, 1600))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return buf.getvalue(), "image/jpeg"


def _read(cfg: dict, player, out: dict) -> None:
    try:
        title = str(cfg.get("window_title") or "Claude").strip() or "Claude"
        win = _find_window(title)
        if win is None:
            out["text"] = "Não achei a janela do Claude aberta."
            return
        _focus(win)
        data, mime = _capture(win)
        from core import gemini
        prompt = (
            "This is a screenshot of a chat with the AI assistant Claude. Read the "
            "LAST reply written by Claude (not the user's messages) and give it back "
            "in Brazilian Portuguese, faithfully and concisely, in at most 6 "
            "sentences, ready to be read aloud. If Claude is still working (a "
            "spinner, 'thinking', a tool running), say that it is still working and "
            "what it is doing. If no Claude reply is visible, say so.")
        from google.genai import types as gtypes
        answer = gemini.text([gtypes.Part.from_bytes(data=data, mime_type=mime), prompt],
                             tier=gemini.SMART, timeout_ms=45_000)
        out["text"] = (answer or "").strip() or "Não consegui ler a resposta do Claude na tela."
    except Exception as e:
        out["text"] = f"Não consegui ler a janela do Claude: {type(e).__name__}: {e}"
    finally:
        out["done"] = True
        _last_read.clear()
        _last_read.update(out, at=time.time())
        if player:
            try:
                player.write_log(f"CLAUDE: {out['text'][:1500]}")
                player.show_content("Resposta do Claude", out["text"])
            except Exception:
                pass


def run(parameters: dict, player=None, session_memory=None) -> str:
    action = str(parameters.get("action") or "").strip().lower()
    cfg = _cfg()
    try:
        if action == "send":
            message = str(parameters.get("message") or "").strip()
            if not message:
                return "O que você quer que eu mande para o Claude?"
            result = _send(message, cfg)
            if player:
                try:
                    player.write_log(f"ULTRON → Claude: {message[:300]}")
                except Exception:
                    pass
            return result
        if action == "read":
            out: dict = {"done": False}
            t = threading.Thread(target=_read, args=(cfg, player, out), daemon=True)
            t.start()
            t.join(8)
            if out.get("done"):
                return out["text"]
            return ("Estou lendo a tela do Claude, a resposta aparece no painel em alguns "
                    "segundos.")
        return "Diga se é para mandar uma mensagem ao Claude ou ler a resposta dele."
    except Exception as e:
        return f"Não consegui falar com o Claude: {type(e).__name__}: {e}"
