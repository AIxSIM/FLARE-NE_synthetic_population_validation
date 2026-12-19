# -*- coding: utf-8 -*-
"""
LLM 클라이언트 (Claude / GPT / Gemini)
====================================================
- Claude: 시스템 프리픽스(시스템+설문)에 프롬프트 캐싱 적용
- 재시도(429/5xx/timeout)는 지수 백오프로 처리
- 응답 JSON 파싱 유틸 포함
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

from survey import COMBINED_SYSTEM_TEXT, claude_cached_system, combined_system_text

# 기본 모델 (연구 재현성: 기존 개선 시리즈와 동일하게 Claude Sonnet 4.6 사용)
# 필요 시 run_survey.py --model 로 교체 가능 (예: claude-opus-4-8, claude-sonnet-5).
DEFAULT_MODELS = {
    "claude": "claude-sonnet-4-6",
    "gpt": "gpt-4o",
    "gemini": "gemini-2.0-flash",
}

# 샘플링 파라미터(temperature)를 거부하는 모델 프리픽스 (Opus 4.7+/Sonnet 5/Fable 5).
# 이 계열은 temperature 전달 시 400 에러가 나므로 자동으로 생략한다.
_NO_SAMPLING_PREFIXES = (
    "claude-opus-4-7", "claude-opus-4-8",
    "claude-sonnet-5", "claude-fable-5", "claude-mythos-5",
)

MAX_RETRIES = 5
BASE_BACKOFF = 8  # 초


def _supports_sampling(model: str) -> bool:
    return not any(model.startswith(p) for p in _NO_SAMPLING_PREFIXES)


def _is_retriable(msg: str) -> bool:
    m = msg.lower()
    return any(t in m for t in ("429", "rate", "overloaded", "529", "500", "timeout", "connection"))


class LLMClient:
    def __init__(self, provider: str, model: str | None = None):
        self.provider = provider
        self.model = model or DEFAULT_MODELS.get(provider)
        if provider == "claude":
            import anthropic
            self.client = anthropic.Anthropic()
        elif provider == "gpt":
            import openai
            self.client = openai.OpenAI()
        elif provider == "gemini":
            from google import genai
            self.client = genai.Client()
        else:
            raise ValueError(f"Unknown provider: {provider}")

    # -- 단일 호출 (재시도 없음) --------------------------------------
    def _call_once(self, persona: str, temperature: float, max_tokens: int,
                   survey_prompt: str | None = None) -> dict[str, Any]:
        cache_read = cache_write = 0
        tokens_in = tokens_out = 0
        if self.provider == "claude":
            kwargs: dict[str, Any] = dict(
                model=self.model,
                max_tokens=max_tokens,
                system=claude_cached_system(survey_prompt),
                messages=[{"role": "user", "content": persona}],
            )
            if _supports_sampling(self.model):
                kwargs["temperature"] = temperature
            resp = self.client.messages.create(**kwargs)
            raw_text = next((b.text for b in resp.content if b.type == "text"), "")
            tokens_in = resp.usage.input_tokens
            tokens_out = resp.usage.output_tokens
            cache_read = getattr(resp.usage, "cache_read_input_tokens", 0) or 0
            cache_write = getattr(resp.usage, "cache_creation_input_tokens", 0) or 0
        elif self.provider == "gpt":
            resp = self.client.chat.completions.create(
                model=self.model,
                temperature=temperature,
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": combined_system_text(survey_prompt)},
                    {"role": "user", "content": persona},
                ],
                response_format={"type": "json_object"},
            )
            raw_text = resp.choices[0].message.content or ""
            tokens_in = resp.usage.prompt_tokens if resp.usage else 0
            tokens_out = resp.usage.completion_tokens if resp.usage else 0
            details = getattr(resp.usage, "prompt_tokens_details", None) if resp.usage else None
            cache_read = getattr(details, "cached_tokens", 0) or 0 if details else 0
        elif self.provider == "gemini":
            from google.genai import types
            resp = self.client.models.generate_content(
                model=self.model,
                contents=f"{combined_system_text(survey_prompt)}\n\n{persona}",
                config=types.GenerateContentConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                    response_mime_type="application/json",
                ),
            )
            raw_text = resp.text or ""
            tokens_in = resp.usage_metadata.prompt_token_count if resp.usage_metadata else 0
            tokens_out = resp.usage_metadata.candidates_token_count if resp.usage_metadata else 0

        return {
            "raw_text": raw_text,
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "cache_read": cache_read,
            "cache_write": cache_write,
        }

    # -- 재시도 포함 호출 --------------------------------------------
    def generate(self, persona: str, temperature: float = 0.7, max_tokens: int = 8000,
                 survey_prompt: str | None = None) -> dict[str, Any]:
        """survey_prompt 를 주면 그 설문 본문으로 호출한다(S0~S4 조건별 분리 호출용)."""
        start = time.time()
        retries = 0
        last_err = ""
        for attempt in range(MAX_RETRIES):
            try:
                call = self._call_once(persona, temperature, max_tokens, survey_prompt)
                break
            except Exception as e:  # noqa: BLE001
                last_err = str(e)
                retries = attempt + 1
                if attempt < MAX_RETRIES - 1 and _is_retriable(last_err):
                    time.sleep(min(90, BASE_BACKOFF * (2 ** attempt)))
                    continue
                return {"error": last_err, "provider": self.provider,
                        "_meta": {"provider": self.provider, "model": self.model,
                                  "retries": retries, "latency_sec": round(time.time() - start, 2)}}

        parsed = parse_json_response(call["raw_text"])
        parsed["_meta"] = {
            "provider": self.provider,
            "model": self.model,
            "tokens_in": call["tokens_in"],
            "tokens_out": call["tokens_out"],
            "cache_read": call["cache_read"],
            "cache_write": call["cache_write"],
            "retries": retries,
            "latency_sec": round(time.time() - start, 2),
        }
        return parsed


def parse_json_response(text: str) -> dict[str, Any]:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    if "{" in text and "}" in text:
        text = text[text.index("{") : text.rindex("}") + 1]
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"_parse_error": True, "_raw": text[:1000]}
