"""SNS 공유 카드 이미지 (Pillow).

세 종류:
- weekly   : "이번 주 왕좌 교체 N곳"      (홈 OG 이미지)
- category : "{분야} 1위 {브랜드} · N주째 집권"  (분야 페이지 OG 이미지)
- hof      : "최장 집권 TOP 5"             (명예의 전당 OG 이미지)

디자인: 신문 지면 느낌 — 종이색 바탕, 먹색 글자, 딥레드 강조, 얇은 괘선.
(보라·파랑 그라데이션, 이모지, 색 띠 카드, 유리 상자 같은 흔한 AI 디자인을 쓰지 않는다.)
"""
from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import config

# --- 색 ---------------------------------------------------------------------
PAPER = (246, 240, 227)
PAPER_DEEP = (233, 224, 205)
INK = (23, 19, 14)
MUTED = (107, 98, 83)
RULE = (209, 197, 173)
ACCENT = (140, 28, 19)      # 딥레드
BRASS = (138, 106, 31)


def _first_existing(paths) -> str | None:
    for p in paths:
        if p and os.path.exists(p):
            return p
    return None


_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    key = (kind, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    if kind == "serif":
        path = _first_existing(config.SERIF_FONT_CANDIDATES)
    elif kind == "bold":
        path = _first_existing(config.SANS_BOLD_CANDIDATES) or _first_existing(config.SANS_FONT_CANDIDATES)
    else:
        path = _first_existing(config.SANS_FONT_CANDIDATES)
    if not path:
        f = ImageFont.load_default()
    else:
        f = ImageFont.truetype(path, size)
    _FONT_CACHE[key] = f
    return f


def _wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_width: int) -> list[str]:
    """공백 우선, 한글은 글자 단위로 접는다."""
    if not text:
        return [""]
    words = text.split(" ")
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = w if not cur else cur + " " + w
        if draw.textlength(cand, font=fnt) <= max_width:
            cur = cand
            continue
        if cur:
            lines.append(cur)
            cur = ""
        if draw.textlength(w, font=fnt) <= max_width:
            cur = w
        else:  # 단어 하나가 너무 길면 글자로 자른다
            piece = ""
            for ch in w:
                if draw.textlength(piece + ch, font=fnt) <= max_width:
                    piece += ch
                else:
                    lines.append(piece)
                    piece = ch
            cur = piece
    if cur:
        lines.append(cur)
    return lines or [""]


def _bottom(d: ImageDraw.ImageDraw, xy, text: str, fnt, stroke: int = 0) -> int:
    """그린 글자의 실제 아래끝 y좌표(textbbox 기준)."""
    bb = d.textbbox(xy, text, font=fnt, stroke_width=stroke)
    return bb[3]


def _fit(draw, text: str, kind: str, max_size: int, min_size: int, max_width: int):
    """폭에 맞는 가장 큰 글꼴 크기."""
    size = max_size
    while size > min_size:
        f = font(kind, size)
        if draw.textlength(text, font=f) <= max_width:
            return f
        size -= 2
    return font(kind, min_size)


def _mmdd(week_start: str) -> str:
    return f"{int(week_start[5:7])}.{int(week_start[8:10])}"


def _footer(draw, w: int, h: int, week_start: str, extra: str = "") -> None:
    y = h - 52
    draw.line([(48, y - 14), (w - 48, y - 14)], fill=RULE, width=2)
    f = font("sans", 22)
    left = f"측정 주 {week_start} (일요일 시작 주)"
    if extra:
        left += f" · {extra}"
    draw.text((48, y), left, font=f, fill=MUTED)
    right = "출처: GenRank.com"
    tw = draw.textlength(right, font=font("sans", 24))
    draw.text((w - 48 - tw, y - 1), right, font=font("sans", 24), fill=INK)


def _masthead(draw, w: int) -> None:
    draw.text((48, 34), "1위의 임기", font=font("serif", 40), fill=INK, stroke_width=1, stroke_fill=INK)
    tag = "AI 6곳이 바꾼 마음, 1위는 얼마나 오래 버티나"
    f = font("sans", 20)
    tw = draw.textlength(tag, font=f)
    draw.text((w - 48 - tw, 48), tag, font=f, fill=MUTED)
    draw.line([(48, 96), (w - 48, 96)], fill=INK, width=3)


