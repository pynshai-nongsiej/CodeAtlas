from __future__ import annotations

from app.database.session import SessionLocal
from app.models import ApiEndpoint, DatabaseModel, RepoFile, Symbol


def test_analysis_completed_with_real_metrics(analysed_repository):
    _, run = analysed_repository
    assert run["durationMs"] is not None
    assert run["progress"] == 100
    stats = run["stats"]
    assert stats["files"] >= 15
    assert stats["symbols"] >= 20
    assert stats["languages"]["python"] >= 8
    assert stats["languages"]["typescript"] >= 2
    assert stats["endpoints"] >= 5
    assert stats["databaseModels"] == 2
    assert "FastAPI" in stats["frameworks"]


def test_repository_detail_and_overview(client, repository_id):
    detail = client.get(f"/api/repositories/{repository_id}").json()
    assert detail["status"].startswith("completed")
    assert detail["primaryLanguage"] == "python"

    overview = client.get(f"/api/repositories/{repository_id}/overview")
    assert overview.status_code == 200
    body = overview.json()
    assert body["languageDistribution"][0]["name"] == "python"
    assert any(module["name"] == "app" for module in body["topModules"])
    assert body["dependencySummary"]["internalEdges"] > 0
    assert body["summary"] == detail["summary"]


def test_file_tree_and_content(client, repository_id):
    tree = client.get(f"/api/repositories/{repository_id}/files/tree").json()
    assert tree["totalFiles"] >= 15
    assert tree["nodes"]

    files = client.get(
        f"/api/repositories/{repository_id}/files",
        params={"q": "user_service", "pageSize": 10},
    ).json()
    assert files["items"]
    file_id = files["items"][0]["id"]

    content = client.get(
        f"/api/repositories/{repository_id}/files/{file_id}/content"
    ).json()
    assert "def get_user" in content["content"]
    assert content["lineCount"] > 5

    detail = client.get(f"/api/repositories/{repository_id}/files/{file_id}").json()
    assert any(symbol["name"] == "get_user" for symbol in detail["symbols"])


def test_symbols_and_detail(client, repository_id):
    response = client.get(
        f"/api/repositories/{repository_id}/symbols",
        params={"q": "get_user", "pageSize": 10},
    ).json()
    assert response["meta"]["total"] == 1
    symbol = response["items"][0]
    assert symbol["symbolType"] == "function"

    detail = client.get(
        f"/api/repositories/{repository_id}/symbols/{symbol['id']}"
    ).json()
    assert "def get_user" in detail["code"]["content"]
    assert detail["filePath"].endswith("user_service.py")


def test_detected_endpoints(client, repository_id):
    response = client.get(f"/api/repositories/{repository_id}/endpoints").json()
    assert response["summary"]["total"] >= 5
    paths = {(endpoint["method"], endpoint["path"]) for endpoint in response["endpoints"]}
    assert ("GET", "/health") in paths
    assert ("GET", "/users/{user_id}") in paths
    assert all(endpoint["framework"] == "FastAPI" for endpoint in response["endpoints"])


def test_detected_database_models(client, repository_id):
    schema = client.get(f"/api/repositories/{repository_id}/database").json()
    names = {model["name"] for model in schema["models"]}
    assert {"User", "Post"} <= names
    user = next(model for model in schema["models"] if model["name"] == "User")
    assert user["tableName"] == "users"
    assert user["orm"] == "SQLAlchemy"
    assert any(field["name"] == "email" for field in user["fields"])
    assert schema["relationships"]
    assert {relationship["relationshipType"] for relationship in schema["relationships"]} == {
        "association"
    }


def test_architecture_and_insights(client, repository_id):
    architecture = client.get(
        f"/api/repositories/{repository_id}/architecture"
    ).json()
    types = {component["componentType"] for component in architecture["components"]}
    assert {"api", "services", "data_models", "frontend"} <= types
    assert architecture["entryPoints"]
    assert architecture["edges"]

    insights = client.get(f"/api/repositories/{repository_id}/insights").json()
    assert insights["summary"]["totalFindings"] >= 1
    assert "limitations" in insights and insights["limitations"]


def test_dependency_graph_views(client, repository_id):
    file_graph = client.get(
        f"/api/repositories/{repository_id}/graph/dependencies",
        params={"includeExternal": "true"},
    ).json()
    assert file_graph["stats"]["nodeCount"] > 0
    assert file_graph["stats"]["edgeCount"] > 0
    assert file_graph["stats"]["density"] is not None
    assert file_graph["stats"]["density"] <= 1
    assert any(node["type"] == "external" for node in file_graph["nodes"])

    package_graph = client.get(
        f"/api/repositories/{repository_id}/graph/dependencies",
        params={"view": "package"},
    ).json()
    assert package_graph["stats"]["nodeCount"] > 0

    node_id = file_graph["nodes"][0]["id"]
    focused = client.get(
        f"/api/repositories/{repository_id}/graph/dependencies",
        params={"focus": node_id, "depth": 1},
    ).json()
    assert focused["stats"]["nodeCount"] >= 1


