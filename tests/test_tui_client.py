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


class TestDoomsdayAppCommands:
    """Tests for TUI command handling."""
    
    def test_app_init_with_urls(self):
        """Test DoomsdayApp can be initialized with custom URLs."""
        from doomsday.tui.app import DoomsdayApp
        
        app = DoomsdayApp(
            api_url="http://api:8000",
            kiwix_url="http://kiwix:8080",
            gui_url="http://gui:3000",
        )
        assert app.api_url == "http://api:8000"
        assert app.kiwix_url == "http://kiwix:8080"
        assert app.gui_url == "http://gui:3000"
    
    def test_app_init_default_gui_url(self):
        """Test DoomsdayApp defaults gui_url to api_url."""
        from doomsday.tui.app import DoomsdayApp
        
        app = DoomsdayApp(api_url="http://api:8000")
        assert app.gui_url == "http://api:8000"
    
    def test_is_command_true(self):
        """Test _is_command returns True for commands."""
        from doomsday.tui.app import DoomsdayApp
        
        app = DoomsdayApp()
        assert app._is_command(":kiwix") is True
        assert app._is_command(":gui") is True
        assert app._is_command(":help") is True
        assert app._is_command(":kiwix aspirin") is True
    
    def test_is_command_false(self):
        """Test _is_command returns False for non-commands."""
        from doomsday.tui.app import DoomsdayApp
        
        app = DoomsdayApp()
        assert app._is_command("hello") is False
        assert app._is_command("what is aspirin?") is False
        assert app._is_command("") is False
        assert app._is_command(" :kiwix") is False  # Space before colon
    
    def test_commands_dict_exists(self):
        """Test that TUI_COMMANDS dict is defined (renamed from COMMANDS)."""
        from doomsday.tui.app import DoomsdayApp
        
        assert "kiwix" in DoomsdayApp.TUI_COMMANDS
        assert "gui" in DoomsdayApp.TUI_COMMANDS
        assert "help" in DoomsdayApp.TUI_COMMANDS
        assert "quit" in DoomsdayApp.TUI_COMMANDS
    
    def test_cmd_kiwix_basic(self):
        """Test _cmd_kiwix opens correct URL."""
        from doomsday.tui.app import DoomsdayApp
        
        app = DoomsdayApp(kiwix_url="http://kiwix:8080")
        
        with patch.object(app, '_open_browser') as mock_open:
            with patch.object(app, 'notify'):
                app._cmd_kiwix("")
                mock_open.assert_called_once_with("http://kiwix:8080")
    
    def test_cmd_kiwix_with_query(self):
        """Test _cmd_kiwix with search query."""
        from doomsday.tui.app import DoomsdayApp
        
        app = DoomsdayApp(kiwix_url="http://kiwix:8080")
        
        with patch.object(app, '_open_browser') as mock_open:
            with patch.object(app, 'notify'):
                app._cmd_kiwix("aspirin")
                mock_open.assert_called_once_with("http://kiwix:8080/search?pattern=aspirin")
    
    def test_cmd_gui(self):
        """Test _cmd_gui opens correct URL."""
        from doomsday.tui.app import DoomsdayApp
        
        app = DoomsdayApp(gui_url="http://gui:3000")
        
        with patch.object(app, '_open_browser') as mock_open:
            with patch.object(app, 'notify'):
                app._cmd_gui("")
                mock_open.assert_called_once_with("http://gui:3000")
    
    @pytest.mark.asyncio
    async def test_handle_command_kiwix(self):
        """Test _handle_command dispatches to _cmd_kiwix."""
        from doomsday.tui.app import DoomsdayApp
        
        app = DoomsdayApp()
        
        with patch.object(app, '_cmd_kiwix') as mock_cmd:
            await app._handle_command(":kiwix aspirin")
            mock_cmd.assert_called_once_with("aspirin")
    
    @pytest.mark.asyncio
    async def test_handle_command_gui(self):
        """Test _handle_command dispatches to _cmd_gui."""
        from doomsday.tui.app import DoomsdayApp
        
        app = DoomsdayApp()
        
        with patch.object(app, '_cmd_gui') as mock_cmd:
            await app._handle_command(":gui")
            mock_cmd.assert_called_once_with("")
    
    @pytest.mark.asyncio
    async def test_handle_command_help(self):
        """Test _handle_command dispatches to _cmd_help."""
        from doomsday.tui.app import DoomsdayApp
        
        app = DoomsdayApp()
        
        with patch.object(app, '_cmd_help') as mock_cmd:
            await app._handle_command(":help")
            mock_cmd.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_handle_command_unknown(self):
        """Test _handle_command notifies for unknown command."""
        from doomsday.tui.app import DoomsdayApp
        
        app = DoomsdayApp()
        
        with patch.object(app, 'notify') as mock_notify:
            await app._handle_command(":unknown")
            mock_notify.assert_called_once()
            # Check that it mentions "unknown" in the message
            call_args = mock_notify.call_args
            assert "unknown" in call_args[0][0].lower()
