"""
FastAPI application for the Doomsday OS Agent Runtime.

Provides REST API endpoints for agent interaction, including:
- Health checks
- Agent listing
- Chat with streaming responses via SSE
- Conversation management
"""

import asyncio
import json
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, AsyncGenerator

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from doomsday.agents import (
    AgentConfig,
    AgentRegistry,
    Conversation,
    Message,
    SimpleAgent,
    create_simple_agent,
    get_builtin_agents_path,
)
from doomsday.runtime.kiwix_client import KiwixClient
from doomsday.runtime.ollama_client import OllamaClient
from doomsday.tools import ToolRegistry, get_builtin_tools_path

logger = logging.getLogger(__name__)


# ============================================================
# Pydantic Models for API
# ============================================================


class HealthResponse(BaseModel):
    """Response for health check endpoint."""

    status: str = Field(description="Overall health status")
    services: dict[str, bool] = Field(description="Individual service statuses")
    timestamp: str = Field(description="ISO timestamp of check")


class AgentInfo(BaseModel):
    """Public agent information."""

    id: str = Field(description="Agent identifier")
    name: str = Field(description="Human-readable name")
    description: str = Field(description="Agent description")
    version: str = Field(description="Agent version")
    tools: list[str] = Field(description="Tools available to this agent")


class AgentListResponse(BaseModel):
    """Response for agent listing endpoint."""

    agents: list[AgentInfo] = Field(description="List of available agents")
    count: int = Field(description="Total number of agents")


class ChatRequest(BaseModel):
    """Request body for chat endpoint."""

    agent_id: str = Field(description="ID of agent to chat with")
    message: str = Field(description="User message")
    conversation_id: str | None = Field(
        default=None, description="Optional conversation ID for context"
    )


class ChatEvent(BaseModel):
    """A Server-Sent Event for chat streaming."""

    event: str = Field(description="Event type: message, tool_call, done, error")
    data: dict[str, Any] = Field(description="Event data")


class ConversationInfo(BaseModel):
    """Public conversation information."""

    id: str = Field(description="Conversation identifier")
    agent_id: str = Field(description="Agent this conversation is with")
    title: str = Field(description="Conversation title")
    message_count: int = Field(description="Number of messages")
    created_at: str = Field(description="ISO timestamp of creation")
    updated_at: str = Field(description="ISO timestamp of last update")


class ConversationListResponse(BaseModel):
    """Response for conversation listing endpoint."""

    conversations: list[ConversationInfo] = Field(description="List of conversations")
    count: int = Field(description="Total number of conversations")


# ============================================================
# Application State
# ============================================================


class RuntimeState:
    """Global runtime state for the application."""

    def __init__(self) -> None:
        self.ollama: OllamaClient | None = None
        self.kiwix: KiwixClient | None = None
        self.tool_registry: ToolRegistry | None = None
        self.agent_registry: AgentRegistry | None = None
        self.conversations: dict[str, Conversation] = {}
        self.agents: dict[str, SimpleAgent] = {}

    async def initialize(
        self,
        ollama_host: str = "http://localhost:11434",
        ollama_model: str = "qwen3:1.7b",
        kiwix_url: str = "http://localhost:8080",
    ) -> None:
        """Initialize all runtime components."""
        # Initialize clients
        self.ollama = OllamaClient(host=ollama_host, model=ollama_model)
        self.kiwix = KiwixClient(base_url=kiwix_url)

        # Initialize tool registry and load builtin tools
        self.tool_registry = ToolRegistry()
        builtin_tools = get_builtin_tools_path()
        if builtin_tools.exists():
            loaded = self.tool_registry.discover_from_directory(builtin_tools)
            logger.info(f"Loaded {loaded} builtin tools")

        # Initialize agent registry and load builtin agents
        self.agent_registry = AgentRegistry()
        builtin_agents = get_builtin_agents_path()
        if builtin_agents.exists():
            loaded = self.agent_registry.discover_from_directory(builtin_agents)
            logger.info(f"Loaded {loaded} builtin agents")

        # Pre-create agent instances for registered configs
        for config in self.agent_registry.get_all_configs():
            agent = create_simple_agent(
                config=config,
                ollama_client=self.ollama,
                kiwix_client=self.kiwix,
                tool_registry=self.tool_registry,
            )
            self.agents[config.id] = agent
            self.agent_registry.register(agent)

    async def shutdown(self) -> None:
        """Clean up resources."""
        if self.kiwix:
            await self.kiwix.close()


# Global state instance
state = RuntimeState()


# ============================================================
# Lifespan Management
# ============================================================


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan handler."""
    # Startup
    logger.info("Starting Doomsday Agent Runtime...")
    await state.initialize()
    logger.info("Runtime initialized")

    yield

    # Shutdown
    logger.info("Shutting down...")
    await state.shutdown()
    logger.info("Shutdown complete")


# ============================================================
# FastAPI Application
# ============================================================


app = FastAPI(
    title="Doomsday Agent Runtime",
    description="AI Agent runtime for the Doomsday OS",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware for web UI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict to specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# Endpoints
# ============================================================


@app.get("/api/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    Check the health of all services.

    Returns status of:
    - Ollama (LLM server)
    - Kiwix (knowledge server)
    - Runtime (this service)
    """
    ollama_ok = False
    kiwix_ok = False

    if state.ollama:
        ollama_ok = await state.ollama.health_check()

    if state.kiwix:
        kiwix_ok = await state.kiwix.health_check()

    services = {
        "ollama": ollama_ok,
        "kiwix": kiwix_ok,
        "runtime": True,
    }

    overall = "healthy" if all(services.values()) else "degraded"

    return HealthResponse(
        status=overall,
        services=services,
        timestamp=datetime.now().isoformat(),
    )


