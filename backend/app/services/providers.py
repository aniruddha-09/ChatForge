"""Multi-model LLM provider abstraction layer.

Supports OpenAI, Anthropic, Google Gemini, Mistral, and Ollama
with unified streaming and non-streaming interfaces.
"""

import asyncio
import json
import logging
import time
from abc import ABC, abstractmethod
from typing import Any, AsyncGenerator, Dict, List, Optional

import httpx

from app.core.config import settings
from app.models.schemas import ModelInfo

logger = logging.getLogger(__name__)


# ---------- Pricing (per 1K tokens, USD) ----------
PRICING = {
    "gpt-4o": {"input": 0.0025, "output": 0.01},
    "gpt-4o-mini": {"input": 0.00015, "output": 0.0006},
    "gpt-4-turbo": {"input": 0.01, "output": 0.03},
    "gpt-3.5-turbo": {"input": 0.0005, "output": 0.0015},
    "claude-sonnet-4-20250514": {"input": 0.003, "output": 0.015},
    "claude-haiku-3-5-20241022": {"input": 0.0008, "output": 0.004},
    "claude-opus-4-20250514": {"input": 0.015, "output": 0.075},
    "gemini-1.5-pro": {"input": 0.00125, "output": 0.005},
    "gemini-1.5-flash": {"input": 0.000075, "output": 0.0003},
    "mistral-large-latest": {"input": 0.002, "output": 0.006},
    "mistral-small-latest": {"input": 0.0002, "output": 0.0006},
    "open-mistral-nemo": {"input": 0.00015, "output": 0.00015},
}


def estimate_cost(model_id: str, tokens_in: int, tokens_out: int) -> float:
    """Estimate cost based on token usage."""
    prices = PRICING.get(model_id, {"input": 0, "output": 0})
    return (tokens_in / 1000 * prices["input"]) + (tokens_out / 1000 * prices["output"])


