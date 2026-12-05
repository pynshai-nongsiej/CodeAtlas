from __future__ import annotations

import os
import shutil
import tempfile
import time
from pathlib import Path

import pytest

TEST_ROOT = Path(__file__).resolve().parent
FIXTURE_PROJECT = TEST_ROOT / "fixtures" / "sample_project"
_TEST_TEMP_DIR: Path | None = None


def pytest_configure(config: pytest.Config) -> None:
    global _TEST_TEMP_DIR
    _TEST_TEMP_DIR = Path(tempfile.mkdtemp(prefix="codeatlas-test-"))
    os.environ["ENVIRONMENT"] = "test"
    os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_TEMP_DIR / 'codeatlas.db'}"
    os.environ["DATA_DIR"] = str(_TEST_TEMP_DIR / "data")
    os.environ["AI_PROVIDER"] = "none"
    os.environ["EMBEDDING_PROVIDER"] = "none"
    os.environ["LOG_LEVEL"] = "WARNING"


def pytest_unconfigure(config: pytest.Config) -> None:
    if _TEST_TEMP_DIR is not None and _TEST_TEMP_DIR.exists():
        shutil.rmtree(_TEST_TEMP_DIR, ignore_errors=True)


@pytest.fixture(scope="session", autouse=True)
def _environment():
    yield _TEST_TEMP_DIR


@pytest.fixture(scope="session")
def client(_environment):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def analysed_repository(client):
    response = client.post(
        "/api/repositories/local",
        json={"path": str(FIXTURE_PROJECT), "name": "fixture"},
    )
    assert response.status_code == 201, response.text
    repository_id = response.json()["repository"]["id"]
    for _ in range(600):
        run = client.get(f"/api/repositories/{repository_id}/analysis").json()
        if run["status"] not in ("pending", "running"):
            break
        time.sleep(0.1)
    else:
        pytest.fail("Analysis did not finish in time")
    assert run["status"] in ("completed", "completed_with_warnings"), run
    return repository_id, run


@pytest.fixture()
def repository_id(analysed_repository):
    return analysed_repository[0]


@pytest.fixture(scope="session")
def copied_fixture(tmp_path_factory: pytest.TempPathFactory):
    destination = tmp_path_factory.mktemp("repo") / "sample_project"
    shutil.copytree(FIXTURE_PROJECT, destination)
    return destination
