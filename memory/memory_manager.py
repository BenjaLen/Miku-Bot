"""
Sistema de memoria de Miku Bot.
Gestiona memoria corta, larga, emocional y semántica.
"""

import hashlib
import json
import logging
from collections import deque
from datetime import datetime
from typing import Any, Optional

logger = logging.getLogger("miku_bot.memory")


class ShortTermMemory:
    """Memoria corta: contexto reciente de conversación por canal."""

    def __init__(self, max_size: int = 30):
        self.max_size = max_size
        # {channel_id: deque de mensajes}
        self._buffers: dict[str, deque] = {}

    def add_message(self, channel_id: str, message: dict):
        """Agrega un mensaje al buffer del canal."""
        if channel_id not in self._buffers:
            self._buffers[channel_id] = deque(maxlen=self.max_size)
        self._buffers[channel_id].append({
            "username": message.get("username", "?"),
            "user_id": message.get("user_id", ""),
            "content": message.get("content", ""),
            "timestamp": message.get("timestamp", datetime.now().isoformat()),
            "is_bot": message.get("is_bot_message", False),
        })

    def get_context(self, channel_id: str, n: int = 15) -> list[dict]:
        """Obtiene los últimos N mensajes del canal."""
        if channel_id not in self._buffers:
            return []
        buf = list(self._buffers[channel_id])
        return buf[-n:] if len(buf) > n else buf

    def get_active_users(self, channel_id: str) -> list[str]:
        """Obtiene usuarios activos en el canal recientemente."""
        context = self.get_context(channel_id)
        seen = []
        for msg in context:
            uid = msg.get("user_id", "")
            if uid and not msg.get("is_bot") and uid not in seen:
                seen.append(uid)
        return seen

    def count_recent_messages(self, channel_id: str) -> int:
        """Cuenta mensajes recientes en el canal."""
        if channel_id not in self._buffers:
            return 0
        return len(self._buffers[channel_id])