# ---------- Base Provider ----------
class LLMProvider(ABC):
    """Abstract base class for LLM providers."""

    name: str = ""

    @abstractmethod
    async def generate(
        self,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs,
    ) -> Dict[str, Any]:
        """Generate a complete response."""
        pass

    @abstractmethod
    async def stream(
        self,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs,
    ) -> AsyncGenerator[str, None]:
        """Stream response tokens."""
        pass

    @abstractmethod
    def get_models(self) -> List[ModelInfo]:
        """List available models."""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if provider is configured."""
        pass


# ---------- OpenAI ----------
class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.openai_api_key
        self.base_url = "https://api.openai.com/v1"

    def is_available(self) -> bool:
        return bool(self.api_key)

    def get_models(self) -> List[ModelInfo]:
        return [
            ModelInfo(
                id="gpt-4o", name="GPT-4o", provider="openai",
                description="Most capable OpenAI model",
                max_tokens=128000, supports_vision=True,
                cost_per_1k_input=0.0025, cost_per_1k_output=0.01,
            ),
            ModelInfo(
                id="gpt-4o-mini", name="GPT-4o Mini", provider="openai",
                description="Fast and affordable",
                max_tokens=128000, supports_vision=True,
                cost_per_1k_input=0.00015, cost_per_1k_output=0.0006,
            ),
            ModelInfo(
                id="gpt-4-turbo", name="GPT-4 Turbo", provider="openai",
                description="Previous flagship with vision",
                max_tokens=128000, supports_vision=True,
                cost_per_1k_input=0.01, cost_per_1k_output=0.03,
            ),
            ModelInfo(
                id="gpt-3.5-turbo", name="GPT-3.5 Turbo", provider="openai",
                description="Fast legacy model",
                max_tokens=16385,
                cost_per_1k_input=0.0005, cost_per_1k_output=0.0015,
            ),
        ]

    async def generate(self, messages, model, temperature=0.7, max_tokens=4096, **kwargs):
        start = time.time()
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            choice = data["choices"][0]
            usage = data.get("usage", {})
            tokens_in = usage.get("prompt_tokens", 0)
            tokens_out = usage.get("completion_tokens", 0)
            return {
                "content": choice["message"]["content"],
                "tokens_input": tokens_in,
                "tokens_output": tokens_out,
                "latency_ms": int((time.time() - start) * 1000),
                "cost_estimate": estimate_cost(model, tokens_in, tokens_out),
            }

    async def stream(self, messages, model, temperature=0.7, max_tokens=4096, **kwargs):
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "stream": True,
                },
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if line.startswith("data: ") and line != "data: [DONE]":
                        try:
                            chunk = json.loads(line[6:])
                            delta = chunk["choices"][0].get("delta", {})
                            if "content" in delta and delta["content"]:
                                yield delta["content"]
                        except (json.JSONDecodeError, KeyError, IndexError):
                            continue


# ---------- Anthropic ----------
class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.anthropic_api_key
        self.base_url = "https://api.anthropic.com/v1"

    def is_available(self) -> bool:
        return bool(self.api_key)

    def get_models(self) -> List[ModelInfo]:
        return [
            ModelInfo(
                id="claude-sonnet-4-20250514", name="Claude Sonnet 4", provider="anthropic",
                description="Best balance of speed and intelligence",
                max_tokens=8192,
                cost_per_1k_input=0.003, cost_per_1k_output=0.015,
            ),
            ModelInfo(
                id="claude-haiku-3-5-20241022", name="Claude Haiku 3.5", provider="anthropic",
                description="Fastest Claude model",
                max_tokens=8192,
                cost_per_1k_input=0.0008, cost_per_1k_output=0.004,
            ),
            ModelInfo(
                id="claude-opus-4-20250514", name="Claude Opus 4", provider="anthropic",
                description="Most capable Claude model",
                max_tokens=8192,
                cost_per_1k_input=0.015, cost_per_1k_output=0.075,
            ),
        ]

    async def generate(self, messages, model, temperature=0.7, max_tokens=4096, **kwargs):
        start = time.time()
        # Extract system message
        system_msg = ""
        chat_messages = []
        for m in messages:
            if m["role"] == "system":
                system_msg = m["content"]
            else:
                chat_messages.append(m)

        body = {
            "model": model,
            "messages": chat_messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if system_msg:
            body["system"] = system_msg

        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{self.base_url}/messages",
                headers={
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json=body,
            )
            resp.raise_for_status()
            data = resp.json()
            content = data["content"][0]["text"]
            usage = data.get("usage", {})
            tokens_in = usage.get("input_tokens", 0)
            tokens_out = usage.get("output_tokens", 0)
            return {
                "content": content,
                "tokens_input": tokens_in,
                "tokens_output": tokens_out,
                "latency_ms": int((time.time() - start) * 1000),
                "cost_estimate": estimate_cost(model, tokens_in, tokens_out),
            }

    async def stream(self, messages, model, temperature=0.7, max_tokens=4096, **kwargs):
        system_msg = ""
        chat_messages = []
        for m in messages:
            if m["role"] == "system":
                system_msg = m["content"]
            else:
                chat_messages.append(m)

        body = {
            "model": model,
            "messages": chat_messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        if system_msg:
            body["system"] = system_msg

        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/messages",
                headers={
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json=body,
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if line.startswith("data: "):
                        try:
                            event = json.loads(line[6:])
                            if event.get("type") == "content_block_delta":
                                text = event.get("delta", {}).get("text", "")
                                if text:
                                    yield text
                        except json.JSONDecodeError:
                            continue


# ---------- Google Gemini ----------
class GoogleProvider(LLMProvider):
    name = "google"

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.google_api_key
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"

    def is_available(self) -> bool:
        return bool(self.api_key)

    def get_models(self) -> List[ModelInfo]:
        return [
            ModelInfo(
                id="gemini-1.5-pro", name="Gemini 1.5 Pro", provider="google",
                description="Most capable Gemini model",
                max_tokens=8192, supports_vision=True,
                cost_per_1k_input=0.00125, cost_per_1k_output=0.005,
            ),
            ModelInfo(
                id="gemini-1.5-flash", name="Gemini 1.5 Flash", provider="google",
                description="Fast and efficient",
                max_tokens=8192, supports_vision=True,
                cost_per_1k_input=0.000075, cost_per_1k_output=0.0003,
            ),
        ]

    async def generate(self, messages, model, temperature=0.7, max_tokens=4096, **kwargs):
        start = time.time()
        # Convert messages to Gemini format
        system_instruction = None
        contents = []
        for m in messages:
            if m["role"] == "system":
                system_instruction = m["content"]
            else:
                role = "user" if m["role"] == "user" else "model"
                contents.append({"role": role, "parts": [{"text": m["content"]}]})

        body = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        if system_instruction:
            body["systemInstruction"] = {"parts": [{"text": system_instruction}]}

        url = f"{self.base_url}/models/{model}:generateContent?key={self.api_key}"
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(url, json=body)
            resp.raise_for_status()
            data = resp.json()
            content = data["candidates"][0]["content"]["parts"][0]["text"]
            usage = data.get("usageMetadata", {})
            tokens_in = usage.get("promptTokenCount", 0)
            tokens_out = usage.get("candidatesTokenCount", 0)
            return {
                "content": content,
                "tokens_input": tokens_in,
                "tokens_output": tokens_out,
                "latency_ms": int((time.time() - start) * 1000),
                "cost_estimate": estimate_cost(model, tokens_in, tokens_out),
            }

    async def stream(self, messages, model, temperature=0.7, max_tokens=4096, **kwargs):
        system_instruction = None
        contents = []
        for m in messages:
            if m["role"] == "system":
                system_instruction = m["content"]
            else:
                role = "user" if m["role"] == "user" else "model"
                contents.append({"role": role, "parts": [{"text": m["content"]}]})

        body = {
            "contents": contents,
            "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
        }
        if system_instruction:
            body["systemInstruction"] = {"parts": [{"text": system_instruction}]}

        url = f"{self.base_url}/models/{model}:streamGenerateContent?key={self.api_key}&alt=sse"
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream("POST", url, json=body) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if line.startswith("data: "):
                        try:
                            chunk = json.loads(line[6:])
                            parts = chunk.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                            for part in parts:
                                if "text" in part:
                                    yield part["text"]
                        except (json.JSONDecodeError, KeyError, IndexError):
                            continue


# ---------- Mistral ----------
class MistralProvider(LLMProvider):
    name = "mistral"

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.mistral_api_key
        self.base_url = "https://api.mistral.ai/v1"

    def is_available(self) -> bool:
        return bool(self.api_key)

    def get_models(self) -> List[ModelInfo]:
        return [
            ModelInfo(
                id="mistral-large-latest", name="Mistral Large", provider="mistral",
                description="Most capable Mistral model",
                max_tokens=128000,
                cost_per_1k_input=0.002, cost_per_1k_output=0.006,
            ),
            ModelInfo(
                id="mistral-small-latest", name="Mistral Small", provider="mistral",
                description="Efficient and fast",
                max_tokens=128000,
                cost_per_1k_input=0.0002, cost_per_1k_output=0.0006,
            ),
            ModelInfo(
                id="open-mistral-nemo", name="Mistral Nemo", provider="mistral",
                description="Open-weight model",
                max_tokens=128000,
                cost_per_1k_input=0.00015, cost_per_1k_output=0.00015,
            ),
        ]

    async def generate(self, messages, model, temperature=0.7, max_tokens=4096, **kwargs):
        start = time.time()
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            choice = data["choices"][0]
            usage = data.get("usage", {})
            tokens_in = usage.get("prompt_tokens", 0)
            tokens_out = usage.get("completion_tokens", 0)
            return {
                "content": choice["message"]["content"],
                "tokens_input": tokens_in,
                "tokens_output": tokens_out,
                "latency_ms": int((time.time() - start) * 1000),
                "cost_estimate": estimate_cost(model, tokens_in, tokens_out),
            }

    async def stream(self, messages, model, temperature=0.7, max_tokens=4096, **kwargs):
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "stream": True,
                },
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if line.startswith("data: ") and line != "data: [DONE]":
                        try:
                            chunk = json.loads(line[6:])
                            delta = chunk["choices"][0].get("delta", {})
                            if "content" in delta and delta["content"]:
                                yield delta["content"]
                        except (json.JSONDecodeError, KeyError, IndexError):
                            continue


# ---------- Ollama (Local) ----------
class OllamaProvider(LLMProvider):
    name = "ollama"

    def __init__(self, base_url: Optional[str] = None):
        self.base_url = base_url or settings.ollama_base_url
        self._available = None
        self._models_cache = None

    def is_available(self) -> bool:
        return True  # Checked dynamically since it's local

    def get_models(self) -> List[ModelInfo]:
        return [
            ModelInfo(
                id="llama3", name="Llama 3 (8B)", provider="ollama",
                description="Meta's open model — run locally",
                max_tokens=8192,
            ),
            ModelInfo(
                id="llama3:70b", name="Llama 3 (70B)", provider="ollama",
                description="Larger Llama 3 — needs 40GB+ VRAM",
                max_tokens=8192,
            ),
            ModelInfo(
                id="mistral", name="Mistral 7B (local)", provider="ollama",
                description="Mistral open model — run locally",
                max_tokens=32768,
            ),
            ModelInfo(
                id="gemma2", name="Gemma 2 (9B)", provider="ollama",
                description="Google's open model — run locally",
                max_tokens=8192,
            ),
            ModelInfo(
                id="qwen2.5", name="Qwen 2.5 (7B)", provider="ollama",
                description="Alibaba's open model — run locally",
                max_tokens=32768,
            ),
            ModelInfo(
                id="phi3", name="Phi-3 (3.8B)", provider="ollama",
                description="Microsoft's small model — fast",
                max_tokens=4096,
            ),
        ]

    async def generate(self, messages, model, temperature=0.7, max_tokens=4096, **kwargs):
        start = time.time()
        async with httpx.AsyncClient(timeout=300) as client:
            resp = await client.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": model,
                    "messages": messages,
                    "options": {"temperature": temperature, "num_predict": max_tokens},
                    "stream": False,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            tokens_in = data.get("prompt_eval_count", 0)
            tokens_out = data.get("eval_count", 0)
            return {
                "content": data["message"]["content"],
                "tokens_input": tokens_in,
                "tokens_output": tokens_out,
                "latency_ms": int((time.time() - start) * 1000),
                "cost_estimate": 0.0,
            }

    async def stream(self, messages, model, temperature=0.7, max_tokens=4096, **kwargs):
        async with httpx.AsyncClient(timeout=300) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/api/chat",
                json={
                    "model": model,
                    "messages": messages,
                    "options": {"temperature": temperature, "num_predict": max_tokens},
                    "stream": True,
                },
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if line.strip():
                        try:
                            chunk = json.loads(line)
                            content = chunk.get("message", {}).get("content", "")
                            if content:
                                yield content
                        except json.JSONDecodeError:
                            continue


# ---------- Provider Registry ----------
class ProviderRegistry:
    """Central registry for all LLM providers."""

    def __init__(self):
        self._providers: Dict[str, LLMProvider] = {}
        self._register_defaults()

    def _register_defaults(self):
        self._providers = {
            "openai": OpenAIProvider(),
            "anthropic": AnthropicProvider(),
            "google": GoogleProvider(),
            "mistral": MistralProvider(),
            "ollama": OllamaProvider(),
        }

    def get_provider(self, name: str, api_key: Optional[str] = None) -> LLMProvider:
        """Get provider by name, optionally with a user-specific API key."""
        if api_key:
            if name == "openai":
                return OpenAIProvider(api_key=api_key)
            elif name == "anthropic":
                return AnthropicProvider(api_key=api_key)
            elif name == "google":
                return GoogleProvider(api_key=api_key)
            elif name == "mistral":
                return MistralProvider(api_key=api_key)

        provider = self._providers.get(name)
        if not provider:
            raise ValueError(f"Unknown provider: {name}")
        return provider

    def list_providers(self) -> List[Dict[str, Any]]:
        """List all providers and their status."""
        result = []
        for name, provider in self._providers.items():
            result.append({
                "provider": name,
                "available": provider.is_available(),
                "models": [m.model_dump() for m in provider.get_models()],
            })
        return result

    def get_all_models(self) -> List[ModelInfo]:
        """Get all models across all available providers."""
        models = []
        for provider in self._providers.values():
            if provider.is_available():
                models.extend(provider.get_models())
        return models

    def resolve_model(self, model_id: str, provider_name: Optional[str] = None) -> tuple:
        """Resolve model ID to (provider_name, provider_instance).

        If provider is not specified, searches all providers.
        """
        if provider_name:
            return provider_name, self.get_provider(provider_name)

        for name, provider in self._providers.items():
            for model in provider.get_models():
                if model.id == model_id:
                    return name, provider

        raise ValueError(f"Model not found: {model_id}")


# Singleton registry
registry = ProviderRegistry()
