from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx

from app.services.settings_service import AIRuntimeConfig

logger = logging.getLogger(__name__)


class ProviderError(RuntimeError):
    pass


@dataclass
class ChatResult:
    content: str
    provider: str
    model: str


def _normalize_base(base: str | None, provider: str) -> str:
    if base:
        return base.rstrip("/")
    return "http://localhost:11434" if provider == "ollama" else "https://api.openai.com/v1"


class AIProvider:
    def __init__(self, config: AIRuntimeConfig):
        self.config = config

    async def list_models(self) -> list[str]:
        raise NotImplementedError

    async def chat(self, system: str, messages: list[dict]) -> ChatResult:
        raise NotImplementedError

    async def embed(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError


class OllamaProvider(AIProvider):
    async def list_models(self) -> list[str]:
        base = _normalize_base(self.config.base_url, "ollama")
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(f"{base}/api/tags")
            if response.status_code >= 400:
                raise ProviderError(f"Ollama returned HTTP {response.status_code}")
            data = response.json()
            return [model.get("name", "") for model in data.get("models", []) if model.get("name")]

    async def chat(self, system: str, messages: list[dict]) -> ChatResult:
        base = _normalize_base(self.config.base_url, "ollama")
        payload = {
            "model": self.config.model,
            "stream": False,
            "options": {"temperature": self.config.temperature},
            "messages": [{"role": "system", "content": system}, *messages],
        }
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(f"{base}/api/chat", json=payload)
            if response.status_code >= 400:
                raise ProviderError(f"Ollama returned HTTP {response.status_code}: {response.text[:300]}")
            data = response.json()
            content = (data.get("message") or {}).get("content", "")
            if not content:
                raise ProviderError("Ollama returned an empty response.")
            return ChatResult(content=content, provider="ollama", model=self.config.model)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        base = _normalize_base(
            self.config.embedding_base_url or self.config.base_url, "ollama"
        )
        results: list[list[float]] = []
        async with httpx.AsyncClient(timeout=120) as client:
            for text in texts:
                response = await client.post(
                    f"{base}/api/embeddings",
                    json={"model": self.config.embedding_model, "prompt": text},
                )
                if response.status_code >= 400:
                    raise ProviderError(
                        f"Ollama embeddings returned HTTP {response.status_code}"
                    )
                data = response.json()
                vector = data.get("embedding")
                if not vector:
                    raise ProviderError("Ollama returned no embedding vector.")
                results.append(vector)
        return results


class OpenAIProvider(AIProvider):
    def _headers(self) -> dict:
        key = self.config.api_key
        if not key:
            raise ProviderError("An API key is required for OpenAI-compatible providers.")
        return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

    async def list_models(self) -> list[str]:
        base = _normalize_base(self.config.base_url, "openai")
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(f"{base}/models", headers=self._headers())
            if response.status_code >= 400:
                raise ProviderError(f"Provider returned HTTP {response.status_code}")
            data = response.json()
            return [item.get("id", "") for item in data.get("data", []) if item.get("id")]

    async def chat(self, system: str, messages: list[dict]) -> ChatResult:
        base = _normalize_base(self.config.base_url, "openai")
        payload = {
            "model": self.config.model,
            "temperature": self.config.temperature,
            "messages": [{"role": "system", "content": system}, *messages],
        }
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                f"{base}/chat/completions", headers=self._headers(), json=payload
            )
            if response.status_code >= 400:
                raise ProviderError(
                    f"Provider returned HTTP {response.status_code}: {response.text[:300]}"
                )
            data = response.json()
            choices = data.get("choices") or []
            content = (choices[0].get("message") or {}).get("content", "") if choices else ""
            if not content:
                raise ProviderError("The provider returned an empty response.")
            return ChatResult(content=content, provider="openai", model=self.config.model)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        base = _normalize_base(
            self.config.embedding_base_url or self.config.base_url, "openai"
        )
        headers = {
            "Authorization": f"Bearer {self.config.embedding_api_key or self.config.api_key}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                f"{base}/embeddings",
                headers=headers,
                json={"model": self.config.embedding_model, "input": texts},
            )
            if response.status_code >= 400:
                raise ProviderError(
                    f"Embedding provider returned HTTP {response.status_code}: {response.text[:300]}"
                )
            data = response.json()
            items = sorted(data.get("data", []), key=lambda item: item.get("index", 0))
            vectors = [item.get("embedding") for item in items]
            if not vectors or any(v is None for v in vectors):
                raise ProviderError("Embedding provider returned incomplete vectors.")
            return vectors


def get_chat_provider(config: AIRuntimeConfig) -> AIProvider | None:
    if config.provider == "ollama":
        return OllamaProvider(config)
    if config.provider == "openai":
        return OpenAIProvider(config)
    return None


def get_embedding_provider(config: AIRuntimeConfig) -> AIProvider | None:
    if not config.embeddings_configured:
        return None
    if config.embedding_provider == "ollama":
        return OllamaProvider(config)
    if config.embedding_provider == "openai":
        return OpenAIProvider(config)
    return None
