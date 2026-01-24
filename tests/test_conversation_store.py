"""Tests for the ConversationStore."""

import asyncio
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

from doomsday.agents import Citation, Conversation, Message
from doomsday.runtime.conversation_store import ConversationStore


@pytest.fixture
def temp_db_path():
    """Create a temporary database path."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir) / "test_conversations.db"


@pytest.fixture
async def store(temp_db_path):
    """Create a ConversationStore for testing."""
    store = ConversationStore(temp_db_path)
    await store.connect()
    yield store
    await store.close()


@pytest.mark.asyncio
async def test_create_and_get_conversation(store):
    """Test creating and retrieving a conversation."""
    conv = Conversation(
        id="test-conv-1",
        agent_id="medical",
        title="Test Conversation",
    )
    
    await store.save_conversation(conv)
    
    # Retrieve it
    loaded = await store.get_conversation("test-conv-1")
    
    assert loaded is not None
    assert loaded.id == "test-conv-1"
    assert loaded.agent_id == "medical"
    assert loaded.title == "Test Conversation"


@pytest.mark.asyncio
async def test_conversation_not_found(store):
    """Test getting a non-existent conversation."""
    result = await store.get_conversation("non-existent")
    assert result is None


@pytest.mark.asyncio
async def test_save_messages(store):
    """Test saving messages to a conversation."""
    conv = Conversation(
        id="test-conv-2",
        agent_id="general",
        title="Chat about science",
    )
    await store.save_conversation(conv)
    
    # Save user message
    user_msg = Message(
        role="user",
        content="What is DNA?",
    )
    await store.save_message(conv.id, user_msg)
    
    # Save assistant message with citations
    assistant_msg = Message(
        role="assistant",
        content="DNA is deoxyribonucleic acid...",
        citations=[
            Citation(
                book="wikipedia_en",
                path="/wiki/DNA",
                title="DNA",
                section="Introduction",
            ),
        ],
    )
    await store.save_message(conv.id, assistant_msg)
    
    # Load and verify
    loaded = await store.get_conversation("test-conv-2")
    assert loaded is not None
    assert len(loaded.messages) == 2
    
    assert loaded.messages[0].role == "user"
    assert loaded.messages[0].content == "What is DNA?"
    
    assert loaded.messages[1].role == "assistant"
    assert len(loaded.messages[1].citations) == 1
    assert loaded.messages[1].citations[0].book == "wikipedia_en"
    assert loaded.messages[1].citations[0].section == "Introduction"


@pytest.mark.asyncio
async def test_save_tool_message(store):
    """Test saving a tool result message."""
    conv = Conversation(
        id="test-conv-3",
        agent_id="medical",
        title="Tool test",
    )
    await store.save_conversation(conv)
    
    tool_msg = Message(
        role="tool",
        content="",
        tool_name="kiwix_search",
        tool_result='{"results": [{"title": "Aspirin"}]}',
    )
    await store.save_message(conv.id, tool_msg)
    
    loaded = await store.get_conversation("test-conv-3")
    assert loaded is not None
    assert len(loaded.messages) == 1
    assert loaded.messages[0].tool_name == "kiwix_search"
    assert "Aspirin" in loaded.messages[0].tool_result


@pytest.mark.asyncio
async def test_list_conversations(store):
    """Test listing conversations."""
    # Create several conversations
    for i in range(5):
        conv = Conversation(
            id=f"list-test-{i}",
            agent_id="general",
            title=f"Conversation {i}",
        )
        await store.save_conversation(conv)
        # Add a small delay to ensure different timestamps
        await asyncio.sleep(0.01)
    
    # List all
    convs = await store.list_conversations()
    assert len(convs) == 5
    
    # Should be ordered by updated_at DESC
    for i in range(len(convs) - 1):
        assert convs[i].updated_at >= convs[i + 1].updated_at
    
    # Test limit
    limited = await store.list_conversations(limit=3)
    assert len(limited) == 3
    
    # Test offset
    offset = await store.list_conversations(limit=2, offset=2)
    assert len(offset) == 2


@pytest.mark.asyncio
async def test_delete_conversation(store):
    """Test deleting a conversation."""
    conv = Conversation(
        id="delete-test",
        agent_id="survival",
        title="To be deleted",
    )
    await store.save_conversation(conv)
    
    # Add a message
    msg = Message(role="user", content="Hello")
    await store.save_message(conv.id, msg)
    
    # Delete
    result = await store.delete_conversation("delete-test")
    assert result is True
    
    # Verify gone
    loaded = await store.get_conversation("delete-test")
    assert loaded is None
    
    # Delete non-existent
    result = await store.delete_conversation("delete-test")
    assert result is False


@pytest.mark.asyncio
async def test_update_conversation(store):
    """Test updating a conversation."""
    conv = Conversation(
        id="update-test",
        agent_id="general",
        title="Original Title",
    )
    await store.save_conversation(conv)
    
    # Update title
    conv.title = "Updated Title"
    conv.updated_at = datetime.now()
    await store.save_conversation(conv)
    
    # Verify
    loaded = await store.get_conversation("update-test")
    assert loaded is not None
    assert loaded.title == "Updated Title"


@pytest.mark.asyncio
async def test_get_conversation_count(store):
    """Test counting conversations."""
    initial = await store.get_conversation_count()
    assert initial == 0
    
    for i in range(3):
        conv = Conversation(
            id=f"count-test-{i}",
            agent_id="general",
            title=f"Count test {i}",
        )
        await store.save_conversation(conv)
    
    count = await store.get_conversation_count()
    assert count == 3


@pytest.mark.asyncio
async def test_search_conversations(store):
    """Test searching conversations."""
    # Create conversations with different titles
    conv1 = Conversation(
        id="search-1",
        agent_id="medical",
        title="Headache remedies",
    )
    await store.save_conversation(conv1)
    await store.save_message(conv1.id, Message(role="user", content="How to treat headaches?"))
    
    conv2 = Conversation(
        id="search-2",
        agent_id="survival",
        title="Water purification",
    )
    await store.save_conversation(conv2)
    await store.save_message(conv2.id, Message(role="user", content="How to purify water?"))
    
    conv3 = Conversation(
        id="search-3",
        agent_id="general",
        title="Weather patterns",
    )
    await store.save_conversation(conv3)
    
    # Search by title
    results = await store.search_conversations("headache")
    assert len(results) == 1
    assert results[0].id == "search-1"
    
    # Search by message content
    results = await store.search_conversations("purify water")
    assert len(results) == 1
    assert results[0].id == "search-2"
    
    # Search with no matches
    results = await store.search_conversations("quantum physics")
    assert len(results) == 0


@pytest.mark.asyncio
async def test_context_manager(temp_db_path):
    """Test using ConversationStore as async context manager."""
    async with ConversationStore(temp_db_path) as store:
        conv = Conversation(
            id="context-test",
            agent_id="general",
            title="Context manager test",
        )
        await store.save_conversation(conv)
        
        loaded = await store.get_conversation("context-test")
        assert loaded is not None


@pytest.mark.asyncio
async def test_message_order_preserved(store):
    """Test that message order is preserved."""
    conv = Conversation(
        id="order-test",
        agent_id="general",
        title="Order test",
    )
    await store.save_conversation(conv)
    
    # Add messages in order
    for i in range(10):
        msg = Message(
            role="user" if i % 2 == 0 else "assistant",
            content=f"Message {i}",
        )
        await store.save_message(conv.id, msg)
    
    # Load and verify order
    loaded = await store.get_conversation("order-test")
    assert loaded is not None
    assert len(loaded.messages) == 10
    
    for i, msg in enumerate(loaded.messages):
        assert msg.content == f"Message {i}"


@pytest.mark.asyncio
async def test_multiple_citations(store):
    """Test message with multiple citations."""
    conv = Conversation(
        id="citations-test",
        agent_id="medical",
        title="Multiple citations",
    )
    await store.save_conversation(conv)
    
    msg = Message(
        role="assistant",
        content="Based on multiple sources...",
        citations=[
            Citation(book="wiki1", path="/a", title="Article A", section="Intro"),
            Citation(book="wiki2", path="/b", title="Article B", section=None),
            Citation(book="wiki3", path="/c", title="Article C", section="Section 3"),
        ],
    )
    await store.save_message(conv.id, msg)
    
    loaded = await store.get_conversation("citations-test")
    assert loaded is not None
    assert len(loaded.messages) == 1
    assert len(loaded.messages[0].citations) == 3
    
    # Verify all citations
    books = {c.book for c in loaded.messages[0].citations}
    assert books == {"wiki1", "wiki2", "wiki3"}
