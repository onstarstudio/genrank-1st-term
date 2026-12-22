"""GenRank API v2 → 내부 스냅샷 모델 변환(어댑터).

- API 응답 원본(dict)을 그대로 받아 `SnapshotData` 로 정규화한다.
- 스냅샷은 주(week_start)마다 `data/snapshots/{language}/{week_start}/` 에 저장한다.
  (원본 응답은 공개 저장소에 커밋하지 않는다 — .gitignore)
- Mock 모드(`genrank.mock`)도 같은 모양의 가짜 응답을 만들어 같은 정규화를 탄다.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from . import config
from .client import GenRankClient


# --------------------------------------------------------------------------
# 정규화 모델
# --------------------------------------------------------------------------
@dataclass
class CategoryData:
    key: str
    name: str
    name_en: str | None
    name_ja: str | None
    level: int
    parent_key: str | None
    questions: int
    regional_questions: int
    brands: int
    ancestors: tuple[str, ...]          # 루트 → 직계 부모
    is_leaf: bool                        # 자식 카테고리가 없는 말단 분야
    leaders: list[dict] = field(default_factory=list)   # 현재 상위 3 [{id,slug,name,score}]
    weeks: list[dict] = field(default_factory=list)     # [{week_start, methodology_version}]
    entities: list[dict] = field(default_factory=list)  # [{id,slug,name,current_rank}]
    points: list[dict] = field(default_factory=list)    # [{week_start,entity_id,rank,score}]


@dataclass
class SnapshotData:
    language: str
    week_start: str
    previous_week: str | None
    methodology_version: str | None
    completed_at: str | None
    generated_at: str | None
    source: str                                  # "api" | "mock"
    categories: list[CategoryData]               # 순위가 있는 분야(brands>0)
    runs: list[dict] = field(default_factory=list)
    category_total_all: int = 0                  # 전체 카테고리(순위 없는 것 포함)
    notes: list[str] = field(default_factory=list)

    def ranked_categories(self) -> list[CategoryData]:
        return self.categories


# --------------------------------------------------------------------------
# 응답 → 모델
# --------------------------------------------------------------------------
def apply_ancestors(all_categories: Iterable[dict]) -> tuple[dict[str, tuple[str, ...]], set[str]]:
    """전체 카테고리(622개)에서 각 key 의 조상 경로와 '자식이 있는 key' 집합을 만든다."""
    by_key = {c["key"]: c for c in all_categories}
    children_of: set[str] = {c["parent_key"] for c in all_categories if c.get("parent_key")}
    ancestors: dict[str, tuple[str, ...]] = {}

    def walk(key: str) -> tuple[str, ...]:
        if key in ancestors:
            return ancestors[key]
        parent = by_key.get(key, {}).get("parent_key")
        if not parent or parent not in by_key:
            ancestors[key] = ()
        else:
            ancestors[key] = walk(parent) + (parent,)
        return ancestors[key]

    for k in by_key:
        walk(k)
    return ancestors, children_of


def normalize_categories(categories_body: dict) -> tuple[list[dict], dict[str, tuple[str, ...]], set[str]]:
    """`/categories` 응답 → (순위 있는 분야 목록(brands>0), 조상맵, 자식있는 key)."""
    all_cats = categories_body.get("categories") or []
    ancestors, parents = apply_ancestors(all_cats)
    ranked = [c for c in all_cats if (c.get("brands") or 0) > 0]
    return ranked, ancestors, parents


def category_from_raw(
    raw: dict,
    *,
    ancestors: dict[str, tuple[str, ...]],
    parents: set[str],
    history: dict | None,
) -> CategoryData:
    history = history or {}
    return CategoryData(
        key=raw["key"],
        name=raw.get("name_ko") or raw.get("name_en") or raw["key"],
        name_en=raw.get("name_en"),
        name_ja=raw.get("name_ja"),
        level=int(raw.get("level") or 0),
        parent_key=raw.get("parent_key"),
        questions=int(raw.get("questions") or 0),
        regional_questions=int(raw.get("regional_questions") or 0),
        brands=int(raw.get("brands") or 0),
        ancestors=ancestors.get(raw["key"], ()),
        is_leaf=raw["key"] not in parents,
        leaders=list(raw.get("leaders") or []),
        weeks=list(history.get("weeks") or []),
        entities=list(history.get("entities") or []),
        points=list(history.get("points") or []),
    )


def snapshot_from_payloads(
    *,
    language: str,
    week_start: str,
    categories_body: dict,
    histories: dict[str, dict],
    runs_body: dict | None = None,
    source: str = "api",
) -> SnapshotData:
    """API 원본 응답들(또는 같은 모양의 mock)을 SnapshotData 로 묶는다."""
    ranked, ancestors, parents = normalize_categories(categories_body)
    cats: list[CategoryData] = []
    for raw in ranked:
        cats.append(
            category_from_raw(
                raw,
                ancestors=ancestors,
                parents=parents,
                history=histories.get(raw["key"]),
            )
        )

    runs = list((runs_body or {}).get("runs") or [])
    # 해당 주의 완료 실행(가장 늦게 끝난 것)
    same_week = [
        r for r in runs
        if r.get("week_start") == week_start and r.get("scope") == "national"
        and r.get("status") == "completed" and r.get("language") in (language, None)
    ]
    same_week.sort(key=lambda r: r.get("completed_at") or "")
    completed_at = same_week[-1].get("completed_at") if same_week else None
    methodology_version = (same_week[-1] if same_week else {}).get("methodology_version")
    if not methodology_version:
        # 응답 meta 또는 history 의 최신 버전에서 보충
        for h in histories.values():
            for w in reversed(h.get("weeks") or []):
                if w.get("methodology_version"):
                    methodology_version = w["methodology_version"]
                    break
            if methodology_version:
                break

    completed_weeks = sorted({
        r["week_start"] for r in runs
        if r.get("scope") == "national" and r.get("status") == "completed"
        and r.get("language") in (language, None) and r.get("week_start")
    })
    previous_week = None
    if week_start in completed_weeks:
        i = completed_weeks.index(week_start)
        if i > 0:
            previous_week = completed_weeks[i - 1]

    generated_at = (categories_body.get("meta") or {}).get("generated_at")
    notes: list[str] = []
    running = [r for r in runs if r.get("status") == "running" and r.get("scope") == "national"]
    if running:
        notes.append(f"이번 주 측정 실행이 진행 중: {running[0].get('week_start')}")

    return SnapshotData(
        language=language,
        week_start=week_start,
        previous_week=previous_week,
        methodology_version=methodology_version,
        completed_at=completed_at,
        generated_at=generated_at,
        source=source,
        categories=cats,
        runs=runs,
        category_total_all=len((categories_body.get("categories") or [])),
        notes=notes,
    )


# --------------------------------------------------------------------------
# 스냅샷 디스크 입출력
# --------------------------------------------------------------------------
def snapshot_dir(language: str, week_start: str, data_dir: Path | None = None) -> Path:
    base = data_dir or config.DATA_DIR
    return Path(base) / "snapshots" / language / week_start


def save_snapshot_manifest(path: Path, manifest: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")


def load_snapshot(snap_dir: Path) -> SnapshotData:
    """디스크의 스냅샷 폴더(원본 응답들)를 SnapshotData 로 읽는다."""
    snap_dir = Path(snap_dir)
    manifest = json.loads((snap_dir / "manifest.json").read_text(encoding="utf-8"))
    categories_body = json.loads((snap_dir / "categories.json").read_text(encoding="utf-8"))
    runs_body = {}
    runs_file = snap_dir / "runs.json"
    if runs_file.exists():
        runs_body = json.loads(runs_file.read_text(encoding="utf-8"))

    histories: dict[str, dict] = {}
    hist_dir = snap_dir / "histories"
    if hist_dir.exists():
        for f in hist_dir.glob("*.json"):
            try:
                histories[f.stem] = json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                continue

    snap = snapshot_from_payloads(
        language=manifest.get("language", config.LANGUAGE),
        week_start=manifest["week_start"],
        categories_body=categories_body,
        histories=histories,
        runs_body=runs_body,
        source=manifest.get("source", "api"),
    )
    if manifest.get("completed_at") and not snap.completed_at:
        snap.completed_at = manifest["completed_at"]
    snap.generated_at = snap.generated_at or manifest.get("fetched_at")
    return snap


# --------------------------------------------------------------------------
# API 읽기 (얇은 래퍼)
# --------------------------------------------------------------------------
def fetch_runs(client: GenRankClient, *, language: str = "ko", weeks: int = 26) -> dict:
    r = client.get("runs", {"language": language, "weeks": weeks})
    return r.data or {}


def fetch_categories(client: GenRankClient, *, language: str = "ko", limit: int = 1000) -> dict:
    r = client.get("categories", {"language": language, "limit": limit})
    return r.data or {}


def fetch_history(
    client: GenRankClient,
    key: str,
    *,
    language: str = "ko",
    weeks: int = config.HISTORY_WEEKS,
    top: int = config.HISTORY_TOP,
) -> dict:
    r = client.get(f"categories/{key}/history", {"language": language, "weeks": weeks, "top": top})
    return r.data or {}


def latest_completed_national(runs_body: dict, *, language: str = "ko") -> dict | None:
    """가장 최근의 'completed' 국내(national) 실행."""
    runs = [
        r for r in (runs_body.get("runs") or [])
        if r.get("scope") == "national" and r.get("status") == "completed"
        and r.get("language") in (language, None) and r.get("week_start")
    ]
    if not runs:
        return None
    return max(runs, key=lambda r: (r["week_start"], r.get("completed_at") or ""))


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
