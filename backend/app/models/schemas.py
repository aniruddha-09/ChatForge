"""Pydantic models for request/response validation."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


# ---------- Auth ----------
class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=6)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    token: str
    user: Dict[str, Any]


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    created_at: Optional[str] = None


# ---------- Provider / Model ----------
class ModelInfo(BaseModel):
    id: str
    name: str
    provider: str
    description: str = ""
    max_tokens: int = 4096
    supports_streaming: bool = True
    supports_vision: bool = False
    cost_per_1k_input: float = 0.0
    cost_per_1k_output: float = 0.0


class ProviderStatus(BaseModel):
    provider: str
    available: bool
    models: List[ModelInfo] = []
    error: Optional[str] = None


# ---------- Chat ----------
class ChatMessage(BaseModel):
    role: str = Field(..., pattern="^(user|assistant|system)$")
    content: str


class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[int] = None
    model_id: Optional[str] = None
    provider: Optional[str] = None
    system_prompt: Optional[str] = None
    temperature: float = Field(0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(4096, ge=1, le=128000)
    stream: bool = True


class ChatResponse(BaseModel):
    message_id: int
    conversation_id: int
    content: str
    model_id: str
    provider: str
    tokens_input: int = 0
    tokens_output: int = 0
    latency_ms: int = 0
    cost_estimate: float = 0.0


# ---------- Comparison ----------
class CompareRequest(BaseModel):
    prompt: str
    models: List[Dict[str, str]]  # [{"provider": "openai", "model_id": "gpt-4o"}, ...]
    system_prompt: Optional[str] = None
    temperature: float = Field(0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(4096, ge=1, le=128000)
    conversation_id: Optional[int] = None


class CompareResponseItem(BaseModel):
    model_id: str
    provider: str
    content: str
    tokens_input: int = 0
    tokens_output: int = 0
    latency_ms: int = 0
    cost_estimate: float = 0.0
    error: Optional[str] = None


class CompareResponse(BaseModel):
    comparison_id: int
    conversation_id: int
    prompt: str
    responses: List[CompareResponseItem]


# ---------- Conversation ----------
class ConversationCreate(BaseModel):
    title: str = "New Chat"
    model_id: Optional[str] = None
    system_prompt: str = ""
    temperature: float = 0.7
    max_tokens: int = 4096


class ConversationUpdate(BaseModel):
    title: Optional[str] = None
    system_prompt: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    is_archived: Optional[bool] = None
    is_pinned: Optional[bool] = None


class ConversationResponse(BaseModel):
    id: int
    title: str
    model_id: Optional[str]
    system_prompt: str
    temperature: float
    max_tokens: int
    is_comparison: bool
    is_archived: bool
    is_pinned: bool
    message_count: int = 0
    last_message: Optional[str] = None
    created_at: str
    updated_at: str


class MessageResponse(BaseModel):
    id: int
    role: str
    content: str
    model_id: Optional[str]
    provider: Optional[str]
    tokens_input: int
    tokens_output: int
    latency_ms: int
    cost_estimate: float
    rating: Optional[int]
    created_at: str


# ---------- Templates ----------
class TemplateCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: str = ""
    system_prompt: str = ""
    template: str
    category: str = "general"
    is_public: bool = False


class TemplateUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    system_prompt: Optional[str] = None
    template: Optional[str] = None
    category: Optional[str] = None
    is_public: Optional[bool] = None


class TemplateResponse(BaseModel):
    id: int
    user_id: Optional[int]
    name: str
    description: str
    system_prompt: str
    template: str
    category: str
    is_public: bool
    usage_count: int
    created_at: str


# ---------- API Keys ----------
class ApiKeyCreate(BaseModel):
    provider: str = Field(..., pattern="^(openai|anthropic|google|mistral)$")
    api_key: str = Field(..., min_length=10)


class ApiKeyResponse(BaseModel):
    id: int
    provider: str
    is_active: bool
    created_at: str


# ---------- Analytics ----------
class UsageStats(BaseModel):
    total_conversations: int = 0
    total_messages: int = 0
    total_tokens_input: int = 0
    total_tokens_output: int = 0
    total_cost: float = 0.0
    messages_by_provider: Dict[str, int] = {}
    tokens_by_provider: Dict[str, int] = {}
    cost_by_provider: Dict[str, float] = {}
    messages_by_day: List[Dict[str, Any]] = []
    top_models: List[Dict[str, Any]] = []
    avg_latency_by_provider: Dict[str, float] = {}


class RatingRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)


# ---------- Export ----------
class ExportRequest(BaseModel):
    format: str = Field("json", pattern="^(json|markdown|csv)$")
    conversation_ids: Optional[List[int]] = None


# ---------- Settings ----------
class UserSettings(BaseModel):
    default_model: Optional[str] = None
    default_provider: Optional[str] = None
    default_temperature: float = 0.7
    default_max_tokens: int = 4096
    default_system_prompt: str = ""
    theme: str = "dark"
    stream_responses: bool = True
    show_token_usage: bool = True
    show_cost: bool = True
    show_latency: bool = True