# --------------------------------------------------------------------------
# 1) 주간 카드 (이번 주 왕좌 교체)
# --------------------------------------------------------------------------
def make_weekly_card(digest, out_path: Path, *, size: tuple[int, int] = config.CARD_OG_SIZE) -> Path:
    w, h = size
    img = Image.new("RGB", (w, h), PAPER)
    d = ImageDraw.Draw(img)
    _masthead(d, w)

    portrait = h > w
    left_w = int(w * (0.52 if not portrait else 1.0))

    # 큰 숫자
    big = f"{len(digest.changed)}곳"
    f_big = _fit(d, big, "serif", 210 if not portrait else 250, 90, left_w - 96)
    y = 116
    d.text((48, y), "이번 주 왕좌 교체", font=font("sans", 30), fill=ACCENT)
    y = _bottom(d, (48, y), "이번 주 왕좌 교체", font("sans", 30)) + 2
    d.text((44, y), big, font=f_big, fill=ACCENT, stroke_width=2, stroke_fill=ACCENT)
    y = _bottom(d, (44, y), big, f_big, stroke=2) + 18
    sub = ""
    if digest.defense_rate is not None:
        sub = f"순위 있는 분야 {digest.with_current}곳 중 · 방어율 {digest.defense_rate:.1f}%".replace(".0%", "%")
    else:
        sub = f"순위 있는 분야 {digest.with_current}곳"
    d.text((48, y), sub, font=font("sans", 26), fill=INK)
    sub_bottom = _bottom(d, (48, y), sub, font("sans", 26))

    # 오른쪽(세로 카드에서는 아래): 교체 목록 상위 4
    rows = digest.changed[:4]
    if rows:
        x0 = 48 if portrait else int(w * 0.54) + 14
        y0 = (sub_bottom + 34) if portrait else 116
        col_w = (w - 48 - x0)
        d.text((x0, y0), "새로 오른 왕", font=font("sans", 24), fill=ACCENT)
        y = y0 + 44
        for c in rows:
            prev = c.previous_ruler_name or "-"
            new = c.current.leader_name if c.current else "-"
            cat = c.name
            f_cat = _fit(d, cat, "bold", 28, 18, col_w)
            d.text((x0, y), cat, font=f_cat, fill=INK)
            y += 34
            f_line = _fit(d, f"{prev} → {new}", "sans", 24, 16, col_w)
            d.text((x0, y), prev, font=f_line, fill=MUTED)
            wprev = d.textlength(prev, font=f_line)
            d.text((x0 + wprev + 8, y), "→", font=f_line, fill=MUTED)
            d.text((x0 + wprev + 8 + d.textlength("→", font=f_line) + 8, y), new, font=f_line, fill=ACCENT)
            y += 46
            if y > h - 110:
                break

    _footer(d, w, h, digest.week_start, f"방법론 v{digest.methodology_version or '-'}")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG")
    return out_path


