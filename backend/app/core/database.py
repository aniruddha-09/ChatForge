"""SQLite database with async access."""

import aiosqlite
import os
from contextlib import asynccontextmanager

DB_PATH = os.getenv("CHATFORGE_DB_PATH", "chatforge.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    settings_json TEXT DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL DEFAULT 'New Chat',
    model_id TEXT,
    system_prompt TEXT DEFAULT '',
    temperature REAL DEFAULT 0.7,
    max_tokens INTEGER DEFAULT 4096,
    is_comparison BOOLEAN DEFAULT 0,
    is_archived BOOLEAN DEFAULT 0,
    is_pinned BOOLEAN DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    model_id TEXT,
    provider TEXT,
    tokens_input INTEGER DEFAULT 0,
    tokens_output INTEGER DEFAULT 0,
    latency_ms INTEGER DEFAULT 0,
    cost_estimate REAL DEFAULT 0.0,
    rating INTEGER CHECK (rating BETWEEN 1 AND 5),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS comparison_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL,
    prompt TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS comparison_responses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    comparison_id INTEGER NOT NULL,
    model_id TEXT NOT NULL,
    provider TEXT NOT NULL,
    content TEXT NOT NULL,
    tokens_input INTEGER DEFAULT 0,
    tokens_output INTEGER DEFAULT 0,
    latency_ms INTEGER DEFAULT 0,
    cost_estimate REAL DEFAULT 0.0,
    rating INTEGER CHECK (rating BETWEEN 1 AND 5),
    FOREIGN KEY (comparison_id) REFERENCES comparison_results(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS prompt_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    system_prompt TEXT DEFAULT '',
    template TEXT NOT NULL,
    category TEXT DEFAULT 'general',
    is_public BOOLEAN DEFAULT 0,
    usage_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS api_keys (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    provider TEXT NOT NULL,
    encrypted_key TEXT NOT NULL,
    is_active BOOLEAN DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_conversations_user ON conversations(user_id);
CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id);
CREATE INDEX IF NOT EXISTS idx_comparison_responses_comparison ON comparison_responses(comparison_id);
CREATE INDEX IF NOT EXISTS idx_templates_user ON prompt_templates(user_id);
CREATE INDEX IF NOT EXISTS idx_templates_category ON prompt_templates(category);
"""


async def init_db():
    """Initialize database with schema."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(SCHEMA)
        await db.commit()

        # Seed default prompt templates
        cursor = await db.execute("SELECT COUNT(*) FROM prompt_templates WHERE user_id IS NULL")
        count = (await cursor.fetchone())[0]
        if count == 0:
            defaults = [
                ("Code Review", "Review code for bugs and improvements", "",
                 "Review the following code and provide feedback on bugs, performance, and best practices:\n\n{code}",
                 "coding"),
                ("Explain Like I'm 5", "Simple explanation of complex topics", "",
                 "Explain the following concept in simple terms that a 5-year-old could understand:\n\n{topic}",
                 "education"),
                ("Blog Writer", "Generate blog post content", "You are a professional blog writer.",
                 "Write a blog post about: {topic}\n\nTarget audience: {audience}\nTone: {tone}",
                 "writing"),
                ("Debug Helper", "Help debug code issues",
                 "You are a senior software engineer helping debug issues.",
                 "I'm encountering the following error:\n\n{error}\n\nIn this code:\n\n{code}\n\nPlease help me fix it.",
                 "coding"),
                ("Summarizer", "Summarize long text", "",
                 "Summarize the following text in {length} sentences:\n\n{text}",
                 "productivity"),
                ("Translator", "Translate text between languages", "",
                 "Translate the following text from {source_lang} to {target_lang}:\n\n{text}",
                 "productivity"),
            ]
            await db.executemany(
                "INSERT INTO prompt_templates (user_id, name, description, system_prompt, template, category) VALUES (NULL, ?, ?, ?, ?, ?)",
                defaults,
            )
            await db.commit()


@asynccontextmanager
async def get_db():
    """Async context manager for database connections."""
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    try:
        yield db
    finally:
        await db.close()
