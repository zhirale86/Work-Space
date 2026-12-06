#!/usr/bin/env python3
"""Разметка присланной озвучки под шаблон Remotion.

Пользователь делает голос в сторонней нейросети (или записывает сам) и присылает
1–3 аудиофайла. Скрипт:
  1. перебирает все порядки файлов и выбирает тот, где фразы сценария ложатся на
     речь равномернее всего (порядок по имени файла НЕ угадывается);
  2. склеивает файлы (паузы 0,4 с), находит паузы в речи, раскладывает фразы
     сценария по речевым отрезкам (динамическое программирование по скорости речи);
  3. пишет <project>/public/audio.wav (0,3 с тишины + голос + тихий пэд, −15 LUFS)
     и <project>/public/timeline.json (сцены, фразы, слова, captions).

Время фраз — по паузам в записи, время слов внутри фразы — оценка по длине слов.
Отчёт показывает скорость каждой фразы: выбросы = возможно, фраза пропущена,
переставлена или в записи есть лишний текст. Их проверять на слух.

Пример:
  python3 voice.py script.json ./video part1.mp3 part2.mp3
  python3 voice.py script.json ./video voice.wav --order 1     # порядок подтверждён
  python3 voice.py script.json ./video voice.wav --human       # голос живой, не ИИ
"""
import argparse
import itertools
import json
import math
import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

SR = 44100
OFFSET = 0.30     # тишина перед голосом, с
JOIN_GAP = 0.40   # пауза между файлами
TAIL = 1.4        # хвост после голоса
VOWELS = re.compile(r"[аеёиоуыэюяaeiouy]", re.I)


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        sys.exit(f"Команда упала: {' '.join(map(str, cmd))}\n{r.stderr[-2000:]}")
    return r


def load_clean(src, dst):
    """Моно 44,1 кГц, обрезка тишины по краям; возвращает длительность и признак обрыва."""
    flt = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.02,"
           "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,"
           "areverse,afade=t=in:d=0.01")
    run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", flt,
         "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(dst)])
    # обрыв: речь до самого конца исходного файла (громкий последний фрагмент)
    r = run(["ffmpeg", "-v", "info", "-sseof", "-0.25", "-i", str(src), "-af", "volumedetect",
             "-f", "null", "-"])
    m = re.search(r"mean_volume: (-?[\d.]+) dB", r.stderr)
    cut = bool(m and float(m.group(1)) > -30)
    with wave.open(str(dst)) as w:
        return w.getnframes() / w.getframerate(), cut


def speech_segments(path, noise_db, min_sil):
    r = run(["ffmpeg", "-v", "info", "-i", str(path), "-af",
             f"silencedetect=noise={noise_db}dB:d={min_sil}", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    with wave.open(str(path)) as w:
        total = w.getnframes() / w.getframerate()
    sil = list(zip(starts, ends + [total] * (len(starts) - len(ends))))
    segs, t = [], 0.0
    for s, e in sil:
        if s - t > 0.04:
            segs.append((t, s))
        t = e
    if total - t > 0.04:
        segs.append((t, total))
    return segs


def vowels(text):
    return max(1, len(VOWELS.findall(text)))


def align(phrases, segs):
    """Разбить речевые отрезки на len(phrases) подряд идущих групп.
    Цена = разброс скорости (гласные/с) + штраф за деление отрезка внутри."""
    n, m = len(phrases), len(segs)
    v = [vowels(p) for p in phrases]
    speech = sum(e - s for s, e in segs)
    rate0 = sum(v) / max(speech, 1e-6)

    if m < n:  # пауз меньше, чем фраз: делим речь пропорционально гласным
        return None, float("inf")

    def cost(i, a, b):  # фраза i на отрезках a..b-1
        dur = sum(segs[k][1] - segs[k][0] for k in range(a, b))
        r = v[i] / max(dur, 1e-3)
        return math.log(r / rate0) ** 2

    INF = float("inf")
    dp = [[INF] * (m + 1) for _ in range(n + 1)]
    back = [[0] * (m + 1) for _ in range(n + 1)]
    dp[0][0] = 0.0
    for i in range(1, n + 1):
        for b in range(i, m - (n - i) + 1):
            for a in range(i - 1, b):
                if dp[i - 1][a] == INF:
                    continue
                c = dp[i - 1][a] + cost(i - 1, a, b)
                if c < dp[i][b]:
                    dp[i][b], back[i][b] = c, a
    groups, b = [], m
    for i in range(n, 0, -1):
        a = back[i][b]
        groups.append((a, b))
        b = a
    groups.reverse()
    return groups, dp[n][m] / n


def proportional(phrases, segs):
    """Запасной путь: делим всю речь пропорционально гласным."""
    start, end = segs[0][0], segs[-1][1]
    v = [vowels(p) for p in phrases]
    tot, acc, out = sum(v), 0, []
    for x in v:
        a = start + (end - start) * acc / tot
        acc += x
        out.append((a, start + (end - start) * acc / tot))
    return out


def word_weights(words):
    return [max(len(re.sub(r"[^\wёЁ]", "", w)), 1) + 1.5 + (3 if re.search(r"[,.;:!?…—]$", w) else 0)
            for w in words]


def split_words(text):
    """Тире и слова из 1–2 букв не отрываются от соседа (для субтитров)."""
    out = []
    for w in text.split():
        if out and w in ("—", "–", "-"):
            out[-1] += " " + w
        else:
            out.append(w)
    merged, carry = [], ""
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


def make_bed(path, total):
    """Тихий синтезированный пэд: синусы 55–140 Гц с расстройкой."""
    freqs = [55, 55.4, 82.4, 82.9, 110, 110.6, 138.6]
    expr = "+".join(f"0.12*sin(2*PI*{f}*t)" for f in freqs)
    env = f"min(t/1\\,1)*min(({total}-t)/2\\,1)"
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
         f"aevalsrc=({expr})*{env}*0.5:s={SR}:d={total}", "-ac", "1", str(path)])


