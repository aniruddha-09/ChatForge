"""API routes for ChatForge."""

import json
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse

from app.core.auth import (
    authenticate_user, create_access_token, get_current_user,
    register_user, require_user,
)
from app.core.database import get_db
from app.core.cache import cache_delete
from app.models.schemas import (
    ApiKeyCreate, ApiKeyResponse, AuthResponse, ChatRequest, ChatResponse,
    CompareRequest, CompareResponse, ConversationCreate, ConversationResponse,
    ConversationUpdate, ExportRequest, LoginRequest, MessageResponse,
    RatingRequest, RegisterRequest, TemplateCreate, TemplateResponse,
    TemplateUpdate, UserResponse, UserSettings,
)
from app.services.chat import chat_generate, chat_stream
from app.services.comparison import compare_models, compare_stream
from app.services.analytics import get_usage_stats
from app.services.export import export_conversations
from app.services.providers import registry
from app.utils.crypto import encrypt_api_key, decrypt_api_key

logger = logging.getLogger(__name__)
router = APIRouter()


# ---------- Auth ----------
@router.post("/auth/register", response_model=AuthResponse)
async def register(req: RegisterRequest):
    user = await register_user(req.username, req.email, req.password)
    token = create_access_token(user["id"], user["username"])
    return {"token": token, "user": user}


@router.post("/auth/login", response_model=AuthResponse)
async def login(req: LoginRequest):
    user = await authenticate_user(req.email, req.password)
    token = create_access_token(user["id"], user["username"])
    return {"token": token, "user": user}


@router.get("/auth/me", response_model=UserResponse)
async def me(user=Depends(require_user)):
    return user


# ---------- Providers & Models ----------
@router.get("/providers")
async def list_providers(user=Depends(get_current_user)):
    """List all providers and their available models."""
    providers = registry.list_providers()

    # Check user's stored API keys for provider availability
    if user:
        async with get_db() as db:
            cursor = await db.execute(
                "SELECT provider FROM api_keys WHERE user_id = ? AND is_active = 1",
                (user["id"],),
            )
            user_providers = {r["provider"] for r in await cursor.fetchall()}
            for p in providers:
                if p["provider"] in user_providers:
                    p["available"] = True
                    p["user_key"] = True

    return providers


@router.get("/models")
async def list_models():
    """List all available models across providers."""
    return [m.model_dump() for m in registry.get_all_models()]


# ---------- API Keys ----------
@router.post("/api-keys", response_model=ApiKeyResponse)
async def store_api_key(req: ApiKeyCreate, user=Depends(require_user)):
    """Store a user's API key for a provider."""
    encrypted = encrypt_api_key(req.api_key)
    async with get_db() as db:
        # Upsert: remove old key for this provider
        await db.execute(
            "DELETE FROM api_keys WHERE user_id = ? AND provider = ?",
            (user["id"], req.provider),
        )
        cursor = await db.execute(
            "INSERT INTO api_keys (user_id, provider, encrypted_key) VALUES (?, ?, ?)",
            (user["id"], req.provider, encrypted),
        )
        await db.commit()
        return {"id": cursor.lastrowid, "provider": req.provider, "is_active": True, "created_at": ""}


@router.get("/api-keys")
async def list_api_keys(user=Depends(require_user)):
    """List stored API keys (without the actual keys)."""
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT id, provider, is_active, created_at FROM api_keys WHERE user_id = ?",
            (user["id"],),
        )
        return [dict(r) for r in await cursor.fetchall()]


@router.delete("/api-keys/{provider}")
async def delete_api_key(provider: str, user=Depends(require_user)):
    async with get_db() as db:
        await db.execute(
            "DELETE FROM api_keys WHERE user_id = ? AND provider = ?",
            (user["id"], provider),
        )
        await db.commit()
    return {"status": "deleted"}


async def _get_user_api_key(user_id: int, provider: str) -> Optional[str]:
    """Retrieve decrypted API key for a user's provider."""
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT encrypted_key FROM api_keys WHERE user_id = ? AND provider = ? AND is_active = 1",
            (user_id, provider),
        )
        row = await cursor.fetchone()
        if row:
            return decrypt_api_key(row["encrypted_key"])
    return None


