"""Tests for GeneratorService with mocked HTTP client."""
import pytest
from unittest.mock import AsyncMock

from src.generator.schemas import GenerateRequest
from src.generator.service import GeneratorService


@pytest.mark.asyncio
async def test_generate_sends_correct_payload():
    """generate() must send json_data + repo_name to LangGraph."""
    service = GeneratorService()
    service._client.create_thread = AsyncMock(return_value={"thread_id": "t1"})
    service._client.run_and_wait = AsyncMock(return_value={
        "deploy_url": "https://sites.example.com/mysite_abc123",
        "repo_name": "mysite_abc123",
        "deploy_log": "$ git push...",
    })

    request = GenerateRequest(json_data={"brand": "ACME"}, repo_name="mysite")
    response = await service.generate(request)

    assert response.deploy_url == "https://sites.example.com/mysite_abc123"
    assert response.repo_name == "mysite_abc123"

    _, input_data = service._client.run_and_wait.call_args[0]
    assert input_data["json_data"] == {"brand": "ACME"}
    assert input_data["repo_name"] == "mysite"
    assert "git_remote_url" not in input_data


@pytest.mark.asyncio
async def test_generate_includes_git_remote_when_set():
    """git_remote_url must be forwarded to LangGraph when provided."""
    service = GeneratorService()
    service._client.create_thread = AsyncMock(return_value={"thread_id": "t1"})
    service._client.run_and_wait = AsyncMock(return_value={})

    request = GenerateRequest(
        json_data={"brand": "X"},
        repo_name="x-site",
        git_remote_url="git@github.com:org/x.git",
    )
    await service.generate(request)

    _, input_data = service._client.run_and_wait.call_args[0]
    assert input_data["git_remote_url"] == "git@github.com:org/x.git"


@pytest.mark.asyncio
async def test_generate_returns_none_deploy_url_on_empty_result():
    """If LangGraph returns no deploy_url, response.deploy_url must be None."""
    service = GeneratorService()
    service._client.create_thread = AsyncMock(return_value={"thread_id": "t1"})
    service._client.run_and_wait = AsyncMock(return_value={})

    response = await service.generate(GenerateRequest(json_data={"brand": "Y"}, repo_name="y"))
    assert response.deploy_url is None
