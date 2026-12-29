# ClosedAI × MDViewer — Design Template v2 (`design-v2/`)

Дубликат оригинального `D:\Projects\antigravity-fix\design\` (оригинал **не изменён**), обновлённый по глобальному скиллу **`liquid-glass-motion-design` v3.0** (`SKILL.md` + `REFERENCES.md`) и **43 / 43** скачанным репозиториям с `.git` в `D:\Projects\design-repos\`.

## Что улучшено (Before → After → Why)
| Before (`design/template.html` / early `v2`) | After (`design-v2/template.html` v3.0) | Why |
|---|---|---|
| В `--font-text` / `--font-display` остался fallback на `Segoe UI` | `'Onest', -apple-system, BlinkMacSystemFont, sans-serif` + `'ClosedAI Text', 'Onest', sans-serif` + локальные `fonts-inline.css` / `closedai-inline.css` | Работает офлайн и на `file://`, ноль отката в `Segoe UI` |
| Относительные пути `../assets/...` (ломается при копировании папки) | Полностью автономная папка (`./assets/fonts/*`, `./assets/closedai-mark-white.png`, `./vendor/*`) | Можно копировать целиком в любой проект |
| Плоский `blur(14px)` на `.card.glass` и рамка `rgba(255,255,255,.085)` | Двойной specular rim + hairline-фаска на `::after` + низкий frost `8px` (`jcm-developer/liquid-glass-components` v4) | Настоящий материал стекла без мыльного блюра |
| Ноль интерактивности и анимаций | CSS-first вход (`riseIn`) + нативная CSS-пружина `linear()` + pointer sheen + локальные `GSAP` и `Ola` | Живой тактильный отклик, работает даже без JS |
| Секция справа с отдельным заголовком и отступами | Тонкие hairline-разделители `border-bottom: 1px solid var(--border)` | Чище ритм, ноль «карточек-матрёшек» |
| Негейтированный `:hover` и `.lg-card:active { scale(0.99) }` | `:hover` внутри `@media (hover: hover) and (pointer: fine)`; `.lg-card:active { transform: scale(1.015) }` | Нет залипающего hover на тач-экранах; жидкое стекло раздувается при нажатии |
| Не хватало 2 из 4 a11y-фолбэков | Добавлены `prefers-contrast: more`, `prefers-reduced-motion: reduce`, и `backdrop-filter: none !important` в `forced-colors: active` | Полное соответствие 4 обязательным a11y-гейтам `liquid-glass-components` v4 |
| `getBoundingClientRect()` внутри `pointermove` | `WeakMap`-кэш координат, обновляемый через `ResizeObserver` и passive `resize` | Ноль forced reflow на каждый кадр (`tempus` / `satus` / `Analog-UI`) |
| `<img>` без `width`/`height` и `404` на `/favicon.ico` | Явные `width="29" height="29"` / `21×21` и `<link rel="icon" href="./assets/closedai-mark-white.png">` | Ноль CLS и ноль ошибок сети в консоли |
| Устаревшая подпись `38 репозиториев` / `8 cloned locally` | Актуально `43 / 43 cloned with .git & read from source`, `ζ=0.91–0.999`, `4 a11y`, пилюля `SKILL V3.0 · 2026` | Полная синхронизация со скиллом `v3.0` |

## Локальные зависимости
- `./assets/fonts/fonts-inline.css` (`Onest` 400–700; `Bebas Neue Cyrillic` в этой системе **не используется**)
- `./assets/fonts/closedai-inline.css` (`ClosedAI Text Bold Italic 1.004`, регистрирует семейство `'ClosedAI'`; используется для заголовков и подписи **`ClosedAI News`** в футере)
- `./vendor/` (`gsap`, `ola`, и полный пакет из `D:\Projects\design-base\vendor\`)
- Скилл v3.0: `C:\Users\DomPC\.gemini\config\skills\liquid-glass-motion-design\SKILL.md`
- Полный справочник по всем 43 репозиториям: `C:\Users\DomPC\.gemini\config\skills\liquid-glass-motion-design\REFERENCES.md`
- **43 / 43 исходников с `.git`**: `D:\Projects\design-repos\`
