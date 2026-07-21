"""
Motor emocional de Miku Bot.
Simula emociones dinámicas que afectan el comportamiento del bot.
"""

import asyncio
import logging
import random
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

logger = logging.getLogger("miku_bot.emotions")


@dataclass
class EmotionState:
    """Estado emocional completo del bot en un servidor."""
    guild_id: str
    happiness: float = 0.6       # 0.0 - 1.0
    excitement: float = 0.5      # 0.0 - 1.0
    shyness: float = 0.2         # 0.0 - 1.0
    anger: float = 0.0           # 0.0 - 1.0
    social_attachment: float = 0.5  # 0.0 - 1.0
    social_fatigue: float = 0.0  # 0.0 - 1.0
    last_updated: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        return {
            "happiness": self.happiness,
            "excitement": self.excitement,
            "shyness": self.shyness,
            "anger": self.anger,
            "social_attachment": self.social_attachment,
            "social_fatigue": self.social_fatigue,
        }

    @classmethod
    def from_dict(cls, guild_id: str, data: dict) -> "EmotionState":
        return cls(
            guild_id=guild_id,
            happiness=data.get("happiness", 0.6),
            excitement=data.get("excitement", 0.5),
            shyness=data.get("shyness", 0.2),
            anger=data.get("anger", 0.0),
            social_attachment=data.get("social_attachment", 0.5),
            social_fatigue=data.get("social_fatigue", 0.0),
        )

    @property
    def dominant_emotion(self) -> str:
        """Retorna la emoción dominante actual."""
        emotions = {
            "feliz": self.happiness * (1 - self.social_fatigue),
            "emocionada": self.excitement,
            "tímida": self.shyness,
            "enojada": self.anger,
            "cariñosa": self.social_attachment,
            "cansada": self.social_fatigue,
        }
        return max(emotions, key=emotions.get)

    @property
    def energy_level(self) -> float:
        """Nivel de energía general (afecta longitud de mensajes)."""
        return max(
            0.0,
            (self.happiness * 0.4 + self.excitement * 0.4 - self.social_fatigue * 0.8)
        )

    @property
    def emoji_frequency(self) -> float:
        """Cuántos emojis usar (0 = pocos, 1 = muchos)."""
        return min(1.0, (self.happiness * 0.5 + self.excitement * 0.5))

    @property
    def response_length_modifier(self) -> float:
        """Modificador de longitud de respuesta."""
        if self.social_fatigue > 0.7:
            return 0.4   # Respuestas muy cortas
        if self.excitement > 0.8:
            return 1.4   # Respuestas más largas y caóticas
        if self.anger > 0.5:
            return 0.7   # Respuestas más cortantes
        return 1.0

    @property
    def spontaneous_chance_modifier(self) -> float:
        """Modifica la probabilidad de participar espontáneamente."""
        modifier = 1.0
        modifier *= (1 + self.excitement * 0.5)
        modifier *= (1 - self.social_fatigue * 0.7)
        modifier *= (1 + self.social_attachment * 0.3)
        return max(0.1, min(2.5, modifier))


