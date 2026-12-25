import pytest
from unittest.mock import MagicMock

import agent.agent as agent_module
from agent.agent import GENIE_ALLOWED_TOOLS, build_genie_tool, require_environment


def test_genie_tool_uses_workspace_and_connection():
    tool = build_genie_tool("https://adb-1.azuredatabricks.net/", "123")
    assert tool.server_url == (
        "https://adb-1.azuredatabricks.net/ai-gateway/mcp-services/"
        "system.ai.genie_one_mcp?o=123"
    )
    assert tool.allowed_tools == GENIE_ALLOWED_TOOLS
    assert tool.project_connection_id == "databricks-genie-one"


@pytest.mark.parametrize(
    ("host", "workspace_id"),
    [
        ("http://example.com", "123"),
        ("https://user@example.com", "123"),
        ("https://example.com/path", "123"),
        ("https://example.com?x=1", "123"),
        ("https://example.com:invalid", "123"),
        ("https://example.com:99999", "123"),
        ("https://example.com", "123&x=1"),
        ("https://example.com", ""),
    ],
)
def test_genie_tool_rejects_invalid_endpoints(host, workspace_id):
    with pytest.raises(ValueError):
        build_genie_tool(host, workspace_id)


def test_require_environment_reports_missing_values(monkeypatch):
    monkeypatch.delenv("TEST_MISSING_ONE", raising=False)
    monkeypatch.setenv("TEST_MISSING_TWO", "  ")
    with pytest.raises(RuntimeError, match="TEST_MISSING_ONE.*TEST_MISSING_TWO"):
        require_environment(["TEST_MISSING_ONE", "TEST_MISSING_TWO"])


def test_register_without_question_does_not_invoke_agent(monkeypatch):
    monkeypatch.setenv("DATABRICKS_HOST", "https://adb-1.azuredatabricks.net")
    monkeypatch.setenv("DATABRICKS_WORKSPACE_ID", "123")
    monkeypatch.setenv("FOUNDRY_PROJECT_ENDPOINT", "https://example.com/project")
    monkeypatch.setattr("sys.argv", ["agent"])
    project = MagicMock()
    project.agents.create_version.return_value.name = "test-agent"
    client = MagicMock()
    client.__enter__.return_value = project
    monkeypatch.setattr(agent_module, "AIProjectClient", lambda **kwargs: client)
    monkeypatch.setattr(agent_module, "DefaultAzureCredential", MagicMock())

    agent_module.main()

    project.agents.create_version.assert_called_once()
    project.get_openai_client.assert_not_called()


def test_conversation_is_deleted_when_question_fails(monkeypatch):
    monkeypatch.setenv("DATABRICKS_HOST", "https://adb-1.azuredatabricks.net")
    monkeypatch.setenv("DATABRICKS_WORKSPACE_ID", "123")
    monkeypatch.setenv("FOUNDRY_PROJECT_ENDPOINT", "https://example.com/project")
    monkeypatch.setattr("sys.argv", ["agent", "--question", "What failed?"])
    project = MagicMock()
    openai = project.get_openai_client.return_value.__enter__.return_value
    openai.conversations.create.return_value.id = "conversation-id"
    openai.responses.create.side_effect = RuntimeError("request failed")
    client = MagicMock()
    client.__enter__.return_value = project
    monkeypatch.setattr(agent_module, "AIProjectClient", lambda **kwargs: client)
    monkeypatch.setattr(agent_module, "DefaultAzureCredential", MagicMock())

    with pytest.raises(RuntimeError, match="request failed"):
        agent_module.main()
    openai.conversations.delete.assert_called_once_with(conversation_id="conversation-id")
