"""
A realistic human face for the HUD centre, played from pre-rendered clips.

WHY CLIPS AND NOT LIVE GENERATION
    A photo-driven talking-head model makes the face (avatar/gerar_clipes.py),
    but on a GTX 1080 Ti it renders about three times slower than speech, so it
    cannot keep up with a live answer. The clips are rendered once instead:

        avatar/clips/idle.mp4      silence — blinking, breathing, small head motion
        avatar/clips/talk_*.mp4    speaking

    While ULTRON is quiet the idle clip plays back and forth; while it speaks a
    talking clip plays, and another follows if the answer is longer. Switching
    cross-fades for a quarter of a second, so there is no jump. The mouth moves
    like real speech without forming ULTRON's exact words — the trade that keeps
    this at zero GPU cost during a conversation.

THREADING (AGENTS.md)
    Decoding runs on a worker thread and produces only bytes (JPEG frames). The
    QImage is made from those bytes in paint(), on the Qt thread. Nothing here
    creates a widget.

FALLBACK
    No clips, or a clip that will not open, and `available()` stays False: the
    HUD draws the holographic head instead, exactly as before.
"""
from __future__ import annotations

import random
import threading
from pathlib import Path

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen

CLIPS_DIR = Path(__file__).resolve().parent.parent / "avatar" / "clips"
STILLS = ("rosto_1024_natural.png", "rosto_1024_nitido.png")


