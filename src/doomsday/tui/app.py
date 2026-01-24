"""
Doomsday OS TUI Application.

A terminal-based chat interface for interacting with AI agents.
"""

import asyncio
import logging
import uuid
from datetime import datetime

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Button, Footer, Header, Label, ListView, Static

from doomsday.tui.client import APIClient, AgentInfo, ChatEvent
from doomsday.tui.theme import DOOMSDAY_CSS
from doomsday.tui.widgets import (
    AgentTab,
    ChatInput,
    ConversationData,
    ConversationItem,
    EmptyState,
    MessageData,
    MessageList,
    StatusBar,
    ThinkingIndicator,
)

logger = logging.getLogger(__name__)


class DoomsdayApp(App):
    """
    Doomsday OS TUI Chat Application.
    
    Features:
    - Agent selection via tabs
    - Conversation history sidebar
    - Streaming chat responses
    - Tool call visibility
    - Vim-style keybindings
    """
    
    CSS = DOOMSDAY_CSS
    
    TITLE = "Doomsday OS"
    SUB_TITLE = "AI Agent Interface"
    
    BINDINGS = [
        Binding("q", "quit", "Quit", show=True),
        Binding("n", "new_conversation", "New Chat", show=True),
        Binding("tab", "cycle_agent", "Next Agent", show=True),
        Binding("?", "show_help", "Help", show=True),
        Binding("escape", "focus_input", "Focus Input", show=False),
        Binding("j", "scroll_down", "Scroll Down", show=False),
        Binding("k", "scroll_up", "Scroll Up", show=False),
        Binding("g", "scroll_top", "Scroll Top", show=False),
        Binding("G", "scroll_bottom", "Scroll Bottom", show=False),
    ]
    
    def __init__(
        self,
        api_url: str = "http://localhost:8000",
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.api_url = api_url
        self._api_client: APIClient | None = None
        
        # State
        self.agents: list[AgentInfo] = []
        self.current_agent_id: str | None = None
        self.conversations: dict[str, ConversationData] = {}
        self.current_conversation_id: str | None = None
        self._is_processing = False
    
    def compose(self) -> ComposeResult:
        yield Header()
        
        with Horizontal(id="main-container"):
            # Sidebar
            with Vertical(id="sidebar"):
                yield Label("Conversations", id="sidebar-header")
                yield ListView(id="conversation-list")
                yield Button("+ New Chat", id="new-chat-btn", variant="primary")
            
            # Main chat area
            with Vertical(id="chat-area"):
                # Agent tabs
                with Horizontal(id="agent-tabs"):
                    yield Label("Agents:", id="agent-label")
                    # Tabs will be added dynamically
                
                # Message area
                yield MessageList(id="messages")
                yield ThinkingIndicator(id="thinking")
                
                # Empty state (shown when no messages)
                yield EmptyState(
                    title="👋 Welcome to Doomsday OS",
                    hint="Select an agent and start chatting!",
                    id="empty-state",
                )
                
                # Input
                yield ChatInput(id="chat-input")
        
        yield StatusBar(id="status-bar")
        yield Footer()
    
    async def on_mount(self) -> None:
        """Initialize the application on mount."""
        # Create API client
        self._api_client = APIClient(base_url=self.api_url)
        await self._api_client.__aenter__()
        
        # Check health and load data
        await self._check_health()
        await self._load_agents()
        await self._load_conversations()
        
        # Start health check timer
        self.set_interval(30, self._check_health)
        
        # Focus input
        self.query_one("#chat-input", ChatInput).focus_input()
    
    async def on_unmount(self) -> None:
        """Cleanup on unmount."""
        if self._api_client:
            await self._api_client.__aexit__(None, None, None)
    
    # ============================================================
    # API Interactions
    # ============================================================
    
    async def _check_health(self) -> None:
        """Check runtime health status."""
        if not self._api_client:
            return
        
        try:
            health = await self._api_client.health_check()
            status_bar = self.query_one("#status-bar", StatusBar)
            status_bar.update_status(
                ollama=health.services.get("ollama", False),
                kiwix=health.services.get("kiwix", False),
                api=health.status == "healthy",
            )
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            status_bar = self.query_one("#status-bar", StatusBar)
            status_bar.update_status(api=False)
    
    async def _load_agents(self) -> None:
        """Load available agents from API."""
        if not self._api_client:
            return
        
        try:
            self.agents = await self._api_client.list_agents()
            
            # Add agent tabs
            tabs_container = self.query_one("#agent-tabs", Horizontal)
            for agent in self.agents:
                tab = AgentTab(agent.id, agent.name, id=f"agent-{agent.id}")
                tabs_container.mount(tab)
            
            # Select first agent
            if self.agents:
                await self._select_agent(self.agents[0].id)
        except Exception as e:
            logger.error(f"Failed to load agents: {e}")
            self.notify(f"Failed to load agents: {e}", severity="error")
    
    async def _load_conversations(self) -> None:
        """Load conversation list from API."""
        if not self._api_client:
            return
        
        try:
            conv_list = await self._api_client.list_conversations()
            
            list_view = self.query_one("#conversation-list", ListView)
            list_view.clear()
            
            for conv_info in conv_list:
                conv_data = ConversationData(
                    id=conv_info.id,
                    agent_id=conv_info.agent_id,
                    title=conv_info.title,
                )
                self.conversations[conv_info.id] = conv_data
                list_view.append(ConversationItem(conv_data))
        except Exception as e:
            logger.error(f"Failed to load conversations: {e}")
    
    async def _select_agent(self, agent_id: str) -> None:
        """Select an agent."""
        # Update tab styling
        for tab in self.query(AgentTab):
            if tab.agent_id == agent_id:
                tab.add_class("-active")
            else:
                tab.remove_class("-active")
        
        self.current_agent_id = agent_id
        
        # Start new conversation with this agent
        await self._new_conversation()
    
    async def _new_conversation(self) -> None:
        """Start a new conversation."""
        if not self.current_agent_id:
            return
        
        conv_id = str(uuid.uuid4())
        conv = ConversationData(
            id=conv_id,
            agent_id=self.current_agent_id,
            title="New Conversation",
        )
        self.conversations[conv_id] = conv
        self.current_conversation_id = conv_id
        
        # Clear messages
        messages = self.query_one("#messages", MessageList)
        messages.clear_messages()
        
        # Show empty state
        self.query_one("#empty-state", EmptyState).display = True
    
    async def _send_message(self, text: str) -> None:
        """Send a message to the current agent."""
        if not self._api_client or not self.current_agent_id:
            self.notify("No agent selected", severity="warning")
            return
        
        if self._is_processing:
            return
        
        self._is_processing = True
        chat_input = self.query_one("#chat-input", ChatInput)
        chat_input.disable()
        
        # Hide empty state
        self.query_one("#empty-state", EmptyState).display = False
        
        # Add user message
        messages = self.query_one("#messages", MessageList)
        user_msg = MessageData(role="user", content=text)
        messages.add_message(user_msg)
        
        # Show thinking indicator
        thinking = self.query_one("#thinking", ThinkingIndicator)
        thinking.show()
        
        # Stream response
        assistant_content = ""
        try:
            async for event in self._api_client.chat_stream(
                agent_id=self.current_agent_id,
                message=text,
                conversation_id=self.current_conversation_id,
            ):
                if event.event == "message":
                    content = event.data.get("content", "")
                    assistant_content += content
                
                elif event.event == "tool_call":
                    # Show tool call
                    tool_msg = MessageData(
                        role="tool",
                        content=f"Calling: {event.data.get('name', 'unknown')}",
                        tool_name=event.data.get("name"),
                    )
                    messages.add_message(tool_msg)
                
                elif event.event == "tool_result":
                    # Update last tool message with result
                    result = event.data.get("result", "")
                    # For now just log it
                    logger.debug(f"Tool result: {result[:100]}")
                
                elif event.event == "done":
                    self.current_conversation_id = event.data.get("conversation_id")
                
                elif event.event == "error":
                    self.notify(
                        f"Error: {event.data.get('message', 'Unknown error')}",
                        severity="error",
                    )
            
            # Add assistant response
            if assistant_content:
                assistant_msg = MessageData(role="assistant", content=assistant_content)
                messages.add_message(assistant_msg)
                
                # Update conversation title if first message
                if self.current_conversation_id:
                    conv = self.conversations.get(self.current_conversation_id)
                    if conv and conv.title == "New Conversation":
                        # Use first few words of user message as title
                        conv.title = text[:30] + ("..." if len(text) > 30 else "")
        
        except Exception as e:
            logger.error(f"Chat error: {e}")
            self.notify(f"Error: {e}", severity="error")
        
        finally:
            thinking.hide()
            chat_input.enable()
            chat_input.focus_input()
            self._is_processing = False
    
    # ============================================================
    # Event Handlers
    # ============================================================
    
    async def on_chat_input_submitted(self, event: ChatInput.Submitted) -> None:
        """Handle chat input submission."""
        await self._send_message(event.text)
    
    async def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button presses."""
        if event.button.id == "new-chat-btn":
            await self._new_conversation()
        elif isinstance(event.button, AgentTab):
            await self._select_agent(event.button.agent_id)
    
    async def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Handle conversation selection."""
        if event.list_view.id == "conversation-list":
            if isinstance(event.item, ConversationItem):
                conv = event.item.conversation
                self.current_conversation_id = conv.id
                
                # Load conversation messages
                if self._api_client:
                    try:
                        data = await self._api_client.get_conversation(conv.id)
                        messages = self.query_one("#messages", MessageList)
                        messages.clear_messages()
                        
                        for msg in data.get("messages", []):
                            msg_data = MessageData(
                                role=msg["role"],
                                content=msg["content"],
                                tool_name=msg.get("tool_name"),
                                tool_result=msg.get("tool_result"),
                            )
                            messages.add_message(msg_data)
                        
                        # Hide empty state if we have messages
                        if data.get("messages"):
                            self.query_one("#empty-state", EmptyState).display = False
                    except Exception as e:
                        logger.error(f"Failed to load conversation: {e}")
    
    # ============================================================
    # Actions (Keybindings)
    # ============================================================
    
    def action_quit(self) -> None:
        """Quit the application."""
        self.exit()
    
    async def action_new_conversation(self) -> None:
        """Start a new conversation."""
        await self._new_conversation()
    
    async def action_cycle_agent(self) -> None:
        """Cycle to the next agent."""
        if not self.agents:
            return
        
        current_idx = 0
        for i, agent in enumerate(self.agents):
            if agent.id == self.current_agent_id:
                current_idx = i
                break
        
        next_idx = (current_idx + 1) % len(self.agents)
        await self._select_agent(self.agents[next_idx].id)
    
    def action_show_help(self) -> None:
        """Show help dialog."""
        self.notify(
            "Keybindings:\n"
            "  q - Quit\n"
            "  n - New conversation\n"
            "  Tab - Cycle agents\n"
            "  j/k - Scroll up/down\n"
            "  g/G - Scroll to top/bottom",
            title="Help",
        )
    
    def action_focus_input(self) -> None:
        """Focus the chat input."""
        self.query_one("#chat-input", ChatInput).focus_input()
    
    def action_scroll_down(self) -> None:
        """Scroll messages down."""
        messages = self.query_one("#messages", MessageList)
        messages.scroll_down()
    
    def action_scroll_up(self) -> None:
        """Scroll messages up."""
        messages = self.query_one("#messages", MessageList)
        messages.scroll_up()
    
    def action_scroll_top(self) -> None:
        """Scroll to top of messages."""
        messages = self.query_one("#messages", MessageList)
        messages.scroll_home()
    
    def action_scroll_bottom(self) -> None:
        """Scroll to bottom of messages."""
        messages = self.query_one("#messages", MessageList)
        messages.scroll_end()


def run_tui(api_url: str = "http://localhost:8000") -> None:
    """Run the TUI application."""
    app = DoomsdayApp(api_url=api_url)
    app.run()


if __name__ == "__main__":
    run_tui()
