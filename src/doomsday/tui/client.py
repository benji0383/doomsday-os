"""
Server-Sent Events (SSE) client for streaming chat responses.

Handles connecting to the agent runtime API and streaming events.
"""

import asyncio
import json
import logging
from dataclasses import dataclass, field
from typing import AsyncIterator

import httpx

logger = logging.getLogger(__name__)


@dataclass
class ChatEvent:
    """A single event from the chat stream."""
    
    event: str  # "message", "tool_call", "tool_result", "done", "error"
    data: dict

    @classmethod
    def from_sse(cls, event_type: str, data_line: str) -> "ChatEvent":
        """Parse a ChatEvent from SSE format."""
        try:
            data = json.loads(data_line)
        except json.JSONDecodeError:
            data = {"raw": data_line}
        return cls(event=event_type, data=data)


@dataclass 
class AgentInfo:
    """Information about an available agent."""
    
    id: str
    name: str
    description: str
    version: str
    tools: list[str] = field(default_factory=list)


@dataclass
class ConversationInfo:
    """Information about a conversation."""
    
    id: str
    agent_id: str
    title: str
    message_count: int
    created_at: str
    updated_at: str


@dataclass
class HealthStatus:
    """Health status of runtime services."""
    
    status: str
    services: dict[str, bool]
    timestamp: str
    active_model: str | None = None
    
    @property
    def is_healthy(self) -> bool:
        """Check if all services are healthy."""
        return self.status == "healthy" and all(self.services.values())


@dataclass
class ModelInfo:
    """Information about an available model."""
    
    id: str
    name: str
    active: bool
    min_ram_gb: int = 0
    size_gb: float = 0.0


