"""Chat service — handles conversation flow and message persistence."""

import json
import logging
import time
from typing import Any, AsyncGenerator, Dict, List, Optional

from app.core.database import get_db
from app.core.cache import cache_get, cache_set, cache_delete
from app.services.providers import registry, estimate_cost

logger = logging.getLogger(__name__)


async def get_or_create_conversation(
    user_id: int,
    conversation_id: Optional[int],
    model_id: Optional[str],
    system_prompt: Optional[str],
    temperature: float,
    max_tokens: int,
) -> int:
    """Get existing conversation or create a new one."""
    if conversation_id:
        async with get_db() as db:
            cursor = await db.execute(
                "SELECT id FROM conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user_id),
            )
            row = await cursor.fetchone()
            if row:
                return row["id"]
            raise ValueError("Conversation not found")

    # Create new conversation
    async with get_db() as db:
        cursor = await db.execute(
            """INSERT INTO conversations (user_id, model_id, system_prompt, temperature, max_tokens)
               VALUES (?, ?, ?, ?, ?)""",
            (user_id, model_id, system_prompt or "", temperature, max_tokens),
        )
        await db.commit()
        return cursor.lastrowid


async def get_conversation_history(conversation_id: int, limit: int = 50) -> List[Dict[str, str]]:
    """Load conversation messages for LLM context."""
    async with get_db() as db:
        cursor = await db.execute(
            """SELECT role, content FROM messages
               WHERE conversation_id = ?
               ORDER BY created_at DESC LIMIT ?""",
            (conversation_id, limit),
        )
        rows = await cursor.fetchall()
        return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


async def save_message(
    conversation_id: int,
    role: str,
    content: str,
    model_id: Optional[str] = None,
    provider: Optional[str] = None,
    tokens_input: int = 0,
    tokens_output: int = 0,
    latency_ms: int = 0,
    cost_estimate: float = 0.0,
) -> int:
    """Save a message to the database."""
    async with get_db() as db:
        cursor = await db.execute(
            """INSERT INTO messages
               (conversation_id, role, content, model_id, provider,
                tokens_input, tokens_output, latency_ms, cost_estimate)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (conversation_id, role, content, model_id, provider,
             tokens_input, tokens_output, latency_ms, cost_estimate),
        )
        # Update conversation timestamp and title if first message
        await db.execute(
            "UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (conversation_id,),
        )
        # Auto-title from first user message
        count_cursor = await db.execute(
            "SELECT COUNT(*) FROM messages WHERE conversation_id = ? AND role = 'user'",
            (conversation_id,),
        )
        count = (await count_cursor.fetchone())[0]
        if count == 1 and role == "user":
            title = content[:80] + ("..." if len(content) > 80 else "")
            await db.execute(
                "UPDATE conversations SET title = ? WHERE id = ?",
                (title, conversation_id),
            )
        await db.commit()
        await cache_delete(f"conversation:{conversation_id}")
        return cursor.lastrowid


async def chat_generate(
    user_id: int,
    message: str,
    conversation_id: Optional[int],
    model_id: str,
    provider_name: str,
    system_prompt: Optional[str],
    temperature: float,
    max_tokens: int,
    api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate a complete (non-streaming) chat response."""
    conv_id = await get_or_create_conversation(
        user_id, conversation_id, model_id, system_prompt, temperature, max_tokens
    )

    # Build message history
    history = await get_conversation_history(conv_id)

    # Add system prompt
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    elif not any(m["role"] == "system" for m in history):
        # Check conversation's system prompt
        async with get_db() as db:
            cursor = await db.execute(
                "SELECT system_prompt FROM conversations WHERE id = ?", (conv_id,)
            )
            row = await cursor.fetchone()
            if row and row["system_prompt"]:
                messages.append({"role": "system", "content": row["system_prompt"]})

    messages.extend(history)
    messages.append({"role": "user", "content": message})

    # Save user message
    await save_message(conv_id, "user", message)

    # Generate response
    provider = registry.get_provider(provider_name, api_key=api_key)
    result = await provider.generate(messages, model_id, temperature, max_tokens)

    # Save assistant message
    msg_id = await save_message(
        conv_id, "assistant", result["content"],
        model_id=model_id, provider=provider_name,
        tokens_input=result["tokens_input"],
        tokens_output=result["tokens_output"],
        latency_ms=result["latency_ms"],
        cost_estimate=result["cost_estimate"],
    )

    return {
        "message_id": msg_id,
        "conversation_id": conv_id,
        "content": result["content"],
        "model_id": model_id,
        "provider": provider_name,
        "tokens_input": result["tokens_input"],
        "tokens_output": result["tokens_output"],
        "latency_ms": result["latency_ms"],
        "cost_estimate": result["cost_estimate"],
    }


async def chat_stream(
    user_id: int,
    message: str,
    conversation_id: Optional[int],
    model_id: str,
    provider_name: str,
    system_prompt: Optional[str],
    temperature: float,
    max_tokens: int,
    api_key: Optional[str] = None,
) -> AsyncGenerator[str, None]:
    """Stream a chat response via SSE."""
    conv_id = await get_or_create_conversation(
        user_id, conversation_id, model_id, system_prompt, temperature, max_tokens
    )

    history = await get_conversation_history(conv_id)

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    elif not any(m["role"] == "system" for m in history):
        async with get_db() as db:
            cursor = await db.execute(
                "SELECT system_prompt FROM conversations WHERE id = ?", (conv_id,)
            )
            row = await cursor.fetchone()
            if row and row["system_prompt"]:
                messages.append({"role": "system", "content": row["system_prompt"]})

    messages.extend(history)
    messages.append({"role": "user", "content": message})

    await save_message(conv_id, "user", message)

    provider = registry.get_provider(provider_name, api_key=api_key)
    full_content = []
    start_time = time.time()

    # Send conversation ID first
    yield json.dumps({"type": "meta", "conversation_id": conv_id})

    try:
        async for chunk in provider.stream(messages, model_id, temperature, max_tokens):
            full_content.append(chunk)
            yield json.dumps({"type": "token", "content": chunk})
    except Exception as e:
        yield json.dumps({"type": "error", "error": str(e)})
        return

    # Save complete message
    content = "".join(full_content)
    latency_ms = int((time.time() - start_time) * 1000)

    # Rough token estimate for streaming (no exact counts available)
    tokens_in_est = sum(len(m["content"].split()) for m in messages) * 1.3
    tokens_out_est = len(content.split()) * 1.3
    cost = estimate_cost(model_id, int(tokens_in_est), int(tokens_out_est))

    msg_id = await save_message(
        conv_id, "assistant", content,
        model_id=model_id, provider=provider_name,
        tokens_input=int(tokens_in_est),
        tokens_output=int(tokens_out_est),
        latency_ms=latency_ms,
        cost_estimate=cost,
    )

    yield json.dumps({
        "type": "done",
        "message_id": msg_id,
        "conversation_id": conv_id,
        "tokens_input": int(tokens_in_est),
        "tokens_output": int(tokens_out_est),
        "latency_ms": latency_ms,
        "cost_estimate": cost,
    })
