"""Bounded, opt-in LLM advisor. Never a proof or publication authority.

The key is read only in memory from an environment variable or operator-provided local file.
Only selected public literature metadata is sent. Calls have hard input/output budgets,
timeouts, one retry, content-hash cache and deterministic no-network fallback. Suggestions
are private drafts requiring deterministic extraction, provenance checks and human review.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

DEFAULT_ENDPOINT = "https://api.deepseek.com/chat/completions"
DEFAULT_MODEL = "deepseek-chat"
DEFAULT_CACHE = Path("llm-cache.local.json")


@dataclass(frozen=True)
class LLMBudget:
    max_calls: int = 1
    max_input_chars: int = 4200
    max_tokens: int = 280
    timeout_seconds: float = 35.0
    retries: int = 1


def _key_from(key_file: Optional[Path]) -> str:
    value = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if value:
        return value
    if key_file:
        raw = Path(key_file).read_text(encoding="utf-8").strip()
        if raw.startswith("sk-"):
            return raw.splitlines()[0].strip()
        for line in raw.splitlines():
            if "=" in line and line.split("=", 1)[1].strip().startswith("sk-"):
                return line.split("=", 1)[1].strip()
    return ""


def build_public_batch(papers: list[dict[str, Any]], max_records: int = 3, max_input_chars: int = 4200) -> list[dict[str, str]]:
    """Minimise upload: public titles + short abstract excerpts only, no workspace claims."""
    batch = []
    for paper in papers:
        if paper.get("source") not in ("pubmed", "europepmc", "crossref"):
            continue
        item = {"paper_id": str(paper.get("id")), "pmid": str(paper.get("pmid") or ""), "title": str(paper.get("title") or "")[:280], "abstract_excerpt": str(paper.get("abstract") or "")[:900]}
        probe = json.dumps(batch + [item], ensure_ascii=False)
        if len(probe) > max_input_chars:
            break
        batch.append(item)
        if len(batch) >= max_records:
            break
    return batch


def _user_prompt(batch: list[dict[str, str]]) -> str:
    return (
        "You are a conservative biology curation assistant. Read ONLY the public excerpts below. "
        "Return strict JSON {\"suggestions\":[{\"paper_id\":\"...\",\"subject\":\"...\",\"relation\":\"activates|inhibits|associates|other\",\"object\":\"...\",\"quote\":\"exact short excerpt\",\"reason\":\"why\",\"uncertain\":true}]} with at most 3 suggestions. "
        "Do not infer directions not explicit in the excerpt. If none are clear return an empty list. Never claim empirical truth or novelty. Data:\n" + json.dumps(batch, ensure_ascii=False)
    )


def _post_json(url: str, headers: dict[str, str], payload: dict[str, Any], timeout: float) -> dict[str, Any]:
    request = urllib.request.Request(url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def advise(
    papers: list[dict[str, Any]],
    *,
    key_file: Optional[Path] = None,
    model: str = DEFAULT_MODEL,
    endpoint: str = DEFAULT_ENDPOINT,
    budget: LLMBudget = LLMBudget(),
    cache_path: Path = DEFAULT_CACHE,
    transporter: Callable[[str, dict[str, str], dict[str, Any], float], dict[str, Any]] = _post_json,
) -> dict[str, Any]:
    batch = build_public_batch(papers, max_input_chars=budget.max_input_chars)
    if not batch:
        return {"status": "skipped", "reason": "no public literature batch", "suggestions": [], "model_calls": 0}
    messages = [
        {"role": "system", "content": "You suggest only verification leads from supplied public text; you are not an authority."},
        {"role": "user", "content": _user_prompt(batch)},
    ]
    payload = {"model": model, "messages": messages, "temperature": 0, "max_tokens": budget.max_tokens, "response_format": {"type": "json_object"}}
    digest = hashlib.sha256(json.dumps({"endpoint": endpoint, "payload": payload}, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    cache: dict[str, Any] = {}
    if cache_path.exists():
        try:
            cache = json.loads(cache_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            cache = {}
    if digest in cache:
        cached = dict(cache[digest]); cached["cache_hit"] = True; cached["model_calls"] = 0
        return cached
    key = _key_from(key_file)
    if not key:
        return {"status": "fallback", "reason": "no local API key; deterministic baseline remains active", "suggestions": [], "model_calls": 0}
    if budget.max_calls < 1:
        return {"status": "fallback", "reason": "call budget exhausted", "suggestions": [], "model_calls": 0}
    attempts = 0
    error = ""
    for attempt in range(min(max(1, budget.retries + 1), budget.max_calls)):
        attempts += 1
        try:
            response = transporter(endpoint, {"Authorization": "Bearer " + key, "Content-Type": "application/json"}, payload, budget.timeout_seconds)
            content = response["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            result = {
                "status": "suggested", "provider": "deepseek", "model": model, "source": "llm_unverified_suggestion",
                "input_paper_ids": [item["paper_id"] for item in batch], "suggestions": parsed.get("suggestions", [])[:3],
                "usage": response.get("usage", {}), "model_calls": attempts, "cache_hit": False,
                "warning": "Private LLM suggestion only. Not verified evidence, not a Lean result, never auto-published.",
            }
            cache[digest] = result
            try:
                cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
            except OSError:
                pass
            return result
        except Exception as exc:
            error = type(exc).__name__
    return {"status": "fallback", "reason": "LLM request failed: " + error + "; deterministic baseline remains active", "suggestions": [], "model_calls": attempts, "input_paper_ids": [item["paper_id"] for item in batch]}


__all__ = ["DEFAULT_CACHE", "DEFAULT_ENDPOINT", "DEFAULT_MODEL", "LLMBudget", "advise", "build_public_batch"]
