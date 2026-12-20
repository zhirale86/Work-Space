"""Сквозные сценарии: настоящий Dispatcher aiogram, Telegram подменён фальшивой сессией."""

from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest
from aiogram.client.session.base import BaseSession
from aiogram.methods import AnswerCallbackQuery, EditMessageText, GetFile, SendMessage, TelegramMethod
from aiogram.types import CallbackQuery, Chat, File, Message, PhotoSize, Update, User

from br_agent.bot.app import build_bot, build_dispatcher
from br_agent.bot.config import Config
from br_agent.bot.market import Market
from br_agent.bot.storage import Storage
from br_agent.tests.conftest import make_bars
from br_agent.tests.fakes import FakeLLM, fake_market

OWNER, STRANGER = 111, 999


class FakeSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.calls: list[TelegramMethod] = []

    async def make_request(self, bot, method, timeout=None):
        self.calls.append(method)
        if isinstance(method, (SendMessage, EditMessageText)):
            return Message(message_id=len(self.calls), date=datetime.now(), chat=Chat(id=method.chat_id or OWNER, type="private"), text=method.text)
        if isinstance(method, GetFile):
            return File(file_id=method.file_id, file_unique_id="u", file_path="photos/x.jpg")
        if isinstance(method, AnswerCallbackQuery):
            return True
        raise AssertionError(f"неожиданный метод {type(method).__name__}")

    async def stream_content(self, url, headers=None, timeout=30, chunk_size=65536, raise_for_status=True):
        yield b"\x89PNG fake"

    async def close(self):
        pass

    def texts(self) -> list[str]:
        return [c.text for c in self.calls if isinstance(c, (SendMessage, EditMessageText))]

    def last_markup(self):
        return [c for c in self.calls if isinstance(c, SendMessage)][-1].reply_markup


def fake_series(tf):
    df = make_bars([90.0 + ((i % 20) - 10) * 0.05 + i * 0.002 for i in range(300)])
    df["contract"] = "BRF7"
    return df


def fake_specs():
    return pd.DataFrame([{"SECID": "BRF7", "MINSTEP": 0.01, "STEPPRICE": 8.34458, "INITIALMARGIN": 15997.81}])


@pytest.fixture
def env(tmp_path: Path, request):
    config = Config("123:TEST", frozenset({OWNER}), tmp_path)
    db = Storage(":memory:")
    session = FakeSession()
    bot = build_bot(config)
    bot.session = session
    with_llm = getattr(request, "param", False)
    market = fake_market() if with_llm else Market(series_fn=fake_series, specs_fn=fake_specs)
    dp = build_dispatcher(config, db, market, FakeLLM() if with_llm else None)
    counter = {"n": 0}

    async def send_text(text, user=OWNER):
        counter["n"] += 1
        msg = Message(message_id=counter["n"], date=datetime.now(), chat=Chat(id=user, type="private"),
                      from_user=User(id=user, is_bot=False, first_name="Тест"), text=text)
        await dp.feed_update(bot, Update(update_id=counter["n"], message=msg))

    async def send_photo(user=OWNER):
        counter["n"] += 1
        msg = Message(message_id=counter["n"], date=datetime.now(), chat=Chat(id=user, type="private"),
                      from_user=User(id=user, is_bot=False, first_name="Тест"),
                      photo=[PhotoSize(file_id="ph", file_unique_id="u", width=800, height=600)])
        await dp.feed_update(bot, Update(update_id=counter["n"], message=msg))

    async def press(data, user=OWNER):
        counter["n"] += 1
        msg = Message(message_id=500, date=datetime.now(), chat=Chat(id=user, type="private"), text="кнопки")
        cq = CallbackQuery(id=str(counter["n"]), from_user=User(id=user, is_bot=False, first_name="Тест"),
                           chat_instance="ci", data=data, message=msg)
        await dp.feed_update(bot, Update(update_id=counter["n"], callback_query=cq))

    return {"session": session, "db": db, "text": send_text, "photo": send_photo, "press": press, "dir": tmp_path}


async def test_stranger_is_ignored(env):
    await env["text"]("/help", user=STRANGER)
    await env["photo"](user=STRANGER)
    assert env["session"].calls == []


async def test_screenshot_then_timeframe(env):
    await env["photo"]()
    kb = env["session"].last_markup().inline_keyboard[0]
    assert [b.text for b in kb] == ["M15", "H1", "H4", "D1"]
    assert list((env["dir"] / "screens" / str(OWNER)).iterdir())  # скрин сохранён

    await env["press"](kb[1].callback_data)
    final = env["session"].texts()[-1]
    assert "BR-1.27 (BRF7) · H1" in final and "Сопротивления" in final and "ГО 15 998 ₽" in final
    assert env["db"].get_request(1)["status"] == "done"


async def test_foreign_request_id_rejected(env):
    await env["photo"]()
    await env["press"]("tf:1:H1", user=STRANGER)  # чужой не проходит middleware
    await env["press"]("tf:42:H1")                # несуществующий запрос
    assert env["db"].get_request(1)["status"] == "awaiting_tf"


async def test_settings_and_size_flow(env):
    await env["text"]("/size 90,5 89,9")
    assert "Сначала задайте депозит" in env["session"].texts()[-1]

    await env["text"]("/settings")
    await env["press"]("set:deposit")
    await env["text"]("abc")
    assert "Не принято" in env["session"].texts()[-1]
    await env["text"]("300 000")
    assert "300 000" in env["session"].texts()[-1]

    await env["text"]("/size")
    await env["text"]("90,50")
    await env["text"]("89,90")
    assert "5 контр." in env["session"].texts()[-1]


async def test_command_interrupts_input_state(env):
    await env["text"]("/settings")
    await env["press"]("set:risk_pct")
    await env["text"]("/help")
    assert "Бот анализа фьючерса BR" in env["session"].texts()[-1]


@pytest.mark.parametrize("env", [True], indirect=True)
async def test_full_analysis_in_bot(env):
    await env["text"]("/settings")
    await env["press"]("set:deposit")
    await env["text"]("300000")
    await env["photo"]()
    await env["press"]("tf:1:H1")
    texts = env["session"].texts()
    assert any(t.startswith("⏳ H1:") for t in texts)  # этапы показываются
    assert "ИТОГ: ЛОНГ" in texts[-1] and "контр." in texts[-1]
    row = env["db"].get_request(1)
    assert row["status"] == "done" and '"consolidator"' in row["snapshot_json"]
