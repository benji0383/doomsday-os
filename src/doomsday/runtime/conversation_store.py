"""
SQLite-based conversation persistence for the Doomsday OS runtime.

Provides persistent storage for conversations and messages using SQLite.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import aiosqlite

from doomsday.agents import Citation, Conversation, Message

logger = logging.getLogger(__name__)


class ConversationStore:
    """
    SQLite-based store for conversations.
    
    Provides persistent storage for conversations, messages,
    and citations.
    """
    
    def __init__(self, db_path: str | Path = "conversations.db"):
        """
        Initialize the conversation store.
        
        Args:
            db_path: Path to the SQLite database file
        """
        self.db_path = Path(db_path)
        self._connection: aiosqlite.Connection | None = None
    
    async def connect(self) -> None:
        """Connect to the database and ensure schema exists."""
        self._connection = await aiosqlite.connect(self.db_path)
        self._connection.row_factory = aiosqlite.Row
        await self._create_schema()
        logger.info(f"Connected to conversation store: {self.db_path}")
    
    async def close(self) -> None:
        """Close the database connection."""
        if self._connection:
            await self._connection.close()
            self._connection = None
    
    async def __aenter__(self) -> "ConversationStore":
        """Async context manager entry."""
        await self.connect()
        return self
    
    async def __aexit__(self, *args: Any) -> None:
        """Async context manager exit."""
        await self.close()
    
    async def _get_connection(self) -> aiosqlite.Connection:
        """Get the database connection, connecting if necessary."""
        if self._connection is None:
            await self.connect()
        return self._connection  # type: ignore
    
    async def _create_schema(self) -> None:
        """Create the database schema if it doesn't exist."""
        conn = await self._get_connection()
        
        await conn.executescript("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                tool_name TEXT,
                tool_result TEXT,
                timestamp TEXT NOT NULL,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
            );
            
            CREATE TABLE IF NOT EXISTS citations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message_id INTEGER NOT NULL,
                book TEXT NOT NULL,
                path TEXT NOT NULL,
                title TEXT NOT NULL,
                section TEXT,
                FOREIGN KEY (message_id) REFERENCES messages(id) ON DELETE CASCADE
            );
            
            CREATE INDEX IF NOT EXISTS idx_messages_conversation
                ON messages(conversation_id);
            
            CREATE INDEX IF NOT EXISTS idx_citations_message
                ON citations(message_id);
            
            CREATE INDEX IF NOT EXISTS idx_conversations_updated
                ON conversations(updated_at DESC);
        """)
        await conn.commit()
    
    async def save_conversation(self, conversation: Conversation) -> None:
        """
        Save or update a conversation.
        
        Args:
            conversation: The conversation to save
        """
        conn = await self._get_connection()
        
        # Check if conversation exists
        async with conn.execute(
            "SELECT id FROM conversations WHERE id = ?",
            (conversation.id,)
        ) as cursor:
            exists = await cursor.fetchone() is not None
        
        if exists:
            # Update existing conversation
            await conn.execute(
                """
                UPDATE conversations 
                SET title = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    conversation.title,
                    conversation.updated_at.isoformat(),
                    conversation.id,
                )
            )
        else:
            # Insert new conversation
            await conn.execute(
                """
                INSERT INTO conversations (id, agent_id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    conversation.id,
                    conversation.agent_id,
                    conversation.title,
                    conversation.created_at.isoformat(),
                    conversation.updated_at.isoformat(),
                )
            )
        
        await conn.commit()
    
    async def save_message(
        self,
        conversation_id: str,
        message: Message,
    ) -> int:
        """
        Save a message to a conversation.
        
        Args:
            conversation_id: ID of the conversation
            message: The message to save
            
        Returns:
            The message ID
        """
        conn = await self._get_connection()
        
        # Insert message
        async with conn.execute(
            """
            INSERT INTO messages (conversation_id, role, content, tool_name, tool_result, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                conversation_id,
                message.role,
                message.content,
                message.tool_name,
                message.tool_result,
                message.timestamp.isoformat(),
            )
        ) as cursor:
            message_id = cursor.lastrowid
        
        # Insert citations
        for citation in message.citations:
            await conn.execute(
                """
                INSERT INTO citations (message_id, book, path, title, section)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    message_id,
                    citation.book,
                    citation.path,
                    citation.title,
                    citation.section,
                )
            )
        
        # Update conversation timestamp
        await conn.execute(
            """
            UPDATE conversations SET updated_at = ? WHERE id = ?
            """,
            (datetime.now().isoformat(), conversation_id)
        )
        
        await conn.commit()
        return message_id  # type: ignore
    
    async def get_conversation(self, conversation_id: str) -> Conversation | None:
        """
        Load a conversation by ID.
        
        Args:
            conversation_id: The conversation ID
            
        Returns:
            The conversation, or None if not found
        """
        conn = await self._get_connection()
        
        # Get conversation
        async with conn.execute(
            """
            SELECT id, agent_id, title, created_at, updated_at
            FROM conversations WHERE id = ?
            """,
            (conversation_id,)
        ) as cursor:
            row = await cursor.fetchone()
        
        if not row:
            return None
        
        conversation = Conversation(
            id=row["id"],
            agent_id=row["agent_id"],
            title=row["title"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )
        
        # Get messages
        async with conn.execute(
            """
            SELECT id, role, content, tool_name, tool_result, timestamp
            FROM messages WHERE conversation_id = ?
            ORDER BY id ASC
            """,
            (conversation_id,)
        ) as cursor:
            message_rows = await cursor.fetchall()
        
        for msg_row in message_rows:
            # Get citations for this message
            async with conn.execute(
                """
                SELECT book, path, title, section
                FROM citations WHERE message_id = ?
                """,
                (msg_row["id"],)
            ) as cursor:
                citation_rows = await cursor.fetchall()
            
            citations = [
                Citation(
                    book=c["book"],
                    path=c["path"],
                    title=c["title"],
                    section=c["section"],
                )
                for c in citation_rows
            ]
            
            message = Message(
                role=msg_row["role"],
                content=msg_row["content"],
                id=str(msg_row["id"]),
                tool_name=msg_row["tool_name"],
                tool_result=msg_row["tool_result"],
                citations=citations,
                timestamp=datetime.fromisoformat(msg_row["timestamp"]),
            )
            conversation.messages.append(message)
        
        return conversation
    
    async def list_conversations(
        self,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Conversation]:
        """
        List conversations, ordered by most recently updated.
        
        Args:
            limit: Maximum number of conversations to return
            offset: Number of conversations to skip
            
        Returns:
            List of conversations (without full message history)
        """
        conn = await self._get_connection()
        
        async with conn.execute(
            """
            SELECT c.id, c.agent_id, c.title, c.created_at, c.updated_at,
                   COUNT(m.id) as message_count
            FROM conversations c
            LEFT JOIN messages m ON c.id = m.conversation_id
            GROUP BY c.id
            ORDER BY c.updated_at DESC
            LIMIT ? OFFSET ?
            """,
            (limit, offset)
        ) as cursor:
            rows = await cursor.fetchall()
        
        conversations = []
        for row in rows:
            conv = Conversation(
                id=row["id"],
                agent_id=row["agent_id"],
                title=row["title"],
                created_at=datetime.fromisoformat(row["created_at"]),
                updated_at=datetime.fromisoformat(row["updated_at"]),
            )
            # Note: messages list is empty for listing, use get_conversation for full history
            conversations.append(conv)
        
        return conversations
    
    async def delete_conversation(self, conversation_id: str) -> bool:
        """
        Delete a conversation and all its messages.
        
        Args:
            conversation_id: The conversation ID
            
        Returns:
            True if deleted, False if not found
        """
        conn = await self._get_connection()
        
        # Delete messages first (citations will cascade)
        await conn.execute(
            "DELETE FROM messages WHERE conversation_id = ?",
            (conversation_id,)
        )
        
        # Delete conversation
        async with conn.execute(
            "DELETE FROM conversations WHERE id = ?",
            (conversation_id,)
        ) as cursor:
            deleted = cursor.rowcount > 0
        
        await conn.commit()
        return deleted
    
    async def get_conversation_count(self) -> int:
        """
        Get the total number of conversations.
        
        Returns:
            Number of conversations
        """
        conn = await self._get_connection()
        
        async with conn.execute("SELECT COUNT(*) FROM conversations") as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0
    
    async def search_conversations(
        self,
        query: str,
        limit: int = 20,
    ) -> list[Conversation]:
        """
        Search conversations by title or message content.
        
        Args:
            query: Search query
            limit: Maximum results
            
        Returns:
            Matching conversations
        """
        conn = await self._get_connection()
        
        # Search in conversation titles and message content
        search_term = f"%{query}%"
        
        async with conn.execute(
            """
            SELECT DISTINCT c.id, c.agent_id, c.title, c.created_at, c.updated_at
            FROM conversations c
            LEFT JOIN messages m ON c.id = m.conversation_id
            WHERE c.title LIKE ? OR m.content LIKE ?
            ORDER BY c.updated_at DESC
            LIMIT ?
            """,
            (search_term, search_term, limit)
        ) as cursor:
            rows = await cursor.fetchall()
        
        conversations = []
        for row in rows:
            conv = Conversation(
                id=row["id"],
                agent_id=row["agent_id"],
                title=row["title"],
                created_at=datetime.fromisoformat(row["created_at"]),
                updated_at=datetime.fromisoformat(row["updated_at"]),
            )
            conversations.append(conv)
        
        return conversations
