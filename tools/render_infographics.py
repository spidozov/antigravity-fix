# -*- coding: utf-8 -*-
"""ClosedAI-styled infographics rendered with Pillow.

Fonts: Onest (variable, 400-700) for text, ClosedAI Text Bold Italic v1.004 for
display headings, Consolas for terminal/code snippets.
Palette: ClosedAI Liquid Graphite Glass (R >= G >= B): #090909 / #141413 /
#f2f1ee with amber #d48f3a. Footer credits the ClosedAI project and Telegram
channel @closedai_news, bot @closed_aibot.
"""
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = Path(__file__).resolve().parent.parent
OUT = HERE / "assets"
FONT_DIR = OUT / "fonts"
LOGO_PATH = OUT / "closedai-mark-white.png"

_USER_FONTS = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts"
F_ONEST = FONT_DIR / "Onest[wght].ttf"
if not F_ONEST.exists():
    F_ONEST = _USER_FONTS / "Onest[wght].ttf"
F_DISPLAY = FONT_DIR / "ClosedAIText-BoldItalic.ttf"
if not F_DISPLAY.exists():
    _alt = _USER_FONTS / "ClosedAIText-BoldItalic.ttf"
    F_DISPLAY = _alt if _alt.exists() else F_ONEST
F_MONO = Path(r"C:\Windows\Fonts\consola.ttf")
F_MONOB = Path(r"C:\Windows\Fonts\consolab.ttf")

W, H = 1600, 900
C = {
    "bg": (9, 9, 9), "card": (20, 20, 19), "card_border": (38, 38, 36),
    "term": (14, 14, 13), "term_border": (38, 38, 36),
    "white": (242, 241, 238), "text": (232, 230, 225), "muted": (154, 150, 142),
    "dim": (115, 112, 106), "amber": (212, 143, 58), "amber_hi": (232, 184, 106),
    "amber_ink": (11, 11, 10), "tx2": (201, 199, 193), "green": (104, 176, 123),
    "tan": (201, 158, 99), "clay": (201, 111, 99), "cream": (217, 199, 163),
    "gray": (143, 141, 135),
}

_font_cache = {}


