import pytest


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert "database" in data


@pytest.mark.asyncio
async def test_register(client):
    resp = await client.post("/api/auth/register", json={
        "username": "newuser",
        "email": "new@example.com",
        "password": "password123"
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["user"]["username"] == "newuser"


@pytest.mark.asyncio
async def test_register_duplicate(client):
    await client.post("/api/auth/register", json={
        "username": "dupuser",
        "email": "dup@example.com",
        "password": "password123"
    })
    resp = await client.post("/api/auth/register", json={
        "username": "dupuser",
        "email": "dup2@example.com",
        "password": "password123"
    })
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_login(client):
    await client.post("/api/auth/register", json={
        "username": "loginuser",
        "email": "login@example.com",
        "password": "password123"
    })
    resp = await client.post("/api/auth/login", json={
        "username": "loginuser",
        "password": "password123"
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    await client.post("/api/auth/register", json={
        "username": "wrongpw",
        "email": "wrongpw@example.com",
        "password": "password123"
    })
    resp = await client.post("/api/auth/login", json={
        "username": "wrongpw",
        "password": "wrongpassword"
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_get_me(auth_client):
    resp = await auth_client.get("/api/auth/me")
    assert resp.status_code == 200
    assert resp.json()["username"] == "testuser"


@pytest.mark.asyncio
async def test_get_me_unauthorized(client):
    resp = await client.get("/api/auth/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_list_providers(auth_client):
    resp = await auth_client.get("/api/providers")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    providers = [p["provider"] for p in data]
    assert "openai" in providers
    assert "anthropic" in providers


@pytest.mark.asyncio
async def test_list_models(auth_client):
    resp = await auth_client.get("/api/models")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) > 0
    assert "id" in data[0]
    assert "provider" in data[0]


@pytest.mark.asyncio
async def test_create_conversation(auth_client):
    resp = await auth_client.post("/api/conversations", json={
        "title": "Test Conversation",
        "model_id": "gpt-4o",
        "provider": "openai"
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "Test Conversation"
    assert "id" in data


@pytest.mark.asyncio
async def test_list_conversations(auth_client):
    await auth_client.post("/api/conversations", json={
        "title": "Conv 1", "model_id": "gpt-4o", "provider": "openai"
    })
    await auth_client.post("/api/conversations", json={
        "title": "Conv 2", "model_id": "gpt-4o", "provider": "openai"
    })
    resp = await auth_client.get("/api/conversations")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 2


@pytest.mark.asyncio
async def test_search_conversations(auth_client):
    await auth_client.post("/api/conversations", json={
        "title": "Python Discussion", "model_id": "gpt-4o", "provider": "openai"
    })
    resp = await auth_client.get("/api/conversations?search=python")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_delete_conversation(auth_client):
    resp = await auth_client.post("/api/conversations", json={
        "title": "To Delete", "model_id": "gpt-4o", "provider": "openai"
    })
    conv_id = resp.json()["id"]
    resp = await auth_client.delete(f"/api/conversations/{conv_id}")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_templates_crud(auth_client):
    # Create
    resp = await auth_client.post("/api/templates", json={
        "name": "Test Template",
        "description": "A test template",
        "system_prompt": "You are a helpful test assistant.",
        "category": "general"
    })
    assert resp.status_code == 200
    tmpl_id = resp.json()["id"]

    # List
    resp = await auth_client.get("/api/templates")
    assert resp.status_code == 200
    assert any(t["id"] == tmpl_id for t in resp.json())

    # Update
    resp = await auth_client.put(f"/api/templates/{tmpl_id}", json={
        "name": "Updated Template",
        "description": "Updated desc",
        "system_prompt": "Updated prompt.",
        "category": "coding"
    })
    assert resp.status_code == 200
    assert resp.json()["name"] == "Updated Template"

    # Delete
    resp = await auth_client.delete(f"/api/templates/{tmpl_id}")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_api_keys_crud(auth_client):
    # Save
    resp = await auth_client.post("/api/keys", json={
        "provider": "openai",
        "api_key": "sk-test-key-12345"
    })
    assert resp.status_code == 200
    key_id = resp.json()["id"]

    # List
    resp = await auth_client.get("/api/keys")
    assert resp.status_code == 200
    assert any(k["id"] == key_id for k in resp.json())

    # Delete
    resp = await auth_client.delete(f"/api/keys/{key_id}")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_analytics(auth_client):
    resp = await auth_client.get("/api/analytics")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_conversations" in data
    assert "total_messages" in data


@pytest.mark.asyncio
async def test_export(auth_client):
    resp = await auth_client.post("/api/export", json={"format": "json"})
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_user_settings(auth_client):
    resp = await auth_client.put("/api/settings", json={
        "default_provider": "anthropic",
        "default_model": "claude-sonnet-4-20250514",
        "theme": "dark",
        "stream_responses": True
    })
    assert resp.status_code == 200

    resp = await auth_client.get("/api/settings")
    assert resp.status_code == 200
