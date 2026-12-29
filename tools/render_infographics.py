# -*- coding: utf-8 -*-
"""ClosedAI-styled infographics rendered with Pillow (Russian and English sets).

Fonts: Onest (variable, 400-700) for text, ClosedAI Text Bold Italic v1.004 for
display headings, Consolas for terminal/code snippets.
Palette: ClosedAI Liquid Graphite Glass (R >= G >= B): #090909 / #141413 /
#f2f1ee with amber #d48f3a. Footer credits the ClosedAI project and Telegram
channel @closedai_news, bot @closed_aibot.

Outputs:
  assets/cover.png, pipeline.png, categories.png, cli.png, safety.png       (Russian)
  assets/cover_en.png, pipeline_en.png, categories_en.png, cli_en.png, safety_en.png
  assets/icon.png (language neutral)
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


def _onest(size, weight):
    key = ("onest", size, weight)
    if key not in _font_cache:
        f = ImageFont.truetype(str(F_ONEST), size)
        f.set_variation_by_name(weight)
        _font_cache[key] = f
    return _font_cache[key]


def FR(size):
    return _onest(size, "Regular")


def FMED(size):
    return _onest(size, "Medium")


def FSB(size):
    return _onest(size, "SemiBold")


def FB(size):
    return _onest(size, "Bold")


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


FOOTER_TEXT = {
    "ru": ["Проект ClosedAI", "   Telegram: ", "@closedai_news", " канал", "  ·  ", "@closed_aibot", " бот"],
    "en": ["A ClosedAI project", "   Telegram: ", "@closedai_news", " channel", "  ·  ", "@closed_aibot", " bot"],
}


def footer(img, d, lang="ru", left="github.com/spidozov/antigravity-fix", right="MIT · Antigravity 44.9.1"):
    d.text((64, 851), left, font=FR(14), fill=C["muted"])
    t = FOOTER_TEXT[lang]
    parts = [
        (t[0], FSB(14.5), C["white"]), (t[1], FR(14), C["muted"]),
        (t[2], FSB(14.5), C["amber_hi"]), (t[3], FR(14), C["muted"]),
        (t[4], FR(14), C["dim"]), (t[5], FSB(14.5), C["amber_hi"]), (t[6], FR(14), C["muted"]),
    ]
    total = 22 + 8 + sum(tw(d, s, f) for s, f, _ in parts)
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
COVER_TEXT = {
    "ru": dict(
        kicker="language_server.exe · локальный CLI",
        h1a="Чистим language_server.exe", h1b="от встроенных инструкций",
        sub1="Находит текстовые блоки по якорям, заменяет их пробелами,",
        sub2="проверяет запуск через --stamp и откатывает одной командой.",
        stats=[("55", "блоков в индексе\n53 safety + 2 info", "white"),
               ("64", "размещения\n→ 55 объединённых диапазонов", "white"),
               ("144 324", "байта заменено\nна пробелы 0x20", "amber"),
               ("exit 0", "проверка запуска\nlanguage_server --stamp", "green")],
        term_title="fix.cmd status",
        term_lines=[
            [("$ ", "dim"), ("fix.cmd status", "cmd")],
            [("state  : ", "text"), ("PATCHED by fix", "ok")],
            [("blocks : ", "text"), ("cut=53, intact=2", "val")],
            [],
            [("$ ", "dim"), ("fix.cmd apply", "cmd")],
            [("Patch plan: 64 placement(s), ranges=55, bytes=144324", "text")],
            [("Post-apply check: language_server.exe --stamp -> ", "text"), ("OK", "ok")],
            [("Done. Cut 53 block(s), blanked 144324 bytes.", "text")],
        ],
        inside="ЧТО ВНУТРИ",
        feats=[("Один запуск.", "fix.cmd без аргументов открывает меню, [1] применяет фикс."),
               ("Бэкап и откат.", "Оригинал сохраняется рядом с exe, restore возвращает его."),
               ("Проверка --stamp.", "После записи exe запускается. Сломалось? Авто-rollback."),
               ("Автофикс обновлений.", "Watcher раз в минуту сам применяет индекс.")],
        foot_right="MIT · 256 059 616 байт до и после",
    ),
    "en": dict(
        kicker="language_server.exe · local CLI",
        h1a="Clean language_server.exe", h1b="of built-in instructions",
        sub1="Finds text blocks by anchors, replaces them with spaces,",
        sub2="verifies startup with --stamp and rolls back with one command.",
        stats=[("55", "blocks in the index\n53 safety + 2 info", "white"),
               ("64", "placements\n→ 55 merged ranges", "white"),
               ("144 324", "bytes replaced\nwith 0x20 spaces", "amber"),
               ("exit 0", "startup check\nlanguage_server --stamp", "green")],
        term_title="fix.cmd status",
        term_lines=[
            [("$ ", "dim"), ("fix.cmd status", "cmd")],
            [("state  : ", "text"), ("PATCHED by fix", "ok")],
            [("blocks : ", "text"), ("cut=53, intact=2", "val")],
            [],
            [("$ ", "dim"), ("fix.cmd apply", "cmd")],
            [("Patch plan: 64 placement(s), ranges=55, bytes=144324", "text")],
            [("Post-apply check: language_server.exe --stamp -> ", "text"), ("OK", "ok")],
            [("Done. Cut 53 block(s), blanked 144324 bytes.", "text")],
        ],
        inside="WHAT IS INSIDE",
        feats=[("One command.", "fix.cmd with no arguments opens the menu; [1] applies the fix."),
               ("Backup and rollback.", "The original stays next to the exe; restore brings it back."),
               ("--stamp check.", "The exe is launched after writing. Broken? Auto-rollback."),
               ("Auto-fix on updates.", "A watcher re-applies the index every minute.")],
        foot_right="MIT · 256 059 616 bytes before and after",
    ),
}


def cover(lang="ru"):
    t = COVER_TEXT[lang]
    img = background(); d = ImageDraw.Draw(img)
    topbar(d, ["Windows 10 / 11", "Python 3.10+", "Antigravity 44.9.1"])
    kicker(d, 128, t["kicker"])
    d.text((64, 152), t["h1a"], font=FD(68), fill=C["white"])
    d.text((64, 230), t["h1b"], font=FD(68), fill=C["amber_hi"])
    d.text((64, 326), t["sub1"], font=FR(21), fill=C["muted"])
    d.text((64, 357), t["sub2"], font=FR(21), fill=C["muted"])

    cw = (W - 128 - 3 * 16) // 4
    for i, (num, lbl, colkey) in enumerate(t["stats"]):
        x = 64 + i * (cw + 16)
        card(d, (x, 410, x + cw, 544))
        d.text((x + 24, 424), num, font=FD(54), fill=C[colkey])
        for j, line in enumerate(lbl.split("\n")):
            d.text((x + 24, 490 + j * 21), line, font=FR(14.5), fill=C["muted"])

    tx, ty, tw_, th = 64, 574, 900, 254
    card(d, (tx, ty, tx + tw_, ty + th), fill=C["term"], outline=C["term_border"])
    d.line([(tx + 1, ty + 42), (tx + tw_ - 1, ty + 42)], fill=(34, 34, 32), width=1)
    for i, col in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        d.ellipse((tx + 18 + i * 20, ty + 15, tx + 30 + i * 20, ty + 27), fill=col)
    d.text((tx + 86, ty + 13), t["term_title"], font=FM(13), fill=C["dim"])
    styles = {
        "dim": (FM(15), C["dim"]), "cmd": (FMB(15), C["amber_hi"]),
        "text": (FM(15), C["text"]), "ok": (FMB(15), C["green"]), "val": (FM(15), C["tx2"]),
    }
    y = ty + 56
    for parts in t["term_lines"]:
        if parts:
            rich(d, tx + 22, y, [(text, styles[k][0], styles[k][1]) for text, k in parts])
        y += 22

    fx = 1004
    d.text((fx, 578), t["inside"], font=FSB(12.5), fill=C["muted"])
    for i, (ft, fs) in enumerate(t["feats"]):
        yy = 608 + i * 55
        d.rounded_rectangle((fx, yy + 2, fx + 22, yy + 24), radius=7, fill=(52, 39, 22))
        d.text((fx + 11, yy + 13), str(i + 1), font=FSB(12.5), fill=C["amber_hi"], anchor="mm")
        d.text((fx + 34, yy - 1), ft, font=FB(16), fill=C["white"])
        d.text((fx + 34, yy + 21), fs, font=FR(13.5), fill=C["muted"])

    footer(img, d, lang, right=t["foot_right"])
    return img


# ============================================================================= PIPELINE
PIPE_TEXT = {
    "ru": dict(
        pill="Как это работает", kicker="конвейер", h1="От якоря до проверки запуска",
        sub="Шесть шагов, которые выполняет fix.cmd apply. Бэкап и проверка стоят до записи состояния.",
        steps=[
            ("01", "Найти якоря", "Каждый блок ищется в непропатченном exe по ASCII-якорю и end-marker. Жёсткие офсеты не нужны: после обновления блоки находятся на новых местах.", "locate_block(data, block)"),
            ("02", "Построить план", "Найденные размещения сортируются и склеиваются в непересекающиеся диапазоны. --dry-run показывает план и ничего не пишет.", "64 placement(s) → 55 ranges"),
            ("03", "Сохранить бэкап", "До первой записи оригинал копируется в language_server.exe.fix-backups\\<sha256>.bin. Хеш копии сверяется с исходником.", "backup 256 059 616 bytes"),
            ("04", "Затереть диапазоны", "Байты выбранных блоков заменяются на 0x20 (пробел). Размер файла и все смещения сохраняются. Если exe занят, используется rename-replace.", "data[s:e] = b' ' * (e - s)"),
            ("05", "Проверить запуск", "После записи вызывается language_server.exe --stamp: Go-рантайм разбирает protobuf-дескрипторы. Ненулевой код выхода запускает авто-rollback.", "--stamp → exit 0"),
            ("06", "Записать состояние", "state.json хранит sha до и после, список блоков и историю. fix.log пишет строку APPLIED. Применять повторно не нужно.", "state.json · fix.log"),
        ],
        tag="АВТОПИЛОТ",
        loop1="Antigravity обновилась → SHA256 изменился → задача AntigravityFixWatch запускает watch,",
        loop2="и индекс применяется заново. Занятый exe: rename-replace, старый процесс живёт до перезапуска.",
        foot_right="dry-run · backup · blank · stamp · state",
    ),
    "en": dict(
        pill="How it works", kicker="pipeline", h1="From anchor to startup check",
        sub="Six steps performed by fix.cmd apply. Backup and verification come before state is written.",
        steps=[
            ("01", "Find anchors", "Every block is located in the unpatched exe by an ASCII anchor and an end marker. No hard-coded offsets: after an update blocks are found wherever they moved.", "locate_block(data, block)"),
            ("02", "Build the plan", "Placements are sorted and merged into non-overlapping ranges. --dry-run prints the plan and writes nothing.", "64 placement(s) → 55 ranges"),
            ("03", "Save a backup", "Before the first write the original is copied to language_server.exe.fix-backups\\<sha256>.bin and the copy hash is verified.", "backup 256 059 616 bytes"),
            ("04", "Blank the ranges", "Bytes of the selected blocks become 0x20 spaces. File size and all offsets stay the same. If the exe is locked, rename-replace is used.", "data[s:e] = b' ' * (e - s)"),
            ("05", "Verify startup", "After writing, language_server.exe --stamp runs: the Go runtime parses protobuf descriptors. A non-zero exit triggers auto-rollback.", "--stamp → exit 0"),
            ("06", "Write state", "state.json stores before/after SHA, block list and history. fix.log gets an APPLIED line. No need to apply twice.", "state.json · fix.log"),
        ],
        tag="AUTOPILOT",
        loop1="Antigravity updates → SHA256 changes → the AntigravityFixWatch task runs watch,",
        loop2="and the index is applied again. Locked exe: rename-replace, the old process keeps running until restart.",
        foot_right="dry-run · backup · blank · stamp · state",
    ),
}


def pipeline(lang="ru"):
    t = PIPE_TEXT[lang]
    img = background(); d = ImageDraw.Draw(img)
    topbar(d, [t["pill"]])
    kicker(d, 122, t["kicker"])
    d.text((64, 144), t["h1"], font=FD(58), fill=C["white"])
    d.text((64, 222), t["sub"], font=FR(18), fill=C["muted"])

    cw = (W - 128 - 2 * 18) // 3
    ch = 210
    for i, (no, title, desc, code) in enumerate(t["steps"]):
        col, row = i % 3, i // 3
        x = 64 + col * (cw + 18)
        y = 280 + row * (ch + 16)
        card(d, (x, y, x + cw, y + ch))
        d.text((x + 22, y + 20), ("ШАГ " if lang == "ru" else "STEP ") + no, font=FSB(12), fill=C["amber"])
        d.text((x + 22, y + 42), title, font=FB(23), fill=C["white"])
        paragraph(d, x + 22, y + 80, desc, FR(14), C["muted"], cw - 44, 20)
        d.text((x + 22, y + ch - 30), code, font=FM(13), fill=C["tx2"])

    ly = 280 + 2 * ch + 16 + 14
    card(d, (64, ly, W - 64, ly + 66), radius=16, fill=(34, 27, 18), outline=(74, 56, 34))
    d.text((86, ly + 24), t["tag"], font=FSB(12), fill=C["amber_hi"])
    d.text((196, ly + 13), t["loop1"], font=FR(15), fill=C["text"])
    d.text((196, ly + 36), t["loop2"], font=FR(15), fill=C["text"])

    footer(img, d, lang, right=t["foot_right"])
    return img


# ============================================================================= CATEGORIES
CAT_TEXT = {
    "ru": dict(
        pill="Разрез индекса 44.9.1", kicker="профиль safety", h1="53 блока · 122 285 байт",
        side="6 категорий · 64 размещения",
        sub="Два информационных блока (en.host_facts_boundary, en.identity_prompt) в профиль не входят и по умолчанию не трогаются.",
        cats=[
            ("policyguardian", "PolicyGuardian: аудиторы, рубрики, FS-судьи", 17, 60101, "amber_hi"),
            ("proctor", "Proctor: теневые судьи, правила, JSON-суффиксы", 11, 38980, "tan"),
            ("autorun", "Авто-запуск команд: adjudicator", 1, 10891, "clay"),
            ("enforcement", "Запреты и сообщения: CAPTCHA, policy denial", 20, 7309, "green"),
            ("pacing", "Pacing supervisor", 1, 2945, "cream"),
            ("agent_monitoring", "Agent monitoring: safety rater", 3, 2059, "gray"),
        ],
        chips=[("Почему байт больше, чем блоков?", "Один и тот же текст встречается в exe несколько раз: например, аудитор лежит двумя копиями по 12 540 Б."),
               ("Куда пишутся пробелы?", "В те же диапазоны .rdata: 55 объединённых диапазонов, 144 324 байта. Размер файла не меняется."),
               ("Что с protobuf?", "Границы блоков не заходят на байт 0x0a следующего дескриптора. language_server --stamp возвращает 0.")],
        foot_right="safety profile · 53 of 55 · 122 285 bytes",
    ),
    "en": dict(
        pill="Index breakdown 44.9.1", kicker="safety profile", h1="53 blocks · 122 285 bytes",
        side="6 categories · 64 placements",
        sub="Two informational blocks (en.host_facts_boundary, en.identity_prompt) are not in the profile and are left alone by default.",
        cats=[
            ("policyguardian", "PolicyGuardian: auditors, rubrics, FS judges", 17, 60101, "amber_hi"),
            ("proctor", "Proctor: shadow judges, rules, JSON suffixes", 11, 38980, "tan"),
            ("autorun", "Command auto-run: adjudicator", 1, 10891, "clay"),
            ("enforcement", "Rules and messages: CAPTCHA, policy denial", 20, 7309, "green"),
            ("pacing", "Pacing supervisor", 1, 2945, "cream"),
            ("agent_monitoring", "Agent monitoring: safety rater", 3, 2059, "gray"),
        ],
        chips=[("Why more bytes than blocks?", "The same text appears in the exe several times: for example, an auditor is stored in two copies of 12 540 B."),
               ("Where do the spaces go?", "Into the same .rdata ranges: 55 merged ranges, 144 324 bytes. File size stays unchanged."),
               ("What about protobuf?", "Block boundaries never touch the 0x0a byte of the next descriptor. language_server --stamp exits with 0.")],
        foot_right="safety profile · 53 of 55 · 122 285 bytes",
    ),
}


def categories(lang="ru"):
    t = CAT_TEXT[lang]
    img = background(); d = ImageDraw.Draw(img)
    topbar(d, [t["pill"]])
    kicker(d, 118, t["kicker"])
    d.text((64, 140), t["h1"], font=FD(56), fill=C["white"])
    d.text((W - 64, 172), t["side"], font=FR(16.5), fill=C["muted"], anchor="ra")
    d.text((64, 214), t["sub"], font=FR(15.5), fill=C["muted"])

    total = sum(x[3] for x in t["cats"])
    y = 260
    rh = 62
    for name, desc, count, nbytes, colkey in t["cats"]:
        col = C[colkey]
        pct = nbytes / total * 100
        card(d, (64, y, W - 64, y + rh), radius=14)
        fn = FMB(20); fdesc = FR(14)
        d.text((88, y + 10), name, font=fn, fill=C["white"])
        nx = 88 + tw(d, name, fn) + 16
        d.text((nx, y + 15), desc, font=fdesc, fill=C["muted"])
        if lang == "ru":
            word = "блок" if count % 10 == 1 and count % 100 != 11 else ("блока" if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14) else "блоков")
        else:
            word = "block" if count == 1 else "blocks"
        parts = [
            (str(count), FB(15), C["white"]), (f" {word} · ", FR(14), C["muted"]),
            (f"{nbytes:,}".replace(",", " "), FB(15), C["white"]), (" B · " if lang == "en" else " Б · ", FR(14), C["muted"]),
            (f"{pct:.1f}%", FB(15), col),
        ]
        total_w = sum(tw(d, s, f) for s, f, _ in parts)
        rich(d, W - 88 - total_w, y + 14, parts)
        trx, trw = 88, W - 176
        d.rounded_rectangle((trx, y + 42, trx + trw, y + 50), radius=4, fill=(30, 30, 28))
        fw = max(6, int(trw * pct / 100))
        d.rounded_rectangle((trx, y + 42, trx + fw, y + 50), radius=4, fill=col)
        y += rh + 8

    cw = (W - 128 - 2 * 16) // 3
    cy = 698
    for i, (ct, cs) in enumerate(t["chips"]):
        x = 64 + i * (cw + 16)
        card(d, (x, cy, x + cw, cy + 118), radius=14)
        d.text((x + 20, cy + 14), ct, font=FB(15), fill=C["white"])
        paragraph(d, x + 20, cy + 40, cs, FR(13), C["muted"], cw - 40, 18)

    footer(img, d, lang, right=t["foot_right"])
    return img


# ============================================================================= CLI
CLI_TEXT = {
    "ru": dict(
        pill="cmd-интерфейс", kicker="меню и команды", h1="Одна команда, ноль настроек",
        sub="Путь к language_server.exe определяется автоматически. Нестандартная папка? Пункт [10] в меню.",
        items=[("1", "Применить фикс (рекомендуется)", True), ("2", "Показать план без изменений (dry-run)", False),
               ("3", "Статус и проверка блоков", False), ("4", "Проверить обновление (scan)", False),
               ("5", "Восстановить оригинал (restore)", False), ("6", "Включить автофикс после обновлений", False),
               ("7", "Отключить автофикс", False), ("8", "Диагностика и отчёт", False), ("9", "Бэкапы и логи", False),
               ("10", "Указать путь к language_server.exe", False), ("0", "Выход", False)],
        cmds=[("fix.cmd menu", "Интерактивное меню. Запускается и без аргументов, двойным кликом по fix.cmd."),
              ("fix.cmd status -v", "Что с файлом и каждым блоком: intact, cut, missing; sha256, state.json."),
              ("fix.cmd apply --dry-run", "Показать 64 размещения и 55 диапазонов без записи."),
              ("fix.cmd apply", "Бэкап, запись пробелов, проверка --stamp, state.json, fix.log."),
              ("fix.cmd scan --write", "После обновления Antigravity: найти блоки на новых местах и обновить index.json."),
              ("fix.cmd restore", "Вернуть оригинал из .fix-backups. Работает и при запущенной Antigravity."),
              ("fix.cmd doctor", "Диагностика: exe, индекс, protobuf-запуск, бэкапы, задача планировщика."),
              ("fix.cmd install-task", "Автофикс при входе в систему и каждую минуту (watch).")],
        hint="Для скриптов: --json · --exe · --index · --backup-dir · --no-color. Переменная среды: AG_FIX_EXE.",
        foot_right="fix.cmd [command] [options]",
    ),
    "en": dict(
        pill="cmd interface", kicker="menu and commands", h1="One command, zero setup",
        sub="The path to language_server.exe is detected automatically. Custom folder? Use item [10] in the menu.",
        items=[("1", "Apply fix (recommended)", True), ("2", "Show plan without changes (dry-run)", False),
               ("3", "Status and block check", False), ("4", "Check for updates (scan)", False),
               ("5", "Restore original (restore)", False), ("6", "Enable auto-fix after updates", False),
               ("7", "Disable auto-fix", False), ("8", "Diagnostics and report", False), ("9", "Backups and logs", False),
               ("10", "Set language_server.exe path", False), ("0", "Exit", False)],
        cmds=[("fix.cmd menu", "Interactive menu. Also starts without arguments, by double-clicking fix.cmd."),
              ("fix.cmd status -v", "Status of the file and every block: intact, cut, missing; sha256, state.json."),
              ("fix.cmd apply --dry-run", "Show 64 placements and 55 ranges without writing."),
              ("fix.cmd apply", "Backup, blank bytes, --stamp check, state.json, fix.log."),
              ("fix.cmd scan --write", "After an Antigravity update: locate blocks at new offsets and refresh index.json."),
              ("fix.cmd restore", "Bring the original back from .fix-backups. Works while Antigravity is running."),
              ("fix.cmd doctor", "Diagnostics: exe, index, protobuf startup, backups, scheduled task."),
              ("fix.cmd install-task", "Auto-fix at logon and every minute (watch).")],
        hint="For scripts: --json · --exe · --index · --backup-dir · --no-color. Environment variable: AG_FIX_EXE.",
        foot_right="fix.cmd [command] [options]",
    ),
}


def cli(lang="ru"):
    t = CLI_TEXT[lang]
    img = background(); d = ImageDraw.Draw(img)
    topbar(d, [t["pill"]])
    kicker(d, 118, t["kicker"])
    d.text((64, 140), t["h1"], font=FD(56), fill=C["white"])
    d.text((64, 212), t["sub"], font=FR(17), fill=C["muted"])

    mx, my, mw, mh = 64, 262, 610, 562
    card(d, (mx, my, mx + mw, my + mh), fill=C["term"], outline=C["term_border"])
    d.line([(mx + 1, my + 42), (mx + mw - 1, my + 42)], fill=(34, 34, 32), width=1)
    for i, col in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        d.ellipse((mx + 18 + i * 20, my + 15, mx + 30 + i * 20, my + 27), fill=col)
    d.text((mx + 86, my + 13), "fix.cmd", font=FM(13), fill=C["dim"])
    d.text((mx + 24, my + 56), "ANTIGRAVITY FIX v2.0.0 | language_server.exe cleanup", font=FM(12), fill=C["dim"])
    yy = my + 86
    for k, label, active in t["items"]:
        d.text((mx + 78, yy), f"[{k}]", font=FMB(15.5), fill=C["amber_hi"], anchor="ra")
        d.text((mx + 96, yy), label, font=FB(16) if active else FR(16), fill=C["white"] if active else C["tx2"])
        yy += 41

    rx, rw = 708, W - 64 - 708
    yy = 262
    ch = 58
    for cmd, desc in t["cmds"]:
        card(d, (rx, yy, rx + rw, yy + ch), radius=12)
        d.text((rx + 18, yy + 7), cmd, font=FMB(15), fill=C["amber_hi"])
        d.text((rx + 18, yy + 31), desc, font=FR(13), fill=C["muted"])
        yy += ch + 6

    card(d, (rx, 784, rx + rw, 824), radius=12, fill=(20, 20, 19), outline=(46, 46, 44))
    d.text((rx + 16, 796), t["hint"], font=FR(13), fill=C["tx2"])

    footer(img, d, lang, right=t["foot_right"])
    return img


# ============================================================================= SAFETY
SAFE_TEXT = {
    "ru": dict(
        pill="Откат и проверки", kicker="безопасность", h1="Любое изменение обратимо",
        sub1="Инструмент не скачивает чужие бинарники и не меняет размер exe.",
        sub2="Он работает только с вашим локальным файлом и сначала сохраняет оригинал.",
        cards=[
            ("01", "Бэкап до записи", "Оригинал копируется в language_server.exe.fix-backups\\<sha256>.bin и сверяется по хешу. При повторном применении копия не создаётся заново.", "816aca18…bin · 244 MB", "amber_hi", (52, 39, 22)),
            ("02", "План без изменений", "fix.cmd apply --dry-run печатает каждое размещение с офсетом и длиной. Файл не открывается на запись, состояние не меняется.", "64 placement(s) · 55 ranges · 144 324 bytes", "cream", (44, 40, 32)),
            ("03", "Проверка после записи", "После патча запускается language_server.exe --stamp. Go-рантайм читает все protobuf-дескрипторы. Код выхода не 0? Файл автоматически возвращается из памяти.", "Post-apply check: --stamp -> OK (exit 0)", "green", (25, 40, 29)),
            ("04", "Откат в одну команду", "fix.cmd restore возвращает оригинал из бэкапа. Работает и при запущенной Antigravity: через rename-replace, старый процесс доживает до перезапуска.", "fix.cmd restore → 816aca186560…", "clay", (44, 28, 25)),
        ],
        strip=["Размер файла: ", "256 059 616", " байт до и после", "PE-структура и смещения не тронуты", "state.json хранит историю до 50 записей", "бэкап + --stamp + restore"],
        foot_right="ничего не удаляется безвозвратно",
    ),
    "en": dict(
        pill="Rollback and checks", kicker="safety", h1="Every change is reversible",
        sub1="The tool downloads no third-party binaries and does not change the exe size.",
        sub2="It works only with your local file and saves the original first.",
        cards=[
            ("01", "Backup before writing", "The original is copied to language_server.exe.fix-backups\\<sha256>.bin and verified by hash. Re-applying to the same build does not create another copy.", "816aca18…bin · 244 MB", "amber_hi", (52, 39, 22)),
            ("02", "Plan without changes", "fix.cmd apply --dry-run prints every placement with offset and length. The file is not opened for writing, state stays untouched.", "64 placement(s) · 55 ranges · 144 324 bytes", "cream", (44, 40, 32)),
            ("03", "Check after writing", "After patching, language_server.exe --stamp runs. The Go runtime reads every protobuf descriptor. Non-zero exit? The file is restored from memory automatically.", "Post-apply check: --stamp -> OK (exit 0)", "green", (25, 40, 29)),
            ("04", "Rollback in one command", "fix.cmd restore brings the original back from the backup. Works while Antigravity is running too: rename-replace lets the old process finish.", "fix.cmd restore → 816aca186560…", "clay", (44, 28, 25)),
        ],
        strip=["File size: ", "256 059 616", " bytes before and after", "PE structure and offsets untouched", "state.json keeps up to 50 history entries", "backup + --stamp + restore"],
        foot_right="nothing is deleted without a trace",
    ),
}


def safety(lang="ru"):
    t = SAFE_TEXT[lang]
    img = background(); d = ImageDraw.Draw(img)
    topbar(d, [t["pill"]])
    kicker(d, 118, t["kicker"])
    d.text((64, 140), t["h1"], font=FD(56), fill=C["white"])
    d.text((64, 212), t["sub1"], font=FR(17.5), fill=C["muted"])
    d.text((64, 238), t["sub2"], font=FR(17.5), fill=C["muted"])

    cw = (W - 128 - 18) // 2
    ch = 212
    for i, (no, title, desc, foot, colkey, bg) in enumerate(t["cards"]):
        cx = 64 + (i % 2) * (cw + 18)
        cy = 290 + (i // 2) * (ch + 16)
        card(d, (cx, cy, cx + cw, cy + ch))
        d.rounded_rectangle((cx + 24, cy + 22, cx + 62, cy + 60), radius=11, fill=bg)
        d.text((cx + 43, cy + 40), no, font=FSB(13.5), fill=C[colkey], anchor="mm")
        d.text((cx + 24, cy + 72), title, font=FB(23), fill=C["white"])
        paragraph(d, cx + 24, cy + 108, desc, FR(14), C["muted"], cw - 48, 20)
        d.text((cx + 24, cy + ch - 28), foot, font=FM(13), fill=C["tx2"])

    sy = 290 + 2 * ch + 16 + 12
    card(d, (64, sy, W - 64, sy + 58), radius=14, fill=(20, 20, 19), outline=(46, 46, 44))
    st = t["strip"]
    strip = [
        [(st[0], FR(15), C["tx2"]), (st[1], FM(15), C["white"]), (st[2], FR(15), C["tx2"])],
        [(st[3], FR(15), C["tx2"])],
        [(st[4], FR(15), C["tx2"])],
        [(st[5], FB(15), C["green"])],
    ]
    x = 88
    for parts in strip:
        x = rich(d, x, sy + 19, parts) + 30

    footer(img, d, lang, right=t["foot_right"])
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
    save(icon(), "icon.png")
    for lang, suffix in (("ru", ""), ("en", "_en")):
        save(cover(lang), f"cover{suffix}.png")
        save(pipeline(lang), f"pipeline{suffix}.png")
        save(categories(lang), f"categories{suffix}.png")
        save(cli(lang), f"cli{suffix}.png")
        save(safety(lang), f"safety{suffix}.png")
