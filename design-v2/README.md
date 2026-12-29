# Дизайн-шаблон ClosedAI × MDViewer

Файл `design/template.html` это готовый слайд 1600×900 в стиле ClosedAI на базе MDViewer (Liquid Graphite Glass). Открой его в браузере (Brave, Edge, Chrome) и снимай скриншот при масштабе 100%. В конце файла в комментариях лежат готовые секции: три колонки карточек, график, две колонки карточек и плашка-вывод.

Превью шаблона: `design/preview.png`.

## Что заложено

**База MDViewer (graphite glass):**

- графит без синего оттенка: `#090909`, `#10100f`, `#141413`, `#1c1c1a`, `#262624`;
- мягкое свечение и сетка 48 px на фоне;
- стеклянные карточки со скруглением 18 px и рамкой `rgba(255,255,255,.085)`;
- окно терминала как блок кода MDViewer: `#0e0e0d`, три цветные точки, моноширинный шрифт;
- `tabular-nums`, `font-synthesis: none`, `mask-image` для затухания сетки.

**Брендинг ClosedAI:**

- акценты: янтарный `#d48f3a`, светлый `#e8b86a`, зелёный OK `#68b07b`, предупреждение `#c99e63`, опасность `#c96f63`;
- текст: `#f2f1ee`, вторичный `#c9c7c1`, приглушённый `#8f8d87`;
- шрифты: **Onest** (переменный, 400-700) для текста, **ClosedAI Text Bold Italic 1.004** для заголовков и крупных цифр, **Consolas / JetBrains Mono / Cascadia Mono** для кода;
- знак ClosedAI в шапке и футере (`assets/closedai-mark-white.png`) и обязательная подпись в футере: «Проект ClosedAI · Telegram: @closedai_news канал · @closed_aibot бот».

## Переменные

Все токены лежат в `:root`:

```css
--bg: #090909;  --surface-1: #141413;  --surface-2: #1c1c1a;  --surface-3: #262624;
--tx: #f2f1ee;  --tx-2: #c9c7c1;  --muted: #8f8d87;  --dim: #6d6b66;
--amber: #d48f3a;  --amber-hi: #e8b86a;  --ok: #68b07b;  --warn: #c99e63;  --danger: #c96f63;
--font-text: "Onest", ...;  --font-display: "ClosedAI Text", ...;  --font-mono: "JetBrains Mono", ...;
```

## Классы

| Класс | Назначение |
|---|---|
| `.slide` | холст 1600×900 с фоном, свечением и сеткой |
| `.topbar`, `.brand`, `.brand-mark`, `.brand-name`, `.brand-ver`, `.pill` | шапка: знак ClosedAI, название, подпись, бейджи |
| `.kicker`, `h1.title`, `.subtitle` | заголовочный блок, вторая строка выделяется `.accent` |
| `.card.stat`, `.num`, `.lbl` | плитка со значением, `.num.amber` и `.num.ok` для акцентов |
| `.terminal`, `.term-bar`, `.term-body` | мок окна терминала, цвета текста: `.cmd`, `.ok`, `.val`, `.dim` |
| `.features`, `.feat`, `.idx`, `.t`, `.d` | нумерованный список возможностей |
| `.grid-3`, `.grid-2`, `.info-card`, `.step`, `.code` | сетки карточек для шагов и описаний |
| `.bars`, `.bar-row`, `.bar-track`, `.bar-fill` | горизонтальные полосы для графика |
| `.note-strip` | плашка-вывод, `.card.amber` для янтарного варианта |
| `.footer`, `.closedai` | подвал с подписью ClosedAI и ссылками на канал и бота |

## Как сделать новый слайд

1. Скопируй `template.html` в новый файл.
2. Замени `kicker`, `h1.title`, `.subtitle`, тексты карточек, цифры и подписи в футере.
3. Для других раскладок скопируй закомментированные секции из конца файла:
   - `THREE-COLUMN CARDS`: `.grid-3` с шестью `.info-card` и плашка `.note-strip`;
   - `BAR CHART`: `.bars` с `.bar-row` и шириной `.bar-fill` в процентах;
   - `TWO-COLUMN CARDS`: `.grid-2` с четырьмя `.info-card` и нижняя плашка;
   - `COMPACT SUMMARY STRIP`: одна строка-вывод в `.note-strip`.
4. Снимай PNG 1600×900 при 100% масштабе. Для превью можно взять `design/preview.png`.

## Правила стиля

- Нейтральные поверхности и фон только с R >= G >= B, без синих оттенков.
- Заголовки и крупные цифры: только ClosedAI Text Bold Italic. Основной текст: Onest.
- Не подключать Segoe UI, Arial и синтетическую жирность для заголовков.
- Длинные тире не использовать, писать через двоеточия, запятые и скобки.
- Знак ClosedAI и подпись с `@closedai_news` и `@closed_aibot` в футере не убирать.
