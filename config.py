"""
Configuración central de Miku Bot.
Carga variables de entorno y define constantes globales.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

class Config:
    # ── Discord ────────────────────────────────────────────────────────────
    DISCORD_TOKEN: str = os.getenv("DISCORD_TOKEN", "")
    BOT_PREFIX: str = os.getenv("BOT_PREFIX", "!")
    
    # IDs de canales donde el bot puede hablar espontáneamente
    ALLOWED_CHANNEL_IDS: list[int] = [
        int(x) for x in os.getenv("ALLOWED_CHANNEL_IDS", "").split(",") if x.strip()
    ]
    
    # ── AI API ──────────────────────────────────────────────────────────────
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    AI_PROVIDER: str = os.getenv("AI_PROVIDER", "anthropic")  # "anthropic" | "openai"
    AI_MODEL: str = os.getenv("AI_MODEL", "claude-opus-4-5")
    AI_TEMPERATURE: float = float(os.getenv("AI_TEMPERATURE", "0.92"))
    AI_MAX_TOKENS: int = int(os.getenv("AI_MAX_TOKENS", "350"))
    
    # ── Base de datos ───────────────────────────────────────────────────────
    DATABASE_PATH: str = os.getenv("DATABASE_PATH", "data/miku.db")
    CHROMA_PATH: str = os.getenv("CHROMA_PATH", "data/chroma")
    
    # ── Comportamiento social ───────────────────────────────────────────────
    # Probabilidad base de participar espontáneamente (0.0 - 1.0)
    BASE_SPONTANEOUS_CHANCE: float = float(os.getenv("BASE_SPONTANEOUS_CHANCE", "0.07"))
    
    # Mensajes necesarios en el canal antes de intervenir espontáneamente
    MIN_MESSAGES_FOR_SPONTANEOUS: int = int(os.getenv("MIN_MESSAGES_FOR_SPONTANEOUS", "4"))
    
    # Cooldown mínimo entre mensajes espontáneos (segundos)
    SPONTANEOUS_COOLDOWN: int = int(os.getenv("SPONTANEOUS_COOLDOWN", "120"))
    
    # Cooldown mínimo entre cualquier respuesta en el mismo canal (segundos)
    RESPONSE_COOLDOWN: int = int(os.getenv("RESPONSE_COOLDOWN", "3"))
    
    # ── Memoria ─────────────────────────────────────────────────────────────
    # Cuántos mensajes recientes guardar en memoria corta
    SHORT_MEMORY_SIZE: int = int(os.getenv("SHORT_MEMORY_SIZE", "30"))
    
    # Umbral de similitud para recuperar recuerdos (0.0 - 1.0)
    MEMORY_SIMILARITY_THRESHOLD: float = float(os.getenv("MEMORY_SIMILARITY_THRESHOLD", "0.75"))
    
    # Máx recuerdos a recuperar por contexto
    MAX_MEMORIES_RETRIEVED: int = int(os.getenv("MAX_MEMORIES_RETRIEVED", "5"))
    
    # ── Typing simulation ───────────────────────────────────────────────────
    # Delay base antes de "escribir" (segundos)
    TYPING_DELAY_BASE: float = float(os.getenv("TYPING_DELAY_BASE", "0.8"))
    TYPING_DELAY_MAX: float = float(os.getenv("TYPING_DELAY_MAX", "2.5"))
    # Chars por segundo simulados
    TYPING_SPEED_CPS: float = float(os.getenv("TYPING_SPEED_CPS", "8.0"))
    
    # ── Logging ─────────────────────────────────────────────────────────────
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE: str = os.getenv("LOG_FILE", "logs/miku_bot.log")
    
    # ── Personalidad ────────────────────────────────────────────────────────
    BOT_NAME: str = os.getenv("BOT_NAME", "Miku")
    BOT_LANGUAGE: str = os.getenv("BOT_LANGUAGE", "es")  # Idioma principal
    
    # ── Emociones ───────────────────────────────────────────────────────────
    EMOTION_DECAY_RATE: float = float(os.getenv("EMOTION_DECAY_RATE", "0.05"))
    EMOTION_UPDATE_INTERVAL: int = int(os.getenv("EMOTION_UPDATE_INTERVAL", "300"))  # segundos
    
    @classmethod
    def validate(cls) -> list[str]:
        """Valida la configuración y retorna lista de errores."""
        errors = []
        if not cls.DISCORD_TOKEN:
            errors.append("DISCORD_TOKEN no configurado")
        if cls.AI_PROVIDER == "anthropic" and not cls.ANTHROPIC_API_KEY:
            errors.append("ANTHROPIC_API_KEY no configurado")
        if cls.AI_PROVIDER == "openai" and not cls.OPENAI_API_KEY:
            errors.append("OPENAI_API_KEY no configurado")
        return errors