"""Expose the GitHub specialist over A2A using a card built from the live agent."""

import os
from contextlib import asynccontextmanager

import uvicorn
from a2a.server.apps import A2AFastAPIApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities
from a2a.utils.constants import AGENT_CARD_WELL_KNOWN_PATH, EXTENDED_AGENT_CARD_PATH
from fastapi import FastAPI
from google.adk.a2a.executor.a2a_agent_executor import A2aAgentExecutor
from google.adk.a2a.utils.agent_card_builder import AgentCardBuilder
from google.adk.artifacts import InMemoryArtifactService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

from agent import app as agent_app, root_agent

ROUTE = "/a2a/agent"


def public_base():
    if url := os.getenv("APP_URL"):
        return url.rstrip("/")
    if engine := os.getenv("GOOGLE_CLOUD_AGENT_ENGINE_ID"):
        location = os.getenv("GOOGLE_CLOUD_AGENT_ENGINE_LOCATION", "us-central1")
        project = os.environ["GOOGLE_CLOUD_PROJECT"]
        return (
            f"https://{location}-aiplatform.googleapis.com/reasoningEngines/v1/"
            f"projects/{project}/locations/{location}/reasoningEngines/{engine}/api"
        )
    return "http://localhost:8080"


@asynccontextmanager
async def lifespan(api: FastAPI):
    runner = Runner(
        app=agent_app,
        artifact_service=InMemoryArtifactService(),
        session_service=InMemorySessionService(),
        auto_create_session=True,
    )
    api.state.runner = runner
    card = await AgentCardBuilder(
        agent=root_agent,
        capabilities=AgentCapabilities(streaming=True),
        agent_version="1.0.0",
        rpc_url=public_base() + ROUTE,
    ).build()
    handler = DefaultRequestHandler(
        task_store=InMemoryTaskStore(), agent_executor=A2aAgentExecutor(runner=runner)
    )
    A2AFastAPIApplication(agent_card=card, http_handler=handler).add_routes_to_app(
        api,
        rpc_url=ROUTE,
        agent_card_url=ROUTE + AGENT_CARD_WELL_KNOWN_PATH,
        extended_agent_card_url=ROUTE + EXTENDED_AGENT_CARD_PATH,
    )
    yield


app = FastAPI(title="GitHub issue discovery", lifespan=lifespan)
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
