import pytest
from app.services.providers import ProviderRegistry, PRICING
from app.utils.crypto import encrypt_key, decrypt_key


def test_provider_registry_singleton():
    r1 = ProviderRegistry()
    r2 = ProviderRegistry()
    assert r1 is r2


def test_provider_registry_providers():
    registry = ProviderRegistry()
    providers = registry.list_providers()
    assert "openai" in providers
    assert "anthropic" in providers
    assert "google" in providers
    assert "mistral" in providers
    assert "ollama" in providers


def test_provider_registry_all_models():
    registry = ProviderRegistry()
    models = registry.get_all_models()
    assert len(models) > 0
    model_ids = [m["id"] for m in models]
    assert "gpt-4o" in model_ids
    assert "claude-sonnet-4-20250514" in model_ids


def test_provider_registry_resolve():
    registry = ProviderRegistry()
    provider, model = registry.resolve_model("gpt-4o")
    assert provider is not None
    assert model == "gpt-4o"

    provider, model = registry.resolve_model("nonexistent-model")
    assert provider is None


def test_pricing_table():
    assert "gpt-4o" in PRICING
    assert "input" in PRICING["gpt-4o"]
    assert "output" in PRICING["gpt-4o"]
    assert PRICING["gpt-4o"]["input"] > 0


def test_crypto_roundtrip():
    original = "sk-test-secret-api-key-12345"
    encrypted = encrypt_key(original)
    assert encrypted != original
    decrypted = decrypt_key(encrypted)
    assert decrypted == original


def test_crypto_different_keys():
    key1 = encrypt_key("key-one")
    key2 = encrypt_key("key-two")
    assert key1 != key2


def test_crypto_empty():
    encrypted = encrypt_key("")
    decrypted = decrypt_key(encrypted)
    assert decrypted == ""
