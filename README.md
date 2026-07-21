# 🎵 Miku Bot — Discord Social Chatbot

> Una chica real en tu servidor de Discord. No un asistente. Una *persona*.

Miku Bot es un chatbot social avanzado para Discord inspirado completamente en **Hatsune Miku**. NO es un asistente virtual, cumple el rol de "persona" en el grupo.

---

## ✨ ¿Qué hace diferente a Miku Bot?

| Característica | Bot tradicional | Miku Bot |
|---|---|---|
| Respuestas | Formales, correctas | Casuales, caóticas, humanas |
| Participación | Solo cuando se le llama | Espontánea y contextual |
| Memoria | Sin memoria | Memoria corta + larga + semántica |
| Emociones | Ninguna | Sistema emocional dinámico |
| Relaciones | No existen | Afinidad con cada usuario |
| Aprendizaje | Estático | Aprende el vocabulario y memes del servidor |

---

## 🏗️ Arquitectura

```
miku-bot/
│
├── main.py                  # Punto de entrada
├── config.py                # Configuración central
├── .env                     # Variables de entorno (privado)
├── .env.example             # Plantilla de configuración
├── requirements.txt         # Dependencias
│
├── bot/
│   ├── ai_client.py         # Cliente Claude/OpenAI
│   └── response_generator.py # Orquesta todos los sistemas
│
├── discord_client/
│   └── client.py            # Cliente Discord principal + comandos
│
├── prompts/
│   └── prompt_builder.py    # Sistema de prompts modular
│
├── memory/
│   └── memory_manager.py    # Memoria corta, larga y semántica
│
├── emotions/
│   └── emotion_engine.py    # Motor emocional dinámico
│
├── social/
│   └── social_tracker.py    # Relaciones, afinidad, bromas internas
│
├── personality/
│   └── miku_personality.py  # Expresiones y rasgos de personalidad
│
├── database/
│   └── db_manager.py        # SQLite — persistencia estructurada
│
└── utils/
    ├── cooldown_manager.py  # Rate limiting inteligente
    └── logger.py            # Sistema de logging
```

---

## 🚀 Instalación

### Requisitos previos
- Python 3.12+
- Una cuenta de Discord Developer
- API Key de Anthropic (Claude) o OpenAI

### 1. Clonar/descargar el proyecto

```bash
cd miku-bot
```

### 2. Crear entorno virtual

```bash
python -m venv venv

# Linux/Mac
source venv/bin/activate

# Windows
venv\Scripts\activate
```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 4. Configurar variables de entorno

```bash
cp .env.example .env
```

Edita `.env` con tus credenciales:

```env
DISCORD_TOKEN=tu_token_de_discord
ANTHROPIC_API_KEY=tu_api_key_de_anthropic
AI_MODEL=claude-opus-4-5
```

### 5. Crear el bot en Discord