class MemoryManager:
    """Gestor central de todos los sistemas de memoria."""

    def __init__(self, db, chroma_path: str):
        self.db = db
        self.chroma_path = chroma_path
        self.short_term = ShortTermMemory()
        self._chroma_client = None
        self._collection = None
        self._chroma_available = False

    async def initialize(self):
        """Inicializa ChromaDB si está disponible."""
        try:
            import chromadb
            from chromadb.config import Settings

            self._chroma_client = chromadb.PersistentClient(
                path=self.chroma_path,
                settings=Settings(anonymized_telemetry=False),
            )
            self._collection = self._chroma_client.get_or_create_collection(
                name="miku_memories",
                metadata={"hnsw:space": "cosine"},
            )
            self._chroma_available = True
            logger.info("ChromaDB inicializado correctamente ✨")
        except ImportError:
            logger.warning("ChromaDB no instalado — memoria semántica desactivada")
        except Exception as e:
            logger.warning(f"ChromaDB no disponible: {e} — usando solo SQLite")

    # ── Memoria corta ───────────────────────────────────────────────────────

    def add_to_short_term(self, channel_id: str, message: dict):
        """Agrega mensaje a memoria corta."""
        self.short_term.add_message(channel_id, message)

    def get_short_term_context(self, channel_id: str, n: int = 15) -> list[dict]:
        """Obtiene contexto reciente del canal."""
        return self.short_term.get_context(channel_id, n)

    def get_active_users(self, channel_id: str) -> list[str]:
        """Obtiene usuarios activos en el canal."""
        return self.short_term.get_active_users(channel_id)

    def count_channel_messages(self, channel_id: str) -> int:
        """Cuenta mensajes en memoria corta del canal."""
        return self.short_term.count_recent_messages(channel_id)

    # ── Memoria larga ───────────────────────────────────────────────────────

    async def save_long_term(
        self,
        guild_id: str,
        content: str,
        memory_type: str = "general",
        importance: int = 5,
        users: list[str] = None,
        tags: list[str] = None,
    ) -> str:
        """Guarda un recuerdo en memoria larga."""
        embedding_id = None

        # Guardar en ChromaDB si disponible
        if self._chroma_available:
            embedding_id = f"mem_{guild_id}_{hashlib.md5(content.encode()).hexdigest()[:8]}"
            try:
                self._collection.upsert(
                    documents=[content],
                    metadatas=[{
                        "guild_id": guild_id,
                        "memory_type": memory_type,
                        "importance": importance,
                        "users": json.dumps(users or []),
                        "tags": json.dumps(tags or []),
                        "created_at": datetime.now().isoformat(),
                    }],
                    ids=[embedding_id],
                )
            except Exception as e:
                logger.error(f"Error guardando en ChromaDB: {e}")
                embedding_id = None

        # Guardar en SQLite
        mem_id = await self.db.save_memory(
            guild_id=guild_id,
            memory_type=memory_type,
            content=content,
            importance=importance,
            associated_users=users,
            tags=tags,
            embedding_id=embedding_id,
        )

        logger.debug(f"Recuerdo guardado: [{memory_type}] {content[:50]}...")
        return str(mem_id)

    async def retrieve_relevant_memories(
        self,
        guild_id: str,
        query: str,
        n_results: int = 5,
        threshold: float = 0.75,
    ) -> list[dict]:
        """Recupera recuerdos relevantes para el contexto actual."""
        memories = []

        # Búsqueda semántica con ChromaDB
        if self._chroma_available:
            try:
                results = self._collection.query(
                    query_texts=[query],
                    n_results=min(n_results, 10),
                    where={"guild_id": guild_id},
                )
                if results and results["documents"]:
                    for doc, meta, dist in zip(
                        results["documents"][0],
                        results["metadatas"][0],
                        results["distances"][0],
                    ):
                        similarity = 1 - dist  # distancia coseno → similitud
                        if similarity >= threshold:
                            memories.append({
                                "content": doc,
                                "type": meta.get("memory_type", "general"),
                                "importance": meta.get("importance", 5),
                                "similarity": similarity,
                                "source": "semantic",
                            })
            except Exception as e:
                logger.debug(f"Error en búsqueda semántica: {e}")

        # Fallback: búsqueda en SQLite por keywords
        if not memories:
            db_memories = await self.db.get_memories(guild_id, limit=n_results * 2)
            query_lower = query.lower()
            for mem in db_memories:
                content = mem.get("content", "")
                # Scoring básico por palabras clave
                words = query_lower.split()
                matches = sum(1 for w in words if w in content.lower() and len(w) > 3)
                if matches > 0:
                    score = matches / len(words) if words else 0
                    if score >= 0.3:
                        memories.append({
                            "content": content,
                            "type": mem.get("memory_type", "general"),
                            "importance": mem.get("importance", 5),
                            "similarity": score,
                            "source": "keyword",
                        })

        # Ordenar por relevancia e importancia
        memories.sort(
            key=lambda m: m["similarity"] * 0.7 + (m["importance"] / 10) * 0.3,
            reverse=True,
        )
        return memories[:n_results]

    # ── Análisis de vocabulario ─────────────────────────────────────────────

    async def extract_and_learn_vocabulary(
        self, guild_id: str, messages: list[dict]
    ):
        """Extrae vocabulario del servidor para aprendizaje gradual."""
        # Frases/palabras a detectar
        slang_indicators = [
            "xd", "xdd", "xddd", "jaja", "jeje", "lmao", "lol",
            "gg", "kek", "based", "cringe", "fr fr", "no cap",
        ]

        text_bulk = " ".join(
            m.get("content", "").lower()
            for m in messages
            if not m.get("is_bot")
        )

        for indicator in slang_indicators:
            if indicator in text_bulk:
                await self.db.track_vocabulary(guild_id, indicator, "slang")

        # Detectar frases recurrentes (2-4 palabras)
        words = text_bulk.split()
        for i in range(len(words) - 1):
            bigram = f"{words[i]} {words[i+1]}"
            if len(bigram) > 5 and all(c.isalpha() or c.isspace() for c in bigram):
                await self.db.track_vocabulary(guild_id, bigram, "phrase")

    async def get_server_culture(self, guild_id: str) -> dict:
        """Obtiene el resumen cultural del servidor."""
        vocab = await self.db.get_server_vocabulary(guild_id, limit=20)
        jokes = await self.db.get_inside_jokes(guild_id, limit=10)
        memories = await self.db.get_memories(guild_id, limit=10)

        return {
            "vocabulary": [v["word_or_phrase"] for v in vocab[:10]],
            "inside_jokes": [
                {"key": j["joke_key"], "description": j["description"]}
                for j in jokes
            ],
            "important_memories": [
                {"content": m["content"][:100], "type": m["memory_type"]}
                for m in memories
            ],
        }

    # ── Memoria emocional ───────────────────────────────────────────────────

    async def save_emotional_memory(
        self,
        guild_id: str,
        user_id: str,
        event: str,
        sentiment: str,  # "positive" | "negative" | "neutral"
        intensity: float = 0.5,
    ):
        """Guarda una experiencia emocional con un usuario."""
        importance = int(intensity * 10)
        content = f"[Experiencia {sentiment} con usuario {user_id}]: {event}"
        await self.save_long_term(
            guild_id=guild_id,
            content=content,
            memory_type="emotional",
            importance=importance,
            users=[user_id],
            tags=["emotional", sentiment],
        )

    async def format_context_for_prompt(
        self,
        guild_id: str,
        channel_id: str,
        current_query: str,
        n_recent: int = 12,
        n_memories: int = 4,
    ) -> dict:
        """Formatea todo el contexto necesario para el prompt."""
        # Contexto reciente del canal
        recent_messages = self.get_short_term_context(channel_id, n_recent)

        # Recuerdos relevantes
        relevant_memories = await self.retrieve_relevant_memories(
            guild_id, current_query, n_memories
        )

        # Cultura del servidor
        server_culture = await self.get_server_culture(guild_id)

        return {
            "recent_messages": recent_messages,
            "relevant_memories": relevant_memories,
            "server_culture": server_culture,
        }