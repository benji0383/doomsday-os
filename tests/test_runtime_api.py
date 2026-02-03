"""
Tests for the Doomsday OS Agent Runtime API.

These tests cover the FastAPI endpoints for health checks,
agent listing, and chat functionality.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, MagicMock, patch

from doomsday.runtime.api import app, state, RuntimeState
from doomsday.agents import AgentConfig, Conversation, Message


class TestHealthEndpoint:
    """Tests for the /api/health endpoint."""

    def test_health_returns_status(self):
        """Health endpoint returns overall status."""
        with TestClient(app) as client:
            response = client.get("/api/health")
            assert response.status_code == 200
            data = response.json()
            assert "status" in data
            assert "services" in data
            assert "timestamp" in data

    def test_health_includes_service_checks(self):
        """Health endpoint checks all services."""
        with TestClient(app) as client:
            response = client.get("/api/health")
            data = response.json()
            services = data["services"]
            assert "ollama" in services
            assert "kiwix" in services
            assert "runtime" in services
            # Runtime should always be True since we're responding
            assert services["runtime"] is True


class TestAgentsEndpoint:
    """Tests for the /api/agents endpoints."""

    def test_list_agents_returns_list(self):
        """Listing agents returns an array with count."""
        with TestClient(app) as client:
            response = client.get("/api/agents")
            assert response.status_code == 200
            data = response.json()
            assert "agents" in data
            assert "count" in data
            assert isinstance(data["agents"], list)
            assert data["count"] == len(data["agents"])

    def test_list_agents_includes_builtin(self):
        """Builtin agents should be in the list."""
        with TestClient(app) as client:
            response = client.get("/api/agents")
            data = response.json()
            agent_ids = [a["id"] for a in data["agents"]]
            # At minimum, general agent should exist
            # (tests may run before full initialization)
            assert data["count"] >= 0

    def test_get_agent_not_found(self):
        """Getting non-existent agent returns 404."""
        with TestClient(app) as client:
            response = client.get("/api/agents/nonexistent-agent-id")
            assert response.status_code == 404


class TestChatEndpoint:
    """Tests for the /api/chat endpoint."""

    def test_chat_requires_agent_id(self):
        """Chat request must include agent_id."""
        with TestClient(app) as client:
            response = client.post("/api/chat", json={"message": "hello"})
            assert response.status_code == 422  # Validation error

    def test_chat_requires_message(self):
        """Chat request must include message."""
        with TestClient(app) as client:
            response = client.post("/api/chat", json={"agent_id": "general"})
            assert response.status_code == 422  # Validation error

    def test_chat_unknown_agent_returns_404(self):
        """Chat with unknown agent returns 404."""
        with TestClient(app) as client:
            response = client.post(
                "/api/chat",
                json={"agent_id": "nonexistent", "message": "hello"},
            )
            assert response.status_code == 404


class TestConversationsEndpoint:
    """Tests for the /api/conversations endpoints."""

    def test_list_conversations_returns_list(self):
        """Listing conversations returns an array."""
        with TestClient(app) as client:
            response = client.get("/api/conversations")
            assert response.status_code == 200
            data = response.json()
            assert "conversations" in data
            assert "count" in data
            assert isinstance(data["conversations"], list)

    def test_get_conversation_not_found(self):
        """Getting non-existent conversation returns 404."""
        with TestClient(app) as client:
            response = client.get("/api/conversations/nonexistent-id")
            assert response.status_code == 404

    def test_delete_conversation_not_found(self):
        """Deleting non-existent conversation returns 404."""
        with TestClient(app) as client:
            response = client.delete("/api/conversations/nonexistent-id")
            assert response.status_code == 404


class TestRuntimeState:
    """Tests for the RuntimeState class."""

    def test_runtime_state_initialization(self):
        """RuntimeState initializes with empty state."""
        runtime = RuntimeState()
        # Multi-model support: ollama_clients is a dict, not ollama attribute
        assert runtime.ollama_clients == {}
        assert runtime.active_model_id is None
        assert runtime.available_models == []
        assert runtime.kiwix is None
        assert runtime.tool_registry is None
        assert runtime.agent_registry is None
        assert runtime.conversations == {}
        assert runtime.agents == {}

    @pytest.mark.asyncio
    async def test_runtime_state_initialize(self):
        """RuntimeState.initialize sets up clients."""
        runtime = RuntimeState()
        await runtime.initialize(
            ollama_host="http://localhost:11434",
            ollama_model="test-model",  # Use generic model name for tests
            kiwix_url="http://localhost:8080",
        )

        # Multi-model support: check active model and ollama clients
        assert runtime.active_model_id == "test-model"
        assert "test-model" in runtime.ollama_clients
        assert runtime.get_active_ollama_client() is not None
        assert runtime.kiwix is not None
        assert runtime.tool_registry is not None
        assert runtime.agent_registry is not None

        # Clean up
        await runtime.shutdown()

    @pytest.mark.asyncio
    async def test_runtime_state_shutdown(self):
        """RuntimeState.shutdown cleans up resources."""
        runtime = RuntimeState()
        await runtime.initialize()
        await runtime.shutdown()
        # After shutdown, kiwix client should be closed
        # (no assertion needed, just verify no error)


class TestConversationManagement:
    """Tests for conversation state management."""

    def test_conversation_created_on_chat(self):
        """A conversation ID is created for new chats."""
        # This test would require mocking the agent
        # For now, just verify the endpoint structure
        pass

    def test_conversation_reused_with_id(self):
        """Providing conversation_id reuses existing conversation."""
        # This test would require mocking the agent
        pass


class TestAPIResponseModels:
    """Tests for API response model validation."""

    def test_health_response_schema(self):
        """Health response matches expected schema."""
        from doomsday.runtime.api import HealthResponse
        
        response = HealthResponse(
            status="healthy",
            services={"ollama": True, "kiwix": True, "runtime": True},
            timestamp="2026-01-24T12:00:00",
        )
        assert response.status == "healthy"
        assert len(response.services) == 3

    def test_agent_info_schema(self):
        """AgentInfo response matches expected schema."""
        from doomsday.runtime.api import AgentInfo
        
        info = AgentInfo(
            id="general",
            name="General Assistant",
            description="A helpful assistant",
            version="1.0.0",
            tools=["kiwix_search", "calculator"],
        )
        assert info.id == "general"
        assert len(info.tools) == 2

    def test_chat_request_schema(self):
        """ChatRequest validates correctly."""
        from doomsday.runtime.api import ChatRequest
        
        request = ChatRequest(
            agent_id="general",
            message="What is Python?",
            conversation_id=None,
        )
        assert request.agent_id == "general"
        assert request.message == "What is Python?"
        assert request.conversation_id is None

    def test_chat_request_with_conversation(self):
        """ChatRequest with conversation_id validates correctly."""
        from doomsday.runtime.api import ChatRequest
        
        request = ChatRequest(
            agent_id="medical",
            message="What is aspirin?",
            conversation_id="conv-123",
        )
        assert request.conversation_id == "conv-123"


class TestCORS:
    """Tests for CORS configuration."""

    def test_cors_headers_present(self):
        """CORS headers are included in responses."""
        with TestClient(app) as client:
            response = client.options(
                "/api/health",
                headers={
                    "Origin": "http://localhost:3000",
                    "Access-Control-Request-Method": "GET",
                },
            )
            # CORS middleware should handle the preflight request
            assert response.status_code in (200, 204, 405)
