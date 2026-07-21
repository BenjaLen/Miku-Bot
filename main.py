"""
Miku Bot - Discord Social Chatbot
Inspirado en Hatsune Miku. Una persona real dentro del servidor.
"""

import asyncio
import logging
import sys
from pathlib import Path

# Asegurar que el directorio raíz esté en el path
sys.path.insert(0, str(Path(__file__).parent))

from config import Config
from discord_client.client import MikuClient
from database.db_manager import DatabaseManager
from memory.memory_manager import MemoryManager
from emotions.emotion_engine import EmotionEngine
from social.social_tracker import SocialTracker
from utils.logger import setup_logger

async def main():
    """Punto de entrada principal del bot."""
    # Configurar logging
    logger = setup_logger("miku_bot", Config.LOG_LEVEL)
    logger.info("✨ Iniciando Miku Bot...")

    # Inicializar base de datos
    db = DatabaseManager(Config.DATABASE_PATH)
    await db.initialize()
    logger.info("💾 Base de datos inicializada")

    # Inicializar memoria
    memory = MemoryManager(db, Config.CHROMA_PATH)
    await memory.initialize()
    logger.info("🧠 Sistema de memoria inicializado")

    # Inicializar motor emocional
    emotions = EmotionEngine(db)
    await emotions.initialize()
    logger.info("💖 Motor emocional inicializado")

    # Inicializar tracker social
    social = SocialTracker(db, memory)
    logger.info("👥 Tracker social inicializado")

    # Crear y ejecutar el cliente Discord
    client = MikuClient(
        config=Config,
        db=db,
        memory=memory,
        emotions=emotions,
        social=social,
    )

    try:
        logger.info("🚀 Conectando a Discord...")
        await client.start(Config.DISCORD_TOKEN)
    except KeyboardInterrupt:
        logger.info("⏹️ Apagando Miku Bot...")
    finally:
        await client.close()
        await db.close()
        logger.info("👋 Miku Bot apagado correctamente")


if __name__ == "__main__":
    asyncio.run(main())