1. Ve a [Discord Developer Portal](https://discord.com/developers/applications)
2. Crea una nueva aplicación → "Bot"
3. Habilita estos **Privileged Gateway Intents**:
   - ✅ Server Members Intent
   - ✅ Message Content Intent
4. Copia el token y ponlo en `.env`
5. Genera URL de invitación con permisos: `Send Messages`, `Read Message History`, `Add Reactions`, `Embed Links`

### 6. Ejecutar

```bash
python main.py
```

---

## 🎮 Comandos

| Comando | Alias | Descripción |
|---|---|---|
| `!miku [texto]` | `!m` | Habla directamente con Miku |
| `!estado` | `!mood`, `!feelings` | Ver estado emocional actual |
| `!afinidad` | `!affinity`, `!bond` | Ver tu afinidad con Miku |
| `!recuerda [tema]` | `!memoria` | Miku intenta recordar algo |
| `!memes` | `!jokes`, `!bromas` | Ver memes internos detectados |
| `!guardar [texto]` | `!save` | Guardar un recuerdo importante |

---

## 🧠 Sistemas de IA

### Memoria corta
Buffer de los últimos 30 mensajes por canal. Permite que Miku tenga contexto de la conversación actual.

### Memoria larga
SQLite + ChromaDB para recuerdos persistentes entre reinicios:
- Eventos importantes
- Relaciones con usuarios
- Bromas internas
- Vocabulario del servidor

### Memoria semántica (ChromaDB)
Búsqueda por similitud semántica. Si alguien menciona "pizza", Miku puede recordar conversaciones relacionadas con comida de hace semanas.

### Sistema emocional
6 emociones que varían dinámicamente:
- **Felicidad** — afecta positividad general
- **Excitación** — más mensajes, más caos
- **Timidez** — menos intervenciones
- **Enojo** — respuestas más directas
- **Apego social** — más cariñosa con favoritos
- **Fatiga social** — respuestas más cortas

### Sistema de afinidad
Cada usuario tiene un score de 0-100 que evoluciona con las interacciones. Los usuarios con alta afinidad reciben más atención y un tono diferente.

---

## ⚙️ Configuración avanzada

### Ajustar espontaneidad

```env
# Más activa (puede ser invasiva)
BASE_SPONTANEOUS_CHANCE=0.15
SPONTANEOUS_COOLDOWN=60

# Más reservada (interviene poco)  
BASE_SPONTANEOUS_CHANCE=0.03
SPONTANEOUS_COOLDOWN=300
```

### Limitar canales

```env
# Solo habla espontáneamente en estos canales
ALLOWED_CHANNEL_IDS=123456789012345678,987654321098765432
```

### Cambiar personalidad/temperatura

```env
# Más conservadora y coherente
AI_TEMPERATURE=0.75

# Máximo caos y creatividad
AI_TEMPERATURE=1.15
```

---

## 🔧 Extensión del proyecto

### Agregar un nuevo comando

En `discord_client/client.py`, dentro de `_register_commands()`:

```python
@self.command(name="micomando")
async def mi_comando(ctx: commands.Context, *, args: str = ""):
    guild_id = str(ctx.guild.id)
    # Tu lógica aquí
    await ctx.send("respuesta~")
```

### Agregar un nuevo trigger emocional

En `emotions/emotion_engine.py`:

```python
async def on_nuevo_evento(self, guild_id: str):
    state = await self.get_state(guild_id)
    state.happiness = min(1.0, state.happiness + 0.1)
    await self._save_state(guild_id)
```

### Agregar reacciones a nuevos temas

En `social/social_tracker.py`, en `PASSION_TOPICS`:

```python
"gaming": [
    "minecraft", "valorant", "genshin", "lol", "stream",
]
```

---

## 📝 Notas de implementación

- **Sin fine-tuning**: El aprendizaje es 100% contextual mediante embeddings y resúmenes.
- **ChromaDB opcional**: Si no está instalado, el sistema funciona con búsqueda por keywords en SQLite.
- **Dual provider**: Funciona con Claude (Anthropic) u OpenAI cambiando `AI_PROVIDER` en `.env`.
- **Persistencia completa**: Todos los recuerdos, emociones y relaciones sobreviven reinicios.

---

## 🛠️ Troubleshooting

**El bot no responde:**
- Verifica que `Message Content Intent` esté habilitado en Discord Developer Portal
- Asegúrate de que el token sea correcto

**ChromaDB da errores:**
- Instala: `pip install chromadb`
- O ignóralo — el bot funciona sin él

**Respuestas muy largas/formales:**
- Reduce `AI_MAX_TOKENS` en `.env`
- Aumenta `AI_TEMPERATURE` para más variedad

**Bot habla demasiado:**
- Aumenta `SPONTANEOUS_COOLDOWN`
- Reduce `BASE_SPONTANEOUS_CHANCE`

---

## 📄 Licencia

MIT — úsalo como quieras~ ✨

---

*Hecho con 🎵 y demasiado café*