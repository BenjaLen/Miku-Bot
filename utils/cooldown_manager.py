"""
Gestor de cooldowns y rate limiting para Miku Bot.
Controla la frecuencia de participación de manera inteligente.
"""

import asyncio
import logging
import time
from collections import defaultdict
from typing import Optional

logger = logging.getLogger("miku_bot.cooldown")


class CooldownManager:
    """Gestiona cooldowns de forma inteligente."""

    def __init__(self, config):
        self.config = config
        # {channel_id: timestamp último mensaje del bot}
        self._last_bot_message: dict[str, float] = {}
        # {channel_id: timestamp última intervención espontánea}
        self._last_spontaneous: dict[str, float] = {}
        # {user_id: timestamp último mensaje a ese usuario}
        self._last_user_response: dict[str, float] = {}
        # Conteo de mensajes desde última intervención {channel_id: count}
        self._message_count_since_last: dict[str, int] = defaultdict(int)
        # Anti-spam: mensajes del mismo usuario consecutivos
        self._consecutive_user_messages: dict[str, int] = defaultdict(int)
        self._last_message_user: dict[str, str] = {}

    def register_user_message(self, channel_id: str, user_id: str):
        """Registra un mensaje de usuario."""
        self._message_count_since_last[channel_id] += 1

        # Detectar mensajes consecutivos del mismo usuario (spam)
        if self._last_message_user.get(channel_id) == user_id:
            self._consecutive_user_messages[user_id] = \
                self._consecutive_user_messages.get(user_id, 0) + 1
        else:
            self._consecutive_user_messages[user_id] = 1
        self._last_message_user[channel_id] = user_id

    def register_bot_message(self, channel_id: str, is_spontaneous: bool = False):
        """Registra un mensaje del bot."""
        now = time.time()
        self._last_bot_message[channel_id] = now
        self._message_count_since_last[channel_id] = 0
        if is_spontaneous:
            self._last_spontaneous[channel_id] = now

    def register_user_response(self, user_id: str):
        """Registra que el bot respondió a un usuario."""
        self._last_user_response[user_id] = time.time()

    # ── Checks de cooldown ──────────────────────────────────────────────────

    def can_respond_to_mention(self, channel_id: str, user_id: str) -> bool:
        """¿Puede responder a una mención? (casi siempre sí, solo anti-spam)."""
        # Verificar cooldown básico del canal
        last = self._last_bot_message.get(channel_id, 0)
        if time.time() - last < self.config.RESPONSE_COOLDOWN:
            return False

        # Anti-spam: usuario mandando muchos mensajes seguidos
        consecutive = self._consecutive_user_messages.get(user_id, 0)
        if consecutive > 5:
            logger.debug(f"Anti-spam activado para user {user_id}")
            return False

        return True

    def can_respond_spontaneously(self, channel_id: str) -> tuple[bool, str]:
        """
        ¿Puede intervenir espontáneamente?
        
        Returns:
            (puede_responder, razón_si_no)
        """
        now = time.time()

        # Cooldown de intervención espontánea
        last_spontaneous = self._last_spontaneous.get(channel_id, 0)
        spontaneous_cooldown = self.config.SPONTANEOUS_COOLDOWN
        if now - last_spontaneous < spontaneous_cooldown:
            remaining = spontaneous_cooldown - (now - last_spontaneous)
            return False, f"Cooldown espontáneo ({remaining:.0f}s restantes)"

        # Cooldown general del bot en el canal
        last_message = self._last_bot_message.get(channel_id, 0)
        if now - last_message < self.config.RESPONSE_COOLDOWN * 2:
            return False, "Cooldown general"

        # Necesita suficiente actividad
        count = self._message_count_since_last.get(channel_id, 0)
        if count < self.config.MIN_MESSAGES_FOR_SPONTANEOUS:
            return False, f"Poca actividad ({count}/{self.config.MIN_MESSAGES_FOR_SPONTANEOUS} msgs)"

        return True, "ok"

    def can_respond_to_reply(self, channel_id: str) -> bool:
        """¿Puede responder a una reply a su mensaje?"""
        last = self._last_bot_message.get(channel_id, 0)
        return time.time() - last >= self.config.RESPONSE_COOLDOWN

    def is_user_spamming(self, user_id: str) -> bool:
        """¿El usuario está haciendo spam?"""
        return self._consecutive_user_messages.get(user_id, 0) > 8

    def get_message_count(self, channel_id: str) -> int:
        """Obtiene conteo de mensajes desde última intervención."""
        return self._message_count_since_last.get(channel_id, 0)

    def get_seconds_since_last_response(self, channel_id: str) -> float:
        """Segundos desde la última respuesta del bot en el canal."""
        last = self._last_bot_message.get(channel_id, 0)
        return time.time() - last

    def reset_channel(self, channel_id: str):
        """Resetea todos los contadores de un canal."""
        self._last_bot_message.pop(channel_id, None)
        self._last_spontaneous.pop(channel_id, None)
        self._message_count_since_last.pop(channel_id, None)
        self._last_message_user.pop(channel_id, None)