#!/usr/bin/env python3
"""Бесплатная озвучка сценария + разметка времени для шаблона Remotion.

Вход: script.json (сцены и фразы). Выход в <project>/public/:
  audio.wav      — готовая дорожка (пауза OFFSET + голос + тихий пэд, громкость -15 LUFS)
  timeline.json  — сцены, фразы, слова с временем в мс и captions для @remotion/captions

Движки (все бесплатные):
  rhvoice — офлайн, ставится из apt (rhvoice rhvoice-russian). По умолчанию.
  piper   — офлайн, нейросетевой, лучше звучит; модель .onnx скачать один раз (--piper-model).
  edge    — онлайн-голоса Microsoft Edge (pip install edge-tts), лучшее качество,
            нужен доступ к speech.platform.bing.com.

Время фраз — точное (каждая фраза синтезируется отдельно), время слов внутри
фразы — оценка по длине слов.

Пример:
  python3 tts.py script.json ../template --engine rhvoice --voice aleksandr-hq
"""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

SR = 44100
OFFSET = 0.30          # тишина перед голосом, с
PAUSE_PHRASE = 0.28    # пауза между фразами внутри сцены
PAUSE_STRONG = 0.38    # после ? ! …
PAUSE_SCENE = 0.50     # между сценами
TAIL = 1.4             # хвост после голоса (без финальной карточки)


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        sys.exit(f"Команда упала: {' '.join(map(str, cmd))}\n{r.stderr[-2000:]}")
    return r


def synth_raw(text, out, a):
    if a.engine == "rhvoice":
        if not shutil.which("RHVoice-test"):
            sys.exit("Нет RHVoice. Установить: apt-get install -y rhvoice rhvoice-russian")
        run(["RHVoice-test", "-p", a.voice, "-r", str(a.rate), "-o", str(out)], input=text)
    elif a.engine == "piper":
        if not a.piper_model:
            sys.exit("Для piper укажи --piper-model путь/к/ru_RU-....onnx")
        run([sys.executable, "-m", "piper", "-m", a.piper_model, "-f", str(out),
             "--length-scale", str(round(100 / a.rate, 3))], input=text)
    elif a.engine == "edge":
        mp3 = out.with_suffix(".mp3")
        rate = f"{a.rate - 100:+d}%"
        run(["edge-tts", "--voice", a.voice, "--rate", rate, "--text", text,
             "--write-media", str(mp3)])
        out = mp3
    else:
        sys.exit(f"Неизвестный движок {a.engine}")
    return out


def to_clean_wav(src, dst):
    """Моно 44.1 кГц, обрезка тишины по краям."""
    flt = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.02,"
           "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
           "areverse")
    run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", flt,
         "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(dst)])
    with wave.open(str(dst)) as w:
        return w.getnframes() / w.getframerate()


def word_weights(words):
    ws = []
    for i, w in enumerate(words):
        letters = len(re.sub(r"[^\wёЁ]", "", w))
        wt = max(letters, 1) + 1.5
        if re.search(r"[,.;:!?…—]$", w):
            wt += 3
        ws.append(wt)
    return ws


def split_words(text):
    """Тире и слова из 1–2 букв не отрываются от соседа (для субтитров)."""
    out = []
    for w in text.split():
        if out and w in ("—", "–", "-"):
            out[-1] += " " + w          # тире — к предыдущему слову
        else:
            out.append(w)
    merged, carry = [], ""              # предлоги и частицы из 1–2 букв — к следующему
    for w in out:
        core = re.sub(r"[^\wёЁ]", "", w)
        if 0 < len(core) <= 2 and not re.search(r"[,.;:!?…]$", w):
            carry += w + " "
            continue
        merged.append(carry + w)
        carry = ""
    if carry:
        if merged:
            merged[-1] += " " + carry.strip()
        else:
            merged.append(carry.strip())
    return merged


def silence(sec):
    return b"\x00\x00" * int(round(sec * SR))


