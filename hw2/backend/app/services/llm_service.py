"""大模型服务（OpenAI兼容接口）"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import settings


class LLMService:
    """负责与兼容 OpenAI 的聊天接口交互，侧重结构化 JSON 输出"""

    def __init__(self) -> None:
        self.enabled = settings.LLM_ENABLED
        self.api_base = settings.LLM_API_BASE.rstrip("/")
        self.model = settings.LLM_MODEL
        self.timeout = settings.LLM_TIMEOUT
        self.max_retries = settings.LLM_MAX_RETRIES
        self.logger = logging.getLogger(__name__)
        self.api_keys = self._prepare_api_keys(settings)
        self._key_lock = asyncio.Lock()
        self._key_index = 0

    async def generate_json(
        self,
        *,
        text: str,
        prompt: str,
        schema_hint: Optional[str] = None,
        temperature: float = 0.0,
    ) -> Dict[str, Any]:
        """调用大模型并解析其 JSON 输出，失败时抛出 RuntimeError"""

        if not self.enabled:
            raise RuntimeError("LLM service disabled, cannot perform extraction")

        if not self.api_keys:
            raise RuntimeError("LLM API key missing, cannot perform extraction")

        system_prompt = (
            "You are a meticulous information extraction engine. "
            "Always respond with strict JSON that follows the requested schema. "
            "Return null for unknown values and keep arrays even when empty."
        )

        user_prompt = f"{prompt.strip()}\n\nResume Text:\n{text.strip()}"

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt + (f" Schema: {schema_hint}" if schema_hint else ""),
                },
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
        }

        if schema_hint:
            payload["response_format"] = {"type": "json_object"}

        content = await self._post(payload)
        return self._parse_json(content)

    async def _post(self, payload: Dict[str, Any]) -> str:
        """带重试地调用聊天补全接口，返回字符串内容"""

        url = f"{self.api_base}/chat/completions"
        delay = 0.5

        for attempt in range(1, self.max_retries + 1):
            try:
                api_key = await self._get_next_api_key()
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                }
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
                choices: List[Dict[str, Any]] = data.get("choices", [])
                if not choices:
                    raise RuntimeError("LLM response missing choices")
                return choices[0]["message"]["content"]
            except Exception as exc:  # pragma: no cover - 防御性重试逻辑
                self.logger.warning("LLM attempt %s failed: %s", attempt, exc)
                if attempt == self.max_retries:
                    raise RuntimeError("LLM request failed") from exc
                await asyncio.sleep(delay)
                delay = min(delay * 2, 5)

    def _prepare_api_keys(self, config: Any) -> List[str]:
        keys: List[str] = []

        raw_keys = getattr(config, "LLM_API_KEYS", None)
        if raw_keys:
            if isinstance(raw_keys, (list, tuple, set)):
                iterator = raw_keys
            else:
                iterator = str(raw_keys).split(",")
            for key in iterator:
                cleaned = str(key).strip()
                if cleaned:
                    keys.append(cleaned)

        single_key = getattr(config, "LLM_API_KEY", None)
        if single_key:
            cleaned = single_key.strip()
            if cleaned:
                keys.append(cleaned)

        # 去重但保持顺序
        deduped: List[str] = []
        for key in keys:
            if key not in deduped:
                deduped.append(key)
        return deduped

    async def _get_next_api_key(self) -> str:
        if not self.api_keys:
            raise RuntimeError("LLM API key missing, cannot perform extraction")

        if len(self.api_keys) == 1:
            return self.api_keys[0]

        async with self._key_lock:
            key = self.api_keys[self._key_index]
            self._key_index = (self._key_index + 1) % len(self.api_keys)
            return key

    def _parse_json(self, content: str) -> Dict[str, Any]:
        """尝试解析 JSON；若模型返回冗余文本则截取首尾大括号"""

        try:
            return json.loads(content)
        except json.JSONDecodeError:
            start = content.find("{")
            end = content.rfind("}")
            if start != -1 and end != -1 and end > start:
                snippet = content[start : end + 1]
                try:
                    return json.loads(snippet)
                except json.JSONDecodeError:
                    pass
            self.logger.error("LLM returned non-JSON payload: %s", content)
            raise RuntimeError("LLM response could not be parsed as JSON")


# 全局实例
llm_service = LLMService()
