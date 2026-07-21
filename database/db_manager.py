"""
Gestor de base de datos SQLite para Miku Bot
"""

import asyncio
import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import aiosqlite

logger = logging.getLogger("miku_bot.database")


class DatabaseManager:
    """Gestiona la base de datos SQLite del bot"""

    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: Optional[aiosqlite.Connection] = None

    async def initialize(self):
        """Inicia la base de datos y crea las tablas que no existen"""
        self._conn = await aiosqlite.connect(str(self.db_path))
        self._conn.row_factory = aiosqlite.Row
        await self._create_tables()
        logger.info(f"Base de datos inicializada en {self.db_path}")

    async def _create_tables(self):
        """Crea todas las tablas necesarias"""
        schema = """
        -- Mensajes del chat
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id TEXT UNIQUE NOT NULL,
            guild_id TEXT NOT NULL,
            channel_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            username TEXT NOT NULL,
            content TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            is_bot_message BOOLEAN DEFAULT 0,
            bot_responded BOOLEAN DEFAULT 0
        );

        -- Usuarios y sus relaciones con el bot
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT UNIQUE NOT NULL,
            username TEXT NOT NULL,
            nickname TEXT,
            affinity INTEGER DEFAULT 50,
            total_interactions INTEGER DEFAULT 0,
            positive_interactions INTEGER DEFAULT 0,
            negative_interactions INTEGER DEFAULT 0,
            first_seen DATETIME DEFAULT CURRENT_TIMESTAMP,
            last_seen DATETIME DEFAULT CURRENT_TIMESTAMP,
            notes TEXT DEFAULT '[]',
            tone TEXT DEFAULT 'neutral'
        );

        -- Bromas internas y memes del servidor
        CREATE TABLE IF NOT EXISTS inside_jokes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            joke_key TEXT NOT NULL,
            description TEXT NOT NULL,
            occurrences INTEGER DEFAULT 1,
            first_seen DATETIME DEFAULT CURRENT_TIMESTAMP,
            last_referenced DATETIME,
            participants TEXT DEFAULT '[]',
            UNIQUE(guild_id, joke_key)
        );

        -- Recuerdos importantes (memoria larga)
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            memory_type TEXT NOT NULL,
            content TEXT NOT NULL,
            importance INTEGER DEFAULT 5,
            associated_users TEXT DEFAULT '[]',
            tags TEXT DEFAULT '[]',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            last_accessed DATETIME DEFAULT CURRENT_TIMESTAMP,
            access_count INTEGER DEFAULT 0,
            embedding_id TEXT
        );

        -- Estado emocional del bot por servidor
        CREATE TABLE IF NOT EXISTS emotion_states (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL UNIQUE,
            happiness REAL DEFAULT 0.6,
            excitement REAL DEFAULT 0.5,
            shyness REAL DEFAULT 0.2,
            anger REAL DEFAULT 0.0,
            social_attachment REAL DEFAULT 0.5,
            social_fatigue REAL DEFAULT 0.0,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        -- Vocabulario del servidor (palabras, frases, memes aprendidos)
        CREATE TABLE IF NOT EXISTS server_vocabulary (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            word_or_phrase TEXT NOT NULL,
            category TEXT DEFAULT 'general',
            frequency INTEGER DEFAULT 1,
            first_seen DATETIME DEFAULT CURRENT_TIMESTAMP,
            last_seen DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(guild_id, word_or_phrase)
        );

        -- Historial de respuestas del bot (anti-repetición)
        CREATE TABLE IF NOT EXISTS bot_responses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            channel_id TEXT NOT NULL,
            response_hash TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        -- Eventos importantes del servidor
        CREATE TABLE IF NOT EXISTS server_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            description TEXT NOT NULL,
            participants TEXT DEFAULT '[]',
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            importance INTEGER DEFAULT 5
        );

        -- Índices para rendimiento
        CREATE INDEX IF NOT EXISTS idx_messages_guild_channel ON messages(guild_id, channel_id);
        CREATE INDEX IF NOT EXISTS idx_messages_timestamp ON messages(timestamp);
        CREATE INDEX IF NOT EXISTS idx_users_user_id ON users(user_id);
        CREATE INDEX IF NOT EXISTS idx_memories_guild ON memories(guild_id);
        CREATE INDEX IF NOT EXISTS idx_inside_jokes_guild ON inside_jokes(guild_id);
        """

        await self._conn.executescript(schema)
        await self._conn.commit()

    # MENSAJES 

    async def save_message(self, message_data: dict) -> int:
        """Guarda un mensaje en la base de datos"""
        async with self._conn.execute(
            """INSERT OR IGNORE INTO messages 
               (message_id, guild_id, channel_id, user_id, username, content, is_bot_message)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                message_data["message_id"],
                message_data["guild_id"],
                message_data["channel_id"],
                message_data["user_id"],
                message_data["username"],
                message_data["content"],
                message_data.get("is_bot_message", False),
            ),
        ) as cursor:
            await self._conn.commit()
            return cursor.lastrowid

    async def get_recent_messages(
        self, guild_id: str, channel_id: str, limit: int = 30
    ) -> list[dict]:
        """Obtiene mensajes recientes de un canal"""
        async with self._conn.execute(
            """SELECT * FROM messages 
               WHERE guild_id = ? AND channel_id = ?
               ORDER BY timestamp DESC LIMIT ?""",
            (guild_id, channel_id, limit),
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in reversed(rows)]

    # USUARIOS

    async def get_or_create_user(self, user_id: str, username: str) -> dict:
        """Obtiene o crea un usuario"""
        async with self._conn.execute(
            "SELECT * FROM users WHERE user_id = ?", (user_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                # Actualiza la última vez visto
                await self._conn.execute(
                    "UPDATE users SET last_seen = CURRENT_TIMESTAMP, username = ? WHERE user_id = ?",
                    (username, user_id),
                )
                await self._conn.commit()
                return dict(row)

        # Crear nuevo usuario
        await self._conn.execute(
            """INSERT INTO users (user_id, username) VALUES (?, ?)""",
            (user_id, username),
        )
        await self._conn.commit()

        async with self._conn.execute(
            "SELECT * FROM users WHERE user_id = ?", (user_id,)
        ) as cursor:
            return dict(await cursor.fetchone())

    async def update_user_affinity(
        self, user_id: str, delta: int, interaction_type: str = "neutral"
    ):
        """Actualiza la "afinidad con un usuario" basada en interacciones (como un date-sim)"""
        field = (
            "positive_interactions"
            if interaction_type == "positive"
            else "negative_interactions"
            if interaction_type == "negative"
            else None
        )
        sql = """UPDATE users SET 
                 affinity = MAX(0, MIN(100, affinity + ?)),
                 total_interactions = total_interactions + 1,
                 last_seen = CURRENT_TIMESTAMP
                 WHERE user_id = ?"""
        if field:
            sql = sql.replace(
                "total_interactions + 1",
                f"total_interactions + 1, {field} = {field} + 1",
            )
        await self._conn.execute(sql, (delta, user_id))
        await self._conn.commit()

    async def update_user_nickname(self, user_id: str, nickname: str):
        """Actualiza el apodo de un usuario"""
        await self._conn.execute(
            "UPDATE users SET nickname = ? WHERE user_id = ?", (nickname, user_id)
        )
        await self._conn.commit()

    async def get_user_data(self, user_id: str) -> Optional[dict]:
        """Obtiene datos completos de un usuario"""
        async with self._conn.execute(
            "SELECT * FROM users WHERE user_id = ?", (user_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None

    async def get_top_users(self, guild_id: str, limit: int = 10) -> list[dict]:
        """Obtiene usuarios con mayor interacción"""
        async with self._conn.execute(
            """SELECT u.* FROM users u
               INNER JOIN messages m ON u.user_id = m.user_id
               WHERE m.guild_id = ?
               GROUP BY u.user_id
               ORDER BY u.affinity DESC LIMIT ?""",
            (guild_id, limit),
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    # BROMAS INTERNAS

    async def save_inside_joke(
        self, guild_id: str, joke_key: str, description: str, participants: list[str]
    ):
        """Guarda o actualiza una broma interna"""
        participants_json = json.dumps(participants)
        await self._conn.execute(
            """INSERT INTO inside_jokes (guild_id, joke_key, description, participants)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(guild_id, joke_key) DO UPDATE SET
               occurrences = occurrences + 1,
               last_referenced = CURRENT_TIMESTAMP""",
            (guild_id, joke_key, description, participants_json),
        )
        await self._conn.commit()

    async def get_inside_jokes(self, guild_id: str, limit: int = 20) -> list[dict]:
        """Obtiene las bromas internas del servidor"""
        async with self._conn.execute(
            """SELECT * FROM inside_jokes WHERE guild_id = ?
               ORDER BY occurrences DESC LIMIT ?""",
            (guild_id, limit),
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    # RECUERDOS

    async def save_memory(
        self,
        guild_id: str,
        memory_type: str,
        content: str,
        importance: int = 5,
        associated_users: list[str] = None,
        tags: list[str] = None,
        embedding_id: str = None,
    ) -> int:
        """Guarda un recuerdo importante"""
        async with self._conn.execute(
            """INSERT INTO memories 
               (guild_id, memory_type, content, importance, associated_users, tags, embedding_id)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                guild_id,
                memory_type,
                content,
                importance,
                json.dumps(associated_users or []),
                json.dumps(tags or []),
                embedding_id,
            ),
        ) as cursor:
            await self._conn.commit()
            return cursor.lastrowid

    async def get_memories(
        self, guild_id: str, memory_type: str = None, limit: int = 20
    ) -> list[dict]:
        """Obtiene recuerdos del servidor"""
        if memory_type:
            query = """SELECT * FROM memories WHERE guild_id = ? AND memory_type = ?
                      ORDER BY importance DESC, last_accessed DESC LIMIT ?"""
            params = (guild_id, memory_type, limit)
        else:
            query = """SELECT * FROM memories WHERE guild_id = ?
                      ORDER BY importance DESC, last_accessed DESC LIMIT ?"""
            params = (guild_id, limit)

        async with self._conn.execute(query, params) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    # EMOCIONES

    async def get_emotion_state(self, guild_id: str) -> dict:
        """Obtiene el estado emocional actual"""
        async with self._conn.execute(
            "SELECT * FROM emotion_states WHERE guild_id = ?", (guild_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                return dict(row)

        # Crear estado inicial
        await self._conn.execute(
            "INSERT OR IGNORE INTO emotion_states (guild_id) VALUES (?)", (guild_id,)
        )
        await self._conn.commit()

        async with self._conn.execute(
            "SELECT * FROM emotion_states WHERE guild_id = ?", (guild_id,)
        ) as cursor:
            return dict(await cursor.fetchone())

    async def update_emotion_state(self, guild_id: str, emotions: dict):
        """Actualiza el estado emocional"""
        await self._conn.execute(
            """UPDATE emotion_states SET
               happiness = ?, excitement = ?, shyness = ?,
               anger = ?, social_attachment = ?, social_fatigue = ?,
               updated_at = CURRENT_TIMESTAMP
               WHERE guild_id = ?""",
            (
                emotions.get("happiness", 0.6),
                emotions.get("excitement", 0.5),
                emotions.get("shyness", 0.2),
                emotions.get("anger", 0.0),
                emotions.get("social_attachment", 0.5),
                emotions.get("social_fatigue", 0.0),
                guild_id,
            ),
        )
        await self._conn.commit()

    # VOCABULARIO

    async def track_vocabulary(
        self, guild_id: str, word_or_phrase: str, category: str = "general"
    ):
        """Registra una palabra o frase del servidor para aprenderla"""
        await self._conn.execute(
            """INSERT INTO server_vocabulary (guild_id, word_or_phrase, category)
               VALUES (?, ?, ?)
               ON CONFLICT(guild_id, word_or_phrase) DO UPDATE SET
               frequency = frequency + 1,
               last_seen = CURRENT_TIMESTAMP""",
            (guild_id, word_or_phrase, category),
        )
        await self._conn.commit()

    async def get_server_vocabulary(
        self, guild_id: str, limit: int = 30
    ) -> list[dict]:
        """Obtiene el vocabulario más usado del servidor"""
        async with self._conn.execute(
            """SELECT * FROM server_vocabulary WHERE guild_id = ?
               ORDER BY frequency DESC LIMIT ?""",
            (guild_id, limit),
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

    # ANTI-REPETICIÓN

    async def save_response_hash(self, guild_id: str, channel_id: str, response_hash: str):
        """Guarda el hash de una respuesta para evitar repeticiones"""
        await self._conn.execute(
            """INSERT INTO bot_responses (guild_id, channel_id, response_hash)
               VALUES (?, ?, ?)""",
            (guild_id, channel_id, response_hash),
        )
        # Limpiar respuestas antiguas (mantener últimas 100)
        await self._conn.execute(
            """DELETE FROM bot_responses WHERE id NOT IN (
               SELECT id FROM bot_responses 
               WHERE guild_id = ? ORDER BY created_at DESC LIMIT 100
            )""",
            (guild_id,),
        )
        await self._conn.commit()

    async def was_response_recent(
        self, guild_id: str, response_hash: str, hours: int = 24
    ) -> bool:
        """Verifica si una respuesta fue usada recientemente"""
        async with self._conn.execute(
            """SELECT COUNT(*) FROM bot_responses 
               WHERE guild_id = ? AND response_hash = ?
               AND created_at > datetime('now', ?)""",
            (guild_id, response_hash, f"-{hours} hours"),
        ) as cursor:
            count = (await cursor.fetchone())[0]
            return count > 0

    # EVENTOS

    async def save_event(
        self,
        guild_id: str,
        event_type: str,
        description: str,
        participants: list[str] = None,
        importance: int = 5,
    ):
        """Guarda un evento importante del servidor"""
        await self._conn.execute(
            """INSERT INTO server_events 
               (guild_id, event_type, description, participants, importance)
               VALUES (?, ?, ?, ?, ?)""",
            (
                guild_id,
                event_type,
                description,
                json.dumps(participants or []),
                importance,
            ),
        )
        await self._conn.commit()

    async def close(self):
        """Cierra la conexión a la base de datos"""
        if self._conn:
            await self._conn.close()
            logger.info("Conexión a base de datos cerrada")