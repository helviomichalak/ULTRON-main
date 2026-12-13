"""Gera os clipes do avatar humano do ULTRON a partir de rosto_1024_natural.png.

Saída em avatar/clips/:
  idle.mp4      ~12 s sem fala: piscando, respirando, mexendo pouco a cabeça
  talk_1..4.mp4 falando (voz pt-BR do edge-tts; a boca se move de forma natural)

O ULTRON toca idle.mp4 quando está quieto e um talk_*.mp4 enquanto fala.
"""
import asyncio
import json
import subprocess
import sys
import time
import traceback
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CLIPS = HERE / "clips"
WORK = HERE / "_work"
PHOTO = HERE / "rosto_1024_natural.png"
VOICE = "pt-BR-FranciscaNeural"
SR = 16000

FALAS = [
    "Claro, já estou cuidando disso. Me dá só um instante enquanto eu verifico os detalhes "
    "e organizo tudo para você.",
    "Encontrei o que você pediu. Vou te explicar de forma rápida: são três pontos principais, "
    "e o mais importante é o primeiro.",
    "Boa pergunta. Pelo que eu vi, a melhor opção agora é seguir com o plano que combinamos, "
    "e depois a gente ajusta o que for preciso.",
    "Pronto, terminei. Se quiser, posso continuar com o próximo passo ou deixar tudo salvo "
    "para você revisar mais tarde.",
]

log = []


def say(msg):
    print(msg, flush=True)
    log.append(str(msg))


def ffmpeg_exe() -> str:
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def to_wav(src: Path, dst: Path) -> None:
    subprocess.run([ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(src),
                    "-ac", "1", "-ar", str(SR), str(dst)], check=True)


def silence_wav(dst: Path, seconds: float) -> None:
    from scipy.io import wavfile
    rng = np.random.default_rng(0)
    # Room tone, not digital zero: a perfectly flat signal is not something the
    # audio encoder ever saw, and a whisper of noise keeps the mouth closed.
    wav = (rng.standard_normal(int(SR * seconds)) * 30).astype(np.int16)
    wavfile.write(str(dst), SR, wav)


async def tts(text: str, mp3: Path) -> None:
    import edge_tts
    await edge_tts.Communicate(text, VOICE, rate="+5%").save(str(mp3))


def main():
    CLIPS.mkdir(exist_ok=True)
    WORK.mkdir(exist_ok=True)
    from ampixa_talkinghead import Avatar

    t0 = time.time()
    av = Avatar(str(PHOTO), renderer="onnx")
    say(f"Rosto registrado em {time.time() - t0:.1f} s")

    jobs = []
    idle = WORK / "idle.wav"
    silence_wav(idle, 12.0)
    jobs.append(("idle", idle, dict(head_motion=0.6, gestures=None)))

    for i, frase in enumerate(FALAS, 1):
        mp3, wav = WORK / f"talk_{i}.mp3", WORK / f"talk_{i}.wav"
        try:
            asyncio.run(tts(frase, mp3))
            to_wav(mp3, wav)
        except Exception as e:
            say(f"Voz pt-BR indisponível ({e}); usando o áudio de exemplo do modelo.")
            import ampixa_talkinghead
            ex = Path(ampixa_talkinghead.__file__).parent / "web" / "examples" / "english_female_2.wav"
            to_wav(ex, wav)
        jobs.append((f"talk_{i}", wav, dict(head_motion=1.0, gestures="auto")))

    for name, wav, opts in jobs:
        t = time.time()
        out = CLIPS / f"{name}.mp4"
        av.speak(str(wav), str(out), seed=7, **opts)
        say(f"{out.name}: {av.last_stats.get('frames')} quadros em {time.time() - t:.1f} s")

    say(f"Pronto. Clipes em {CLIPS} (total {time.time() - t0:.0f} s)")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        say("ERRO:\n" + traceback.format_exc())
    finally:
        (HERE / "resultado_clipes.txt").write_text("\n".join(log), encoding="utf-8")
