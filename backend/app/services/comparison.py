"""Side-by-side model comparison engine."""

import asyncio
import json
import logging
import time
from typing import Any, AsyncGenerator, Dict, List, Optional

from app.core.database import get_db
from app.services.providers import registry

logger = logging.getLogger(__name__)


async def _query_single_model(
    provider_name: str,
    model_id: str,
    messages: List[Dict[str, str]],
    temperature: float,
    max_tokens: int,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Query a single model and return the result."""
    try:
        provider = registry.get_provider(provider_name, api_key=api_key)
        result = await provider.generate(messages, model_id, temperature, max_tokens)
        return {
            "model_id": model_id,
            "provider": provider_name,
            "content": result["content"],
            "tokens_input": result["tokens_input"],
            "tokens_output": result["tokens_output"],
            "latency_ms": result["latency_ms"],
            "cost_estimate": result["cost_estimate"],
            "error": None,
        }
    except Exception as e:
        logger.error(f"Error querying {provider_name}/{model_id}: {e}")
        return {
            "model_id": model_id,
            "provider": provider_name,
            "content": "",
            "tokens_input": 0,
            "tokens_output": 0,
            "latency_ms": 0,
            "cost_estimate": 0.0,
            "error": str(e),
        }


async def compare_models(
    user_id: int,
    prompt: str,
    models: List[Dict[str, str]],
    system_prompt: Optional[str],
    temperature: float,
    max_tokens: int,
    conversation_id: Optional[int] = None,
    api_keys: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Send the same prompt to multiple models concurrently."""
    api_keys = api_keys or {}

    # Create or use conversation
    async with get_db() as db:
        if conversation_id:
            cursor = await db.execute(
                "SELECT id FROM conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user_id),
            )
            if not await cursor.fetchone():
                raise ValueError("Conversation not found")
            conv_id = conversation_id
        else:
            cursor = await db.execute(
                """INSERT INTO conversations
                   (user_id, title, is_comparison, system_prompt, temperature, max_tokens)
                   VALUES (?, ?, 1, ?, ?, ?)""",
                (user_id, prompt[:80], system_prompt or "", temperature, max_tokens),
            )
            await db.commit()
            conv_id = cursor.lastrowid

    # Build messages
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    # Query all models concurrently
    tasks = [
        _query_single_model(
            m["provider"], m["model_id"], messages, temperature, max_tokens,
            api_key=api_keys.get(m["provider"]),
        )
        for m in models
    ]
    responses = await asyncio.gather(*tasks)

    # Save comparison results
    async with get_db() as db:
        cursor = await db.execute(
            "INSERT INTO comparison_results (conversation_id, prompt) VALUES (?, ?)",
            (conv_id, prompt),
        )
        comparison_id = cursor.lastrowid

        for resp in responses:
            await db.execute(
                """INSERT INTO comparison_responses
                   (comparison_id, model_id, provider, content,
                    tokens_input, tokens_output, latency_ms, cost_estimate)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (comparison_id, resp["model_id"], resp["provider"], resp["content"],
                 resp["tokens_input"], resp["tokens_output"],
                 resp["latency_ms"], resp["cost_estimate"]),
            )
        await db.commit()

    return {
        "comparison_id": comparison_id,
        "conversation_id": conv_id,
        "prompt": prompt,
        "responses": responses,
    }


async def compare_stream(
    user_id: int,
    prompt: str,
    models: List[Dict[str, str]],
    system_prompt: Optional[str],
    temperature: float,
    max_tokens: int,
    conversation_id: Optional[int] = None,
    api_keys: Optional[Dict[str, str]] = None,
) -> AsyncGenerator[str, None]:
    """Stream comparison results as SSE events."""
    api_keys = api_keys or {}

    # Create conversation
    async with get_db() as db:
        if conversation_id:
            conv_id = conversation_id
        else:
            cursor = await db.execute(
                """INSERT INTO conversations
                   (user_id, title, is_comparison, system_prompt, temperature, max_tokens)
                   VALUES (?, ?, 1, ?, ?, ?)""",
                (user_id, prompt[:80], system_prompt or "", temperature, max_tokens),
            )
            await db.commit()
            conv_id = cursor.lastrowid

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    yield json.dumps({"type": "meta", "conversation_id": conv_id, "model_count": len(models)})

    # Stream each model sequentially (interleaved streaming is complex for SSE)
    results = []
    for i, m in enumerate(models):
        model_id = m["model_id"]
        provider_name = m["provider"]
        provider = registry.get_provider(provider_name, api_key=api_keys.get(provider_name))
        full_content = []
        start_time = time.time()

        yield json.dumps({
            "type": "model_start",
            "index": i,
            "model_id": model_id,
            "provider": provider_name,
        })

        try:
            async for chunk in provider.stream(messages, model_id, temperature, max_tokens):
                full_content.append(chunk)
                yield json.dumps({"type": "token", "index": i, "content": chunk})
        except Exception as e:
            yield json.dumps({"type": "model_error", "index": i, "error": str(e)})
            results.append({
                "model_id": model_id, "provider": provider_name,
                "content": "", "error": str(e),
            })
            continue

        content = "".join(full_content)
        latency_ms = int((time.time() - start_time) * 1000)
        results.append({
            "model_id": model_id,
            "provider": provider_name,
            "content": content,
            "latency_ms": latency_ms,
        })

        yield json.dumps({
            "type": "model_done",
            "index": i,
            "model_id": model_id,
            "latency_ms": latency_ms,
        })

    # Save comparison
    async with get_db() as db:
        cursor = await db.execute(
            "INSERT INTO comparison_results (conversation_id, prompt) VALUES (?, ?)",
            (conv_id, prompt),
        )
        comparison_id = cursor.lastrowid
        for r in results:
            await db.execute(
                """INSERT INTO comparison_responses
                   (comparison_id, model_id, provider, content, latency_ms)
                   VALUES (?, ?, ?, ?, ?)""",
                (comparison_id, r["model_id"], r["provider"],
                 r.get("content", ""), r.get("latency_ms", 0)),
            )
        await db.commit()

    yield json.dumps({"type": "done", "comparison_id": comparison_id, "conversation_id": conv_id})
