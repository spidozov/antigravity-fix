# ClosedAI × MDViewer — Design Template v2 (`design-v2/`)

Дубликат оригинального `D:\Projects\antigravity-fix\design\` (оригинал **не изменён**), обновлённый по глобальному скиллу **`liquid-glass-motion-design` v2.0** и 8 скачанным репозиториям в `D:\Projects\design-repos\`.

## Что улучшено (Before → After → Why)
| Before (`design/template.html`) | After (`design-v2/template.html`) | Why |
|---|---|---|
| В `--font-text` / `--font-display` остался fallback на `Segoe UI` | `'Onest', -apple-system, BlinkMacSystemFont, sans-serif` + `'ClosedAI Text', 'Onest', sans-serif` + локальные `fonts-inline.css` / `closedai-inline.css` | Работает офлайн и на `file://`, ноль отката в `Segoe UI` |
| Относительные пути `../assets/...` (ломается при копировании папки) | Полностью автономная папка (`./assets/fonts/*`, `./assets/closedai-mark-white.png`, `./vendor/*`) | Можно копировать целиком в любой проект |
| Плоский `blur(14px)` на `.card.glass` и рамка `rgba(255,255,255,.085)` | Двойной specular rim + hairline-фаска на `::after` + низкий frost `8px` (`jcm-developer/liquid-glass-components` v4) | Настоящий материал стекла без мыльного блюра |
| Ноль интерактивности и анимаций | CSS-first вход (`riseIn`) + нативная CSS-пружина `linear()` + pointer sheen + локальные `GSAP` и `Ola` | Живой тактильный отклик, работает даже без JS |
| Секция справа с отдельным заголовком и отступами | Тонкие hairline-разделители `border-bottom: 1px solid var(--border)` | Чище ритм, ноль «карточек-матрёшек» |

## Локальные зависимости
- `./assets/fonts/fonts-inline.css` (`Onest` + `Bebas Neue Cyrillic`)
- `./assets/fonts/closedai-inline.css` (`ClosedAI Text Bold Italic 1.004`)
- `./vendor/` (`gsap`, `ola`, и полный пакет из `D:\Projects\design-base\vendor\`)
- Полный каталог **38 репозиториев 2026 года**: `C:\Users\DomPC\.gemini\config\skills\liquid-glass-motion-design\SKILL.md`
- 8 скачанных исходников: `D:\Projects\design-repos\` (`emilkowalski-skills`, `gsap-skills`, `liquid-glass-components`, `simple-liquid-glass`, `tempus`, `tono`, `kinesis`, `number-flow`).