@app.get("/api/agents", response_model=AgentListResponse)
async def list_agents() -> AgentListResponse:
    """List all available agents."""
    if not state.agent_registry:
        raise HTTPException(status_code=503, detail="Runtime not initialized")

    agents = []
    for config in state.agent_registry.get_all_configs():
        agents.append(
            AgentInfo(
                id=config.id,
                name=config.name,
                description=config.description,
                version=config.version,
                tools=config.tools,
            )
        )

    return AgentListResponse(agents=agents, count=len(agents))


@app.get("/api/agents/{agent_id}", response_model=AgentInfo)
async def get_agent(agent_id: str) -> AgentInfo:
    """Get information about a specific agent."""
    if not state.agent_registry:
        raise HTTPException(status_code=503, detail="Runtime not initialized")

    config = state.agent_registry.get_config(agent_id)
    if not config:
        raise HTTPException(status_code=404, detail=f"Agent not found: {agent_id}")

    return AgentInfo(
        id=config.id,
        name=config.name,
        description=config.description,
        version=config.version,
        tools=config.tools,
    )


async def _stream_chat_response(
    agent: SimpleAgent,
    message: str,
    conversation: Conversation,
) -> AsyncGenerator[str, None]:
    """
    Stream chat response as Server-Sent Events.

    Event types:
    - message: Text chunk from the agent
    - tool_call: Agent is calling a tool
    - done: Response complete
    - error: An error occurred
    """
    try:
        # Add user message to conversation
        user_msg = Message(role="user", content=message)
        conversation.add_message(user_msg)

        # Stream response from agent
        full_response = ""
        async for chunk in agent.process(message, conversation):
            full_response += chunk
            event_data = {"type": "message", "content": chunk}
            yield f"event: message\ndata: {json.dumps(event_data)}\n\n"

        # Add assistant response to conversation
        assistant_msg = Message(role="assistant", content=full_response)
        conversation.add_message(assistant_msg)

        # Send completion event
        done_data = {
            "type": "done",
            "conversation_id": conversation.id,
            "message_count": len(conversation.messages),
        }
        yield f"event: done\ndata: {json.dumps(done_data)}\n\n"

    except Exception as e:
        logger.exception("Error in chat stream")
        error_data = {"type": "error", "error": str(e)}
        yield f"event: error\ndata: {json.dumps(error_data)}\n\n"


@app.post("/api/chat")
async def chat(request: ChatRequest) -> StreamingResponse:
    """
    Chat with an agent.

    Returns a Server-Sent Event stream with:
    - message events: Text chunks from the agent
    - tool_call events: When the agent calls a tool
    - done events: When the response is complete
    - error events: If an error occurs
    """
    if not state.agent_registry:
        raise HTTPException(status_code=503, detail="Runtime not initialized")

    # Get agent
    agent = state.agents.get(request.agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail=f"Agent not found: {request.agent_id}")

    # Get or create conversation
    if request.conversation_id:
        conversation = state.conversations.get(request.conversation_id)
        if not conversation:
            raise HTTPException(
                status_code=404, detail=f"Conversation not found: {request.conversation_id}"
            )
    else:
        # Create new conversation
        conversation = Conversation(
            id=str(uuid.uuid4()),
            agent_id=request.agent_id,
            title=request.message[:50] + "..." if len(request.message) > 50 else request.message,
        )
        state.conversations[conversation.id] = conversation

    return StreamingResponse(
        _stream_chat_response(agent, request.message, conversation),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Conversation-Id": conversation.id,
        },
    )


@app.get("/api/conversations", response_model=ConversationListResponse)
async def list_conversations() -> ConversationListResponse:
    """List all conversations."""
    conversations = []
    for conv in state.conversations.values():
        conversations.append(
            ConversationInfo(
                id=conv.id,
                agent_id=conv.agent_id,
                title=conv.title,
                message_count=len(conv.messages),
                created_at=conv.created_at.isoformat(),
                updated_at=conv.updated_at.isoformat(),
            )
        )

    # Sort by updated_at descending
    conversations.sort(key=lambda c: c.updated_at, reverse=True)

    return ConversationListResponse(conversations=conversations, count=len(conversations))


@app.get("/api/conversations/{conversation_id}")
async def get_conversation(conversation_id: str) -> dict[str, Any]:
    """Get a conversation with full message history."""
    conversation = state.conversations.get(conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail=f"Conversation not found: {conversation_id}")

    return {
        "id": conversation.id,
        "agent_id": conversation.agent_id,
        "title": conversation.title,
        "messages": [
            {
                "role": msg.role,
                "content": msg.content,
                "tool_name": msg.tool_name,
                "tool_result": msg.tool_result,
                "timestamp": msg.timestamp.isoformat(),
                "citations": [
                    {
                        "book": c.book,
                        "path": c.path,
                        "title": c.title,
                        "section": c.section,
                    }
                    for c in msg.citations
                ],
            }
            for msg in conversation.messages
        ],
        "created_at": conversation.created_at.isoformat(),
        "updated_at": conversation.updated_at.isoformat(),
    }


@app.delete("/api/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str) -> dict[str, str]:
    """Delete a conversation."""
    if conversation_id not in state.conversations:
        raise HTTPException(status_code=404, detail=f"Conversation not found: {conversation_id}")

    del state.conversations[conversation_id]
    return {"status": "deleted", "conversation_id": conversation_id}


# ============================================================
# Main entry point
# ============================================================


def run_server(
    host: str = "0.0.0.0",
    port: int = 8000,
    reload: bool = False,
) -> None:
    """Run the API server."""
    import uvicorn

    uvicorn.run(
        "doomsday.runtime.api:app",
        host=host,
        port=port,
        reload=reload,
    )


if __name__ == "__main__":
    run_server()