class HumanAvatar:
    SIZE = 640          # decoded frame edge, px — sharp at any HUD size we draw
    FPS = 25.0          # the clips' frame rate
    XFADE = 0.25        # seconds of cross-fade between clips
    JPEG_Q = 88

    def __init__(self, clips_dir: Path | str | None = None):
        self.dir = Path(clips_dir) if clips_dir else CLIPS_DIR
        self._idle: list[bytes] = []
        self._talk: list[list[bytes]] = []
        self._ready = False
        self.error = ""
        self._mode = "idle"
        self._clip: list[bytes] = []
        self._clip_i = -1
        self._pos = 0.0
        self._prev: bytes | None = None
        self._fade = 0.0
        self._cache: dict[int, QImage] = {}
        self._still: bytes | None = None      # the photo, shown until the clips are in
        threading.Thread(target=self._load, name="human-avatar-load", daemon=True).start()

    # ── loading (worker thread: bytes only) ──────────────────────────────────
    @classmethod
    def clips_present(cls, clips_dir: Path | None = None) -> bool:
        d = Path(clips_dir) if clips_dir else CLIPS_DIR
        return (d / "idle.mp4").exists() and any(d.glob("talk_*.mp4"))

    def _read(self, path: Path) -> list[bytes]:
        import cv2
        cap = cv2.VideoCapture(str(path))
        frames: list[bytes] = []
        try:
            while True:
                ok, img = cap.read()
                if not ok:
                    break
                h, w = img.shape[:2]
                s = min(h, w)
                y, x = (h - s) // 2, (w - s) // 2
                img = cv2.resize(img[y:y + s, x:x + s], (self.SIZE, self.SIZE),
                                 interpolation=cv2.INTER_AREA)
                ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, self.JPEG_Q])
                if ok:
                    frames.append(buf.tobytes())
        finally:
            cap.release()
        return frames

    def _load_still(self) -> None:
        """The face photo, at once — decoding the clips takes seconds, and the
        HUD should show this face from the first frame, not the old head."""
        import cv2
        for name in STILLS:
            path = self.dir.parent / name
            if path.exists():
                img = cv2.imread(str(path))
                if img is not None:
                    h, w = img.shape[:2]
                    s = min(h, w)
                    img = cv2.resize(img[(h - s) // 2:(h - s) // 2 + s, (w - s) // 2:(w - s) // 2 + s],
                                     (self.SIZE, self.SIZE), interpolation=cv2.INTER_AREA)
                    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, self.JPEG_Q])
                    if ok:
                        self._still = buf.tobytes()
                        return
        # No photo beside the clips: the first frame of the idle clip will do.
        idle = self.dir / "idle.mp4"
        if idle.exists():
            cap = cv2.VideoCapture(str(idle))
            ok, img = cap.read()
            cap.release()
            if ok:
                ok, buf = cv2.imencode(".jpg", cv2.resize(img, (self.SIZE, self.SIZE)),
                                       [cv2.IMWRITE_JPEG_QUALITY, self.JPEG_Q])
                if ok:
                    self._still = buf.tobytes()

    def _load(self) -> None:
        try:
            self._load_still()
            if not self.clips_present(self.dir):
                self.error = f"no clips in {self.dir}"
                return
            # Idle first: it is what shows while ULTRON is quiet, and it makes
            # the face move a few seconds sooner. Talking clips follow.
            idle = self._read(self.dir / "idle.mp4")
            if not idle:
                self.error = f"could not decode {self.dir / 'idle.mp4'} (OpenCV video support missing?)"
                return
            self._idle = idle
            self._clip = idle
            self._ready = True
            for p in sorted(self.dir.glob("talk_*.mp4")):
                frames = self._read(p)
                if frames:
                    self._talk.append(frames)
            if not self._talk:
                self.error = "the talking clips could not be decoded; the idle clip plays instead"
        except Exception as e:          # never let the HUD die over a video
            self.error = f"{type(e).__name__}: {e}"

    def available(self) -> bool:
        """True as soon as there is a face to show — the photo, then the clips."""
        return self._ready or self._still is not None

    # ── animation (Qt thread, called from HudCanvas._step) ───────────────────
    def _frame(self) -> bytes:
        clip = self._clip or self._idle
        n = len(clip)
        if self._mode == "idle" and n > 1:
            # ping-pong, so the loop never jumps from the last frame to the first
            k = int(self._pos) % (2 * n - 2)
            return clip[k if k < n else 2 * n - 2 - k]
        return clip[min(int(self._pos), n - 1)]

    def _switch(self, mode: str) -> None:
        self._prev = self._frame()
        self._fade = 1.0
        self._mode = mode
        self._pos = 0.0
        if mode == "talk":
            choices = [i for i in range(len(self._talk)) if i != self._clip_i] or [0]
            self._clip_i = random.choice(choices)
            self._clip = self._talk[self._clip_i]
        else:
            self._clip = self._idle

    def step(self, dt: float, speaking: bool) -> None:
        if not self._ready:
            return
        dt = min(max(dt, 0.0), 0.1)
        if not self._talk:
            speaking = False            # talking clips still loading: keep the idle loop
        if speaking and self._mode == "idle":
            self._switch("talk")
        elif not speaking and self._mode == "talk":
            self._switch("idle")
        self._pos += dt * self.FPS
        if self._mode == "talk" and self._pos >= len(self._clip):
            self._switch("talk")        # a longer answer: carry on with another clip
        if self._fade > 0.0:
            self._fade = max(0.0, self._fade - dt / self.XFADE)

    # ── painting (Qt thread) ─────────────────────────────────────────────────
    def _image(self, data: bytes) -> QImage:
        key = id(data)
        img = self._cache.get(key)
        if img is None:
            img = QImage.fromData(data, "JPG")
            if len(self._cache) > 6:
                self._cache.clear()
            self._cache[key] = img
        return img

    def paint(self, p: QPainter, rect: QRectF, accent: QColor, active: bool) -> None:
        if not self.available():
            return
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        radius = rect.width() * 0.06
        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        p.setClipPath(path)
        if self._fade > 0.0 and self._prev is not None:
            p.drawImage(rect, self._image(self._prev))
            p.setOpacity(1.0 - self._fade)
        p.drawImage(rect, self._image(self._frame() if self._ready else self._still))
        p.setOpacity(1.0)
        p.setClipping(False)
        glow = QColor(accent)
        for w, a in ((7.0, 40), (3.0, 90), (1.2, 220 if active else 150)):
            glow.setAlpha(a)
            p.setPen(QPen(glow, w))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect, radius, radius)
        p.restore()
