"""Teste do avatar realista na GPU deste PC. Gera teste_avatar.mp4 e resultado_teste.txt."""
import json, sys, time, traceback
from pathlib import Path

here = Path(__file__).resolve().parent
log = []

def say(msg):
    print(msg, flush=True)
    log.append(str(msg))

try:
    import ampixa_talkinghead
    from ampixa_talkinghead import Avatar, device_report
    photo = here / "rosto_1024_natural.png"
    wav = sorted((Path(ampixa_talkinghead.__file__).parent / "web" / "examples").glob("english_female*.wav"))[0]
    say(f"Foto: {photo.name} | audio de teste: {wav.name}")
    try:
        import onnxruntime as ort
        say(f"onnxruntime {ort.__version__} providers: {ort.get_available_providers()}")
    except Exception as e:
        say(f"onnxruntime: {e}")
    say("Medindo a velocidade da placa (device_report)...")
    try:
        say("device_report: " + json.dumps(device_report(seconds=3.0, renderer="onnx"), default=str))
    except Exception as e:
        say(f"device_report falhou: {e}")
    say("Gerando video de teste com o rosto...")
    t = time.time()
    av = Avatar(str(photo), renderer="onnx")
    out = av.speak(str(wav), str(here / "teste_avatar.mp4"))
    say(f"Video: {out} em {time.time() - t:.1f} s")
    say("last_stats: " + json.dumps(av.last_stats, default=str))
except Exception:
    say("ERRO:\n" + traceback.format_exc())
finally:
    (here / "resultado_teste.txt").write_text("\n".join(log), encoding="utf-8")
    print("\nResultado salvo em resultado_teste.txt")
