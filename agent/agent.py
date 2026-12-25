"""Register the Foundry prompt agent and optionally ask a test question."""

import argparse
import os
from urllib.parse import urlsplit

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import MCPTool, PromptAgentDefinition
from azure.identity import DefaultAzureCredential

AGENT_NAME = "databricks-platform-operations-copilot"
GENIE_CONNECTION = "databricks-genie-one"
GENIE_ALLOWED_TOOLS = ["genie_ask", "genie_poll_response"]

INSTRUCTIONS = """You help platform administrators investigate Azure Databricks jobs,
queries, compute and warehouses. Use the Genie tool to retrieve data before answering.
Call genie_ask, then genie_poll_response until the response is no longer in_progress.
Identify Databricks as the source, distinguish observations from recommendations,
and do not invent facts. If the tool fails or returns no data, say so."""


def require_environment(names: list[str]) -> dict[str, str]:
    missing = [name for name in names if not os.environ.get(name, "").strip()]
    if missing:
        raise RuntimeError("Missing required environment variable(s): " + ", ".join(missing))
    return {name: os.environ[name].strip() for name in names}


def validate_workspace(host: str, workspace_id: str) -> str:
    url = urlsplit(host)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username
        or url.password
        or url.path not in ("", "/")
        or url.query
        or url.fragment
    ):
        raise ValueError("DATABRICKS_HOST must be an HTTPS workspace URL without a path or credentials")
    if not workspace_id.isascii() or not workspace_id.isdigit():
        raise ValueError("DATABRICKS_WORKSPACE_ID must contain only digits")
    try:
        url.port
    except ValueError as exc:
        raise ValueError("DATABRICKS_HOST has an invalid port") from exc
    return host.rstrip("/")


def build_genie_tool(host: str, workspace_id: str) -> MCPTool:
    host = validate_workspace(host, workspace_id)
    return MCPTool(
        server_label="genie",
        server_url=f"{host}/ai-gateway/mcp-services/system.ai.genie_one_mcp?o={workspace_id}",
        allowed_tools=GENIE_ALLOWED_TOOLS,
        require_approval="never",
        project_connection_id=GENIE_CONNECTION,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--question", help="Optionally ask a question after registration")
    args = parser.parse_args()
    env = require_environment([
        "DATABRICKS_HOST",
        "DATABRICKS_WORKSPACE_ID",
        "FOUNDRY_PROJECT_ENDPOINT",
    ])
    tool = build_genie_tool(env["DATABRICKS_HOST"], env["DATABRICKS_WORKSPACE_ID"])
    with DefaultAzureCredential() as credential, AIProjectClient(
        endpoint=env["FOUNDRY_PROJECT_ENDPOINT"],
        credential=credential,
        allow_preview=True,
    ) as project:
        agent = project.agents.create_version(
            agent_name=AGENT_NAME,
            definition=PromptAgentDefinition(
                model=os.getenv("MODEL_DEPLOYMENT", "gpt-5-mini"),
                instructions=INSTRUCTIONS,
                tools=[tool],
            ),
        )
        print(f"Registered agent: {agent.name}")
        if args.question:
            with project.get_openai_client(agent_name=agent.name) as client:
                conversation = client.conversations.create()
                try:
                    response = client.responses.create(
                        conversation=conversation.id, input=args.question
                    )
                    print(response.output_text)
                finally:
                    client.conversations.delete(conversation_id=conversation.id)


if __name__ == "__main__":
    main()