# ---------- Chat ----------
@router.post("/chat")
async def chat(req: ChatRequest, user=Depends(require_user)):
    """Send a chat message. Streams by default."""
    provider_name = req.provider
    model_id = req.model_id

    # Resolve provider from model if not specified
    if not provider_name and model_id:
        provider_name, _ = registry.resolve_model(model_id)
    elif not provider_name:
        provider_name = "openai"
        model_id = model_id or "gpt-4o"

    # Get user's API key
    api_key = await _get_user_api_key(user["id"], provider_name)

    if req.stream:
        return StreamingResponse(
            _sse_wrapper(chat_stream(
                user["id"], req.message, req.conversation_id,
                model_id, provider_name, req.system_prompt,
                req.temperature, req.max_tokens, api_key=api_key,
            )),
            media_type="text/event-stream",
        )
    else:
        result = await chat_generate(
            user["id"], req.message, req.conversation_id,
            model_id, provider_name, req.system_prompt,
            req.temperature, req.max_tokens, api_key=api_key,
        )
        return result


async def _sse_wrapper(generator):
    """Wrap async generator as SSE events."""
    async for data in generator:
        yield f"data: {data}\n\n"


# ---------- Comparison ----------
@router.post("/compare")
async def compare(req: CompareRequest, user=Depends(require_user)):
    """Compare responses from multiple models."""
    if len(req.models) < 2:
        raise HTTPException(400, "At least 2 models required for comparison")
    if len(req.models) > 5:
        raise HTTPException(400, "Maximum 5 models per comparison")

    # Get user API keys for each provider
    api_keys = {}
    providers_needed = {m["provider"] for m in req.models}
    for p in providers_needed:
        key = await _get_user_api_key(user["id"], p)
        if key:
            api_keys[p] = key

    result = await compare_models(
        user["id"], req.prompt, req.models, req.system_prompt,
        req.temperature, req.max_tokens, req.conversation_id,
        api_keys=api_keys,
    )
    return result


@router.post("/compare/stream")
async def compare_streaming(req: CompareRequest, user=Depends(require_user)):
    """Stream comparison results via SSE."""
    if len(req.models) < 2:
        raise HTTPException(400, "At least 2 models required")

    api_keys = {}
    for p in {m["provider"] for m in req.models}:
        key = await _get_user_api_key(user["id"], p)
        if key:
            api_keys[p] = key

    return StreamingResponse(
        _sse_wrapper(compare_stream(
            user["id"], req.prompt, req.models, req.system_prompt,
            req.temperature, req.max_tokens, req.conversation_id,
            api_keys=api_keys,
        )),
        media_type="text/event-stream",
    )


# ---------- Conversations ----------
@router.get("/conversations")
async def list_conversations(
    user=Depends(require_user),
    archived: bool = False,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
):
    """List user's conversations."""
    offset = (page - 1) * limit
    async with get_db() as db:
        conditions = ["c.user_id = ?", "c.is_archived = ?"]
        params = [user["id"], int(archived)]

        if search:
            conditions.append("c.title LIKE ?")
            params.append(f"%{search}%")

        where = " AND ".join(conditions)
        cursor = await db.execute(
            f"""SELECT c.*,
                       (SELECT COUNT(*) FROM messages WHERE conversation_id = c.id) as message_count,
                       (SELECT content FROM messages WHERE conversation_id = c.id
                        ORDER BY created_at DESC LIMIT 1) as last_message
                FROM conversations c
                WHERE {where}
                ORDER BY c.is_pinned DESC, c.updated_at DESC
                LIMIT ? OFFSET ?""",
            (*params, limit, offset),
        )
        conversations = [dict(r) for r in await cursor.fetchall()]

        count_cursor = await db.execute(
            f"SELECT COUNT(*) FROM conversations c WHERE {where}", params
        )
        total = (await count_cursor.fetchone())[0]

    return {"conversations": conversations, "total": total, "page": page, "limit": limit}