def _truetype(path, size):
    key = ("tt", str(path), size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(str(path), size)
    return _font_cache[key]


def FR(size):
    key = ("onest", size, "Regular")
    if key not in _font_cache:
        f = ImageFont.truetype(str(F_ONEST), size)
        f.set_variation_by_name("Regular")
        _font_cache[key] = f
    return _font_cache[key]


def FMED(size):
    key = ("onest", size, "Medium")
    if key not in _font_cache:
        f = ImageFont.truetype(str(F_ONEST), size)
        f.set_variation_by_name("Medium")
        _font_cache[key] = f
    return _font_cache[key]


def FSB(size):
    key = ("onest", size, "SemiBold")
    if key not in _font_cache:
        f = ImageFont.truetype(str(F_ONEST), size)
        f.set_variation_by_name("SemiBold")
        _font_cache[key] = f
    return _font_cache[key]


def FB(size):
    key = ("onest", size, "Bold")
    if key not in _font_cache:
        f = ImageFont.truetype(str(F_ONEST), size)
        f.set_variation_by_name("Bold")
        _font_cache[key] = f
    return _font_cache[key]


def FD(size):
    """ClosedAI Text Bold Italic (display headings, big numbers)."""
    return _truetype(F_DISPLAY, size)


def FM(size):
    return _truetype(F_MONO, size)


def FMB(size):
    return _truetype(F_MONOB, size)


def tw(d, s, f):
    return d.textlength(s, font=f)


def background():
    img = Image.new("RGB", (W, H), C["bg"])
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.ellipse((-260, -220, 820, 460), fill=(212, 143, 58, 46))
    od.ellipse((1000, 600, 1900, 1200), fill=(232, 184, 106, 20))
    od.ellipse((820, -200, 1500, 360), fill=(242, 241, 238, 13))
    ov = ov.filter(ImageFilter.GaussianBlur(150))
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdr = ImageDraw.Draw(grid)
    for x in range(0, W, 48):
        gdr.line([(x, 0), (x, H)], fill=(255, 255, 255, 6), width=1)
    for y in range(0, H, 48):
        gdr.line([(0, y), (W, y)], fill=(255, 255, 255, 6), width=1)
    img = Image.alpha_composite(img.convert("RGBA"), grid).convert("RGB")
    return img


def card(d, box, radius=18, fill=None, outline=None, width=1):
    d.rounded_rectangle(box, radius=radius, fill=fill or C["card"], outline=outline or C["card_border"], width=width)


def topbar(d, right_pills=()):
    d.rounded_rectangle((64, 50, 110, 96), radius=13, fill=C["amber"])
    d.text((87, 72), "AF", font=FD(22), fill=C["amber_ink"], anchor="mm")
    d.text((124, 60), "ANTIGRAVITY FIX", font=FD(24), fill=C["white"])
    d.text((124 + tw(d, "ANTIGRAVITY FIX ", FD(24)) + 4, 68), "v2.0.0", font=FR(14), fill=C["muted"])
    x = W - 64
    f = FSB(13.5)
    for label in reversed(list(right_pills)):
        w = tw(d, label, f) + 30
        x -= w
        d.rounded_rectangle((x, 56, x + w, 90), radius=17, fill=(20, 20, 19), outline=(48, 48, 45), width=1)
        d.text((x + w / 2, 73), label, font=f, fill=C["tx2"], anchor="mm")
        x -= 10


def kicker(d, y, text):
    d.text((64, y), text.upper(), font=FSB(12.5), fill=C["amber"])


def footer(img, d, left="github.com/spidozov/antigravity-fix", right="MIT · Antigravity 44.9.1"):
    d.text((64, 851), left, font=FR(14), fill=C["muted"])
    parts = [
        ("Проект ClosedAI", FSB(14.5), C["white"]),
        ("   Telegram: ", FR(14), C["muted"]),
        ("@closedai_news", FSB(14.5), C["amber_hi"]),
        (" канал", FR(14), C["muted"]),
        ("  ·  ", FR(14), C["dim"]),
        ("@closed_aibot", FSB(14.5), C["amber_hi"]),
        (" бот", FR(14), C["muted"]),
    ]
    total = 22 + 8 + sum(tw(d, t, f) for t, f, _ in parts)
    x0 = int((W - total) / 2)
    if LOGO_PATH.exists():
        logo = Image.open(LOGO_PATH).convert("RGBA")
        lh = 22
        lw = int(logo.width * lh / logo.height)
        logo = logo.resize((lw, lh), Image.LANCZOS)
        img.paste(logo, (x0, 846), logo)
    rich(d, x0 + 22 + 8, 849, parts)
    d.text((W - 64, 853), right, font=FM(13), fill=C["dim"], anchor="ra")


def wrap(d, text, f, maxw):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if tw(d, test, f) <= maxw or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def paragraph(d, x, y, text, f, fill, maxw, line_h=None):
    lh = line_h or int(f.size * 1.42)
    lines = wrap(d, text, f, maxw)
    for i, line in enumerate(lines):
        d.text((x, y + i * lh), line, font=f, fill=fill)
    return y + len(lines) * lh


def rich(d, x, y, parts):
    cx = x
    for text, f, color in parts:
        d.text((cx, y), text, font=f, fill=color, anchor="la")
        cx += tw(d, text, f)
    return cx


# ============================================================================= COVER
def cover():
    img = background(); d = ImageDraw.Draw(img)
    topbar(d, ["Windows 10 / 11", "Python 3.10+", "Antigravity 44.9.1"])
    kicker(d, 128, "language_server.exe · локальный CLI")
    d.text((64, 152), "Чистим language_server.exe", font=FD(68), fill=C["white"])
    d.text((64, 230), "от встроенных инструкций", font=FD(68), fill=C["amber_hi"])
    d.text((64, 326), "Находит текстовые блоки по якорям, заменяет их пробелами,", font=FR(21), fill=C["muted"])
    d.text((64, 357), "проверяет запуск через --stamp и откатывает одной командой.", font=FR(21), fill=C["muted"])

    stats = [
        ("55", "блоков в индексе\n53 safety + 2 info", C["white"]),
        ("64", "размещения\n→ 55 объединённых диапазонов", C["white"]),
        ("144 324", "байта заменено\nна пробелы 0x20", C["amber_hi"]),
        ("exit 0", "проверка запуска\nlanguage_server --stamp", C["green"]),
    ]
    cw = (W - 128 - 3 * 16) // 4
    for i, (num, lbl, col) in enumerate(stats):
        x = 64 + i * (cw + 16)
        card(d, (x, 410, x + cw, 544))
        d.text((x + 24, 424), num, font=FD(54), fill=col)
        for j, line in enumerate(lbl.split("\n")):
            d.text((x + 24, 490 + j * 21), line, font=FR(14.5), fill=C["muted"])

    # terminal
    tx, ty, tw_, th = 64, 574, 900, 254
    card(d, (tx, ty, tx + tw_, ty + th), fill=C["term"], outline=C["term_border"])
    d.line([(tx + 1, ty + 42), (tx + tw_ - 1, ty + 42)], fill=(34, 34, 32), width=1)
    for i, col in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        d.ellipse((tx + 18 + i * 20, ty + 15, tx + 30 + i * 20, ty + 27), fill=col)
    d.text((tx + 86, ty + 13), "fix.cmd status", font=FM(13), fill=C["dim"])
    lines = [
        [("$ ", FM(15), C["dim"]), ("fix.cmd status", FMB(15), C["amber_hi"])],
        [("state  : ", FM(15), C["text"]), ("PATCHED by fix", FMB(15), C["green"])],
        [("blocks : ", FM(15), C["text"]), ("cut=53, intact=2", FM(15), C["tx2"])],
        [],
        [("$ ", FM(15), C["dim"]), ("fix.cmd apply", FMB(15), C["amber_hi"])],
        [("Patch plan: 64 placement(s), ranges=55, bytes=144324", FM(15), C["text"])],
        [("Post-apply check: language_server.exe --stamp -> ", FM(15), C["text"]), ("OK", FMB(15), C["green"])],
        [("Done. Cut 53 block(s), blanked 144324 bytes.", FM(15), C["text"])],
    ]
    y = ty + 56
    for parts in lines:
        if parts:
            rich(d, tx + 22, y, parts)
        y += 22

    # features
    fx = 1004
    d.text((fx, 578), "ЧТО ВНУТРИ", font=FSB(12.5), fill=C["muted"])
    feats = [
        ("Один запуск.", "fix.cmd без аргументов открывает меню, [1] применяет фикс."),
        ("Бэкап и откат.", "Оригинал сохраняется рядом с exe, restore возвращает его."),
        ("Проверка --stamp.", "После записи exe запускается. Сломалось? Авто-rollback."),
        ("Автофикс обновлений.", "Watcher раз в минуту сам применяет индекс."),
    ]
    for i, (t, s) in enumerate(feats):
        yy = 608 + i * 55
        d.rounded_rectangle((fx, yy + 2, fx + 22, yy + 24), radius=7, fill=(52, 39, 22))
        d.text((fx + 11, yy + 13), str(i + 1), font=FSB(12.5), fill=C["amber_hi"], anchor="mm")
        d.text((fx + 34, yy - 1), t, font=FB(16), fill=C["white"])
        d.text((fx + 34, yy + 21), s, font=FR(14), fill=C["muted"])

    footer(img, d, right="MIT · 256 059 616 байт до и после")
    return img


# ============================================================================= PIPELINE
def pipeline():
    img = background(); d = ImageDraw.Draw(img)
    topbar(d, ["Как это работает"])
    kicker(d, 122, "конвейер")
    d.text((64, 144), "От якоря до проверки запуска", font=FD(58), fill=C["white"])
    d.text((64, 222), "Шесть шагов, которые выполняет fix.cmd apply. Бэкап и проверка стоят до записи состояния.", font=FR(18), fill=C["muted"])

    steps = [
        ("01", "Найти якоря", "Каждый блок ищется в непропатченном exe по ASCII-якорю и end-marker. Жёсткие офсеты не нужны: после обновления блоки находятся на новых местах.", "locate_block(data, block)"),
        ("02", "Построить план", "Найденные размещения сортируются и склеиваются в непересекающиеся диапазоны. --dry-run показывает план и ничего не пишет.", "64 placement(s) → 55 ranges"),
        ("03", "Сохранить бэкап", "До первой записи оригинал копируется в language_server.exe.fix-backups\\<sha256>.bin. Хеш копии сверяется с исходником.", "backup 256 059 616 bytes"),
        ("04", "Затереть диапазоны", "Байты выбранных блоков заменяются на 0x20 (пробел). Размер файла и все смещения сохраняются. Если exe занят, используется rename-replace.", "data[s:e] = b' ' * (e - s)"),
        ("05", "Проверить запуск", "После записи вызывается language_server.exe --stamp: Go-рантайм разбирает protobuf-дескрипторы. Ненулевой код выхода запускает авто-rollback.", "--stamp → exit 0"),
        ("06", "Записать состояние", "state.json хранит sha до и после, список блоков и историю. fix.log пишет строку APPLIED. Применять повторно не нужно.", "state.json · fix.log"),
    ]
    cw = (W - 128 - 2 * 18) // 3
    ch = 210
    for i, (no, title, desc, code) in enumerate(steps):
        col, row = i % 3, i // 3
        x = 64 + col * (cw + 18)
        y = 280 + row * (ch + 16)
        card(d, (x, y, x + cw, y + ch))
        d.text((x + 22, y + 20), "ШАГ " + no, font=FSB(12), fill=C["amber"])
        d.text((x + 22, y + 42), title, font=FB(23), fill=C["white"])
        paragraph(d, x + 22, y + 80, desc, FR(14), C["muted"], cw - 44, 20)
        d.text((x + 22, y + ch - 30), code, font=FM(13), fill=C["tx2"])

    ly = 280 + 2 * ch + 16 + 14
    card(d, (64, ly, W - 64, ly + 66), radius=16, fill=(34, 27, 18), outline=(74, 56, 34))
    d.text((86, ly + 24), "АВТОПИЛОТ", font=FSB(12), fill=C["amber_hi"])
    txt1 = "Antigravity обновилась → SHA256 изменился → задача AntigravityFixWatch запускает watch,"
    txt2 = "и индекс применяется заново. Занятый exe: rename-replace, старый процесс живёт до перезапуска."
    d.text((196, ly + 13), txt1, font=FR(15), fill=C["text"])
    d.text((196, ly + 36), txt2, font=FR(15), fill=C["text"])

    footer(img, d, right="dry-run · backup · blank · stamp · state")
    return img


# ============================================================================= CATEGORIES
def categories():
    img = background(); d = ImageDraw.Draw(img)
    topbar(d, ["Разрез индекса 44.9.1"])
    kicker(d, 118, "профиль safety")
    d.text((64, 140), "53 блока · 122 285 байт", font=FD(56), fill=C["white"])
    d.text((W - 64, 172), "6 категорий · 64 размещения", font=FR(16.5), fill=C["muted"], anchor="ra")
    d.text((64, 214), "Два информационных блока (en.host_facts_boundary, en.identity_prompt) в профиль не входят и по умолчанию не трогаются.", font=FR(15.5), fill=C["muted"])

    cats = [
        ("policyguardian", "PolicyGuardian: аудиторы, рубрики, FS-судьи", 17, 60101, C["amber_hi"]),
        ("proctor", "Proctor: теневые судьи, правила, JSON-суффиксы", 11, 38980, C["tan"]),
        ("autorun", "Авто-запуск команд: adjudicator", 1, 10891, C["clay"]),
        ("enforcement", "Запреты и сообщения: CAPTCHA, policy denial", 20, 7309, C["green"]),
        ("pacing", "Pacing supervisor", 1, 2945, C["cream"]),
        ("agent_monitoring", "Agent monitoring: safety rater", 3, 2059, C["gray"]),
    ]
    total = sum(x[3] for x in cats)
    y = 260
    rh = 62
    for name, desc, count, nbytes, col in cats:
        pct = nbytes / total * 100
        card(d, (64, y, W - 64, y + rh), radius=14)
        fn = FMB(20); fdesc = FR(14)
        d.text((88, y + 10), name, font=fn, fill=C["white"])
        nx = 88 + tw(d, name, fn) + 16
        d.text((nx, y + 15), desc, font=fdesc, fill=C["muted"])
        word = "блок" if count % 10 == 1 and count % 100 != 11 else ("блока" if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14) else "блоков")
        parts = [
            (str(count), FB(15), C["white"]), (f" {word} · ", FR(14), C["muted"]),
            (f"{nbytes:,}".replace(",", " "), FB(15), C["white"]), (" Б · ", FR(14), C["muted"]),
            (f"{pct:.1f}%", FB(15), col),
        ]
        total_w = sum(tw(d, t, f) for t, f, _ in parts)
        rich(d, W - 88 - total_w, y + 14, parts)
        trx, trw = 88, W - 176
        d.rounded_rectangle((trx, y + 42, trx + trw, y + 50), radius=4, fill=(30, 30, 28))
        fw = max(6, int(trw * pct / 100))
        d.rounded_rectangle((trx, y + 42, trx + fw, y + 50), radius=4, fill=col)
        y += rh + 8

    chips = [
        ("Почему байт больше, чем блоков?", "Один и тот же текст встречается в exe несколько раз: например, аудитор лежит двумя копиями по 12 540 Б."),
        ("Куда пишутся пробелы?", "В те же диапазоны .rdata: 55 объединённых диапазонов, 144 324 байта. Размер файла не меняется."),
        ("Что с protobuf?", "Границы блоков не заходят на байт 0x0a следующего дескриптора. language_server --stamp возвращает 0."),
    ]
    cw = (W - 128 - 2 * 16) // 3
    cy = 698
    for i, (t, s) in enumerate(chips):
        x = 64 + i * (cw + 16)
        card(d, (x, cy, x + cw, cy + 118), radius=14)
        d.text((x + 20, cy + 14), t, font=FB(15), fill=C["white"])
        paragraph(d, x + 20, cy + 40, s, FR(13), C["muted"], cw - 40, 18)

    footer(img, d, right="safety profile · 53 of 55 · 122 285 bytes")
    return img


