"""Suggest nonprofit FAQ entries from a typed question."""

from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


BASE_URL = "https://api.infrai.cc/v1"
# The same endpoint can be passed as base_url="https://api.infrai.cc/v1".
COLLECTION = "nonprofit-faq"


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"Infrai request failed ({status}): {code}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class FaqRequest:
    question: str
    top_k: int = 3


@dataclass(frozen=True)
class FaqSuggestion:
    question: str
    answer: str
    score: float
    category: str


FAQS = (
    {"id": "receipt", "question": "How do I get a donor receipt?", "answer": "Receipts are emailed after a donation is recorded.", "category": "donor receipts"},
    {"id": "volunteer", "question": "When should volunteers receive reminders?", "answer": "Send a reminder two days before the scheduled shift.", "category": "volunteer reminders"},
    {"id": "campaign", "question": "How do I report campaign results?", "answer": "Export the campaign totals and review donations by source.", "category": "campaign reporting"},
)


class InfraiClient:
    def __init__(self, api_key: str, base_url: str = "https://api.infrai.cc/v1") -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def _request(self, path: str, payload: dict[str, Any], method: str = "POST") -> dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        request = Request(
            f"{self.base_url}{path}",
            data=body,
            method=method,
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
        )
        for attempt in range(4):
            try:
                with urlopen(request, timeout=20) as response:
                    raw = response.read().decode("utf-8")
                    status = response.status
            except HTTPError as error:
                raw = error.read().decode("utf-8")
                status = error.code
            except URLError as error:
                raise RuntimeError(f"network request failed: {error.reason}") from error
            envelope = json.loads(raw)
            if not envelope.get("ok"):
                detail = envelope.get("error", {})
                code = detail.get("code", "REQUEST_REJECTED") if isinstance(detail, dict) else "REQUEST_REJECTED"
                if status == 429 and attempt < 3:
                    time.sleep(float(envelope.get("metadata", {}).get("retry_after", 2 ** attempt)))
                    continue
                raise InfraiError(code, detail, status)
            if status >= 500 and attempt < 3:
                time.sleep(2 ** attempt)
                continue
            return envelope
        raise RuntimeError("request retry limit reached")

    def embedding(self, text: str) -> list[float]:
        envelope = self._request("/embeddings", {"input": text, "model": "text-embedding-3-small"})
        return envelope["data"][0]["embedding"]

    def query(self, embedding: list[float], top_k: int) -> list[dict[str, Any]]:
        envelope = self._request("/vector/query", {"collection": COLLECTION, "embedding": embedding, "top_k": top_k, "filter": {}, "include_metadata": True})
        return envelope["data"].get("matches", envelope["data"])

    def rerank(self, question: str, candidates: list[str], top_k: int) -> list[int]:
        envelope = self._request("/ai/rerank", {"query": question, "candidates": candidates, "top_k": top_k, "model": "auto", "vendor": "qwen"})
        return [item["index"] for item in envelope["data"]]


def suggest(request: FaqRequest, client: InfraiClient) -> list[FaqSuggestion]:
    if not request.question.strip():
        raise ValueError("question must not be empty")
    embedding = client.embedding(request.question)
    matches = client.query(embedding, request.top_k)
    candidates = [match["metadata"]["question"] for match in matches]
    order = client.rerank(request.question, candidates, request.top_k)
    return [
        FaqSuggestion(
            question=matches[index]["metadata"]["question"],
            answer=matches[index]["metadata"]["answer"],
            score=float(matches[index].get("score", 0.0)),
            category=matches[index]["metadata"]["category"],
        )
        for index in order
    ]


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: python src/faq_suggester.py 'question'")
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        raise SystemExit("set INFRAI_API_KEY before running")
    result = suggest(FaqRequest(sys.argv[1]), InfraiClient(key))
    print(json.dumps([item.__dict__ for item in result], indent=2))


if __name__ == "__main__":
    main()