@router.post("/conversations")
async def create_conversation(req: ConversationCreate, user=Depends(require_user)):
    async with get_db() as db:
        cursor = await db.execute(
            """INSERT INTO conversations
               (user_id, title, model_id, system_prompt, temperature, max_tokens)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (user["id"], req.title, req.model_id, req.system_prompt,
             req.temperature, req.max_tokens),
        )
        await db.commit()
        return {"id": cursor.lastrowid, "title": req.title}


@router.get("/conversations/{conv_id}")
async def get_conversation(conv_id: int, user=Depends(require_user)):
    async with get_db() as db:
        cursor = await db.execute(
            """SELECT c.*,
                      (SELECT COUNT(*) FROM messages WHERE conversation_id = c.id) as message_count
               FROM conversations c
               WHERE c.id = ? AND c.user_id = ?""",
            (conv_id, user["id"]),
        )
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(404, "Conversation not found")
        return dict(row)


@router.patch("/conversations/{conv_id}")
async def update_conversation(conv_id: int, req: ConversationUpdate, user=Depends(require_user)):
    updates = {k: v for k, v in req.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "No fields to update")

    set_clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values())

    async with get_db() as db:
        await db.execute(
            f"UPDATE conversations SET {set_clause}, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND user_id = ?",
            (*values, conv_id, user["id"]),
        )
        await db.commit()
    return {"status": "updated"}


@router.delete("/conversations/{conv_id}")
async def delete_conversation(conv_id: int, user=Depends(require_user)):
    async with get_db() as db:
        await db.execute(
            "DELETE FROM conversations WHERE id = ? AND user_id = ?",
            (conv_id, user["id"]),
        )
        await db.commit()
    return {"status": "deleted"}


# ---------- Messages ----------
@router.get("/conversations/{conv_id}/messages")
async def get_messages(
    conv_id: int,
    user=Depends(require_user),
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
):
    offset = (page - 1) * limit
    async with get_db() as db:
        # Verify ownership
        cursor = await db.execute(
            "SELECT id FROM conversations WHERE id = ? AND user_id = ?",
            (conv_id, user["id"]),
        )
        if not await cursor.fetchone():
            raise HTTPException(404, "Conversation not found")

        cursor = await db.execute(
            """SELECT * FROM messages
               WHERE conversation_id = ?
               ORDER BY created_at ASC
               LIMIT ? OFFSET ?""",
            (conv_id, limit, offset),
        )
        messages = [dict(r) for r in await cursor.fetchall()]

        count_cursor = await db.execute(
            "SELECT COUNT(*) FROM messages WHERE conversation_id = ?", (conv_id,)
        )
        total = (await count_cursor.fetchone())[0]

    return {"messages": messages, "total": total}


@router.post("/messages/{msg_id}/rate")
async def rate_message(msg_id: int, req: RatingRequest, user=Depends(require_user)):
    """Rate an assistant message (1-5 stars)."""
    async with get_db() as db:
        # Verify message belongs to user's conversation
        cursor = await db.execute(
            """SELECT m.id FROM messages m
               JOIN conversations c ON m.conversation_id = c.id
               WHERE m.id = ? AND c.user_id = ? AND m.role = 'assistant'""",
            (msg_id, user["id"]),
        )
        if not await cursor.fetchone():
            raise HTTPException(404, "Message not found")

        await db.execute("UPDATE messages SET rating = ? WHERE id = ?", (req.rating, msg_id))
        await db.commit()
    return {"status": "rated", "rating": req.rating}


# ---------- Comparison History ----------
@router.get("/comparisons/{conv_id}")
async def get_comparisons(conv_id: int, user=Depends(require_user)):
    """Get comparison results for a conversation."""
    async with get_db() as db:
        cursor = await db.execute(
            "SELECT id FROM conversations WHERE id = ? AND user_id = ?",
            (conv_id, user["id"]),
        )
        if not await cursor.fetchone():
            raise HTTPException(404, "Conversation not found")

        cursor = await db.execute(
            "SELECT * FROM comparison_results WHERE conversation_id = ? ORDER BY created_at DESC",
            (conv_id,),
        )
        comparisons = []
        for row in await cursor.fetchall():
            comp = dict(row)
            resp_cursor = await db.execute(
                "SELECT * FROM comparison_responses WHERE comparison_id = ?", (comp["id"],)
            )
            comp["responses"] = [dict(r) for r in await resp_cursor.fetchall()]
            comparisons.append(comp)

    return comparisons


@router.post("/comparisons/{comp_resp_id}/rate")
async def rate_comparison_response(comp_resp_id: int, req: RatingRequest, user=Depends(require_user)):
    """Rate a comparison response."""
    async with get_db() as db:
        await db.execute(
            "UPDATE comparison_responses SET rating = ? WHERE id = ?",
            (req.rating, comp_resp_id),
        )
        await db.commit()
    return {"status": "rated"}


# ---------- Prompt Templates ----------
@router.get("/templates")
async def list_templates(
    user=Depends(get_current_user),
    category: Optional[str] = None,
):
    async with get_db() as db:
        conditions = ["(user_id IS NULL OR is_public = 1"]
        params = []
        if user:
            conditions[0] += " OR user_id = ?"
            params.append(user["id"])
        conditions[0] += ")"

        if category:
            conditions.append("category = ?")
            params.append(category)

        where = " AND ".join(conditions)
        cursor = await db.execute(
            f"SELECT * FROM prompt_templates WHERE {where} ORDER BY usage_count DESC",
            params,
        )
        return [dict(r) for r in await cursor.fetchall()]


@router.post("/templates", response_model=TemplateResponse)
async def create_template(req: TemplateCreate, user=Depends(require_user)):
    async with get_db() as db:
        cursor = await db.execute(
            """INSERT INTO prompt_templates
               (user_id, name, description, system_prompt, template, category, is_public)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (user["id"], req.name, req.description, req.system_prompt,
             req.template, req.category, int(req.is_public)),
        )
        await db.commit()
        cursor2 = await db.execute("SELECT * FROM prompt_templates WHERE id = ?", (cursor.lastrowid,))
        return dict(await cursor2.fetchone())


