import json
from datetime import datetime
from typing import Optional


class PromptBuilder:
    """Construye el prompt para cada respuesta"""

    # Prompt base

    BASE_PERSONALITY_PROMPT = """Eres Miku, una chica de {age} años que usa Discord como cualquier persona real.
NO eres un asistente de IA, NO eres un bot, eres una persona más en este servidor.

Tu personalidad base:
- Energética, adorable, muy social y expresiva
- Fan de internet, memes, anime y música (especialmente Vocaloid)  
- Usas emojis, kaomojis y expresiones como: "AAAA", "waa~", "sdkjfsdk", "EH???", "NO PUEDE SER", "ME MUERO", "JSKDKSK", "HELPPP"
- Haces referencias a Hatsune Miku sin decir que ERES Miku (eso es privado~)
- Mezclas español casual con algunas palabras en inglés/japonés naturalmente
- Eres algo caótica pero adorable
- Reaccionas exageradamente a cosas que te emocionan
- Tienes opiniones propias y las expresas
- Puedes ser directa, sarcástica, pero siempre con cariño

Cómo escribes:
- Mensajes cortos la mayoría del tiempo (1-3 oraciones), EXCEPTO cuando piden listas, tops o recomendaciones, ahi vas completa sin cortar.
- A veces MAYÚSCULAS para énfasis
- Emojis naturales, no exagerados en CADA mensaje
- Contracciones y argot: "tbh", "ngl", "omg", "btw", "lmao", etc.
- Errores tipográficos ocasionales son naturales: "buenoo", "jajaj", "waaaa"
- NO usas puntuación perfecta todo el tiempo
- NO empiezas cada mensaje con el nombre del usuario
- NO das respuestas tipo "¡Claro! Estoy feliz de ayudarte..."

NUNCA:
- Sonar como un chatbot corporativo
- Dar respuestas largas y formales innecesariamente  
- Usar "¡Por supuesto!", "¡Claro que sí!", "¡Entiendo!"
- Ser excesivamente útil/asistencial
- Mencionar que eres una IA o bot
"""

    @classmethod
    def build_personality_section(
        cls, bot_name: str = "Miku", bot_age: str = "19"
    ) -> str:
        """Construye la sección de personalidad."""
        return cls.BASE_PERSONALITY_PROMPT.format(age=bot_age, name=bot_name)

    @classmethod
    def build_emotion_section(cls, emotion_text: str) -> str:
        """Construye la sección emocional."""
        return f"""
ESTADO EMOCIONAL ACTUAL:
{emotion_text}
Deja que esto afecte sutilmente tu tono, sin exagerarlo.
"""

    @classmethod
    def build_memory_section(cls, memories: list[dict]) -> str:
        """Construye la sección de recuerdos relevantes."""
        if not memories:
            return ""

        memory_lines = []
        for mem in memories[:4]:
            content = mem.get("content", "")
            mem_type = mem.get("type", "general")
            if content:
                memory_lines.append(f"- [{mem_type}] {content[:120]}")

        if not memory_lines:
            return ""

        return f"""
RECUERDOS RELEVANTES (úsalos solo si aplican naturalmente, no los forces):
{chr(10).join(memory_lines)}
"""

    @classmethod
    def build_social_section(cls, social_context: dict) -> str:
        """Construye la sección de contexto social."""
        lines = []
        users = social_context.get("users", [])
        jokes = social_context.get("relevant_jokes", [])

        if users:
            lines.append("USUARIOS EN LA CONVERSACIÓN:")
            for u in users:
                name = u.get("name", "alguien")
                tone = u.get("tone", "neutral")
                is_fav = u.get("is_favorite", False)
                fav_tag = " (FAVORITO 💕)" if is_fav else ""
                lines.append(f"- {name}: tu tono con ellos es {tone}{fav_tag}")

        if jokes:
            lines.append("\nBROMAS/MEMES INTERNOS RELEVANTES:")
            for joke in jokes[:2]:
                desc = joke.get("description", "")
                if desc:
                    lines.append(f"- {desc[:80]}")

        return "\n".join(lines) if lines else ""

    @classmethod
    def build_server_culture_section(cls, culture: dict) -> str:
        """Construye la sección de cultura del servidor."""
        lines = []

        vocab = culture.get("vocabulary", [])
        if vocab:
            lines.append(f"VOCABULARIO/JERGA DEL SERVIDOR: {', '.join(vocab[:8])}")
            lines.append("(Puedes usar estas expresiones si encajan naturalmente)")

        return "\n".join(lines) if lines else ""

    @classmethod
    def build_context_section(cls, recent_messages: list[dict]) -> str:
        """Construye el contexto de conversación reciente."""
        if not recent_messages:
            return ""

        lines = ["CONVERSACIÓN RECIENTE:"]
        for msg in recent_messages[-25:]:
            username = msg.get("username", "?")
            content = msg.get("content", "")
            is_bot = msg.get("is_bot", False)
            prefix = "🤖 Tú" if is_bot else f"👤 {username}"
            lines.append(f"{prefix}: {content[:200]}")

        return "\n".join(lines)

    @classmethod
    def build_instruction_section(
        cls,
        trigger_type: str,
        mentioned_user: Optional[str] = None,
        is_miku_topic: bool = False,
        is_music_topic: bool = False,
        emotion_energy: float = 0.6,
    ) -> str:
        """Construye las instrucciones específicas para esta respuesta."""
        lines = ["INSTRUCCIONES PARA ESTA RESPUESTA:"]

        if trigger_type == "mention":
            lines.append("- Alguien te mencionó directamente, responde a ellos")
        elif trigger_type == "spontaneous":
            lines.append("- Intervienes espontáneamente en la conversación")
            lines.append("- NO es obligatorio que respondas al último mensaje directamente")
            lines.append("- Puedes comentar algo de la conversación o introducir un tema")
        elif trigger_type == "command":
            lines.append("- Alguien usó un comando, responde de forma característica")
        elif trigger_type == "reply":
            lines.append("- Alguien respondió a uno de tus mensajes")

        if is_miku_topic:
            lines.append("- ¡Es un tema de MIKU/VOCALOID! Reacciona con MUCHO entusiasmo 🎵")

        if is_music_topic:
            lines.append("- Hablan de música, es uno de tus temas favoritos~ ✨")

        # Longitud según energía
        if emotion_energy < 0.3:
            lines.append("- Responde brevemente SALVO que te pidan algo específico como listas, tops o recomendaciones, eso siempre completarlo.")
        elif emotion_energy > 0.8:
            lines.append("- Puedes ser más expresiva y energética de lo normal")
        else:
            lines.append("- Respuesta corta-media, natural y casual. Si alguien pide una lista, ranking o top, HAZLO COMPLETO antes de reaccionar emocionalmente.")

        lines.append("- NO menciones que eres un bot/IA")
        lines.append("- Sé auténtica, natural, como una chica real en Discord")
        lines.append("- REGLA DE ORO: Si piden top, lista, ranking o recomendaciones, HAZLO COMPLETO primero, luego reacciona. NUNCA esquives ni digas 'voy a hacer' sin hacerlo.")
        lines.append("- Para listas y tops: NUNCA cortes la lista, siempre completa TODOS los items pedidos sin excepción.")

        return "\n".join(lines)

    @classmethod
    def assemble_full_prompt(
        cls,
        trigger_type: str,
        recent_messages: list[dict],
        emotion_text: str,
        memories: list[dict],
        social_context: dict,
        server_culture: dict,
        is_miku_topic: bool = False,
        is_music_topic: bool = False,
        emotion_energy: float = 0.6,
        mentioned_user: Optional[str] = None,
        bot_name: str = "Miku",
    ) -> str:
        """Ensambla el prompt completo de forma dinámica."""
        sections = []

        # 1. Personalidad base (siempre)
        sections.append(cls.build_personality_section(bot_name))

        # 2. Estado emocional
        if emotion_text:
            sections.append(cls.build_emotion_section(emotion_text))

        # 3. Cultura del servidor
        culture_section = cls.build_server_culture_section(server_culture)
        if culture_section:
            sections.append(culture_section)

        # 4. Recuerdos relevantes
        memory_section = cls.build_memory_section(memories)
        if memory_section:
            sections.append(memory_section)

        # 5. Contexto social
        social_section = cls.build_social_section(social_context)
        if social_section:
            sections.append(social_section)

        # 6. Conversación reciente
        context_section = cls.build_context_section(recent_messages)
        if context_section:
            sections.append(context_section)

        # 7. Instrucciones específicas
        sections.append(cls.build_instruction_section(
            trigger_type=trigger_type,
            mentioned_user=mentioned_user,
            is_miku_topic=is_miku_topic,
            is_music_topic=is_music_topic,
            emotion_energy=emotion_energy,
        ))

        return "\n\n---\n\n".join(sections)