# Дизайн-шаблон: ClosedAI × MDViewer

Файл `design/template.html` это готовый слайд 1600×900 для инфографик Antigravity Fix. Открой его в браузере (Brave, Edge, Chrome) и снимай скриншот при масштабе 100%. Внутри в комментариях лежат готовые блоки для остальных слайдов: pipeline, categories, safety, CLI.

Превью текущего шаблона: `design/preview.png`.

## Что заложено

**База MDViewer (graphite glass):**

- тёмный графит без синего оттенка: `#090909`, `#10100f`, `#141413`, `#1c1c1a`, `#262624`;
- мягкое свечение и сетка 48 px на фоне;
- стеклянные карточки со скруглением 18 px и тонкой рамкой `rgba(255,255,255,.085)`;
- окно терминала в стиле блока кода MDViewer: `#0e0e0d`, три цветные точки, моноширинный шрифт;
- типографика с `tabular-nums`, `font-synthesis: none`.

**Брендинг ClosedAI:**

- акцент: янтарный `#d48f3a`, светлый `#e8b86a`, зелёный OK `#68b07b`, предупреждения `#c99e63`, опасность `#c96f63`;
- текст: `#f2f1ee`, вторичный `#c9c7c1`, приглушённый `#8f8d87`;
- шрифты: **Onest** (переменный, 400–700) для текста, **ClosedAI Text Bold Italic 1.004** для заголовков и крупных цифр, **Consolas / JetBrains Mono / Cascadia Mono** для кода;
- логотип ClosedAI в футере (`assets/closedai-mark-white.png`) и обязательная подпись: `A ClosedAI project · Telegram: @closedai_news канал · @closed_aibot бот`.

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
| `.topbar`, `.brand`, `.brand-mark`, `.pill` | шапка: знак AF, название, версия, бейджи |
| `.kicker`, `h1.title`, `.subtitle` | заголовочный блок, вторая строка выделяется `.accent` |
| `.card.stat`, `.num`, `.lbl` | плитка со статистикой, `.num.amber` и `.num.ok` для акцентов |
| `.terminal`, `.term-bar`, `.term-body` | мок окна cmd, цвета текста: `.cmd`, `.ok`, `.val`, `.dim` |
| `.features`, `.feat`, `.idx`, `.t`, `.d` | нумерованный список возможностей |
| `.grid-3`, `.grid-2`, `.info-card`, `.step`, `.h3`, `.code` | сетки карточек для pipeline и safety |
| `.bars`, `.bar-row`, `.bar-track`, `.bar-fill` | горизонтальные полосы для категорий |
| `.note-strip` | нижняя плашка-вывод |
| `.footer`, `.closedai` | подвал с GitHub-ссылкой и брендингом ClosedAI |

## Как сделать новый слайд

1. Скопируй `template.html` в новый файл.
2. Замени `kicker`, `h1.title`, `.subtitle`, тексты карточек и цифры.
3. Для других раскладок скопируй закомментированные блоки из конца файла:
   - `PIPELINE SLIDE`: `.grid-3` с шестью `.info-card` и плашка `.note-strip`;
   - `CATEGORIES SLIDE`: `.bars` с шестью `.bar-row`, ширины 49.1, 31.9, 8.9, 6.0, 2.4, 1.7 процента;
   - `SAFETY / ROLLBACK SLIDE`: `.grid-2` с четырьмя `.info-card` и нижняя плашка;
   - `CLI / MENU SLIDE`: `.terminal` с пунктами меню и `.info-card` со списком команд.
4. Русские тексты для всех слайдов уже есть в `tools/render_infographics.py` в словарях `COVER_TEXT`, `PIPE_TEXT`, `CAT_TEXT`, `CLI_TEXT`, `SAFE_TEXT` (ветка `lang="ru"`).
5. Снимай PNG 1600×900. Для публикации на Reddit готовые PNG лежат в `assets/*_en.png` и `assets/*.png`.

## Правила, чтобы не ломать стиль

- Не использовать синие оттенки на нейтральных поверхностях и фоне (R >= G >= B).
- Не подключать Segoe UI, Arial и синтетическую жирность для заголовков.
- Длинные тире не использовать, писать через двоеточия, запятые и скобки.
- Подпись ClosedAI в футере не убирать и не заменять.
- Заголовки и крупные цифры: только ClosedAI Text Bold Italic, основной текст: Onest.
