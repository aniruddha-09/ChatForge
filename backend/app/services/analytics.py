"""Usage analytics and statistics."""

import logging
from typing import Any, Dict

from app.core.database import get_db
from app.core.cache import cache_get, cache_set

logger = logging.getLogger(__name__)


async def get_usage_stats(user_id: int) -> Dict[str, Any]:
    """Get comprehensive usage statistics for a user."""
    cached = await cache_get(f"stats:{user_id}")
    if cached:
        return cached

    async with get_db() as db:
        # Total conversations
        cursor = await db.execute(
            "SELECT COUNT(*) FROM conversations WHERE user_id = ?", (user_id,)
        )
        total_conversations = (await cursor.fetchone())[0]

        # Total messages & tokens
        cursor = await db.execute(
            """SELECT COUNT(*) as count,
                      COALESCE(SUM(tokens_input), 0) as tokens_in,
                      COALESCE(SUM(tokens_output), 0) as tokens_out,
                      COALESCE(SUM(cost_estimate), 0) as cost
               FROM messages m
               JOIN conversations c ON m.conversation_id = c.id
               WHERE c.user_id = ?""",
            (user_id,),
        )
        row = await cursor.fetchone()
        total_messages = row["count"]
        total_tokens_in = row["tokens_in"]
        total_tokens_out = row["tokens_out"]
        total_cost = row["cost"]

        # Messages by provider
        cursor = await db.execute(
            """SELECT provider, COUNT(*) as count
               FROM messages m
               JOIN conversations c ON m.conversation_id = c.id
               WHERE c.user_id = ? AND m.role = 'assistant' AND m.provider IS NOT NULL
               GROUP BY provider""",
            (user_id,),
        )
        messages_by_provider = {r["provider"]: r["count"] for r in await cursor.fetchall()}

        # Tokens by provider
        cursor = await db.execute(
            """SELECT provider,
                      COALESCE(SUM(tokens_input + tokens_output), 0) as tokens
               FROM messages m
               JOIN conversations c ON m.conversation_id = c.id
               WHERE c.user_id = ? AND m.provider IS NOT NULL
               GROUP BY provider""",
            (user_id,),
        )
        tokens_by_provider = {r["provider"]: r["tokens"] for r in await cursor.fetchall()}

        # Cost by provider
        cursor = await db.execute(
            """SELECT provider, COALESCE(SUM(cost_estimate), 0) as cost
               FROM messages m
               JOIN conversations c ON m.conversation_id = c.id
               WHERE c.user_id = ? AND m.provider IS NOT NULL
               GROUP BY provider""",
            (user_id,),
        )
        cost_by_provider = {r["provider"]: round(r["cost"], 4) for r in await cursor.fetchall()}

        # Messages by day (last 30 days)
        cursor = await db.execute(
            """SELECT DATE(m.created_at) as day, COUNT(*) as count
               FROM messages m
               JOIN conversations c ON m.conversation_id = c.id
               WHERE c.user_id = ?
                 AND m.created_at >= datetime('now', '-30 days')
               GROUP BY DATE(m.created_at)
               ORDER BY day""",
            (user_id,),
        )
        messages_by_day = [{"day": r["day"], "count": r["count"]} for r in await cursor.fetchall()]

        # Top models
        cursor = await db.execute(
            """SELECT model_id, provider, COUNT(*) as count,
                      COALESCE(AVG(latency_ms), 0) as avg_latency
               FROM messages m
               JOIN conversations c ON m.conversation_id = c.id
               WHERE c.user_id = ? AND m.role = 'assistant' AND m.model_id IS NOT NULL
               GROUP BY model_id, provider
               ORDER BY count DESC LIMIT 10""",
            (user_id,),
        )
        top_models = [
            {"model_id": r["model_id"], "provider": r["provider"],
             "count": r["count"], "avg_latency": round(r["avg_latency"])}
            for r in await cursor.fetchall()
        ]

        # Average latency by provider
        cursor = await db.execute(
            """SELECT provider, AVG(latency_ms) as avg_lat
               FROM messages m
               JOIN conversations c ON m.conversation_id = c.id
               WHERE c.user_id = ? AND m.role = 'assistant'
                 AND m.provider IS NOT NULL AND m.latency_ms > 0
               GROUP BY provider""",
            (user_id,),
        )
        avg_latency = {r["provider"]: round(r["avg_lat"]) for r in await cursor.fetchall()}

    stats = {
        "total_conversations": total_conversations,
        "total_messages": total_messages,
        "total_tokens_input": total_tokens_in,
        "total_tokens_output": total_tokens_out,
        "total_cost": round(total_cost, 4),
        "messages_by_provider": messages_by_provider,
        "tokens_by_provider": tokens_by_provider,
        "cost_by_provider": cost_by_provider,
        "messages_by_day": messages_by_day,
        "top_models": top_models,
        "avg_latency_by_provider": avg_latency,
    }

    await cache_set(f"stats:{user_id}", stats, ttl=300)
    return stats