def make_bed(path, total):
    """Тихий синтезированный пэд: синусы 55–140 Гц с расстройкой."""
    freqs = [55, 55.4, 82.4, 82.9, 110, 110.6, 138.6]
    expr = "+".join(f"0.12*sin(2*PI*{f}*t)" for f in freqs)
    env = f"min(t/1\\,1)*min(({total}-t)/2\\,1)"
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
         f"aevalsrc=({expr})*{env}*0.5:s={SR}:d={total}", "-ac", "1", str(path)])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("script")
    p.add_argument("project", help="папка проекта Remotion (в ней public/)")
    p.add_argument("--engine", default="rhvoice", choices=["rhvoice", "piper", "edge"])
    p.add_argument("--voice", default="aleksandr-hq",
                   help="rhvoice: aleksandr-hq…; edge: ru-RU-DmitryNeural / ru-RU-SvetlanaNeural")
    p.add_argument("--piper-model")
    p.add_argument("--rate", type=int, default=100, help="темп, %% (100 = как есть)")
    p.add_argument("--bed", type=float, default=0.09, help="громкость пэда, 0 = без музыки")
    p.add_argument("--fps", type=int, default=30)
    a = p.parse_args()

    script = json.loads(Path(a.script).read_text(encoding="utf-8"))
    public = Path(a.project) / "public"
    public.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="tts_"))

    pcm = bytearray(silence(OFFSET))
    t = OFFSET
    scenes_out, captions = [], []
    n = 0
    for si, sc in enumerate(script["scenes"]):
        if si > 0:
            pcm += silence(PAUSE_SCENE)
            t += PAUSE_SCENE
        sc_start = t
        phrases_out = []
        for pi, text in enumerate(sc["phrases"]):
            if pi > 0:
                gap = PAUSE_STRONG if re.search(r"[?!…]$", sc["phrases"][pi - 1].strip()) else PAUSE_PHRASE
                pcm += silence(gap)
                t += gap
            n += 1
            raw = synth_raw(text, tmp / f"p{n}.wav", a)
            dur = to_clean_wav(raw, tmp / f"c{n}.wav")
            with wave.open(str(tmp / f"c{n}.wav")) as w:
                pcm += w.readframes(w.getnframes())
            words = split_words(text)
            wts = word_weights(words)
            tot, acc, wout = sum(wts), 0.0, []
            for wi, (w, wt) in enumerate(zip(words, wts)):
                ws = t + dur * acc / tot
                acc += wt
                we = t + dur * acc / tot
                wout.append({"text": w, "startMs": round(ws * 1000), "endMs": round(we * 1000)})
                captions.append({"text": (" " if captions else "") + w,
                                 "startMs": round(ws * 1000), "endMs": round(we * 1000),
                                 "timestampMs": round((ws + we) * 500), "confidence": None,
                                 "pageBreakAfter": wi == len(words) - 1})
            phrases_out.append({"text": text, "startMs": round(t * 1000),
                                "endMs": round((t + dur) * 1000), "words": wout})
            t += dur
            print(f"  [{sc.get('id', si)}] {dur:5.2f}s  {text}")
        scenes_out.append({**{k: v for k, v in sc.items() if k != "phrases"},
                           "id": sc.get("id", f"s{si + 1}"),
                           "startMs": round(sc_start * 1000), "endMs": round(t * 1000),
                           "phrases": phrases_out})

    voice_end = t
    cta = script.get("cta", {})
    cta_sec = float(cta.get("seconds", 0)) if cta.get("silent") else 0.0
    total = voice_end + TAIL + cta_sec
    total = math.ceil(total * a.fps) / a.fps
    pcm += silence(total - voice_end)

    voice = tmp / "voice.wav"
    with wave.open(str(voice), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(bytes(pcm))

    out = public / "audio.wav"
    if a.bed > 0:
        bed = tmp / "bed.wav"
        make_bed(bed, total)
        flt = (f"[1:a]volume={a.bed / 0.09 * 0.55:.3f}[b];[0:a][b]amix=inputs=2:duration=first:normalize=0,"
               f"loudnorm=I=-15:TP=-1.5:LRA=7,atrim=0:{total}[a]")
        run(["ffmpeg", "-y", "-v", "error", "-i", str(voice), "-i", str(bed),
             "-filter_complex", flt, "-map", "[a]", "-ar", str(SR), "-ac", "2", str(out)])
    else:
        run(["ffmpeg", "-y", "-v", "error", "-i", str(voice), "-af",
             f"loudnorm=I=-15:TP=-1.5:LRA=7,atrim=0:{total}", "-ar", str(SR), "-ac", "2", str(out)])

    timeline = {
        "title": script.get("title", ""),
        "fps": a.fps,
        "engine": a.engine, "voice": a.voice, "aiVoice": True,
        "voiceEndMs": round(voice_end * 1000),
        "durationMs": round(total * 1000),
        "durationInFrames": round(total * a.fps),
        "cta": cta,
        "scenes": scenes_out,
        "captions": captions,
    }
    (public / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"Готово: голос {voice_end:.2f} с, ролик {total:.2f} с → {out}, {public / 'timeline.json'}")


if __name__ == "__main__":
    main()
