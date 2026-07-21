"""
Generador de respuestas para Miku
"""

import asyncio
import logging
import random
from typing import Optional

import discord

from bot.ai_client import AIClient
from prompts.prompt_builder import PromptBuilder
from personality.miku_personality import MikuPersonality

logger = logging.getLogger("miku_bot.response_generator")


class ResponseGenerator:
    """Genera respuestas para miku usando IA, contexto, emociones y más"""

    def __init__(self, config, db, memory, emotions, social):
        self.config = config
        self.db = db
        self.memory = memory
        self.emotions = emotions
        self.social = social
        self.ai_client = AIClient(config)
        self.personality = MikuPersonality()

    async def generate(
        self,
        guild_id: str,
        channel_id: str,
        trigger_type: str,  # "mention" | "spontaneous" | "command" | "reply"
        trigger_message: Optional[str] = None,
        trigger_user_id: Optional[str] = None,
        trigger_username: Optional[str] = None,
    ) -> Optional[str]:
        
        try:
            # 1. Obtiene estado emocional actual
            emotion_state = await self.emotions.get_state(guild_id)
            emotion_text = await self.emotions.get_emotion_prompt_modifier(guild_id)

            # 2. Toma los últimos mensajes del canal para tener contexto
            recent_messages = self.memory.get_short_term_context(channel_id, n=25)

            # 3. Detecta usuarios activos
            active_users = self.memory.get_active_users(channel_id)

            # 4. Contexto social
            channel_context = trigger_message or ""
            if not channel_context and recent_messages:
                channel_context = " ".join(
                    m.get("content", "") for m in recent_messages[-3:]
                )

            social_context = await self.social.build_social_context(
                guild_id=guild_id,
                active_user_ids=active_users,
                channel_context=channel_context,
            )

            # 5. Recuerdos relevantes
            memories = await self.memory.retrieve_relevant_memories(
                guild_id=guild_id,
                query=channel_context or "general conversation",
                n_results=self.config.MAX_MEMORIES_RETRIEVED,
                threshold=self.config.MEMORY_SIMILARITY_THRESHOLD,
            )

            # 6. "Cultura" del servidor
            server_culture = await self.memory.get_server_culture(guild_id)

            # 7. Detecta el tema de conversación para ajustar respuestas
            is_miku_topic = self.social.is_miku_related(channel_context)
            is_music_topic = self.social.is_music_related(channel_context)

            # 8. Construye el "prompt" con toda la informaión recopilada
            system_prompt = PromptBuilder.assemble_full_prompt(
                trigger_type=trigger_type,
                recent_messages=recent_messages,
                emotion_text=emotion_text,
                memories=memories,
                social_context=social_context,
                server_culture=server_culture,
                is_miku_topic=is_miku_topic,
                is_music_topic=is_music_topic,
                emotion_energy=emotion_state.energy_level,
                mentioned_user=trigger_username,
                bot_name=self.config.BOT_NAME,
            )

            # 9. Construye el mensaje 
            user_message = self._build_user_message(
                trigger_type=trigger_type,
                trigger_message=trigger_message,
                trigger_username=trigger_username,
                recent_messages=recent_messages,
            )

            # 10. Ajusta según estado emocional 
            temperature = self._get_dynamic_temperature(emotion_state)

            # 11. Llama a la IA
            raw_response = await self.ai_client.generate_response(
                system_prompt=system_prompt,
                user_message=user_message,
                temperature=temperature,
            )

            if not raw_response:
                logger.warning("IA no generó respuesta")
                return self._fallback_response(trigger_type, is_miku_topic)

            # 12. Post-procesado
            response = self.ai_client.post_process_response(raw_response)
            response = self.ai_client.add_personality_touches(
                response,
                excitement_level=emotion_state.excitement,
                is_miku_topic=is_miku_topic,
            )

            # 13. Verificar anti-repetición
            response_hash = self.ai_client.compute_response_hash(response)
            was_recent = await self.db.was_response_recent(guild_id, response_hash)
            if was_recent:
                logger.debug("Respuesta repetida detectada, regenerando...")
                # Aumentar temperatura para mayor variedad
                response = await self._regenerate_with_variety(
                    system_prompt, user_message, temperature
                ) or response

            # 14. Guardar hash de respuesta
            await self.db.save_response_hash(guild_id, channel_id, response_hash)

            return response

        except Exception as e:
            logger.error(f"Error generando respuesta: {e}", exc_info=True)
            return self._fallback_response(trigger_type)

    def _build_user_message(
        self,
        trigger_type: str,
        trigger_message: Optional[str],
        trigger_username: Optional[str],
        recent_messages: list[dict],
    ) -> str:
        """Construye el mensaje de usuario para el modelo."""
        if trigger_type == "mention" and trigger_message:
            user_part = f"{trigger_username}: " if trigger_username else ""
            content = trigger_message

            list_keywords = ["top", "lista", "ranking", "recomienda", "recomendaciones", "mejores", "peores", "favoritas", "favoritos", "canciones", "peliculas", "animes","canciones"]
            is_list_request = any(k in content.lower() for k in list_keywords)

            if is_list_request:
                return f"[Te mencionaron] {user_part}{content}\n\nIMPORTANTE: Responde DIRECTAMENTE con la lista completa numerada. No digas lo que vas a hacer. HAZLA YA en este mensaje. Luego, si quieres, puedes agregar un comentario personal después de la lista."
            
            return f"[Te mencionaron] {user_part}{content}"

        elif trigger_type == "spontaneous":
            # Resumir los últimos 3 mensajes del chat
            if recent_messages:
                last_msgs = recent_messages[-3:]
                summary = " | ".join(
                    f"{m.get('username', '?')}: {m.get('content', '')[:80]}"
                    for m in last_msgs
                )
                return f"[Conversación activa en el canal]: {summary}\n\nParticipa naturalmente."
            return "El canal está activo, únete a la conversación espontáneamente."

        elif trigger_type == "reply":
            return f"[Respondieron a tu mensaje] {trigger_username}: {trigger_message}"

        elif trigger_type == "command":
            return f"[Comando activado] {trigger_message}"

        return trigger_message or "Responde naturalmente al contexto."

    def _get_dynamic_temperature(self, emotion_state) -> float:
        """Temperatura dinámica basada en el estado emocional."""
        base = self.config.AI_TEMPERATURE
        # Más emoción = más temperatura (más "humana")
        excitement_bonus = emotion_state.excitement * 0.12
        # Más cansancio = menos temperatura (más "robot")
        fatigue_penalty = emotion_state.social_fatigue * 0.08

        temp = base + excitement_bonus - fatigue_penalty
        # Agrega una pequeña variación para evitar respuestas iguales
        temp += random.uniform(-0.05, 0.05)
        return max(0.5, min(1.3, temp))

    async def _regenerate_with_variety(
        self, system_prompt: str, user_message: str, base_temp: float
    ) -> Optional[str]:
        """Regenera con mayor temperatura para evitar repetición."""
        varied_prompt = system_prompt + "\n\nIMPORTANTE: Da una respuesta DIFERENTE a la anterior, más original."
        return await self.ai_client.generate_response(
            system_prompt=varied_prompt,
            user_message=user_message,
            temperature=min(1.3, base_temp + 0.2),
        )

    def _fallback_response(
        self, trigger_type: str, is_miku_topic: bool = False
    ) -> str:
        """Respuestas de respaldo por si la IA falla"""
        if is_miku_topic:
            return random.choice([
                "AAAA ese tema me encanta 🎵",
                "waaa sí sí!! ✨",
                "ehhh eso está buenísimo~",
            ])

        fallbacks = {
            "mention": [
                "eh?? qué pasó jaja",
                "sí?? dime dime",
                "me llamaron?? 👀",
            ],
            "spontaneous": [
                "oigan qué hay de nuevo",
                "...estaba pensando en algo jaja nvm",
                "el chat está interesante hoy uwu",
            ],
            "reply": [
                "jaja sí exacto",
                "mmm tienes razón",
                "eso está bien~",
            ],
        }
        options = fallbacks.get(trigger_type, ["jaja ok", "mhm", "sí sí"])
        return random.choice(options)