# Third-party notices

**Antigravity Fix** is a ClosedAI project. The project's own code and documentation are
released under the [MIT License](LICENSE), Copyright (c) 2026 ClosedAI (spidozov).

This file lists third-party components that are redistributed in this repository or
referenced by its tools. Nothing here changes the license of Antigravity Fix itself.

## Trademarks and affiliation

Google, Antigravity, Gemini and related marks are trademarks of Google LLC. All other
product and company names are trademarks of their respective owners. This project is
not affiliated with, sponsored, or endorsed by Google or any other vendor.

No Antigravity binaries, Google icons, or other proprietary Google files are stored
in this repository. The utility only edits a local copy of `language_server.exe` on
the user's machine.

## Runtime and tools

- Python 3 standard library only (`fix.py`, `tools/make_index.py`): no third-party
  Python packages are bundled or required.
- `tools/render_infographics.py` uses [Pillow](https://python-pillow.org/) (MIT-CMU
  license) if you choose to regenerate the infographics. Pillow is not vendored here.
- Windows Task Scheduler (`schtasks.exe`) is used as a system component when the
  optional auto-fix task is installed.

## Fonts

Font files are stored under `assets/fonts/` (and duplicated in
`design-v2/assets/fonts/`).

| Font | File | Version | License | Copyright |
|---|---|---|---|---|
| Onest | `Onest[wght].ttf` | 2.001 | SIL Open Font License 1.1 | Copyright 2021 The Onest Project Authors (https://github.com/simpals/onest) |
| ClosedAI Text | `ClosedAIText-BoldItalic.ttf` | 1.004 | Proprietary brand font, not MIT | (c) ClosedAI |

- **Onest** is redistributed unmodified under the SIL Open Font License, Version 1.1.
  The full license text is in [`assets/fonts/OFL.txt`](assets/fonts/OFL.txt).
- **ClosedAI Text** is the ClosedAI brand typeface. It is included only so that the
  project's own infographics and design assets render as intended. No license to
  reuse, extract, or redistribute it outside this repository is granted.

## design-v2 vendored JavaScript

`design-v2/` is a self-contained HTML design template. Its `vendor/` folder contains
minified copies of third-party JavaScript libraries. `design-v2/template.html`
currently references only `vendor/gsap/gsap.min.js` and `vendor/ola/ola.min.js`; the
rest are vendored for completeness.

| File in `design-v2/vendor/` | Library | Version | License | Copyright notice |
|---|---|---|---|---|
| `anime/anime.min.js` | anime.js | 3.2.2 | MIT | (c) 2023 Julian Garnier |
| `gsap/gsap.min.js` | GSAP | 3.12.7 | GSAP Standard "No Charge" License | Copyright 2025 GreenSock / Webflow |
| `gsap/ScrollTrigger.min.js` | GSAP ScrollTrigger | 3.12.7 | GSAP Standard "No Charge" License | Copyright 2025 GreenSock / Webflow |
| `gsap/TextPlugin.min.js` | GSAP TextPlugin | 3.12.7 | GSAP Standard "No Charge" License | Copyright 2025 GreenSock / Webflow |
| `konva/konva.min.js` | Konva | 9.3.18 | MIT | (c) 2011-2013 Eric Rowell; 2014-present Anton Lavrenov |
| `lottie/lottie_light.min.js` | lottie-web | 5.12.2 | MIT | (c) 2015 Hernan Torrisi / Lottie contributors |
| `motion/motion.js` | Motion | 11.15.0 | MIT | (c) 2024 Framer B.V. |
| `ola/ola.min.js` | Ola | n/a | MIT | (c) 2019 Francisco Presencia |
| `shifty/shifty.min.js` | Shifty | 3.0.1 | MIT | (c) Jeremy Kahn |
| `tweenjs/tweenjs.min.js` | TweenJS | n/a | MIT | (c) 2011-2015 gskinner.com, inc. |
| `two/two.min.js` | Two.js | n/a | MIT | (c) 2012-2021 Jono Brandel |

Notes:

- **GSAP** is used under the [GSAP Standard "No Charge" License](https://gsap.com/standard-license)
  (Webflow, effective 2025-04-30). The copyright and license headers in the vendored
  files are kept intact. The template uses GSAP only for optional visual enhancement
  and is not a visual animation builder.
- The MIT-licensed files above are distributed under the MIT text in the appendix;
  each copyright line applies to its own library.
- If you fork this repository and do not need `design-v2/`, you may remove it;
  the Python utility does not depend on it.

## Appendix: MIT License text

Applies to the MIT-licensed libraries listed above (with their respective copyright
holders shown in the table) and to Antigravity Fix itself (Copyright (c) 2026
ClosedAI (spidozov)).

```
MIT License

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
