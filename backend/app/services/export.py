"""Conversation export in multiple formats."""

import csv
import io
import json
from typing import Any, Dict, List, Optional

from app.core.database import get_db


async def export_conversations(
    user_id: int,
    format: str = "json",
    conversation_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """Export conversations in the specified format."""
    async with get_db() as db:
        if conversation_ids:
            placeholders = ",".join("?" * len(conversation_ids))
            cursor = await db.execute(
                f"""SELECT * FROM conversations
                    WHERE user_id = ? AND id IN ({placeholders})
                    ORDER BY updated_at DESC""",
                (user_id, *conversation_ids),
            )
        else:
            cursor = await db.execute(
                "SELECT * FROM conversations WHERE user_id = ? ORDER BY updated_at DESC",
                (user_id,),
            )
        conversations = [dict(r) for r in await cursor.fetchall()]

        # Load messages for each conversation
        for conv in conversations:
            msg_cursor = await db.execute(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at",
                (conv["id"],),
            )
            conv["messages"] = [dict(r) for r in await msg_cursor.fetchall()]

    if format == "json":
        return _export_json(conversations)
    elif format == "markdown":
        return _export_markdown(conversations)
    elif format == "csv":
        return _export_csv(conversations)
    else:
        raise ValueError(f"Unsupported format: {format}")


def _export_json(conversations: List[Dict]) -> Dict[str, Any]:
    content = json.dumps(conversations, indent=2, default=str)
    return {"content": content, "content_type": "application/json", "extension": "json"}


def _export_markdown(conversations: List[Dict]) -> Dict[str, Any]:
    lines = ["# ChatForge Export\n"]
    for conv in conversations:
        lines.append(f"\n## {conv['title']}")
        lines.append(f"*Created: {conv['created_at']} | Model: {conv.get('model_id', 'N/A')}*\n")
        for msg in conv.get("messages", []):
            role = msg["role"].capitalize()
            lines.append(f"### {role}")
            if msg.get("model_id"):
                lines.append(f"*{msg['provider']}/{msg['model_id']}*\n")
            lines.append(msg["content"])
            lines.append("")
        lines.append("---\n")
    content = "\n".join(lines)
    return {"content": content, "content_type": "text/markdown", "extension": "md"}


def _export_csv(conversations: List[Dict]) -> Dict[str, Any]:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "conversation_id", "conversation_title", "role", "content",
        "model_id", "provider", "tokens_input", "tokens_output",
        "latency_ms", "cost_estimate", "created_at",
    ])
    for conv in conversations:
        for msg in conv.get("messages", []):
            writer.writerow([
                conv["id"], conv["title"], msg["role"], msg["content"],
                msg.get("model_id", ""), msg.get("provider", ""),
                msg.get("tokens_input", 0), msg.get("tokens_output", 0),
                msg.get("latency_ms", 0), msg.get("cost_estimate", 0),
                msg.get("created_at", ""),
            ])
    content = output.getvalue()
    return {"content": content, "content_type": "text/csv", "extension": "csv"}
