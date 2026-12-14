"""Thin TinyFish REST client with caching, timeouts, retries and an Agent budget.

Search and Fetch are free within the daily allowance; Agent runs spend wallet
credits, so every Agent call goes through a per-session budget.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path

import httpx

SEARCH_URL = "https://api.search.tinyfish.ai"
FETCH_URL = "https://api.fetch.tinyfish.ai"
AGENT_URL = "https://agent.tinyfish.ai/v1/automation/run"

CACHE_DIR = Path(os.getenv("CACHE_DIR", ".cache"))
CACHE_TTL_S = int(os.getenv("CACHE_TTL_SECONDS", "3600"))
TRANSIENT = {429, 500, 502, 503, 504}


class TinyFishError(Exception):
    pass


class BudgetExceeded(TinyFishError):
    pass


class TinyFish:
    def __init__(self, api_key: str | None = None, max_agent_runs: int = 5,
                 use_disk_cache: bool = True):
        self.api_key = api_key or os.getenv("TINYFISH_API_KEY", "")
        if not self.api_key:
            raise TinyFishError("TINYFISH_API_KEY is not set. Add it to .env")
        self.max_agent_runs = max_agent_runs
        self.agent_runs_used = 0
        self.calls = {"search": 0, "fetch": 0, "agent": 0, "cache_hits": 0}
        self._lock = threading.Lock()
        self._mem: dict[str, dict] = {}
        self.use_disk_cache = use_disk_cache
        if use_disk_cache:
            CACHE_DIR.mkdir(exist_ok=True)

    # ---------- cache ----------
    def _key(self, kind: str, payload: dict) -> str:
        raw = kind + json.dumps(payload, sort_keys=True)
        return hashlib.sha256(raw.encode()).hexdigest()[:32]

    def _cache_get(self, key: str):
        if key in self._mem:
            return self._mem[key]
        if self.use_disk_cache:
            p = CACHE_DIR / f"{key}.json"
            if p.exists() and time.time() - p.stat().st_mtime < CACHE_TTL_S:
                data = json.loads(p.read_text())
                self._mem[key] = data
                return data
        return None

    def _cache_put(self, key: str, data: dict):
        self._mem[key] = data
        if self.use_disk_cache:
            (CACHE_DIR / f"{key}.json").write_text(json.dumps(data))

    # ---------- http ----------
    def _request(self, method: str, url: str, *, timeout: float, retries: int = 2,
                 **kw) -> dict:
        headers = {"X-API-Key": self.api_key, "Content-Type": "application/json"}
        last = None
        for attempt in range(retries + 1):
            try:
                r = httpx.request(method, url, headers=headers, timeout=timeout, **kw)
                if r.status_code in TRANSIENT and attempt < retries:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                if r.status_code == 402:
                    raise TinyFishError("TinyFish: insufficient credits (402)")
                if r.status_code == 401:
                    raise TinyFishError("TinyFish: invalid API key (401)")
                r.raise_for_status()
                return r.json()
            except (httpx.TimeoutException, httpx.TransportError) as e:
                last = e
                if attempt < retries:
                    time.sleep(1.5 * (attempt + 1))
                    continue
            except httpx.HTTPStatusError as e:
                raise TinyFishError(f"HTTP {e.response.status_code}: {e.response.text[:200]}")
        raise TinyFishError(f"Network failure: {last}")

    # ---------- public API ----------
    def search(self, query: str, location: str = "IN", page: int = 0) -> list[dict]:
        params = {"query": query, "location": location, "page": page}
        key = self._key("search", params)
        if (c := self._cache_get(key)) is not None:
            with self._lock:
                self.calls["cache_hits"] += 1
            return c["results"]
        data = self._request("GET", SEARCH_URL, params=params, timeout=30)
        with self._lock:
            self.calls["search"] += 1
        self._cache_put(key, {"results": data.get("results", [])})
        return data.get("results", [])

    def fetch(self, urls: list[str], links: bool = False, use_cache: bool = True
              ) -> tuple[list[dict], list[dict]]:
        """Returns (results, errors). Batches up to 10 URLs per call."""
        results, errors, todo = [], [], []
        for u in urls:
            key = self._key("fetch", {"url": u, "links": links})
            c = self._cache_get(key) if use_cache else None
            if c is not None:
                results.append(c)
                with self._lock:
                    self.calls["cache_hits"] += 1
            else:
                todo.append(u)
        for i in range(0, len(todo), 10):
            chunk = todo[i:i + 10]
            body = {"urls": chunk, "format": "markdown", "links": links,
                    "per_url_timeout_ms": 45000}
            try:
                data = self._request("POST", FETCH_URL, json=body, timeout=150)
            except TinyFishError as e:
                errors += [{"url": u, "error": str(e)} for u in chunk]
                continue
            with self._lock:
                self.calls["fetch"] += 1
            for res in data.get("results", []) or []:
                self._cache_put(self._key("fetch", {"url": res.get("url"), "links": links}), res)
                results.append(res)
            errors += data.get("errors", []) or []
        return results, errors

    def agent(self, url: str, goal: str, output_schema: dict | None = None,
              stealth: bool = False, max_steps: int = 40) -> dict:
        payload = {"url": url, "goal": goal}
        if output_schema:
            payload["output_schema"] = output_schema
        if stealth:
            payload["browser_profile"] = "stealth"
        payload["agent_config"] = {"max_steps": max_steps}
        key = self._key("agent", payload)
        if (c := self._cache_get(key)) is not None:
            with self._lock:
                self.calls["cache_hits"] += 1
            return c
        with self._lock:
            if self.agent_runs_used >= self.max_agent_runs:
                raise BudgetExceeded(f"Agent budget of {self.max_agent_runs} runs reached")
            self.agent_runs_used += 1
            self.calls["agent"] += 1
        data = self._request("POST", AGENT_URL, json=payload, timeout=240, retries=0)
        status = (data.get("status") or "").upper()
        if status and status != "COMPLETED":
            err = (data.get("error") or {}).get("message") if isinstance(data.get("error"), dict) else data.get("error")
            raise TinyFishError(f"Agent run {status}: {err}")
        result = data.get("result")
        if isinstance(result, str):
            try:
                result = json.loads(result)
            except json.JSONDecodeError:
                result = {"raw": result}
        out = {"result": result or {}}
        self._cache_put(key, out)
        return out
