"""
Cliente unificado para Claude API y OpenAI API
"""

import hashlib
import logging
import random
import re
from typing import Optional

logger = logging.getLogger("miku_bot.ai_client")


class AIClient:
    """Cliente unificado para Claude API y OpenAI API"""

    def __init__(self, config):
        self.config = config
        self._anthropic_client = None
        self._openai_client = None
        self._setup_client()

    def _setup_client(self):
        """Configura el cliente de IA según el proveedor"""
        if self.config.AI_PROVIDER == "anthropic":
            try:
                import anthropic
                self._anthropic_client = anthropic.AsyncAnthropic(
                    api_key=self.config.ANTHROPIC_API_KEY
                )
                logger.info("Cliente Anthropic (Claude) inicializado ✨")
            except ImportError:
                logger.error("Librería 'anthropic' no instalada. Ejecuta: pip install anthropic")
                raise
        elif self.config.AI_PROVIDER == "openai":
            try:
                from openai import AsyncOpenAI
                self._openai_client = AsyncOpenAI(
                    api_key=self.config.OPENAI_API_KEY,
                    base_url="https://openrouter.ai/api/v1",
                    
                )
                logger.info("Cliente OpenAI inicializado")
            except ImportError:
                logger.error("Librería 'openai' no instalada. Ejecuta: pip install openai")
                raise
        else:
            raise ValueError(f"Proveedor de IA desconocido: {self.config.AI_PROVIDER}")

    async def generate_response(
        self,
        system_prompt: str,
        user_message: str,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Optional[str]:

        temp = temperature or self.config.AI_TEMPERATURE
        tokens = max_tokens or self.config.AI_MAX_TOKENS

        try:
            if self._anthropic_client:
                return await self._call_anthropic(system_prompt, user_message, temp, tokens)
            elif self._openai_client:
                return await self._call_openai(system_prompt, user_message, temp, tokens)
        except Exception as e:
            logger.error(f"Error en llamada a API de IA: {e}")
            return None

    async def _call_anthropic(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float,
        max_tokens: int,
    ) -> Optional[str]:
        """Llama a Claude API"""
        try:
            message = await self._anthropic_client.messages.create(
                model=self.config.AI_MODEL,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system_prompt,
                messages=[{"role": "user", "content": user_message}],
            )
            if message.content and len(message.content) > 0:
                return message.content[0].text.strip()
            return None
        except Exception as e:
            logger.error(f"Error en API de Anthropic: {e}")
            raise

    async def _call_openai(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float,
        max_tokens: int,
    ) -> Optional[str]:
        """LLama a OpenAI API"""
        try:
            response = await self._openai_client.chat.completions.create(
                model=self.config.AI_MODEL or "gpt-4o-mini",
                max_tokens=max_tokens,
                temperature=temperature,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
            )
            if response.choices and response.choices[0].message.content:
                return response.choices[0].message.content.strip()
            return None
        except Exception as e:
            logger.error(f"Error en API de OpenAI: {e}")
            raise

    def compute_response_hash(self, text: str) -> str:
        """Anti repetición: genera un hash del texto para evitar respuestas idénticas"""
        # Normaliza el texto: minisculas, sin puntuación y limita a los primeros 50 caracteres
        normalized = re.sub(r'[^\w\s]', '', text.lower())[:50]
        return hashlib.md5(normalized.encode()).hexdigest()

    def post_process_response(self, response: str) -> str:
        """Limpia las respuestas"""
        if not response:
            return response

        # Evita menciones directa de que es un bot o IA"
        bot_phrases = [
            "como IA", "como bot", "soy un bot", "soy una IA",
            "como asistente", "como modelo de lenguaje",
        ]
        for phrase in bot_phrases:
            response = response.replace(phrase, "")

        # Evita saludos demasiado formales
        formal_starters = [
            "¡Por supuesto!", "¡Claro que sí!", "¡Entiendo perfectamente!",
            "¡Claro!", "Por supuesto,", "Entiendo,",
        ]
        for starter in formal_starters:
            if response.startswith(starter):
                response = response[len(starter):].lstrip()

        # Intenta mantener respuestas concisas
        lines = response.split("\n")
        if len(lines) > 5:
            # Miku no escribe ensayos
            response = "\n".join(lines[:4])

        return response.strip()

    def add_personality_touches(
        self,
        response: str,
        excitement_level: float = 0.5,
        is_miku_topic: bool = False,
    ) -> str:
        """Agrega un toque de personalidad a las respuestas (Emojis, expresiones, etc)"""
        # Evitar agregar expresiones si ya suena muy "miku"
        if any(expr in response for expr in ["AAAA", "jskdksk", "sdkfjsd", "waa~"]):
            return response

        # Ocasionalmente agregar una expresión o un emoji para darle una sensación más "miku"
        if excitement_level > 0.75 and random.random() < 0.3:
            extras = ["✨", "~", "!!", " (◕‿◕)", " uwu"]
            response += random.choice(extras)

        if is_miku_topic and random.random() < 0.4:
            response += " 🎵"

        return response