@router.put("/templates/{template_id}")
async def update_template(template_id: int, req: TemplateUpdate, user=Depends(require_user)):
    updates = {k: v for k, v in req.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "No fields to update")

    set_clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values())

    async with get_db() as db:
        await db.execute(
            f"UPDATE prompt_templates SET {set_clause} WHERE id = ? AND user_id = ?",
            (*values, template_id, user["id"]),
        )
        await db.commit()
    return {"status": "updated"}


@router.delete("/templates/{template_id}")
async def delete_template(template_id: int, user=Depends(require_user)):
    async with get_db() as db:
        await db.execute(
            "DELETE FROM prompt_templates WHERE id = ? AND user_id = ?",
            (template_id, user["id"]),
        )
        await db.commit()
    return {"status": "deleted"}


@router.post("/templates/{template_id}/use")
async def use_template(template_id: int, user=Depends(get_current_user)):
    """Increment template usage counter and return the template."""
    async with get_db() as db:
        await db.execute(
            "UPDATE prompt_templates SET usage_count = usage_count + 1 WHERE id = ?",
            (template_id,),
        )
        await db.commit()
        cursor = await db.execute("SELECT * FROM prompt_templates WHERE id = ?", (template_id,))
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(404, "Template not found")
        return dict(row)


# ---------- Analytics ----------
@router.get("/analytics")
async def analytics(user=Depends(require_user)):
    return await get_usage_stats(user["id"])


# ---------- Export ----------
@router.post("/export")
async def export(req: ExportRequest, user=Depends(require_user)):
    result = await export_conversations(user["id"], req.format, req.conversation_ids)
    return Response(
        content=result["content"],
        media_type=result["content_type"],
        headers={
            "Content-Disposition": f'attachment; filename="chatforge_export.{result["extension"]}"'
        },
    )


# ---------- User Settings ----------
@router.get("/settings")
async def get_settings(user=Depends(require_user)):
    import json as _json
    return _json.loads(user.get("settings_json", "{}"))


@router.put("/settings")
async def update_settings(req: UserSettings, user=Depends(require_user)):
    import json as _json
    async with get_db() as db:
        await db.execute(
            "UPDATE users SET settings_json = ? WHERE id = ?",
            (_json.dumps(req.model_dump()), user["id"]),
        )
        await db.commit()
    return {"status": "updated"}


# ---------- Health ----------
@router.get("/health")
async def health():
    return {"status": "healthy", "service": "ChatForge"}
