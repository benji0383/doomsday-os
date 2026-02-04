"""
FastAPI application for the Doomsday OS Agent Runtime.

Provides REST API endpoints for agent interaction, including:
- Health checks
- Agent listing
- Model listing and selection (multi-model support)
- Chat with streaming responses via SSE
- Conversation management
"""

import asyncio
import json
import logging
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, AsyncGenerator

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from doomsday.agents import (
    AgentConfig,
    AgentRegistry,
    Conversation,
    Message,
    SimpleAgent,
    create_simple_agent,
    get_builtin_agents_path,
    # Event types
    ToolCallEvent,
    ToolResultEvent,
    MessageChunkEvent,
    DoneEvent,
    ErrorEvent,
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
    active_model: str | None = Field(default=None, description="Currently active model ID")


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


class ModelInfo(BaseModel):
    """Public model information."""

    id: str = Field(description="Model identifier (e.g., qwen3:4b)")
    name: str = Field(description="Human-readable name")
    active: bool = Field(description="Whether this is the currently active model")
    min_ram_gb: int = Field(default=0, description="Minimum RAM required")
    size_gb: float = Field(default=0.0, description="Model size in GB")


class ModelListResponse(BaseModel):
    """Response for model listing endpoint."""

    models: list[ModelInfo] = Field(description="List of available models")
    active_model_id: str | None = Field(description="Currently active model ID")
    count: int = Field(description="Total number of models")


class ModelSelectRequest(BaseModel):
    """Request body for model selection endpoint."""

    pass  # No body needed, model ID is in URL


class ModelSelectResponse(BaseModel):
    """Response for model selection endpoint."""

    status: str = Field(description="Selection status")
    model_id: str = Field(description="Selected model ID")
    model_name: str = Field(description="Selected model name")


class ChatRequest(BaseModel):
    """Request body for chat endpoint."""

    agent_id: str = Field(description="ID of agent to chat with")
    message: str = Field(description="User message")
    conversation_id: str | None = Field(
        default=None, description="Optional conversation ID for context"
    )
    model_id: str | None = Field(
        default=None, description="Optional model ID override for this chat"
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
        self.ollama_host: str = "http://localhost:11434"
        self.kiwix: KiwixClient | None = None
        self.tool_registry: ToolRegistry | None = None
        self.agent_registry: AgentRegistry | None = None
        self.conversations: dict[str, Conversation] = {}
        self.agents: dict[str, SimpleAgent] = {}

        # Multi-model support
        self.available_models: list[dict[str, Any]] = []  # List of available models
        self.active_model_id: str | None = None
        self.ollama_clients: dict[str, OllamaClient] = {}  # Model ID -> OllamaClient

    async def initialize(
        self,
        ollama_host: str = "http://localhost:11434",
        ollama_model: str | None = None,
        kiwix_url: str = "http://localhost:8080",
        available_models: list[str] | None = None,
    ) -> None:
        """
        Initialize all runtime components.

        Args:
            ollama_host: Ollama server URL
            ollama_model: Default model to use (will be the active model). If None,
                          attempts to auto-detect from Ollama or fails gracefully.
            kiwix_url: Kiwix server URL
            available_models: List of available model IDs (if None, attempts to discover)
        """
        self.ollama_host = ollama_host

        # If no model specified, try to discover from Ollama
        if not ollama_model and not available_models:
            logger.info("No model specified, attempting to discover from Ollama...")
            discovered = await self._discover_ollama_models(ollama_host)
            if discovered:
                available_models = discovered
                ollama_model = discovered[0]
                logger.info(f"Discovered models from Ollama: {discovered}")
            else:
                logger.warning(
                    "No models discovered from Ollama. Agent functionality will be limited."
                )

        # Initialize available models
        if available_models:
            self.available_models = [{"id": m, "name": m} for m in available_models]
        elif ollama_model:
            self.available_models = [{"id": ollama_model, "name": ollama_model}]
        else:
            self.available_models = []

        # Set active model (can be None if no models available)
        self.active_model_id = ollama_model

        # Create Ollama client for active model if we have one
        if ollama_model:
            self.ollama_clients[ollama_model] = OllamaClient(host=ollama_host, model=ollama_model)

        # Initialize Kiwix client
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
        await self._recreate_agents()

    async def _recreate_agents(self) -> None:
        """Recreate agent instances with the current active model."""
        if not self.agent_registry or not self.active_model_id:
            return

        ollama = self.get_active_ollama_client()
        if not ollama:
            return

        self.agents.clear()
        for config in self.agent_registry.get_all_configs():
            agent = create_simple_agent(
                config=config,
                ollama_client=ollama,
                kiwix_client=self.kiwix,
                tool_registry=self.tool_registry,
            )
            self.agents[config.id] = agent
            self.agent_registry.register(agent)

    def get_active_ollama_client(self) -> OllamaClient | None:
        """Get the Ollama client for the active model."""
        if not self.active_model_id:
            return None
        return self.ollama_clients.get(self.active_model_id)

    async def _discover_ollama_models(self, ollama_host: str) -> list[str]:
        """
        Discover available models from Ollama server.

        Args:
            ollama_host: Ollama server URL

        Returns:
            List of model IDs available on the server
        """
        import httpx

        logger.info(f"Auto-discovering models from Ollama at {ollama_host}...")

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{ollama_host}/api/tags")
                if response.status_code == 200:
                    data = response.json()
                    models = data.get("models", [])
                    model_names = [
                        m.get("name", m.get("model", ""))
                        for m in models
                        if m.get("name") or m.get("model")
                    ]
                    logger.info(f"Ollama reported {len(model_names)} models: {model_names}")
                    return model_names
                else:
                    logger.warning(f"Ollama /api/tags returned status {response.status_code}")
        except Exception as e:
            logger.warning(f"Failed to discover models from Ollama: {e}")

        return []

    async def switch_model(self, model_id: str) -> bool:
        """
        Switch to a different model.

        Args:
            model_id: The model ID to switch to

        Returns:
            True if switch was successful, False otherwise
        """
        # Check if model is available
        if not any(m["id"] == model_id for m in self.available_models):
            return False

        # Create Ollama client for this model if not exists
        if model_id not in self.ollama_clients:
            self.ollama_clients[model_id] = OllamaClient(host=self.ollama_host, model=model_id)

        self.active_model_id = model_id

        # Recreate agents with new model
        await self._recreate_agents()

        logger.info(f"Switched to model: {model_id}")
        return True

    def add_available_model(self, model_id: str, model_name: str | None = None) -> None:
        """Add a model to the available models list."""
        if not any(m["id"] == model_id for m in self.available_models):
            self.available_models.append(
                {
                    "id": model_id,
                    "name": model_name or model_id,
                }
            )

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

    # Read configuration from environment
    ollama_host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    ollama_model = os.environ.get("OLLAMA_MODEL")  # No default - will auto-discover if not set
    kiwix_url = os.environ.get("KIWIX_URL", "http://localhost:8080")

    logger.info(
        f"Environment: OLLAMA_MODEL={ollama_model!r}, AVAILABLE_MODELS={os.environ.get('AVAILABLE_MODELS')!r}"
    )

    # Parse available models from environment (comma-separated)
    available_models_str = os.environ.get("AVAILABLE_MODELS", "")
    if available_models_str:
        available_models = [m.strip() for m in available_models_str.split(",") if m.strip()]
    else:
        available_models = None

    await state.initialize(
        ollama_host=ollama_host,
        ollama_model=ollama_model,
        kiwix_url=kiwix_url,
        available_models=available_models,
    )

    # Log actual active model (may have been auto-discovered)
    if state.active_model_id:
        logger.info(f"Runtime initialized with model: {state.active_model_id}")
        # Warn if the active model differs from what was requested
        if ollama_model and state.active_model_id != ollama_model:
            logger.warning(
                f"Model mismatch! Requested '{ollama_model}' but using '{state.active_model_id}'. "
                "Check that the model exists in the data pack and Ollama loaded it correctly."
            )
    else:
        logger.warning("Runtime initialized without any model - chat functionality will be limited")

    if state.available_models:
        logger.info(f"Available models: {[m['id'] for m in state.available_models]}")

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
# Static File Serving for Web UI
# ============================================================

# Get web UI path from environment or use default
WEBUI_PATH = os.environ.get("DOOMSDAY_WEBUI_PATH", "/opt/doomsday/webui")


def _get_webui_path() -> Path | None:
    """
    Get the path to the web UI static files.

    Looks in several locations:
    1. DOOMSDAY_WEBUI_PATH environment variable
    2. DOOMSDAY_ROOT/webui (fat binary extraction)
    3. /opt/doomsday/webui (production)
    4. webui/build relative to project root (development)

    Returns None if no web UI is found.
    """
    # Check environment variable first
    env_path = os.environ.get("DOOMSDAY_WEBUI_PATH")
    if env_path:
        path = Path(env_path)
        if path.exists() and (path / "index.html").exists():
            return path

    # Check DOOMSDAY_ROOT (fat binary extraction directory)
    doomsday_root = os.environ.get("DOOMSDAY_ROOT")
    if doomsday_root:
        root_webui_path = Path(doomsday_root) / "webui"
        if root_webui_path.exists() and (root_webui_path / "index.html").exists():
            return root_webui_path

    # Check production location
    prod_path = Path("/opt/doomsday/webui")
    if prod_path.exists() and (prod_path / "index.html").exists():
        return prod_path

    # Check development location (relative to this file)
    dev_path = Path(__file__).parent.parent.parent.parent / "webui" / "build"
    if dev_path.exists() and (dev_path / "index.html").exists():
        return dev_path

    return None


# Mount static files if web UI is available
_webui_path = _get_webui_path()
if _webui_path:
    logger.info(f"Serving web UI from: {_webui_path}")
    # Mount _app directory for immutable assets (JS/CSS)
    app.mount("/_app", StaticFiles(directory=str(_webui_path / "_app")), name="webui_app")
else:
    logger.warning("Web UI not found. API-only mode.")


# ============================================================
# Endpoints
# ============================================================


# Root endpoint - serve web UI or redirect info
@app.get("/", response_model=None)
async def root():
    """
    Serve the web UI index page.

    If the web UI is not available, returns API info.
    """
    webui_path = _get_webui_path()
    if webui_path:
        return FileResponse(webui_path / "index.html")
    return {
        "service": "Doomsday Agent Runtime",
        "version": "1.0.0",
        "api_docs": "/docs",
        "message": "Web UI not available. Use /docs for API documentation.",
    }


@app.get("/api/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    Check the health of all services.

    Returns status of:
    - Ollama (LLM server)
    - Kiwix (knowledge server)
    - Runtime (this service)
    - Active model
    """
    ollama_ok = False
    kiwix_ok = False

    ollama = state.get_active_ollama_client()
    if ollama:
        ollama_ok = await ollama.health_check()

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
        active_model=state.active_model_id,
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


# ============================================================
# Model Endpoints (Multi-Model Support)
# ============================================================


@app.get("/api/models", response_model=ModelListResponse)
async def list_models() -> ModelListResponse:
    """
    List all available LLM models.

    Returns the list of models that can be used, along with
    which model is currently active.
    """
    models = []
    for model_info in state.available_models:
        models.append(
            ModelInfo(
                id=model_info["id"],
                name=model_info.get("name", model_info["id"]),
                active=model_info["id"] == state.active_model_id,
                min_ram_gb=model_info.get("min_ram_gb", 0),
                size_gb=model_info.get("size_gb", 0.0),
            )
        )

    return ModelListResponse(
        models=models,
        active_model_id=state.active_model_id,
        count=len(models),
    )


@app.get("/api/models/{model_id}", response_model=ModelInfo)
async def get_model(model_id: str) -> ModelInfo:
    """Get information about a specific model."""
    for model_info in state.available_models:
        if model_info["id"] == model_id:
            return ModelInfo(
                id=model_info["id"],
                name=model_info.get("name", model_info["id"]),
                active=model_info["id"] == state.active_model_id,
                min_ram_gb=model_info.get("min_ram_gb", 0),
                size_gb=model_info.get("size_gb", 0.0),
            )

    raise HTTPException(status_code=404, detail=f"Model not found: {model_id}")


@app.post("/api/models/{model_id}/select", response_model=ModelSelectResponse)
async def select_model(model_id: str) -> ModelSelectResponse:
    """
    Select a model as the active model for new chats.

    This will switch the runtime to use the specified model
    for all subsequent chat requests (unless overridden per-request).
    """
    success = await state.switch_model(model_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Model not found or unavailable: {model_id}")

    # Get model name
    model_name = model_id
    for model_info in state.available_models:
        if model_info["id"] == model_id:
            model_name = model_info.get("name", model_id)
            break

    return ModelSelectResponse(
        status="selected",
        model_id=model_id,
        model_name=model_name,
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
    - tool_call: Agent is calling a tool (with name and arguments)
    - tool_result: Tool execution completed (with result)
    - done: Response complete
    - error: An error occurred
    """
    try:
        # Add user message to conversation
        user_msg = Message(role="user", content=message)
        conversation.add_message(user_msg)

        # Stream events from agent
        full_response = ""
        async for event in agent.process_events(message, conversation):
            if isinstance(event, ToolCallEvent):
                # Yield tool call event
                event_data = {
                    "type": "tool_call",
                    "name": event.tool_name,
                    "arguments": event.arguments,
                }
                yield f"data: {json.dumps(event_data)}\n\n"

            elif isinstance(event, ToolResultEvent):
                # Yield tool result event
                event_data = {
                    "type": "tool_result",
                    "name": event.tool_name,
                    "success": event.success,
                    "result": event.result,
                    "error": event.error,
                }
                yield f"data: {json.dumps(event_data)}\n\n"

            elif isinstance(event, MessageChunkEvent):
                # Yield message chunk
                full_response += event.content
                event_data = {
                    "type": "message",
                    "content": event.content,
                }
                yield f"data: {json.dumps(event_data)}\n\n"

            elif isinstance(event, DoneEvent):
                # Add assistant response to conversation
                assistant_msg = Message(role="assistant", content=full_response)
                conversation.add_message(assistant_msg)

                # Send completion event
                done_data = {
                    "type": "done",
                    "conversation_id": conversation.id,
                    "message_count": len(conversation.messages),
                }
                yield f"data: {json.dumps(done_data)}\n\n"

            elif isinstance(event, ErrorEvent):
                error_data = {
                    "type": "error",
                    "message": event.message,
                    "details": event.details,
                }
                yield f"data: {json.dumps(error_data)}\n\n"

    except Exception as e:
        logger.exception("Error in chat stream")
        error_data = {"type": "error", "message": str(e)}
        yield f"data: {json.dumps(error_data)}\n\n"


@app.post("/api/chat")
async def chat(request: ChatRequest) -> StreamingResponse:
    """
    Chat with an agent.

    Returns a Server-Sent Event stream with:
    - message events: Text chunks from the agent
    - tool_call events: When the agent calls a tool
    - done events: When the response is complete
    - error events: If an error occurs

    Supports optional model_id override to use a different model for this chat.
    """
    if not state.agent_registry:
        raise HTTPException(status_code=503, detail="Runtime not initialized")

    # Handle model override for this request
    original_model_id = state.active_model_id
    if request.model_id and request.model_id != state.active_model_id:
        # Temporarily switch to requested model
        success = await state.switch_model(request.model_id)
        if not success:
            raise HTTPException(status_code=400, detail=f"Model not available: {request.model_id}")

    # Get agent (may have been recreated with new model)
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
                "id": msg.id or f"msg-{idx}",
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
            for idx, msg in enumerate(conversation.messages)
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
# SPA Fallback Routes (for client-side routing)
# ============================================================


@app.get("/robots.txt")
async def robots_txt() -> FileResponse:
    """Serve robots.txt from the web UI."""
    webui_path = _get_webui_path()
    if webui_path and (webui_path / "robots.txt").exists():
        return FileResponse(webui_path / "robots.txt")
    raise HTTPException(status_code=404, detail="robots.txt not found")


@app.get("/{path:path}")
async def spa_fallback(path: str) -> FileResponse:
    """
    SPA fallback route for client-side routing.

    Serves the index.html for any non-API routes to support
    client-side routing in the SvelteKit web UI.
    """
    # Skip API routes (they should have been handled already)
    if path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found")

    webui_path = _get_webui_path()
    if not webui_path:
        raise HTTPException(status_code=404, detail="Web UI not available")

    # Try to serve the exact file first (for static assets)
    file_path = webui_path / path
    if file_path.exists() and file_path.is_file():
        return FileResponse(file_path)

    # Fall back to index.html for SPA routing
    index_path = webui_path / "index.html"
    if index_path.exists():
        return FileResponse(index_path)

    raise HTTPException(status_code=404, detail="Page not found")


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
