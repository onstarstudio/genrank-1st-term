"""환경 설정과 서비스 상수.

API 키는 오직 환경변수 `GENRANK_API_KEY` 로만 받는다.
(코드·저장소·브라우저 어디에도 키를 적지 않는다. .env 파일도 커밋하지 않는다.)
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# --- GenRank API v2 ---
API_BASE = "https://www.genrank.com/api/v2"
SITE_URL = os.environ.get("SITE_URL", "https://example.github.io/genrank-1st-term").rstrip("/")
LANGUAGE = os.environ.get("GENRANK_LANGUAGE", "ko")

#: /categories/{key}/history 의 최대 보관 주(API 상한 104).
HISTORY_WEEKS = 104
#: 1·2위 격차(접전도)를 구하려면 2위 점수까지 필요하다 → top=3.
HISTORY_TOP = 3

#: 접전(박빙) 판정 기준: 1위 점수 대비 2위와의 격차가 이 값(%) 이하.
CLOSE_GAP_PCT = 10.0
#: 접전 목록에서 뺄 너무 작은 분야(질문 1개짜리 등) 기준.
MIN_QUESTIONS_FOR_CLOSE = 2
#: 접전 목록의 최소 브랜드 수.
MIN_BRANDS_FOR_CLOSE = 10

#: 대회 개발 트랙 키 한도(2027-01-19까지): 30/분, 1,000/일, 10,000/월.
#: 일요일(KST)은 주간 측정일이라 10/분, 100/일로 내려간다 → 수집은 월요일에.
DEFAULT_SPACING_SECONDS = 2.1   # 30/분에 맞춘 호출 간격

# --- 저장 경로 ---
DATA_DIR = Path(os.environ.get("GENRANK_DATA_DIR", ROOT / "data"))
DIST_DIR = ROOT / "dist"
TEMPLATES_DIR = ROOT / "templates"
STATIC_DIR = ROOT / "static"
FIXTURES_DIR = ROOT / "fixtures"

#: 카드(OG) 이미지 크기
CARD_OG_SIZE = (1200, 630)
CARD_PORTRAIT_SIZE = (1080, 1350)

#: 한글 글꼴 후보(서버 환경에 있는 것 아무거나).
SERIF_FONT_CANDIDATES = (
    "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf",
    "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.otf",
    str(ROOT / "assets" / "fonts" / "NotoSerifCJKkr-Regular.ttf"),
)
SANS_FONT_CANDIDATES = (
    "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf",
    "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf",
    str(ROOT / "assets" / "fonts" / "NotoSansCJKkr-Regular.ttf"),
)
SANS_BOLD_CANDIDATES = (
    "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Bold.ttf",
    "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Bold.otf",
    "/workspace/work/kdp-kfood/fonts/NanumGothic-Bold.ttf",
)


def api_key() -> str | None:
    """환경변수에서만 읽는다. 없으면 None."""
    key = os.environ.get("GENRANK_API_KEY", "").strip()
    return key or None


def genrank_site(language: str | None = None) -> str:
    """GenRank.com 공개 페이지의 언어 경로 접두(ko → ko-kr)."""
    lang = language or LANGUAGE
    prefix = {"ko": "ko-kr", "en": "en-us", "ja": "ja-jp"}.get(lang, "ko-kr")
    return f"https://www.genrank.com/{prefix}"


GENRANK_METHODOLOGY_URL = "https://www.genrank.com/methodology"


def genrank_category_url(key: str, language: str | None = None) -> str:
    """분야 현재 순위 원문(예: https://www.genrank.com/ko-kr/c/places-travel-beaches)."""
    return f"{genrank_site(language)}/c/{key}"


def genrank_week_category_url(week_start: str, key: str, language: str | None = None) -> str:
    """측정 주 에디션 원문(예: https://www.genrank.com/ko-kr/w/2026-52/c/places-travel-beaches).

    GenRank.com 이 '영구 주소'라고 부르는 주간 에디션 페이지다. 주차 라벨은
    `signal.week_label(week_start)` 로 계산한다(일요일 시작 주의 다음 날 월요일 ISO 주차).
    """
    from .signal import week_label
    label = week_label(week_start)
    return f"{genrank_site(language)}/w/{label}/c/{key}"


def genrank_entity_url(slug: str | None, language: str | None = None) -> str:
    """브랜드(엔티티) 원문(예: https://www.genrank.com/ko-kr/e/강릉-경포대해수욕장)."""
    from urllib.parse import quote
    if not slug:
        return f"{genrank_site(language)}/"
    return f"{genrank_site(language)}/e/{quote(str(slug))}"
