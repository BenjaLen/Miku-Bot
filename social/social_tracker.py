"""Tracker social para Miku Bot."""

import json
import logging
import re
from datetime import datetime
from typing import Optional

logger = logging.getLogger("miku_bot.social")


class SocialTracker:
    """Rastrea dinámicas sociales del servidor."""

    def __init__(self, db, memory):
        self.db = db
        self.memory = memory
        # Cache en memoria de usuarios {user_id: user_data}
        self._user_cache: dict[str, dict] = {}
        # Cache de bromas internas {guild_id: [jokes]}
        self._joke_cache: dict[str, list] = {}

    # ── Gestión de usuarios ─────────────────────────────────────────────────

    async def get_or_register_user(self, user_id: str, username: str) -> dict:
        """Obtiene o registra un usuario."""
        if user_id not in self._user_cache:
            user_data = await self.db.get_or_create_user(user_id, username)
            self._user_cache[user_id] = user_data
        return self._user_cache[user_id]

    async def refresh_user(self, user_id: str) -> Optional[dict]:
        """Refresca datos de usuario desde DB."""
        data = await self.db.get_user_data(user_id)
        if data:
            self._user_cache[user_id] = data
        return data

    async def get_user_affinity(self, user_id: str) -> int:
        """Obtiene la afinidad actual con un usuario (0-100)."""
        user = self._user_cache.get(user_id)
        if not user:
            user = await self.db.get_user_data(user_id)
        return user.get("affinity", 50) if user else 50

    async def update_affinity(
        self, user_id: str, delta: int, interaction_type: str = "neutral"
    ):
        """Actualiza la afinidad con un usuario."""
        await self.db.update_user_affinity(user_id, delta, interaction_type)
        # Invalidar cache
        if user_id in self._user_cache:
            del self._user_cache[user_id]

    async def get_nickname(self, user_id: str) -> Optional[str]:
        """Obtiene el apodo de un usuario si existe."""
        user = self._user_cache.get(user_id)
        if not user:
            user = await self.db.get_user_data(user_id)
        if user:
            return user.get("nickname")
        return None

    async def detect_and_save_nickname(
        self, guild_id: str, messages: list[dict]
    ):
        """Detecta apodos que se usan frecuentemente entre usuarios."""
        # Buscar patrones como "@usuario" seguido de un apodo consistente
        # o cuando alguien llama a alguien por un nombre diferente al username
        nickname_patterns = [
            r"(?:llamamos|llaman|apoda(?:do|n)?|aka|conocido como)\s+(\w+)",
            r"(?:oye|hey|ey)\s+(\w{3,12})(?:\s|,|!|\?)",
        ]

        for msg in messages:
            content = msg.get("content", "")
            for pattern in nickname_patterns:
                match = re.search(pattern, content, re.IGNORECASE)
                if match:
                    potential_nick = match.group(1)
                    # Guardar como vocabulario del servidor
                    await self.db.track_vocabulary(guild_id, potential_nick, "nickname")

    # ── Bromas internas ─────────────────────────────────────────────────────

    async def detect_inside_jokes(
        self, guild_id: str, messages: list[dict]
    ) -> list[dict]:
        """Detecta posibles bromas internas en mensajes recientes."""
        detected = []

        # Detectar referencias repetidas
        content_texts = [m.get("content", "").lower() for m in messages if not m.get("is_bot")]

        # Frases que aparecen 3+ veces en la ventana = posible meme interno
        phrase_counts = {}
        for text in content_texts:
            words = text.split()
            for i in range(len(words) - 1):
                phrase = f"{words[i]} {words[i+1]}"
                if len(phrase) > 6:
                    phrase_counts[phrase] = phrase_counts.get(phrase, 0) + 1

        for phrase, count in phrase_counts.items():
            if count >= 3:
                participants = list({
                    m.get("user_id", "")
                    for m in messages
                    if phrase in m.get("content", "").lower()
                    and not m.get("is_bot")
                })
                await self.db.save_inside_joke(
                    guild_id=guild_id,
                    joke_key=phrase,
                    description=f"Frase repetida {count} veces: '{phrase}'",
                    participants=participants,
                )
                detected.append({"phrase": phrase, "count": count})

        return detected

    async def get_relevant_jokes(self, guild_id: str, context: str) -> list[dict]:
        """Obtiene bromas internas relevantes al contexto."""
        if guild_id not in self._joke_cache:
            self._joke_cache[guild_id] = await self.db.get_inside_jokes(guild_id)

        jokes = self._joke_cache[guild_id]
        context_lower = context.lower()

        relevant = []
        for joke in jokes:
            key = joke.get("joke_key", "")
            if key in context_lower or any(
                word in context_lower
                for word in key.split()
                if len(word) > 3
            ):
                relevant.append(joke)

        return relevant[:3]

    def invalidate_joke_cache(self, guild_id: str):
        """Invalida cache de bromas del servidor."""
        if guild_id in self._joke_cache:
            del self._joke_cache[guild_id]

    # ── Análisis de sentimiento básico ──────────────────────────────────────

    def analyze_message_sentiment(self, content: str) -> tuple[str, float]:
        """
        Análisis básico de sentimiento de un mensaje.
        Retorna (sentimiento, intensidad).
        """
        content_lower = content.lower()

        positive_words = [
            "genial", "cool", "bueno", "bien", "me gusta", "love", "uwu",
            "owo", "adorable", "bonito", "lindo", "hermoso", "excelente",
            "perfecto", "gracias", "❤️", "💕", "✨", "🎉", "haha", "jaja",
        ]
        negative_words = [
            "odio", "hate", "feo", "mal", "horrible", "pésimo", "basura",
            "aburrido", "cállate", "shut up", "annoying", "molesto",
        ]

        pos_score = sum(1 for w in positive_words if w in content_lower)
        neg_score = sum(1 for w in negative_words if w in content_lower)

        if pos_score > neg_score:
            intensity = min(1.0, pos_score * 0.25)
            return "positive", intensity
        elif neg_score > pos_score:
            intensity = min(1.0, neg_score * 0.25)
            return "negative", intensity
        return "neutral", 0.0

    def is_miku_related(self, content: str) -> bool:
        """Detecta si el mensaje es sobre Miku/Vocaloid."""
        keywords = [
            "miku", "hatsune", "vocaloid", "初音", "ミク",
            "leek", "puerro", "spring onion", "39", "mikusic",
        ]
        content_lower = content.lower()
        return any(k in content_lower for k in keywords)

    def is_music_related(self, content: str) -> bool:
        """Detecta si el mensaje es sobre música."""
        keywords = [
            "música", "music", "canción", "song", "playlist", "concierto",
            "concert", "anime", "vtuber", "stream", "🎵", "🎶", "🎤",
        ]
        content_lower = content.lower()
        return any(k in content_lower for k in keywords)

    def get_excitement_level(self, content: str) -> float:
        """Detecta cuánto entusiasmo hay en un mensaje (0.0 - 1.0)."""
        indicators = [
            content.count("!"),
            content.count("?"),
            sum(1 for c in content if c.isupper()) / max(len(content), 1),
            content.count("AAAA") * 2,
            content.count("omg"),
            content.count("woooo"),
        ]
        score = sum(indicators) / 10.0
        return min(1.0, score)

    # ── Contexto social para prompts ────────────────────────────────────────

    async def build_social_context(
        self,
        guild_id: str,
        active_user_ids: list[str],
        channel_context: str,
    ) -> dict:
        """Construye contexto social completo para el prompt."""
        user_contexts = []

        for uid in active_user_ids[:5]:  # Máx 5 usuarios
            user_data = await self.db.get_user_data(uid)
            if user_data:
                affinity = user_data.get("affinity", 50)
                nickname = user_data.get("nickname")
                display = nickname or user_data.get("username", uid)

                tone = "amistosa"
                if affinity >= 75:
                    tone = "muy cercana/bromista"
                elif affinity >= 60:
                    tone = "amistosa"
                elif affinity < 35:
                    tone = "algo distante/fría"
                elif affinity < 20:
                    tone = "no confías mucho"

                user_contexts.append({
                    "name": display,
                    "affinity": affinity,
                    "tone": tone,
                    "is_favorite": affinity >= 80,
                })

        # Bromas relevantes
        relevant_jokes = await self.get_relevant_jokes(guild_id, channel_context)

        return {
            "users": user_contexts,
            "relevant_jokes": relevant_jokes,
        }

    async def process_interaction_outcome(
        self,
        guild_id: str,
        user_id: str,
        username: str,
        message_content: str,
        bot_responded: bool,
    ):
        """Procesa el resultado de una interacción y actualiza relaciones."""
        sentiment, intensity = self.analyze_message_sentiment(message_content)

        if bot_responded:
            delta = 1
            if sentiment == "positive":
                delta = 2
            elif sentiment == "negative":
                delta = -2

            await self.update_affinity(user_id, delta, sentiment)

            # Guardar en memoria emocional si la interacción fue significativa
            if intensity > 0.5:
                await self.memory.save_emotional_memory(
                    guild_id=guild_id,
                    user_id=user_id,
                    event=f"{username} dijo: {message_content[:100]}",
                    sentiment=sentiment,
                    intensity=intensity,
                )