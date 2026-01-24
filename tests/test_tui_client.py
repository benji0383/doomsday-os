"""
Tests for the TUI client module.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from doomsday.tui.client import (
    APIClient,
    AgentInfo,
    ChatEvent,
    ConversationInfo,
    HealthStatus,
)


class TestChatEvent:
    """Tests for ChatEvent dataclass."""
    
    def test_from_sse_with_json(self):
        """Test parsing SSE with valid JSON data."""
        event = ChatEvent.from_sse("message", '{"content": "Hello"}')
        assert event.event == "message"
        assert event.data == {"content": "Hello"}
    
    def test_from_sse_with_invalid_json(self):
        """Test parsing SSE with invalid JSON falls back to raw."""
        event = ChatEvent.from_sse("error", "not json")
        assert event.event == "error"
        assert event.data == {"raw": "not json"}
    
    def test_from_sse_tool_call(self):
        """Test parsing tool_call event."""
        data = '{"name": "kiwix_search", "args": {"query": "test"}}'
        event = ChatEvent.from_sse("tool_call", data)
        assert event.event == "tool_call"
        assert event.data["name"] == "kiwix_search"


class TestHealthStatus:
    """Tests for HealthStatus dataclass."""
    
    def test_is_healthy_true(self):
        """Test healthy status when all services are up."""
        status = HealthStatus(
            status="healthy",
            services={"ollama": True, "kiwix": True},
            timestamp="2026-01-24T00:00:00",
        )
        assert status.is_healthy is True
    
    def test_is_healthy_false_status(self):
        """Test unhealthy when status is not healthy."""
        status = HealthStatus(
            status="unhealthy",
            services={"ollama": True, "kiwix": True},
            timestamp="",
        )
        assert status.is_healthy is False
    
    def test_is_healthy_false_services(self):
        """Test unhealthy when a service is down."""
        status = HealthStatus(
            status="healthy",
            services={"ollama": True, "kiwix": False},
            timestamp="",
        )
        assert status.is_healthy is False


class TestAgentInfo:
    """Tests for AgentInfo dataclass."""
    
    def test_default_tools(self):
        """Test that tools defaults to empty list."""
        agent = AgentInfo(
            id="test",
            name="Test Agent",
            description="A test agent",
            version="1.0.0",
        )
        assert agent.tools == []
    
    def test_with_tools(self):
        """Test agent with tools."""
        agent = AgentInfo(
            id="test",
            name="Test Agent",
            description="A test agent",
            version="1.0.0",
            tools=["kiwix_search", "calculator"],
        )
        assert len(agent.tools) == 2


class TestConversationInfo:
    """Tests for ConversationInfo dataclass."""
    
    def test_fields(self):
        """Test conversation info fields."""
        conv = ConversationInfo(
            id="conv-123",
            agent_id="medical",
            title="Test Conversation",
            message_count=5,
            created_at="2026-01-24T00:00:00",
            updated_at="2026-01-24T01:00:00",
        )
        assert conv.id == "conv-123"
        assert conv.agent_id == "medical"
        assert conv.message_count == 5


class TestAPIClient:
    """Tests for APIClient."""
    
    def test_init(self):
        """Test client initialization."""
        client = APIClient(base_url="http://test:8000")
        assert client.base_url == "http://test:8000"
        assert client.timeout == 30.0
    
    def test_init_strips_trailing_slash(self):
        """Test that trailing slashes are stripped from URL."""
        client = APIClient(base_url="http://test:8000/")
        assert client.base_url == "http://test:8000"
    
    def test_client_property_raises_without_context(self):
        """Test that accessing client without context raises."""
        api_client = APIClient()
        with pytest.raises(RuntimeError, match="must be used as async context manager"):
            _ = api_client.client
    
    @pytest.mark.asyncio
    async def test_context_manager(self):
        """Test that client can be used as context manager."""
        async with APIClient() as client:
            assert client._client is not None
        assert client._client is None
    
    @pytest.mark.asyncio
    async def test_health_check_failure(self):
        """Test health check returns unhealthy on connection error."""
        # Use a port that's likely not in use
        async with APIClient(base_url="http://localhost:59999") as client:
            health = await client.health_check()
            assert health.status == "unhealthy"
            assert health.is_healthy is False
