"""GenRank.com API v2 HTTP 클라이언트 (읽기 전용).

- 인증: `Authorization: Bearer $GENRANK_API_KEY` (키는 로그·예외 메시지에 찍지 않는다)
- 호출 간격을 지켜 429(RATE_LIMITED)를 피하고, 429/503 이 오면 Retry-After 만큼 쉰다.
- ETag 를 넘겨 주면 변한 게 없을 때 304(본문 없음)를 받아 호출을 아낀다.
- 응답 헤더의 X-RateLimit-*, X-Quota-* 를 `last_quota` 에 남긴다.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable

import requests

from . import config


class GenRankError(RuntimeError):
    """API 가 2xx/304 가 아닌 응답을 준 경우."""

    def __init__(self, status: int, code: str | None, message: str, retry_after: float | None = None):
        self.status = status
        self.code = code
        self.message = message
        self.retry_after = retry_after
        super().__init__(f"[{status} {code}] {message}")

    @property
    def quota_exceeded(self) -> bool:
        return self.code in ("QUOTA_EXCEEDED", "RATE_LIMITED")


@dataclass
class ApiResponse:
    status: int
    data: dict | None            # 304 이면 None
    etag: str | None = None
    not_modified: bool = False
    quota: dict = field(default_factory=dict)


class GenRankClient:
    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str = config.API_BASE,
        min_interval: float = config.DEFAULT_SPACING_SECONDS,
        timeout: float = 40.0,
        max_retries: int = 4,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        session: requests.Session | None = None,
    ):
        key = api_key if api_key is not None else config.api_key()
        if not key:
            raise GenRankError(0, "NO_KEY", "환경변수 GENRANK_API_KEY 가 없습니다. 서버 환경변수로만 넣어 주세요.")
        self._api_key = key
        self.base_url = base_url.rstrip("/")
        self.min_interval = min_interval
        self.timeout = timeout
        self.max_retries = max_retries
        self._sleep = sleep
        self._clock = clock
        self._last_call = 0.0
        self._session = session or requests.Session()
        self.last_quota: dict[str, Any] = {}
        self.request_count = 0

    # -- 내부 -------------------------------------------------------------
    def _pace(self) -> None:
        """직전 호출로부터 min_interval 초가 지나도록 기다린다."""
        if self.min_interval <= 0:
            return
        wait = self.min_interval - (self._clock() - self._last_call)
        if wait > 0:
            self._sleep(wait)

    @staticmethod
    def _quota_from_headers(h: requests.structures.CaseInsensitiveDict) -> dict:
        def _int(name: str) -> int | None:
            v = h.get(name)
            try:
                return int(v) if v is not None else None
            except ValueError:
                return None
        return {
            "limit_per_minute": _int("X-RateLimit-Limit"),
            "remaining_minute": _int("X-RateLimit-Remaining"),
            "quota_day_limit": _int("X-Quota-Limit"),
            "quota_day_remaining": _int("X-Quota-Remaining"),
            "quota_month_limit": _int("X-Quota-Month-Limit"),
            "quota_month_remaining": _int("X-Quota-Month-Remaining"),
            "stale": h.get("X-GenRank-Stale"),
        }

    # -- 공개 -------------------------------------------------------------
    def get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        *,
        if_none_match: str | None = None,
    ) -> ApiResponse:
        """GET 한 번. 429/503 은 Retry-After 만큼 쉬고 재시도한다."""
        url = f"{self.base_url}/{path.lstrip('/')}"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Accept": "application/json",
        }
        if if_none_match:
            headers["If-None-Match"] = if_none_match

        attempt = 0
        while True:
            attempt += 1
            self._pace()
            try:
                resp = self._session.get(url, params=params, headers=headers, timeout=self.timeout)
            except requests.RequestException as exc:  # 네트워크 오류는 한 번 쉬고 재시도
                if attempt > self.max_retries:
                    raise GenRankError(0, "NETWORK", f"요청 실패: {type(exc).__name__}") from None
                self._sleep(2.0 * attempt)
                continue
            finally:
                self._last_call = self._clock()
                self.request_count += 1

            self.last_quota = self._quota_from_headers(resp.headers)

            if resp.status_code == 304:
                return ApiResponse(304, None, resp.headers.get("ETag"), True, self.last_quota)

            if resp.status_code == 200:
                try:
                    body = resp.json()
                except ValueError:
                    raise GenRankError(200, "BAD_JSON", "JSON 이 아닌 응답") from None
                return ApiResponse(200, body, resp.headers.get("ETag"), False, self.last_quota)

            # 오류 응답
            try:
                err = resp.json()
            except ValueError:
                err = {}
            code = err.get("code") or err.get("errorCode")
            message = err.get("error") or resp.text[:200]
            retry_after = None
            if "retry_after_seconds" in err:
                try:
                    retry_after = float(err["retry_after_seconds"])
                except (TypeError, ValueError):
                    retry_after = None
            if retry_after is None and resp.headers.get("Retry-After"):
                try:
                    retry_after = float(resp.headers["Retry-After"])
                except ValueError:
                    retry_after = None

            retryable = resp.status_code in (429, 503) or resp.status_code >= 500
            if retryable and attempt <= self.max_retries:
                # 429: Retry-After 초 만큼(최대 90초) 쉰다. 그 사이 한도 창이 넘어간다.
                wait = retry_after if retry_after is not None else 5.0 * attempt
                wait = max(1.0, min(float(wait), 90.0))
                self._sleep(wait)
                continue

            raise GenRankError(resp.status_code, code, str(message), retry_after)
