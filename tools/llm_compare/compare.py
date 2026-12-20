"""Сравнение GigaChat и Yandex AI Studio на скриншотах графика BR из QUIK.

Для каждого скрина из truth.yaml обе модели получают две задачи:
1. extract — вернуть JSON с инструментом, таймфреймом, последней ценой и уровнями.
   Ответ сверяется с эталоном автоматически.
2. analyze — дать короткий технический разбор. Его вы оцениваете вручную.

Запуск: python compare.py  (ключи берутся из .env, см. README.md)
"""

from __future__ import annotations

import base64
import json
import os
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import yaml

HERE = Path(__file__).parent
RESULTS_DIR = HERE / "results"

EXTRACT_PROMPT = """На скриншоте график фьючерса из терминала QUIK.
Верни ТОЛЬКО JSON без пояснений, строго такого вида:
{"instrument": "код контракта, например BRH7", "timeframe": "M1|M5|M15|H1|H4|D1|W1",
 "last_price": число, "levels": [числа горизонтальных уровней, нарисованных на графике],
 "indicators": ["названия индикаторов на графике"]}
Если значение не видно, ставь null. Не придумывай числа."""

ANALYZE_PROMPT = """Ты технический аналитик фьючерса Brent (BR, Мосбиржа).
По скриншоту дай разбор не длиннее 12 строк: тренд, ключевые уровни поддержки и сопротивления
(с числами), 2 сценария с условиями отмены. Если чего-то не видно на графике, так и напиши."""


# --- оценка ответа на задачу extract -------------------------------------------------

@dataclass
class Score:
    parsed: bool = False
    instrument_ok: bool = False
    timeframe_ok: bool = False
    price_error_pct: float | None = None
    levels_found: int = 0
    levels_total: int = 0
    invented_levels: int = 0
    notes: list[str] = field(default_factory=list)

    @property
    def points(self) -> float:
        """0–100: JSON 10, инструмент 15, ТФ 15, цена 30, уровни 30, минус за выдуманные уровни."""
        if not self.parsed:
            return 0.0
        pts = 10.0 + 15 * self.instrument_ok + 15 * self.timeframe_ok
        if self.price_error_pct is not None:
            pts += 30 * max(0.0, 1 - self.price_error_pct / 0.5)  # 0% → 30, ≥0,5% → 0
        if self.levels_total:
            pts += 30 * self.levels_found / self.levels_total
        else:
            pts += 30
        pts -= 5 * self.invented_levels
        return round(max(0.0, pts), 1)