# ============================================================================= CLI
def cli():
    img = background(); d = ImageDraw.Draw(img)
    topbar(d, ["cmd-интерфейс"])
    kicker(d, 118, "меню и команды")
    d.text((64, 140), "Одна команда, ноль настроек", font=FD(56), fill=C["white"])
    d.text((64, 212), "Путь к language_server.exe определяется автоматически. Нестандартная папка? Пункт [10] в меню.", font=FR(17), fill=C["muted"])

    mx, my, mw, mh = 64, 262, 610, 562
    card(d, (mx, my, mx + mw, my + mh), fill=C["term"], outline=C["term_border"])
    d.line([(mx + 1, my + 42), (mx + mw - 1, my + 42)], fill=(34, 34, 32), width=1)
    for i, col in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        d.ellipse((mx + 18 + i * 20, my + 15, mx + 30 + i * 20, my + 27), fill=col)
    d.text((mx + 86, my + 13), "fix.cmd", font=FM(13), fill=C["dim"])
    d.text((mx + 24, my + 56), "ANTIGRAVITY FIX v2.0.0 | language_server.exe cleanup", font=FM(12), fill=C["dim"])
    items = [
        ("1", "Применить фикс (рекомендуется)", True),
        ("2", "Показать план без изменений (dry-run)", False),
        ("3", "Статус и проверка блоков", False),
        ("4", "Проверить обновление (scan)", False),
        ("5", "Восстановить оригинал (restore)", False),
        ("6", "Включить автофикс после обновлений", False),
        ("7", "Отключить автофикс", False),
        ("8", "Диагностика и отчёт", False),
        ("9", "Бэкапы и логи", False),
        ("10", "Указать путь к language_server.exe", False),
        ("0", "Выход", False),
    ]
    yy = my + 86
    for k, label, active in items:
        d.text((mx + 78, yy), f"[{k}]", font=FMB(15.5), fill=C["amber_hi"], anchor="ra")
        d.text((mx + 96, yy), label, font=FB(16) if active else FR(16), fill=C["white"] if active else C["tx2"])
        yy += 41

    rx, rw = 708, W - 64 - 708
    cmds = [
        ("fix.cmd menu", "Интерактивное меню. Запускается и без аргументов, двойным кликом по fix.cmd."),
        ("fix.cmd status -v", "Что с файлом и каждым блоком: intact, cut, missing; sha256, state.json."),
        ("fix.cmd apply --dry-run", "Показать 64 размещения и 55 диапазонов без записи."),
        ("fix.cmd apply", "Бэкап, запись пробелов, проверка --stamp, state.json, fix.log."),
        ("fix.cmd scan --write", "После обновления Antigravity: найти блоки на новых местах и обновить index.json."),
        ("fix.cmd restore", "Вернуть оригинал из .fix-backups. Работает и при запущенной Antigravity."),
        ("fix.cmd doctor", "Диагностика: exe, индекс, protobuf-запуск, бэкапы, задача планировщика."),
        ("fix.cmd install-task", "Автофикс при входе в систему и каждую минуту (watch)."),
    ]
    yy = 262
    ch = 58
    for cmd, desc in cmds:
        card(d, (rx, yy, rx + rw, yy + ch), radius=12)
        d.text((rx + 18, yy + 7), cmd, font=FMB(15), fill=C["amber_hi"])
        d.text((rx + 18, yy + 31), desc, font=FR(13), fill=C["muted"])
        yy += ch + 6

    card(d, (rx, 784, rx + rw, 824), radius=12, fill=(20, 20, 19), outline=(46, 46, 44))
    d.text((rx + 16, 796), "Для скриптов: --json · --exe · --index · --backup-dir · --no-color. Переменная среды: AG_FIX_EXE.", font=FR(13), fill=C["tx2"])

    footer(img, d, right="fix.cmd [command] [options]")
    return img