class APIClient:
    """
    Client for the Doomsday OS Agent Runtime API.
    
    Supports both regular REST calls and SSE streaming for chat.
    """
    
    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        timeout: float = 30.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._client: httpx.AsyncClient | None = None
    
    async def __aenter__(self) -> "APIClient":
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(self.timeout, connect=5.0),
        )
        return self
    
    async def __aexit__(self, *args) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None
    
    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            raise RuntimeError("APIClient must be used as async context manager")
        return self._client
    
    # ============================================================
    # Health Check
    # ============================================================
    
    async def health_check(self) -> HealthStatus:
        """Check the health of the runtime services."""
        try:
            response = await self.client.get("/api/health")
            response.raise_for_status()
            data = response.json()
            return HealthStatus(
                status=data["status"],
                services=data["services"],
                timestamp=data["timestamp"],
                active_model=data.get("active_model"),
            )
        except httpx.HTTPError as e:
            logger.warning(f"Health check failed: {e}")
            return HealthStatus(
                status="unhealthy",
                services={"api": False},
                timestamp="",
            )
    
    # ============================================================
    # Models (Multi-Model Support)
    # ============================================================
    
    async def list_models(self) -> list[ModelInfo]:
        """Get list of available models."""
        try:
            response = await self.client.get("/api/models")
            response.raise_for_status()
            data = response.json()
            return [
                ModelInfo(
                    id=model["id"],
                    name=model["name"],
                    active=model["active"],
                    min_ram_gb=model.get("min_ram_gb", 0),
                    size_gb=model.get("size_gb", 0.0),
                )
                for model in data["models"]
            ]
        except httpx.HTTPError as e:
            logger.warning(f"Failed to list models: {e}")
            return []
    
    async def select_model(self, model_id: str) -> bool:
        """Select a model as the active model."""
        try:
            response = await self.client.post(f"/api/models/{model_id}/select")
            response.raise_for_status()
            return True
        except httpx.HTTPError as e:
            logger.warning(f"Failed to select model: {e}")
            return False
    
    # ============================================================
    # Agents
    # ============================================================
    
    async def list_agents(self) -> list[AgentInfo]:
        """Get list of available agents."""
        response = await self.client.get("/api/agents")
        response.raise_for_status()
        data = response.json()
        return [
            AgentInfo(
                id=agent["id"],
                name=agent["name"],
                description=agent["description"],
                version=agent["version"],
                tools=agent.get("tools", []),
            )
            for agent in data["agents"]
        ]
    
    # ============================================================
    # Conversations
    # ============================================================
    
    async def list_conversations(self) -> list[ConversationInfo]:
        """Get list of all conversations."""
        response = await self.client.get("/api/conversations")
        response.raise_for_status()
        data = response.json()
        return [
            ConversationInfo(
                id=conv["id"],
                agent_id=conv["agent_id"],
                title=conv["title"],
                message_count=conv["message_count"],
                created_at=conv["created_at"],
                updated_at=conv["updated_at"],
            )
            for conv in data["conversations"]
        ]
    
    async def get_conversation(self, conversation_id: str) -> dict:
        """Get full conversation with messages."""
        response = await self.client.get(f"/api/conversations/{conversation_id}")
        response.raise_for_status()
        return response.json()
    
    async def delete_conversation(self, conversation_id: str) -> None:
        """Delete a conversation."""
        response = await self.client.delete(f"/api/conversations/{conversation_id}")
        response.raise_for_status()
    
    # ============================================================
    # Chat (Streaming)
    # ============================================================
    
    async def chat_stream(
        self,
        agent_id: str,
        message: str,
        conversation_id: str | None = None,
        model_id: str | None = None,
    ) -> AsyncIterator[ChatEvent]:
        """
        Send a message and stream the response.
        
        Yields ChatEvent objects as they arrive.
        
        Args:
            agent_id: ID of the agent to chat with
            message: User message
            conversation_id: Optional conversation ID for context
            model_id: Optional model ID override for this chat
            
        Yields:
            ChatEvent objects (message, tool_call, tool_result, done, error)
        """
        payload = {
            "agent_id": agent_id,
            "message": message,
        }
        if conversation_id:
            payload["conversation_id"] = conversation_id
        if model_id:
            payload["model_id"] = model_id
        
        async with self.client.stream(
            "POST",
            "/api/chat",
            json=payload,
            headers={"Accept": "text/event-stream"},
            timeout=httpx.Timeout(300.0, connect=5.0),  # Long timeout for streaming
        ) as response:
            response.raise_for_status()
            
            event_type = "message"
            async for line in response.aiter_lines():
                line = line.strip()
                if not line:
                    continue
                
                # Parse SSE format
                if line.startswith("event:"):
                    event_type = line[6:].strip()
                elif line.startswith("data:"):
                    data_str = line[5:].strip()
                    yield ChatEvent.from_sse(event_type, data_str)
                    event_type = "message"  # Reset to default
    
    async def chat_sync(
        self,
        agent_id: str,
        message: str,
        conversation_id: str | None = None,
    ) -> dict:
        """
        Send a message and wait for full response (non-streaming).
        
        Returns the complete chat response.
        """
        payload = {
            "agent_id": agent_id,
            "message": message,
        }
        if conversation_id:
            payload["conversation_id"] = conversation_id
        
        # Collect streaming events into full response
        response_text = ""
        tool_calls = []
        conversation_id_out = None
        
        async for event in self.chat_stream(agent_id, message, conversation_id):
            if event.event == "message":
                response_text += event.data.get("content", "")
            elif event.event == "tool_call":
                tool_calls.append(event.data)
            elif event.event == "done":
                conversation_id_out = event.data.get("conversation_id")
        
        return {
            "response": response_text,
            "tool_calls": tool_calls,
            "conversation_id": conversation_id_out,
        }


async def main():
    """Simple test of the API client."""
    async with APIClient() as client:
        # Health check
        health = await client.health_check()
        print(f"Health: {health.status}")
        print(f"Services: {health.services}")
        
        # List agents
        agents = await client.list_agents()
        print(f"\nAgents ({len(agents)}):")
        for agent in agents:
            print(f"  - {agent.name} ({agent.id})")


if __name__ == "__main__":
    asyncio.run(main())
