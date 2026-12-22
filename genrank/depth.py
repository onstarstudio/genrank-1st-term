"""history 깊이 자동 감지.

`/categories/{key}/history` 응답은 보관된 회차(edition)마다
`week_start` 와 `methodology_version` 을 준다. 여기서

1. 보관 회차 수(depth)를 세고,
2. 서로 비교할 수 있는 "연속 구간"을 최신 주에서 거꾸로 세고,
3. 그 길이로 화면 모드(full/basic/minimal/none)를 고른다.

비교 가능 규칙(GenRank API 문서):
- 같은 major 버전의 minor 변경은 비교 가능. major 가 바뀌면(3.x → 4.x) 끊긴다.
- 다만 changelog 2.9.4: 7.0 은 비교를 끊지 않는다 — 4.x·5.x·6.x 는 7.x 로 이어진다고 본다.
  "a later major number will again mean a break" → 8.x 부터는 끊김.
- methodology_version 이 null 인 회차(2026-10-18, 초기 부분 측정)는 버전을 알 수 없으므로
  연속 구간에서 제외한다(신규 서비스 초기 데이터이므로 깊이 계산에는 포함하되 비교는 안 함).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

#: 비교 가능 구간으로 묶는 예외(7.0 은 4~6 의 연속). 문서 2.9.4.
_CONTINUOUS_MAJORS = frozenset({4, 5, 6, 7})

#: 모드 경계: 비교 가능 회차 수
FULL_MIN = 4     # 임기·방어율·교체 통계 모두 가능
BASIC_MIN = 2    # '지난주 대비 교체'만 가능
MINIMAL = 1      # 이번 주 1위만 보여 준다


def era_of(version: str | None) -> str | None:
    """버전 문자열('7.2') → 비교 연대 키. 알 수 없으면 None."""
    if version is None:
        return None
    m = re.match(r"^\s*v?(\d+)", str(version))
    if not m:
        return None
    major = int(m.group(1))
    if major in _CONTINUOUS_MAJORS:
        return "era-4-7"
    return f"era-{major}"


@dataclass(frozen=True)
class DepthInfo:
    total_weeks: int                          # history.weeks 길이(보관 회차 수)
    comparable_weeks: tuple[str, ...]         # 비교 가능한 연속 구간, 오래된 순
    unversioned_weeks: tuple[str, ...]        # methodology_version 이 null 이라 제외한 회차
    break_weeks: tuple[str, ...]              # major 버전이 끊겨 제외한 회차
    latest_week: str | None                   # 보관 회차 중 가장 최근 주
    previous_week: str | None                 # 비교 가능 구간에서 직전 주
    mode: str                                 # full | basic | minimal | none
    truncated: bool = False                   # API 상한(104주)에 닿았는지
    notes: tuple[str, ...] = field(default_factory=tuple)
    disconnected_weeks: tuple[str, ...] = () # 같은 era 지만 버전 없는 주 등 ‘끊긴 자리’ 뒤라 제외

    @property
    def depth(self) -> int:
        """비교 가능한 회차 수 = 지금 화면이 근거로 삼는 '임기'의 최대 폭."""
        return len(self.comparable_weeks)

    def as_dict(self) -> dict:
        return {
            "total_weeks": self.total_weeks,
            "depth": self.depth,
            "comparable_weeks": list(self.comparable_weeks),
            "unversioned_weeks": list(self.unversioned_weeks),
            "break_weeks": list(self.break_weeks),
            "disconnected_weeks": list(self.disconnected_weeks),
            "latest_week": self.latest_week,
            "previous_week": self.previous_week,
            "mode": self.mode,
            "truncated": self.truncated,
            "notes": list(self.notes),
        }


def mode_for(depth: int) -> str:
    if depth >= FULL_MIN:
        return "full"
    if depth >= BASIC_MIN:
        return "basic"
    if depth >= MINIMAL:
        return "minimal"
    return "none"


def detect_depth(history: dict, *, max_weeks: int = 104) -> DepthInfo:
    """history 응답 하나에서 비교 가능 깊이를 판정한다.

    `history` 는 `/categories/{key}/history` 응답(또는 같은 모양의 dict).
    """
    weeks = list(history.get("weeks") or [])
    total = len(weeks)
    if total == 0:
        return DepthInfo(0, (), (), (), None, None, "none", False, ("보관 회차 없음",))

    latest_week = weeks[-1].get("week_start")

    # 최신 주에서 거꾸로: 버전이 있고 era 가 같은 동안만 비교 대상.
    comparable_rev: list[str] = []
    unversioned: list[str] = []
    breaks: list[str] = []
    disconnected: list[str] = []
    latest_era: str | None = None
    stopped = False   # 어떤 사유로든 연속 구간이 끊긴 뒤인가

    for w in reversed(weeks):
        ws = w.get("week_start")
        ver = w.get("methodology_version")
        era = era_of(ver)
        if era is None:
            unversioned.append(ws)
            stopped = True
            continue
        if latest_era is None and not stopped:
            latest_era = era
        if not stopped and era == latest_era:
            comparable_rev.append(ws)
            continue
        # 비교 구간 밖: 이유별로 나눠 기록
        stopped = True
        if era != latest_era:
            breaks.append(ws)
        else:
            disconnected.append(ws)

    comparable = tuple(reversed(comparable_rev))
    depth = len(comparable)
    mode = mode_for(depth)

    notes: list[str] = []
    if unversioned:
        notes.append(
            f"methodology_version 이 없는 {len(unversioned)}개 회차({unversioned[0]} 등)는 비교에서 제외"
        )
    if breaks:
        notes.append(f"major 버전이 바뀐 {len(breaks)}개 회차는 비교에서 제외")
    if disconnected:
        notes.append(f"끊긴 구간 뒤의 같은 버전 {len(disconnected)}개 회차는 비교에서 제외")
    truncated = total >= max_weeks
    if truncated:
        notes.append(f"보관 상한 {max_weeks}주에 닿음 — 임기가 그보다 길 수 있음")

    previous_week = comparable[-2] if depth >= 2 else None

    return DepthInfo(
        total_weeks=total,
        comparable_weeks=comparable,
        unversioned_weeks=tuple(reversed(unversioned)),
        break_weeks=tuple(reversed(breaks)),
        latest_week=latest_week,
        previous_week=previous_week,
        mode=mode,
        truncated=truncated,
        notes=tuple(notes),
        disconnected_weeks=tuple(reversed(disconnected)),
    )
