from __future__ import annotations

import json
import time
from typing import Callable

from openai import OpenAI

from app.rag.service import RagAnswer
from app.usage import UsageRecord


SYSTEM_PROMPT = """你是清华大学软件学院网站的检索增强问答助手。
只能根据给定来源回答。证据不足时，明确说明索引语料中没有足够证据。
回答应与用户问题语言一致，尽量给出精确日期、人物、机构、奖项、地点或数量。
每个答案必须引用来源。"""


def build_context(contexts) -> str:
    blocks = []
    for index, context in enumerate(contexts, start=1):
        blocks.append(
            f"[{index}] 标题: {context.title}\n"
            f"URL: {context.url}\n"
            f"日期: {getattr(context, 'published_date', None) or '未知'}\n"
            f"内容: {context.text}"
        )
    return "\n\n".join(blocks)


class OpenAIChatGenerator:
    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        reasoning_effort: str = "",
        usage_recorder: Callable[[UsageRecord], None] | None = None,
    ):
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model
        self.reasoning_effort = reasoning_effort
        self.usage_recorder = usage_recorder

    def _emit_usage(
        self,
        *,
        provider: str,
        status: str,
        prompt_tokens: int | None,
        completion_tokens: int | None,
        total_tokens: int | None,
        latency_ms: int | None,
        error_message: str | None,
    ) -> None:
        if self.usage_recorder is None:
            return
        self.usage_recorder(
            UsageRecord(
                provider=provider,
                model=self.model,
                status=status,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                latency_ms=latency_ms,
                error_message=error_message,
            )
        )

    def generate(self, question: str, contexts) -> RagAnswer:
        start = time.perf_counter()
        payload = {
            "model": self.model,
            "temperature": 0.1,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        "请基于以下来源回答问题，并返回 JSON："
                        '{"answer": "...", "citations": [{"title": "...", "url": "..."}]}\n\n'
                        f"来源:\n{build_context(contexts)}\n\n问题: {question}"
                    ),
                },
            ],
        }
        if self.reasoning_effort:
            payload["reasoning_effort"] = self.reasoning_effort
        try:
            response = self.client.chat.completions.create(**payload)
        except Exception as exc:
            answer = ExtractiveGenerator().generate(question, contexts)
            self._emit_usage(
                provider="openai_compatible",
                status="fallback",
                prompt_tokens=None,
                completion_tokens=None,
                total_tokens=None,
                latency_ms=round((time.perf_counter() - start) * 1000),
                error_message=str(exc),
            )
            return answer
        content = response.choices[0].message.content or "{}"
        try:
            payload = json.loads(content)
        except json.JSONDecodeError:
            payload = {
                "answer": content,
                "citations": [{"title": item.title, "url": item.url} for item in contexts[:2]],
            }
        usage = getattr(response, "usage", None)
        self._emit_usage(
            provider="openai_compatible",
            status="success",
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
            total_tokens=getattr(usage, "total_tokens", None),
            latency_ms=round((time.perf_counter() - start) * 1000),
            error_message=None,
        )
        return RagAnswer(answer=payload.get("answer", ""), citations=payload.get("citations", []))


class ExtractiveGenerator:
    def generate(self, question: str, contexts) -> RagAnswer:
        best = contexts[0]
        answer = best.text[:500]
        return RagAnswer(answer=answer, citations=[{"title": best.title, "url": best.url}])