class EmotionEngine:
    """Motor de emociones dinámicas."""

    def __init__(self, db, decay_rate: float = 0.05):
        self.db = db
        self.decay_rate = decay_rate
        self._states: dict[str, EmotionState] = {}
        self._message_counts: dict[str, int] = {}  # conteo por guild
        self._decay_task: Optional[asyncio.Task] = None

    async def initialize(self):
        """Inicializa el motor emocional."""
        self._decay_task = asyncio.create_task(self._periodic_decay())
        logger.info("Motor emocional iniciado")

    async def get_state(self, guild_id: str) -> EmotionState:
        """Obtiene el estado emocional de un servidor."""
        if guild_id not in self._states:
            # Cargar desde DB
            data = await self.db.get_emotion_state(guild_id)
            self._states[guild_id] = EmotionState.from_dict(guild_id, data)
        return self._states[guild_id]

    async def _save_state(self, guild_id: str):
        """Persiste el estado emocional en DB."""
        state = self._states.get(guild_id)
        if state:
            await self.db.update_emotion_state(guild_id, state.to_dict())

    # ── Triggers emocionales ────────────────────────────────────────────────

    async def on_message_received(self, guild_id: str, message: dict):
        """Procesa un mensaje y actualiza emociones."""
        state = await self.get_state(guild_id)
        content = message.get("content", "").lower()
        user_id = message.get("user_id", "")

        # Contar mensajes (actividad aumenta excitación)
        self._message_counts[guild_id] = self._message_counts.get(guild_id, 0) + 1

        # Detectar contenido positivo
        positive_signals = ["uwu", "owo", "🎵", "🎶", "miku", "vocaloid",
                           "genial", "cool", "love", "❤️", "jaja", "xd"]
        negative_signals = ["odio", "hate", "basura", "feo", "mal", "horrible"]
        hype_signals = ["!!!", "omg", "AAAA", "woooo", "siiii", "JAJA", "LMAO"]

        if any(s in content for s in positive_signals):
            state.happiness = min(1.0, state.happiness + 0.05)
            state.excitement = min(1.0, state.excitement + 0.03)

        if any(s in content for s in negative_signals):
            state.anger = min(1.0, state.anger + 0.08)
            state.happiness = max(0.0, state.happiness - 0.05)

        if any(s in content for s in hype_signals):
            state.excitement = min(1.0, state.excitement + 0.1)

        # La actividad alta causa fatiga social gradual
        count = self._message_counts.get(guild_id, 0)
        if count > 50:
            state.social_fatigue = min(0.8, state.social_fatigue + 0.01)

        state.last_updated = datetime.now()
        await self._save_state(guild_id)

    async def on_mention_received(self, guild_id: str, user_id: str, sentiment: str = "neutral"):
        """Alguien mencionó al bot."""
        state = await self.get_state(guild_id)

        if sentiment == "positive":
            state.happiness = min(1.0, state.happiness + 0.1)
            state.excitement = min(1.0, state.excitement + 0.15)
            state.social_attachment = min(1.0, state.social_attachment + 0.05)
        elif sentiment == "negative":
            state.anger = min(1.0, state.anger + 0.15)
            state.shyness = min(1.0, state.shyness + 0.08)
        else:
            state.excitement = min(1.0, state.excitement + 0.05)

        await self._save_state(guild_id)

    async def on_bot_responded(self, guild_id: str):
        """El bot respondió — ligera fatiga social."""
        state = await self.get_state(guild_id)
        state.social_fatigue = min(1.0, state.social_fatigue + 0.03)
        self._message_counts[guild_id] = 0  # Reset conteo tras responder
        await self._save_state(guild_id)

    async def on_positive_interaction(self, guild_id: str, intensity: float = 0.5):
        """Interacción positiva recibida."""
        state = await self.get_state(guild_id)
        state.happiness = min(1.0, state.happiness + 0.08 * intensity)
        state.excitement = min(1.0, state.excitement + 0.05 * intensity)
        state.anger = max(0.0, state.anger - 0.1 * intensity)
        await self._save_state(guild_id)

    async def on_negative_interaction(self, guild_id: str, intensity: float = 0.5):
        """Interacción negativa recibida."""
        state = await self.get_state(guild_id)
        state.anger = min(1.0, state.anger + 0.1 * intensity)
        state.happiness = max(0.0, state.happiness - 0.08 * intensity)
        await self._save_state(guild_id)

    # ── Decay periódico ─────────────────────────────────────────────────────

    async def _periodic_decay(self):
        """Decae las emociones gradualmente hacia valores base."""
        BASE = {
            "happiness": 0.6,
            "excitement": 0.4,
            "shyness": 0.15,
            "anger": 0.0,
            "social_attachment": 0.5,
            "social_fatigue": 0.0,
        }
        while True:
            try:
                await asyncio.sleep(300)  # Cada 5 minutos
                for guild_id, state in self._states.items():
                    changed = False
                    for attr, base in BASE.items():
                        current = getattr(state, attr)
                        diff = base - current
                        if abs(diff) > 0.005:
                            setattr(state, attr, current + diff * self.decay_rate)
                            changed = True
                    if changed:
                        await self._save_state(guild_id)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error en decay emocional: {e}")

    # ── Utilidades para prompts ─────────────────────────────────────────────

    async def get_emotion_prompt_modifier(self, guild_id: str) -> str:
        """Genera el texto que modifica el prompt según el estado emocional."""
        state = await self.get_state(guild_id)
        dominant = state.dominant_emotion
        energy = state.energy_level

        lines = []

        if dominant == "feliz":
            lines.append("Estás de muy buen humor hoy, todo te parece divertido y adorable.")
        elif dominant == "emocionada":
            lines.append("Estás SUPER emocionada, más caótica de lo normal, usas más mayúsculas y emojis.")
        elif dominant == "tímida":
            lines.append("Estás un poco tímida hoy, más reservada, menos invasiva en la conversación.")
        elif dominant == "enojada":
            lines.append("Estás un poco molesta/irritable hoy. Menos entusiasmo, respuestas más directas.")
        elif dominant == "cariñosa":
            lines.append("Estás en modo cariñoso, muy apegada a los usuarios que conoces.")
        elif dominant == "cansada":
            lines.append("Estás un poco cansada del chat. Respuestas cortas, menos energía.")

        if energy < 0.3:
            lines.append("Responde MUY brevemente, estás con poca energía.")
        elif energy > 0.8:
            lines.append("Mucha energía ahora mismo, puedes ser más expressiva y larga.")

        if state.excitement > 0.8:
            lines.append("Nivel de emoción al máximo, sé más caótica y espontánea.")

        return " ".join(lines) if lines else "Estado emocional normal."

    async def get_typing_delay(self, guild_id: str, message_length: int) -> float:
        """Calcula el delay de typing basado en el estado emocional."""
        state = await self.get_state(guild_id)
        # Base: 0.8s + tiempo proporcional al mensaje
        base_delay = 0.8 + (message_length / 80) * 1.5

        # Más energía = responde más rápido
        energy_modifier = 1.0 - (state.energy_level * 0.3)

        # Fatiga = más lenta
        fatigue_modifier = 1.0 + (state.social_fatigue * 0.5)

        total = base_delay * energy_modifier * fatigue_modifier
        # Agregar variación aleatoria humana
        total += random.uniform(-0.3, 0.5)
        return max(0.5, min(4.0, total))

    async def shutdown(self):
        """Limpia el motor emocional."""
        if self._decay_task:
            self._decay_task.cancel()