# ============================================================================= SAFETY
def safety():
    img = background(); d = ImageDraw.Draw(img)
    topbar(d, ["Откат и проверки"])
    kicker(d, 118, "безопасность")
    d.text((64, 140), "Любое изменение обратимо", font=FD(56), fill=C["white"])
    d.text((64, 212), "Инструмент не скачивает чужие бинарники и не меняет размер exe.", font=FR(17.5), fill=C["muted"])
    d.text((64, 238), "Он работает только с вашим локальным файлом и сначала сохраняет оригинал.", font=FR(17.5), fill=C["muted"])

    cards = [
        ("01", "Бэкап до записи", "Оригинал копируется в language_server.exe.fix-backups\\<sha256>.bin и сверяется по хешу. При повторном применении копия не создаётся заново.", "816aca18…bin · 244 MB", C["amber_hi"], (52, 39, 22)),
        ("02", "План без изменений", "fix.cmd apply --dry-run печатает каждое размещение с офсетом и длиной. Файл не открывается на запись, состояние не меняется.", "64 placement(s) · 55 ranges · 144 324 bytes", C["cream"], (44, 40, 32)),
        ("03", "Проверка после записи", "После патча запускается language_server.exe --stamp. Go-рантайм читает все protobuf-дескрипторы. Код выхода не 0? Файл автоматически возвращается из памяти.", "Post-apply check: --stamp -> OK (exit 0)", C["green"], (25, 40, 29)),
        ("04", "Откат в одну команду", "fix.cmd restore возвращает оригинал из бэкапа. Работает и при запущенной Antigravity: через rename-replace, старый процесс доживает до перезапуска.", "fix.cmd restore → 816aca186560…", C["clay"], (44, 28, 25)),
    ]
    cw = (W - 128 - 18) // 2
    ch = 212
    for i, (no, title, desc, foot, col, bg) in enumerate(cards):
        cx = 64 + (i % 2) * (cw + 18)
        cy = 290 + (i // 2) * (ch + 16)
        card(d, (cx, cy, cx + cw, cy + ch))
        d.rounded_rectangle((cx + 24, cy + 22, cx + 62, cy + 60), radius=11, fill=bg)
        d.text((cx + 43, cy + 40), no, font=FSB(13.5), fill=col, anchor="mm")
        d.text((cx + 24, cy + 72), title, font=FB(23), fill=C["white"])
        paragraph(d, cx + 24, cy + 108, desc, FR(14), C["muted"], cw - 48, 20)
        d.text((cx + 24, cy + ch - 28), foot, font=FM(13), fill=C["tx2"])

    sy = 290 + 2 * ch + 16 + 12
    card(d, (64, sy, W - 64, sy + 58), radius=14, fill=(20, 20, 19), outline=(46, 46, 44))
    strip = [
        [("Размер файла: ", FR(15), C["tx2"]), ("256 059 616", FM(15), C["white"]), (" байт до и после", FR(15), C["tx2"])],
        [("PE-структура и смещения не тронуты", FR(15), C["tx2"])],
        [("state.json хранит историю до 50 записей", FR(15), C["tx2"])],
        [("бэкап + --stamp + restore", FB(15), C["green"])],
    ]
    x = 88
    for parts in strip:
        x = rich(d, x, sy + 19, parts) + 30

    footer(img, d, right="ничего не удаляется безвозвратно")
    return img


# ============================================================================= ICON
def icon():
    S = 512
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ov = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.rounded_rectangle((28, 28, 484, 484), radius=108, fill=(16, 16, 15, 255))
    od.ellipse((20, 20, 320, 250), fill=(212, 143, 58, 60))
    ov = ov.filter(ImageFilter.GaussianBlur(60))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((28, 28, 484, 484), radius=108, fill=255)
    base = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    base.paste(ov, (0, 0), mask)
    final = Image.alpha_composite(base, Image.new("RGBA", (S, S), (0, 0, 0, 0)))
    d = ImageDraw.Draw(final)
    d.rounded_rectangle((28, 28, 484, 484), radius=108, fill=None, outline=(255, 255, 255, 32), width=2)
    f = FD(180)
    d.text((126, 176), "A", font=f, fill=C["amber_hi"], anchor="lm")
    d.text((126 + tw(d, "A", f) - 12, 176), "F", font=f, fill=C["white"], anchor="lm")
    d.rounded_rectangle((118, 372, 394, 384), radius=6, fill=(255, 255, 255, 32))
    d.rounded_rectangle((118, 372, 118 + int(276 * 0.64), 384), radius=6, fill=C["amber_hi"])
    return final


def save(img, name):
    p = OUT / name
    img.save(p, "PNG")
    print(name, p.stat().st_size)


if __name__ == "__main__":
    save(cover(), "cover.png")
    save(pipeline(), "pipeline.png")
    save(categories(), "categories.png")
    save(cli(), "cli.png")
    save(safety(), "safety.png")
    save(icon(), "icon.png")
