"""Cliente principal de Discord para Miku"""

import asyncio
import logging
import random
import time
from typing import Optional

import discord
from discord.ext import commands, tasks

from bot.response_generator import ResponseGenerator
from personality.miku_personality import MikuPersonality
from utils.cooldown_manager import CooldownManager

logger = logging.getLogger("miku_bot.client")


class MikuClient(commands.Bot):

    def __init__(self, config, db, memory, emotions, social):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        intents.guilds = True
        intents.reactions = True

        super().__init__(
            command_prefix=config.BOT_PREFIX,
            intents=intents,
            help_command=None,
        )

        self.config = config
        self.db = db
        self.memory = memory
        self.emotions = emotions
        self.social = social

        self.response_generator = ResponseGenerator(config, db, memory, emotions, social)
        self.cooldown = CooldownManager(config)
        self.personality = MikuPersonality()

        self._pending_spontaneous: dict[str, asyncio.Task] = {}

        self._register_commands()


    async def on_ready(self):
        """Bot listo y conectado."""
        logger.info(f"✨ {self.user} conectada a Discord!")
        logger.info(f"Servidores: {len(self.guilds)}")

        # Actividad dinámica
        await self._update_presence()
        self._presence_rotation.start()

        logger.info("🎵 Miku Bot lista para socializar~")

    async def on_message(self, message: discord.Message):
        """Procesa cada mensaje entrante."""
        # Ignora mensajes propios
        if message.author == self.user:
            return

        # Ignora otros bots
        if message.author.bot:
            return

        # Procesa comandos primero
        await self.process_commands(message)

        # Ignorar canales no permitidos (si está configurado)
        if (
            self.config.ALLOWED_CHANNEL_IDS
            and message.channel.id not in self.config.ALLOWED_CHANNEL_IDS
        ):
            return

        # Solo procesar mensajes en guilds
        if not message.guild:
            return

        guild_id = str(message.guild.id)
        channel_id = str(message.channel.id)
        user_id = str(message.author.id)
        username = message.author.display_name

        # Registra en cooldown
        self.cooldown.register_user_message(channel_id, user_id)

        # Guarda en memoria corta
        msg_data = {
            "message_id": str(message.id),
            "guild_id": guild_id,
            "channel_id": channel_id,
            "user_id": user_id,
            "username": username,
            "content": message.content,
            "is_bot_message": False,
            "timestamp": message.created_at.isoformat(),
        }
        self.memory.add_to_short_term(channel_id, msg_data)

        # Guarda en DB (async, no bloqueante)
        asyncio.create_task(self.db.save_message(msg_data))

        # Actualiza emociones según el mensaje
        asyncio.create_task(
            self.emotions.on_message_received(guild_id, msg_data)
        )

        # Asegura que el usuario exista en la DB
        asyncio.create_task(
            self.social.get_or_register_user(user_id, username)
        )

        #  Lógica de respuesta ─

        # 1. ¿Me mencionaron directamente?
        if self.user in message.mentions:
            asyncio.create_task(
                self._handle_mention(message, guild_id, channel_id, user_id, username)
            )
            return

        # 2. ¿Respondieron a un mensaje mío?
        if (
            message.reference
            and message.reference.resolved
            and isinstance(message.reference.resolved, discord.Message)
            and message.reference.resolved.author == self.user
        ):
            asyncio.create_task(
                self._handle_reply(message, guild_id, channel_id, user_id, username)
            )
            return

        # 3. ¿Miku o Vocaloid topic? Alta probabilidad de reaccionar
        if self.social.is_miku_related(message.content):
            if random.random() < 0.65:
                asyncio.create_task(
                    self._handle_special_topic(
                        message, guild_id, channel_id, user_id, username, "miku"
                    )
                )
                return

        # 4. Aprendizaje de vocabulario (en background)
        asyncio.create_task(
            self._background_learning(guild_id, channel_id)
        )

        # 5. Intervención espontánea (probabilidad dinámica)
        asyncio.create_task(
            self._consider_spontaneous(message, guild_id, channel_id)
        )

    async def on_reaction_add(self, reaction: discord.Reaction, user: discord.Member):
        """Reacciona a reacciones en mensajes del bot."""
        if user.bot:
            return
        if reaction.message.author != self.user:
            return

        guild_id = str(reaction.message.guild.id)
        emoji = str(reaction.emoji)

        # Reaccionar emocionalmente a reacciones
        positive_emojis = ["❤️", "💕", "✨", "🎵", "⭐", "💫", "🎉", "👍"]
        negative_emojis = ["💀", "😭", "👎"]

        if emoji in positive_emojis:
            await self.emotions.on_positive_interaction(guild_id, intensity=0.4)
        elif emoji in negative_emojis:
            # Las reacciones "💀" en discord son muchas veces positivas/de risa
            # Solo tratar como negativo el 👎
            if emoji == "👎":
                await self.emotions.on_negative_interaction(guild_id, intensity=0.3)

    async def on_guild_join(self, guild: discord.Guild):
        """El bot entra a un nuevo servidor."""
        logger.info(f"✨ Entré a un nuevo servidor: {guild.name} ({guild.id})")

        # Buscar canal general o primero disponible
        channel = guild.system_channel
        if not channel:
            for ch in guild.text_channels:
                if ch.permissions_for(guild.me).send_messages:
                    channel = ch
                    break

        if channel:
            intro = random.choice([
                "hola!! soy nueva por acá~ 👀✨ (bueno más o menos jaja)",
                "ey!! me llamo Miku~ estoy por aquí merodeando 🎵",
                "holi!! llegué!! alguien me invitó y aquí estoy uwu 🌸",
            ])
            await asyncio.sleep(2)
            await channel.send(intro)

    #  Handlers de respuesta ─

    async def _handle_mention(
        self,
        message: discord.Message,
        guild_id: str,
        channel_id: str,
        user_id: str,
        username: str,
    ):
        """Maneja cuando alguien menciona al bot."""
        if not self.cooldown.can_respond_to_mention(channel_id, user_id):
            logger.debug(f"Cooldown de mención activo para {username}")
            return

        # Actualizar emociones
        sentiment, intensity = self.social.analyze_message_sentiment(message.content)
        await self.emotions.on_mention_received(guild_id, user_id, sentiment)

        # Simular typing
        async with message.channel.typing():
            emotion_state = await self.emotions.get_state(guild_id)
            typing_delay = await self.emotions.get_typing_delay(
                guild_id, len(message.content)
            )
            await asyncio.sleep(typing_delay)

            response = await self.response_generator.generate(
                guild_id=guild_id,
                channel_id=channel_id,
                trigger_type="mention",
                trigger_message=message.content,
                trigger_user_id=user_id,
                trigger_username=username,
            )

        if response:
            await message.reply(response, mention_author=False)
            self._register_bot_sent(channel_id, guild_id, response, is_spontaneous=False)

            # Procesar resultado de interacción
            asyncio.create_task(
                self.social.process_interaction_outcome(
                    guild_id, user_id, username, message.content, True
                )
            )

    async def _handle_reply(
        self,
        message: discord.Message,
        guild_id: str,
        channel_id: str,
        user_id: str,
        username: str,
    ):
        """Maneja cuando alguien responde a un mensaje del bot."""
        if not self.cooldown.can_respond_to_reply(channel_id):
            return

        async with message.channel.typing():
            typing_delay = await self.emotions.get_typing_delay(
                guild_id, len(message.content)
            )
            await asyncio.sleep(typing_delay)

            response = await self.response_generator.generate(
                guild_id=guild_id,
                channel_id=channel_id,
                trigger_type="reply",
                trigger_message=message.content,
                trigger_user_id=user_id,
                trigger_username=username,
            )

        if response:
            await message.reply(response, mention_author=False)
            self._register_bot_sent(channel_id, guild_id, response, is_spontaneous=False)

    async def _handle_special_topic(
        self,
        message: discord.Message,
        guild_id: str,
        channel_id: str,
        user_id: str,
        username: str,
        topic: str,
    ):
        """Maneja cuando se toca un tema especial (Miku, música, etc.)."""
        can_respond, reason = self.cooldown.can_respond_spontaneously(channel_id)
        if not can_respond:
            return

        # Reaccionar con emoji primero (más natural)
        if random.random() < 0.5:
            try:
                emoji_reactions = ["🎵", "✨", "🎤", "💕"]
                await message.add_reaction(random.choice(emoji_reactions))
            except Exception:
                pass

        # Luego posiblemente mandar mensaje
        if random.random() < 0.7:
            async with message.channel.typing():
                await asyncio.sleep(random.uniform(1.0, 2.5))

                response = await self.response_generator.generate(
                    guild_id=guild_id,
                    channel_id=channel_id,
                    trigger_type="spontaneous",
                    trigger_message=message.content,
                    trigger_user_id=user_id,
                    trigger_username=username,
                )

            if response:
                await message.channel.send(response)
                self._register_bot_sent(channel_id, guild_id, response, is_spontaneous=True)

    async def _consider_spontaneous(
        self, message: discord.Message, guild_id: str, channel_id: str
    ):
        """Considera intervenir espontáneamente en la conversación."""
        can_respond, reason = self.cooldown.can_respond_spontaneously(channel_id)
        if not can_respond:
            return

        # Calcular probabilidad dinámica
        emotion_state = await self.emotions.get_state(guild_id)
        base_prob = self.config.BASE_SPONTANEOUS_CHANCE
        modifier = emotion_state.spontaneous_chance_modifier

        # Más mensajes desde última intervención = más probabilidad
        msg_count = self.cooldown.get_message_count(channel_id)
        activity_bonus = min(0.08, msg_count * 0.008)

        final_prob = (base_prob * modifier) + activity_bonus

        if random.random() > final_prob:
            return

        logger.debug(f"Intervención espontánea disparada (prob={final_prob:.3f})")

        # Delay aleatorio para sentirse natural (como si estuviera leyendo)
        await asyncio.sleep(random.uniform(2.0, 6.0))

        # Verificar que el cooldown siga válido después del delay
        can_still, _ = self.cooldown.can_respond_spontaneously(channel_id)
        if not can_still:
            return

        async with message.channel.typing():
            await asyncio.sleep(random.uniform(1.0, 2.5))

            response = await self.response_generator.generate(
                guild_id=guild_id,
                channel_id=channel_id,
                trigger_type="spontaneous",
            )

        if response:
            await message.channel.send(response)
            self._register_bot_sent(channel_id, guild_id, response, is_spontaneous=True)

    async def _background_learning(self, guild_id: str, channel_id: str):
        """Aprendizaje en background de vocabulario y bromas."""
        recent = self.memory.get_short_term_context(channel_id, n=20)
        if len(recent) >= 10:
            await self.memory.extract_and_learn_vocabulary(guild_id, recent)
            await self.social.detect_inside_jokes(guild_id, recent)
            await self.social.detect_and_save_nickname(guild_id, recent)

    def _register_bot_sent(
        self, channel_id: str, guild_id: str, content: str, is_spontaneous: bool
    ):
        """Registra que el bot envió un mensaje."""
        self.cooldown.register_bot_message(channel_id, is_spontaneous)
        asyncio.create_task(self.emotions.on_bot_responded(guild_id))

        # Guardar en memoria corta
        self.memory.add_to_short_term(channel_id, {
            "username": self.config.BOT_NAME,
            "user_id": str(self.user.id) if self.user else "bot",
            "content": content,
            "is_bot_message": True,
        })

    #  Comandos 

    def _register_commands(self):
        """Registra todos los comandos del bot."""

        @self.command(name="miku", aliases=["m"])
        async def miku_command(ctx: commands.Context, *, texto: str = ""):
            """Comando para hablar directamente con Miku."""
            guild_id = str(ctx.guild.id)
            channel_id = str(ctx.channel.id)
            user_id = str(ctx.author.id)
            username = ctx.author.display_name

            if self.cooldown.is_user_spamming(user_id):
                return

            async with ctx.typing():
                typing_delay = await self.emotions.get_typing_delay(guild_id, len(texto))
                await asyncio.sleep(typing_delay)

                response = await self.response_generator.generate(
                    guild_id=guild_id,
                    channel_id=channel_id,
                    trigger_type="command",
                    trigger_message=texto or "hola~",
                    trigger_user_id=user_id,
                    trigger_username=username,
                )

            if response:
                await ctx.reply(response, mention_author=False)
                self._register_bot_sent(channel_id, guild_id, response, False)

        @self.command(name="estado", aliases=["mood", "feelings"])
        async def estado_command(ctx: commands.Context):
            """Muestra el estado emocional actual del bot."""
            guild_id = str(ctx.guild.id)
            state = await self.emotions.get_state(guild_id)

            def bar(value: float) -> str:
                filled = int(value * 10)
                return "█" * filled + "░" * (10 - filled)

            embed = discord.Embed(
                title=f"✨ Estado emocional de {self.config.BOT_NAME}",
                color=0x39C5BB,
            )
            embed.add_field(
                name="💖 Felicidad",
                value=f"{bar(state.happiness)} {state.happiness:.0%}",
                inline=False,
            )
            embed.add_field(
                name="⚡ Excitación",
                value=f"{bar(state.excitement)} {state.excitement:.0%}",
                inline=False,
            )
            embed.add_field(
                name="😳 Timidez",
                value=f"{bar(state.shyness)} {state.shyness:.0%}",
                inline=False,
            )
            embed.add_field(
                name="😤 Enojo",
                value=f"{bar(state.anger)} {state.anger:.0%}",
                inline=False,
            )
            embed.add_field(
                name="😴 Fatiga social",
                value=f"{bar(state.social_fatigue)} {state.social_fatigue:.0%}",
                inline=False,
            )
            embed.set_footer(text=f"Emoción dominante: {state.dominant_emotion}")
            await ctx.send(embed=embed)

        @self.command(name="afinidad", aliases=["affinity", "bond"])
        async def afinidad_command(ctx: commands.Context):
            """Muestra la afinidad con el usuario."""
            user_id = str(ctx.author.id)
            username = ctx.author.display_name

            user_data = await self.db.get_user_data(user_id)
            if not user_data:
                await ctx.send("No te conozco todavía~ habla más conmigo jajaj")
                return

            affinity = user_data.get("affinity", 50)
            nickname = user_data.get("nickname", username)
            interactions = user_data.get("total_interactions", 0)

            def affinity_label(a: int) -> str:
                if a >= 85: return "💕 MUY CERCANAS"
                if a >= 70: return "😊 Amigos"
                if a >= 55: return "🤝 Conocidos"
                if a >= 40: return "😐 Neutral"
                if a >= 25: return "😒 Distante"
                return "😤 No muy bien..."

            def bar(value: float) -> str:
                filled = int(value / 10)
                return "♦" * filled + "◇" * (10 - filled)

            label = affinity_label(affinity)
            embed = discord.Embed(
                title=f"💖 Afinidad con {nickname}",
                description=f"{bar(affinity)} **{affinity}/100**\n{label}",
                color=0xFF69B4,
            )
            embed.add_field(
                name="📊 Stats",
                value=f"Interacciones: {interactions}",
                inline=False,
            )
            await ctx.send(embed=embed)

        @self.command(name="recuerda", aliases=["memoria", "remember"])
        async def recuerda_command(ctx: commands.Context, *, tema: str = ""):
            """Miku intenta recordar algo."""
            guild_id = str(ctx.guild.id)

            memories = await self.memory.retrieve_relevant_memories(
                guild_id=guild_id,
                query=tema or "cosas importantes",
                n_results=3,
            )

            if not memories:
                responses = [
                    f"hmm no me acuerdo de nada sobre eso la verdad jaja",
                    f"tengo memoria de goldfish a veces sdkfjsd",
                    f"mm no tengo nada guardado sobre eso~",
                ]
                await ctx.send(random.choice(responses))
                return

            response_parts = [f"*piensa* 🤔 sobre '{tema}'...\n"]
            for mem in memories:
                content = mem.get("content", "")[:120]
                response_parts.append(f"• {content}")

            await ctx.send("\n".join(response_parts))

        @self.command(name="memes", aliases=["jokes", "bromas"])
        async def memes_command(ctx: commands.Context):
            """Muestra las bromas internas del servidor."""
            guild_id = str(ctx.guild.id)
            jokes = await self.db.get_inside_jokes(guild_id, limit=5)

            if not jokes:
                await ctx.send("Todavía no hay memes internos detectados~")
                return

            embed = discord.Embed(
                title="🎭 Memes/bromas internas del servidor",
                color=0x9B59B6,
            )
            for joke in jokes:
                embed.add_field(
                    name=f"'{joke['joke_key']}'",
                    value=f"{joke['description'][:80]} (x{joke['occurrences']})",
                    inline=False,
                )
            await ctx.send(embed=embed)

        @self.command(name="guardar", aliases=["save", "remember_this"])
        async def guardar_command(ctx: commands.Context, *, contenido: str):
            """Guarda un recuerdo importante."""
            guild_id = str(ctx.guild.id)
            user_id = str(ctx.author.id)
            username = ctx.author.display_name

            await self.memory.save_long_term(
                guild_id=guild_id,
                content=f"[Anotado por {username}]: {contenido}",
                memory_type="user_noted",
                importance=7,
                users=[user_id],
            )

            responses = [
                f"ok lo guardé~ ✨ '{contenido[:40]}...'",
                f"anotado!! 📝 no lo olvidaré (espero jajaj)",
                f"guardado~ 💕 '{contenido[:40]}'",
            ]
            await ctx.reply(random.choice(responses), mention_author=False)

    #  Presencia dinámica 

    @tasks.loop(minutes=15)
    async def _presence_rotation(self):
        """Rota la presencia del bot periódicamente."""
        await self._update_presence()

    async def _update_presence(self):
        """Actualiza la presencia del bot."""
        statuses = [
            discord.Activity(type=discord.ActivityType.listening, name="Vocaloid 🎵"),
            discord.Activity(type=discord.ActivityType.watching, name="el chat 👀"),
            discord.Activity(type=discord.ActivityType.playing, name="con mis leeks 🌱"),
            discord.Game(name="Project DIVA ✨"),
            discord.Activity(type=discord.ActivityType.listening, name="Ievan Polkka 🎶"),
        ]
        try:
            await self.change_presence(
                activity=random.choice(statuses),
                status=discord.Status.online,
            )
        except Exception as e:
            logger.debug(f"Error actualizando presencia: {e}")