# --------------------------------------------------------------------------
# 2) 분야 카드 (1위의 임기)
# --------------------------------------------------------------------------
def make_category_card(cat, out_path: Path, *, size: tuple[int, int] = config.CARD_OG_SIZE) -> Path:
    w, h = size
    img = Image.new("RGB", (w, h), PAPER)
    d = ImageDraw.Draw(img)
    _masthead(d, w)
    portrait = h > w
    maxw = w - 96

    d.text((48, 118), cat.name, font=_fit(d, cat.name, "sans", 34, 22, maxw), fill=MUTED)

    leader = cat.current.leader_name if cat.current else "-"
    f_name = _fit(d, leader, "serif", 108 if not portrait else 128, 44, maxw)
    y = 162
    d.text((44, y), leader, font=f_name, fill=INK, stroke_width=2, stroke_fill=INK)
    y = _bottom(d, (44, y), leader, f_name, stroke=2) + 10

    reign_txt = f"{cat.reign_weeks}주째 1위" if cat.reign_weeks else "-"
    f_reign = _fit(d, reign_txt, "serif", 96 if not portrait else 120, 44, maxw)
    d.text((44, y), reign_txt, font=f_reign, fill=ACCENT, stroke_width=2, stroke_fill=ACCENT)
    y = _bottom(d, (44, y), reign_txt, f_reign, stroke=2) + 16

    bits = []
    if cat.gap_pct is not None and cat.current and cat.current.runner_up_name:
        bits.append(f"2위 {cat.current.runner_up_name}와 격차 {cat.gap_pct:.1f}%")
    if cat.defense_rate is not None:
        bits.append(f"왕좌 방어율 {cat.defense_rate:.0f}%")
    d.text((48, y), " · ".join(bits), font=_fit(d, " · ".join(bits), "sans", 27, 18, maxw), fill=INK)
    y += 52

    # 임기 띠: 비교 가능 회차마다 1칸, 지금 1위가 이긴 칸은 딥레드
    tl = cat.timeline
    if tl and y < h - 120:
        n = len(tl)
        gap_px = 6
        cell = min(int((w - 96 - gap_px * (n - 1)) / max(n, 1)), 92)
        if cell >= 16:
            x = 48
            cur_id = cat.current.leader_id if cat.current else None
            for wp in tl:
                col = ACCENT if (wp.leader_id is not None and wp.leader_id == cur_id) else PAPER_DEEP
                d.rectangle([x, y, x + cell, y + 34], fill=col, outline=RULE, width=1)
                x += cell + gap_px
            # 시작·끝 주 라벨
            d.text((48, y + 42), _mmdd(tl[0].week_start), font=font("sans", 18), fill=MUTED)
            last = _mmdd(tl[-1].week_start)
            tw = d.textlength(last, font=font("sans", 18))
            d.text((w - 48 - tw, y + 42), last, font=font("sans", 18), fill=MUTED)

    last_wp = cat.timeline[-1] if cat.timeline else None
    _footer(d, w, h,
            last_wp.week_start if last_wp else "",
            f"방법론 v{(last_wp.methodology_version if last_wp else None) or '-'}")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG")
    return out_path


# --------------------------------------------------------------------------
# 3) 명예의 전당 카드 (최장 집권 TOP 5)
# --------------------------------------------------------------------------
def make_hof_card(digest, out_path: Path, *, size: tuple[int, int] = config.CARD_OG_SIZE, top: int = 5) -> Path:
    w, h = size
    img = Image.new("RGB", (w, h), PAPER)
    d = ImageDraw.Draw(img)
    _masthead(d, w)
    portrait = h > w

    d.text((48, 112), "최장 집권 왕좌", font=font("serif", 46), fill=INK, stroke_width=1, stroke_fill=INK)
    sub = f"{digest.week_start} 주 기준 · 순위 있는 분야 {digest.with_current}곳"
    d.text((48, 178), sub, font=font("sans", 22), fill=MUTED)

    rows = digest.hall_of_fame[:top]
    y = 224
    for i, c in enumerate(rows, 1):
        nm = c.current.leader_name if c.current else "-"
        d.text((48, y + 4), f"{i}", font=font("serif", 38), fill=ACCENT, stroke_width=1, stroke_fill=ACCENT)
        d.text((96, y + 4), f"{c.reign_weeks}주", font=font("serif", 38), fill=ACCENT, stroke_width=1, stroke_fill=ACCENT)
        f_nm = _fit(d, nm, "serif", 36, 22, int(w * 0.33))
        d.text((208, y + 6), nm, font=f_nm, fill=INK, stroke_width=1, stroke_fill=INK)
        where = f"{c.name}" + (f" · 방어율 {c.defense_rate:.0f}%" if c.defense_rate is not None else "")
        f_w = _fit(d, where, "sans", 22, 14, int(w * 0.36))
        d.text((w - 48 - d.textlength(where, font=f_w), y + 14), where, font=f_w, fill=MUTED)
        y += 62
        if y > h - 110:
            break

    _footer(d, w, h, digest.week_start, f"방법론 v{digest.methodology_version or '-'}")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG")
    return out_path
