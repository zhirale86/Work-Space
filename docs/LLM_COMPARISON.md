# GigaChat и Yandex AI Studio для агента BR: сравнение по документации

Дата: 2026-12-20. Данные взяты из открытых источников, часть из них сторонние и расходятся между собой. Перед выбором сверьте цены и модели на официальных страницах. Решающим будет тест на ваших скринах: `tools/llm_compare/`.

## Коротко

По бумагам обе подходят. У GigaChat ниже цена, у Yandex AI Studio удобнее инструменты для агента: встроенный веб-поиск и OpenAI-совместимый API. Насколько точно каждая читает график QUIK, из документации не узнать. Это покажет только тест.

## Таблица

| Что нужно агенту | GigaChat (Сбер) | Yandex AI Studio |
|---|---|---|
| Чтение скриншотов | Есть у моделей Pro/Max. По данным LiteLLM, 1 картинка на сообщение и до 10 на диалог | Есть: Alice AI VLM, по одному гайду также Qwen. Какая VLM доступна в API сейчас, нужно уточнить в каталоге |
| Вызов функций (для субагентов) | Есть. По данным LiteLLM, одна функция за запрос, параллельных вызовов нет | Есть, через OpenAI-совместимый API и Responses API |
| Веб-поиск для новостей | Встроенного для API в источниках не нашёл, нужно подключать свой поиск | Встроенный в Responses API, можно ограничить доменами. Около 0,49 ₽ за запрос (стороннее, на момент написания) |
| Цена старшей модели, синхронно, за 1000 токенов | Max 0,65 ₽, Pro 0,5 ₽ (официально для юрлиц, с 01.02.2026) | Pro 5.1 около 0,8 ₽ (стороннее). Цена VLM не найдена |
| Совместимость SDK | Свой SDK `gigachat`, есть интеграции с LangChain и LiteLLM | Совместим с OpenAI SDK, проще будет заменить провайдера |
| Подключение | Ключ авторизации на developers.sber.ru. Может понадобиться сертификат НУЦ Минцифры | Аккаунт Yandex Cloud, каталог, сервисный аккаунт, API-ключ |

## Порядок стоимости одного анализа

Один анализ — это распознавание скрина, четыре субагента и консолидатор. Получается примерно 20–40 тыс. токенов. По ценам выше это порядка 15–35 ₽ без учёта веб-поиска. Оценка грубая: зависит от длины ответов и от того, как считаются токены картинки, а этого я не знаю. При 5–10 анализах в день на двоих выходит несколько тысяч рублей в месяц.

## Слабые места обоих вариантов

- Ни у одной модели нет публичных тестов на чтение биржевых графиков. Качество неизвестно до теста.
- Ограничение GigaChat «одна функция за запрос» не мешает агенту: субагенты запускаются как отдельные запросы. Но цикл с несколькими инструментами внутри одного субагента придётся писать вручную.
- У GigaChat нет встроенного поиска, поэтому новостной субагент потребует отдельного источника. Это может быть Yandex Search API, тогда всё равно понадобится Yandex Cloud.

## Источники

- [GigaChat: Python SDK (режим Vision)](https://developers.sber.ru/docs/ru/gigachain/tools/python/gigachat)
- [GigaChat: встроенные функции](https://developers.sber.ru/docs/ru/gigachat/guides/functions/calling-builtin-functions)
- [GigaChat: тарифы для юрлиц](https://developers.sber.ru/docs/ru/gigachat/tariffs/legal-tariffs)
- [GigaChat: тарифы для физлиц](https://developers.sber.ru/docs/ru/gigachat/tariffs/individual-tariffs)
- [LiteLLM: ограничения GigaChat](https://docs.litellm.ai/docs/providers/gigachat)
- [Обзор GigaChat API 2026](https://webdev.anilau.com/en/publications/gigachat-api-review-2026-en)
- [Yandex AI Studio: function calling](https://aistudio.yandex.ru/docs/en/ai-studio/operations/generation/completions-function.html)
- [Yandex Cloud: агентские API и веб-поиск](https://yandex.cloud/ru/blog/ai-studio-llm-agentic-api-context)
- [Yandex Foundation Models: тарификация](https://yandex.cloud/ru/docs/foundation-models/pricing)
- [Alice AI (Wikipedia)](https://en.wikipedia.org/wiki/Alice_AI_(AI_model_family))
- [Подключение Yandex AI Studio (despi)](https://docs.despi.ru/despi-aiconnector/providers/yandex/)
- [Quasa: GigaChat или YandexGPT, цены](https://quasa.io/ru/media/yandexgpt-ili-gigachat-api-chto-vybrat-biznesu-dlya-tekstov-dokumentov-i-chat-bota)