def parse_json(text: str) -> dict | None:
    """Достаёт первый JSON-объект из ответа модели (модели любят оборачивать его в ```)."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def _num(value) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.replace(" ", "").replace(",", "."))
        except ValueError:
            return None
    return None


def score_extract(answer: str, truth: dict, level_tolerance_pct: float = 0.15) -> Score:
    s = Score()
    data = parse_json(answer)
    if data is None:
        s.notes.append("ответ не JSON")
        return s
    s.parsed = True

    s.instrument_ok = str(data.get("instrument") or "").upper().strip() == str(truth["instrument"]).upper()
    s.timeframe_ok = str(data.get("timeframe") or "").upper().strip() == str(truth["timeframe"]).upper()

    price = _num(data.get("last_price"))
    if price is not None:
        s.price_error_pct = abs(price - truth["last_price"]) / truth["last_price"] * 100
    else:
        s.notes.append("нет цены")

    true_levels = [float(x) for x in truth.get("levels", [])]
    got_levels = [v for v in (_num(x) for x in data.get("levels") or []) if v is not None]
    s.levels_total = len(true_levels)

    def close(a: float, b: float) -> bool:
        return abs(a - b) / b * 100 <= level_tolerance_pct

    s.levels_found = sum(any(close(g, t) for g in got_levels) for t in true_levels)
    s.invented_levels = sum(not any(close(g, t) for t in true_levels) for g in got_levels)
    return s


# --- клиенты моделей -----------------------------------------------------------------

def ask_gigachat(image: Path, prompt: str) -> str:
    from gigachat import GigaChat
    from gigachat.models import Chat, Messages, MessagesRole

    with GigaChat(
        credentials=os.environ["GIGACHAT_CREDENTIALS"],
        scope=os.environ.get("GIGACHAT_SCOPE", "GIGACHAT_API_PERS"),
        model=os.environ.get("GIGACHAT_MODEL", "GigaChat-2-Max"),
        ca_bundle_file=os.environ.get("GIGACHAT_CA_BUNDLE") or None,
        timeout=120,
    ) as giga:
        with image.open("rb") as f:
            uploaded = giga.upload_file(f)
        try:
            resp = giga.chat(Chat(
                messages=[Messages(role=MessagesRole.USER, content=prompt, attachments=[uploaded.id_])],
                temperature=0.1,
            ))
        finally:
            giga.delete_file(uploaded.id_)
    return resp.choices[0].message.content


def ask_yandex(image: Path, prompt: str) -> str:
    from openai import OpenAI

    folder = os.environ["YANDEX_FOLDER_ID"]
    client = OpenAI(
        api_key=os.environ["YANDEX_API_KEY"],
        base_url=os.environ.get("YANDEX_BASE_URL", "https://llm.api.cloud.yandex.net/v1"),
        project=folder,
        timeout=120,
    )
    mime = "image/png" if image.suffix.lower() == ".png" else "image/jpeg"
    b64 = base64.b64encode(image.read_bytes()).decode()
    resp = client.chat.completions.create(
        model=f"gpt://{folder}/{os.environ['YANDEX_VLM_MODEL']}",
        temperature=0.1,
        messages=[{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
        ]}],
    )
    return resp.choices[0].message.content or ""


PROVIDERS = {"gigachat": ask_gigachat, "yandex": ask_yandex}


def configured_providers() -> list[str]:
    need = {"gigachat": ["GIGACHAT_CREDENTIALS"], "yandex": ["YANDEX_API_KEY", "YANDEX_FOLDER_ID", "YANDEX_VLM_MODEL"]}
    return [p for p, keys in need.items() if all(os.environ.get(k) for k in keys)]


# --- прогон --------------------------------------------------------------------------

def load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip('"'))


def main() -> int:
    load_env(HERE / ".env")
    providers = configured_providers()
    if not providers:
        print("Не заданы ключи ни для одной модели. Заполните .env по образцу .env.example.")
        return 1

    cases = yaml.safe_load((HERE / "truth.yaml").read_text(encoding="utf-8"))["screens"]
    RESULTS_DIR.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    raw: list[dict] = []
    rows: list[str] = []
    analyses: list[str] = []
    totals: dict[str, list[float]] = {p: [] for p in providers}

    for case in cases:
        image = HERE / "screens" / case["file"]
        if not image.exists():
            print(f"Пропуск: нет файла {image}")
            continue
        for provider in providers:
            ask = PROVIDERS[provider]
            print(f"{case['file']} → {provider} …", flush=True)
            t0 = time.monotonic()
            try:
                extract = ask(image, EXTRACT_PROMPT)
                extract_sec = time.monotonic() - t0
                analysis = ask(image, ANALYZE_PROMPT)
            except Exception as exc:  # сеть, ключи, лимиты — фиксируем и идём дальше
                print(f"  ошибка: {exc}")
                rows.append(f"| {case['file']} | {provider} | ошибка: {str(exc)[:80]} | | | | | |")
                raw.append({"file": case["file"], "provider": provider, "error": str(exc)})
                continue
            s = score_extract(extract, case)
            totals[provider].append(s.points)
            price = "—" if s.price_error_pct is None else f"{s.price_error_pct:.2f}%"
            rows.append(
                f"| {case['file']} | {provider} | {s.points} | {'✅' if s.instrument_ok else '❌'} | "
                f"{'✅' if s.timeframe_ok else '❌'} | {price} | {s.levels_found}/{s.levels_total} | "
                f"{s.invented_levels} | {extract_sec:.0f} с |"
            )
            analyses.append(f"### {case['file']} — {provider}\n\n{analysis}\n\nОценка (1–5): ___\n")
            raw.append({"file": case["file"], "provider": provider, "extract": extract,
                        "analysis": analysis, "score": s.__dict__ | {"points": s.points}})

    summary = "\n".join(
        f"- **{p}**: средний балл {sum(v) / len(v):.1f} из 100 по {len(v)} скринам" if v else f"- **{p}**: нет результатов"
        for p, v in totals.items()
    )
    report = (
        f"# Сравнение моделей на скринах QUIK — {stamp}\n\n## Итог\n\n{summary}\n\n"
        "## Распознавание (автоматическая оценка)\n\n"
        "| Скрин | Модель | Балл | Инструмент | ТФ | Ошибка цены | Уровни | Выдуманные уровни | Время |\n"
        "|---|---|---|---|---|---|---|---|---|\n" + "\n".join(rows) +
        "\n\n## Разборы (оцените вручную)\n\n" + "\n".join(analyses)
    )
    (RESULTS_DIR / f"{stamp}.md").write_text(report, encoding="utf-8")
    (RESULTS_DIR / f"{stamp}.json").write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nГотово: {RESULTS_DIR / (stamp + '.md')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
