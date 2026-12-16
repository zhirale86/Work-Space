# Видео сервисного направления — графика UTECH

Оформление по фирменному стилю UTECH (скилл `u-tech`): палитра #A51F2D / #1D1D1F / #6E7681 / #EEF0F2, шрифт Inter, оригинальный логотип в правом нижнем углу.

## Готовые файлы (`overlays/`)

| Файл | Сцена | Длительность | Формат |
|---|---|---|---|
| `LowerThird.mov` | 1 — плашка с именем | 5 с | ProRes 4444, прозрачный фон |
| `KpiRepairs.mov` | 2 — «×5», рост ремонтов | 4 с | ProRes 4444, прозрачный фон |
| `KpiPrefab.mov` | 6 — «≈1 млрд ₽», Prefab | 4 с | ProRes 4444, прозрачный фон |
| `LogoBug.png` | логотип на весь ролик | — | PNG 1920×1080, прозрачный фон |
| `EndCard.mp4` | 7 — финальная карточка | 5 с | H.264, 1920×1080 |

Все файлы 1920×1080, 30 к/с. Кладутся дорожкой поверх видео в DaVinci Resolve / Premiere / CapCut. Превью — в `previews/` (тестовый серый фон вместо съёмки).

## Как поменять текст и перерендерить

Тексты — в `utech-graphics/src/Root.tsx` (`defaultProps`).

```bash
cd video/utech-graphics && npm i
npx remotion render KpiRepairs ../overlays/KpiRepairs.mov --codec=prores --prores-profile=4444 --pixel-format=yuva444p10le --image-format=png
```