def join(files, tmp, order):
    pcm = bytearray()
    for k, idx in enumerate(order):
        if k:
            pcm += b"\x00\x00" * int(JOIN_GAP * SR)
        with wave.open(str(files[idx])) as w:
            pcm += w.readframes(w.getnframes())
    out = tmp / ("join_" + "".join(map(str, order)) + ".wav")
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(bytes(pcm))
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("script")
    p.add_argument("project", help="папка проекта Remotion (в ней public/)")
    p.add_argument("audio", nargs="+", help="1–3 аудиофайла (wav/mp3/m4a/ogg)")
    p.add_argument("--order", help="подтверждённый порядок файлов, напр. 2,1 (номера как в командной строке)")
    p.add_argument("--human", action="store_true", help="голос живой (не ИИ): без плашки «Озвучено ИИ»")
    p.add_argument("--noise", type=float, default=-38, help="порог тишины, дБ")
    p.add_argument("--min-pause", type=float, default=0.12, help="минимальная пауза, с")
    p.add_argument("--bed", type=float, default=0.09, help="громкость пэда, 0 = без музыки")
    p.add_argument("--fps", type=int, default=30)
    a = p.parse_args()

    script = json.loads(Path(a.script).read_text(encoding="utf-8"))
    phrases = [ph for sc in script["scenes"] for ph in sc["phrases"]]
    public = Path(a.project) / "public"
    public.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="voice_"))

    files, info = [], []
    for i, f in enumerate(a.audio):
        dst = tmp / f"in{i}.wav"
        dur, cut = load_clean(f, dst)
        files.append(dst)
        info.append((f, dur, cut))
        print(f"Файл {i + 1}: {f} — {dur:.2f} с" + ("  ⚠ речь до самого конца — возможен обрыв" if cut else ""))

    if a.order:
        orders = [tuple(int(x) - 1 for x in a.order.split(","))]
    else:
        orders = list(itertools.permutations(range(len(files))))

    results = []
    for order in orders:
        joined = join(files, tmp, order)
        segs = speech_segments(joined, a.noise, a.min_pause)
        groups, c = align(phrases, segs)
        results.append((c, order, joined, segs, groups))
    results.sort(key=lambda r: r[0])
    if len(results) > 1:
        print("Порядок файлов (меньше = лучше):")
        for c, order, *_ in results:
            print(f"  {','.join(str(o + 1) for o in order)}: {c:.3f}")
        if results[1][0] < results[0][0] * 1.5:
            print("⚠ Порядок неоднозначен — спроси пользователя и перезапусти с --order.")
    cost, order, joined, segs, groups = results[0]

    if groups is None:
        print(f"⚠ Пауз ({len(segs)} отрезков) меньше, чем фраз ({len(phrases)}): "
              "делю речь пропорционально — проверь синхронизацию на превью.")
        spans = proportional(phrases, segs)
    else:
        spans = [(segs[g0][0], segs[g1 - 1][1]) for g0, g1 in groups]

    # отчёт по скорости
    rates = [vowels(ph) / max(e - s, 1e-3) for ph, (s, e) in zip(phrases, spans)]
    med = sorted(rates)[len(rates) // 2]
    print(f"Порядок: {','.join(str(o + 1) for o in order)}; отрезков речи {len(segs)}, фраз {len(phrases)}; "
          f"медиана {med:.1f} гласных/с")
    for ph, (s, e), r in zip(phrases, spans, rates):
        flag = "  ⚠ проверить" if vowels(ph) >= 4 and (r > med * 1.6 or r < med / 1.6) else ""
        print(f"  {s:6.2f}–{e:6.2f}  {r:4.1f}/с  {ph}{flag}")

    # сцены и слова (время итоговой дорожки = OFFSET + время склейки)
    scenes_out, captions, k = [], [], 0
    for si, sc in enumerate(script["scenes"]):
        ph_out = []
        for text in sc["phrases"]:
            s, e = spans[k]
            k += 1
            s, e = s + OFFSET, e + OFFSET
            words = split_words(text)
            wts = word_weights(words)
            tot, acc, wout = sum(wts), 0.0, []
            for wi, (w, wt) in enumerate(zip(words, wts)):
                ws = s + (e - s) * acc / tot
                acc += wt
                we = s + (e - s) * acc / tot
                wout.append({"text": w, "startMs": round(ws * 1000), "endMs": round(we * 1000)})
                captions.append({"text": (" " if captions else "") + w,
                                 "startMs": round(ws * 1000), "endMs": round(we * 1000),
                                 "timestampMs": round((ws + we) * 500), "confidence": None,
                                 "pageBreakAfter": wi == len(words) - 1})
            ph_out.append({"text": text, "startMs": round(s * 1000), "endMs": round(e * 1000), "words": wout})
        scenes_out.append({**{x: y for x, y in sc.items() if x != "phrases"},
                           "id": sc.get("id", f"s{si + 1}"),
                           "startMs": ph_out[0]["startMs"], "endMs": ph_out[-1]["endMs"],
                           "phrases": ph_out})

    with wave.open(str(joined)) as w:
        voice_len = w.getnframes() / w.getframerate()
    voice_end = OFFSET + voice_len
    cta = script.get("cta", {})
    total = voice_end + TAIL + (float(cta.get("seconds", 0)) if cta.get("silent") else 0.0)
    total = math.ceil(total * a.fps) / a.fps

    out = public / "audio.wav"
    delay = int(OFFSET * 1000)
    if a.bed > 0:
        bed = tmp / "bed.wav"
        make_bed(bed, total)
        flt = (f"[0:a]adelay={delay}|{delay},apad[v];[1:a]volume={a.bed / 0.09 * 0.55:.3f}[b];"
               f"[v][b]amix=inputs=2:duration=shortest:normalize=0,"
               f"loudnorm=I=-15:TP=-1.5:LRA=7,atrim=0:{total}[a]")
        run(["ffmpeg", "-y", "-v", "error", "-i", str(joined), "-i", str(bed),
             "-filter_complex", flt, "-map", "[a]", "-ar", str(SR), "-ac", "2", str(out)])
    else:
        run(["ffmpeg", "-y", "-v", "error", "-i", str(joined), "-af",
             f"adelay={delay}|{delay},apad,loudnorm=I=-15:TP=-1.5:LRA=7,atrim=0:{total}",
             "-ar", str(SR), "-ac", "2", str(out)])

    timeline = {
        "title": script.get("title", ""),
        "fps": a.fps,
        "aiVoice": not a.human,
        "sources": [str(info[o][0]) for o in order],
        "voiceEndMs": round(voice_end * 1000),
        "durationMs": round(total * 1000),
        "durationInFrames": round(total * a.fps),
        "cta": cta,
        "scenes": scenes_out,
        "captions": captions,
    }
    (public / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Готово: голос {voice_len:.2f} с, ролик {total:.2f} с → {out}, {public / 'timeline.json'}")


if __name__ == "__main__":
    main()