def test_call_graph_and_impact(client, repository_id):
    calls = client.get(f"/api/repositories/{repository_id}/graph/calls").json()
    assert calls["nodes"]
    assert calls["edges"]
    assert calls["unresolved"]

    db = SessionLocal()
    try:
        get_user = (
            db.query(Symbol)
            .filter(
                Symbol.repository_id == repository_id,
                Symbol.name == "get_user",
            )
            .first()
        )
        assert get_user is not None
        impact = client.get(
            f"/api/repositories/{repository_id}/impact",
            params={"symbolId": get_user.id, "depth": 2},
        ).json()
    finally:
        db.close()
    assert impact["targetType"] == "symbol"
    assert impact["impactedFiles"]
    assert impact["disclaimer"]


def test_search_modes(client, repository_id):
    response = client.get(
        f"/api/repositories/{repository_id}/search", params={"q": "user_service"}
    ).json()
    assert response["mode"] == "structural"
    assert response["results"]
    assert response["tookMs"] >= 0

    semantic = client.get(
        f"/api/repositories/{repository_id}/search",
        params={"q": "user", "mode": "semantic"},
    ).json()
    assert semantic["mode"] == "semantic-fallback"
    assert semantic["notice"]
    assert semantic["results"]

    suggestions = client.get(
        f"/api/repositories/{repository_id}/search/suggestions", params={"q": "user"}
    ).json()
    assert suggestions["suggestions"]


def test_assistant_fallback_is_grounded(client, repository_id):
    status = client.get(
        f"/api/repositories/{repository_id}/assistant/status"
    ).json()
    assert status["configured"] is False
    assert "optional" in status["message"].lower()

    response = client.post(
        f"/api/repositories/{repository_id}/assistant/chat",
        json={"message": "How are users created in this repository?"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["provider"] == "none"
    assert body["grounded"] is True
    assert body["uncertain"] is True
    assert body["citations"]
    assert body["conversationId"].startswith("")
    conversations = client.get(
        f"/api/repositories/{repository_id}/conversations"
    ).json()
    assert any(conversation["id"] == body["conversationId"] for conversation in conversations)


def test_settings_roundtrip(client):
    settings = client.get("/api/settings").json()
    assert settings["ai"]["provider"] == "none"
    assert "python" in [
        item["language"] for item in settings["analysis"]["supportedLanguages"]
    ]

    updated = client.put(
        "/api/settings/ai",
        json={"provider": "none", "model": "test-model", "embeddingProvider": "none"},
    )
    assert updated.status_code == 200
    assert updated.json()["model"] == "test-model"

    analysis = client.put(
        "/api/settings/analysis",
        json={"excludedPatterns": ["*.generated.ts"], "maxFileBytes": 500000},
    )
    assert analysis.status_code == 200
    assert analysis.json()["excludedPatterns"] == ["*.generated.ts"]

    test = client.post(
        "/api/settings/ai/test", json={"provider": "none"}
    ).json()
    assert test["ok"] is True


def test_unknown_resources_return_404(client, repository_id):
    assert client.get("/api/repositories/missing").status_code == 404
    assert (
        client.get(
            f"/api/repositories/{repository_id}/files/missing/content"
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/repositories/{repository_id}/symbols/missing"
        ).status_code
        == 404
    )
    with SessionLocal() as db:
        endpoint_count = (
            db.query(ApiEndpoint)
            .filter(ApiEndpoint.repository_id == repository_id)
            .count()
        )
        model_count = (
            db.query(DatabaseModel)
            .filter(DatabaseModel.repository_id == repository_id)
            .count()
        )
    assert endpoint_count >= 5
    assert model_count == 2


def test_repository_delete_removes_data(client):
    from pathlib import Path

    from app.database.session import SessionLocal
    from app.models import Repository

    response = client.post(
        "/api/repositories/local",
        json={"path": str(Path("tests/fixtures/sample_project").resolve()), "name": "delete-me"},
    )
    repository_id = response.json()["repository"]["id"]
    import time

    for _ in range(600):
        run = client.get(f"/api/repositories/{repository_id}/analysis").json()
        if run["status"] not in ("pending", "running"):
            break
        time.sleep(0.1)
    storage_path = None
    with SessionLocal() as db:
        repository = db.get(Repository, repository_id)
        storage_path = repository.storage_path
    deleted = client.delete(f"/api/repositories/{repository_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/repositories/{repository_id}").status_code == 404
    assert not Path(storage_path).exists()
