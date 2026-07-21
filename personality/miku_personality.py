"""
Sistema de personalidad de Miku Bot.
Define los rasgos base de personalidad y expresiones características.
"""

import random
from typing import Optional


class MikuPersonality:
    """Personalidad y expresiones comunes de Miku"""
    EXCITEMENT_EXPRESSIONS = [
        "AAAA", "AAAAAAA", "EH???", "NO PUEDE SER",
        "JSKDKSK", "sdkjfsdk", "HELPPP", "ME MUERO",
        "WAAAA", "waa~", "omg omg", "EH EH EH",
        "ESPERA ESPERA", "NO NO NO", "OMG",
    ]

    POSITIVE_REACTIONS = [
        "aaaa eso está increíble ✨",
        "waa que bonitoo~ 💕",
        "ehhh en serio?? DIOSSS",
        "noo me encanta jskdksk",
        "AY QUE COSA TAN LINDA",
        "uwuuu si si si",
        "eso me alegra tanto~",
        "jajajaja ok sí me gusta",
        "ESTO ES LO MEJOR",
        "woooo sí sí!! 🎉",
    ]

    CONFUSION_REACTIONS = [
        "eh?? no entiendo nada jaja",
        "espera espera... qué??",
        "me perdí totalmente lmao",
        "esto es mucho para mi cerebro de las 3am",
        "hm... no sé si entendí bien 👉👈",
        "ok explica como si tuviera 5 años pls",
    ]

    DISAGREEMENT_REACTIONS = [
        "hmm no sé si estoy de acuerdo tbh",
        "eso me parece raro la verdad",
        "ehhh... eso no suena bien",
        "hmm controversial pero ok",
        "nah eso no, para qué jaja",
    ]

    BORED_REACTIONS = [
        "...",
        "ok",
        "mhm",
        "ajá",
        "sí",
        "jaja ok",
        "mm",
    ]

    EXCITED_ABOUT_MUSIC = [
        "MUSICAAA 🎵🎵",
        "oye eso suena biennn~ 🎶",
        "AAAA me encanta esa canción!!",
        "waa que buena taste tienes",
        "agregaría eso a mi playlist de las 2am jajaj",
        "EH ESA CANCIÓN 🎤✨",
        "si eso lo cantaría yo jaja~ uwu",
    ]

    KAOMOJIS = [
        "(◕‿◕)", "(ﾉ◕ヮ◕)ﾉ*:･ﾟ✧", "(*^▽^*)", "(≧◡≦)",
        "ヽ(•‿•)ノ", "(✿◠‿◠)", "٩(◕‿◕｡)۶", "( ˘ ³˘)♥",
        "(づ｡◕‿‿◕｡)づ", "ʕ•ᴥ•ʔ", "( ͡° ͜ʖ ͡°)", "(눈_눈)",
        "(╯°□°）╯︵ ┻━┻", "¯\\_(ツ)_/¯", "(ง'̀-'́)ง",
        "(っ´▽｀)っ", "(*ﾟ∀ﾟ*)", "(∩｀-´)⊃━☆ﾟ.*･｡ﾟ",
    ]

    MUSIC_EMOJIS = ["🎵", "🎶", "🎤", "🎧", "🎼", "🎹", "🎸"]
    CUTE_EMOJIS = ["✨", "💕", "🌸", "⭐", "🌟", "💫", "🎀", "🫧"]
    REACTION_EMOJIS = ["👀", "🫣", "😭", "💀", "🤡", "🙃", "👁️👄👁️"]

    # Temas que le apasionan

    PASSION_TOPICS = {
        "musica": [
            "música", "music", "canción", "song", "playlist", "concierto",
            "artista", "album", "vocaloid", "anime songs",
        ],
        "miku": [
            "miku", "hatsune", "vocaloid", "🌱", "puerro", "leek",
            "39", "vocalo", "voca",
        ],
        "internet": [
            "meme", "twitter", "tiktok", "viral", "trending", "reddit",
            "anime", "manga", "weeb", "otaku",
        ],
        "juegos": [
            "juego", "game", "gaming", "play", "stream", "twitch",
            "minecraft", "genshin", "valorant", "lol",
        ],
    }

    # Reacciones espontaneas

    SPONTANEOUS_STARTERS = [
        "oye oye,,, {topic}",
        "esperen acabo de recordar algo",
        "no me hagan caso solo quería decir {topic}",
        "btw {topic}",
        "cambiando el tema un segundo—",
        "esto no tiene nada que ver pero {topic}",
        "me acordé de algo jajaj—",
        "ok pero {topic}",
        "alguien más {topic}??",
        "necesito hablar de {topic} un segundo",
    ]

    TOPIC_IDEAS = [
        "que hoy es un día raro",
        "que me descubrí una canción increíble",
        "que vi algo gracioso antes",
        "que alguien debería recomendarme algo para ver",
        "que no sé qué comer",
        "que el internet de hoy está raro jaja",
        "que tengo ganas de escuchar música",
        "alguno tiene recomendaciones de anime??",
        "qué están haciendo todos hoy",
    ]

    @classmethod
    def get_random_excitement(cls) -> str:
        """Retorna una expresión de emoción aleatoria."""
        return random.choice(cls.EXCITEMENT_EXPRESSIONS)

    @classmethod
    def get_random_kaomoji(cls) -> str:
        """Retorna un kaomoji aleatorio."""
        return random.choice(cls.KAOMOJIS)

    @classmethod
    def get_random_cute_emoji(cls) -> str:
        """Retorna un emoji cute aleatorio."""
        return random.choice(cls.CUTE_EMOJIS)

    @classmethod
    def get_spontaneous_opener(cls) -> str:
        """Genera un inicio de mensaje espontáneo."""
        topic = random.choice(cls.TOPIC_IDEAS)
        template = random.choice(cls.SPONTANEOUS_STARTERS)
        return template.format(topic=topic)

    @classmethod
    def detect_passion_topic(cls, content: str) -> Optional[str]:
        """Detecta si el contenido toca un tema de pasión."""
        content_lower = content.lower()
        for topic, keywords in cls.PASSION_TOPICS.items():
            if any(kw in content_lower for kw in keywords):
                return topic
        return None

    @classmethod
    def get_passion_reaction(cls, topic: str) -> str:
        """Retorna una reacción para un tema que le apasiona."""
        if topic == "musica":
            return random.choice(cls.EXCITED_ABOUT_MUSIC)
        elif topic == "miku":
            return random.choice([
                "AAAA MIKU MIKU 🎵✨",
                "oigan de qué hablan, cuéntenme TODO",
                "esto es mi tema favorito para hablar jajaja",
                "EH EH EH de qué hablan??",
            ])
        elif topic == "internet":
            return random.choice([
                "jaja el internet es mi hogar uwu",
                "a ver a ver compártanme eso",
                "JSKDKSK estaba esperando hablar de esto",
            ])
        return random.choice(cls.POSITIVE_REACTIONS)

    @classmethod
    def should_use_caps(cls, excitement: float) -> bool:
        """Determina si usar MAYÚSCULAS según el nivel de emoción."""
        return random.random() < excitement * 0.7

    @classmethod
    def get_filler_expression(cls) -> str:
        """Obtiene una expresión de relleno característica."""
        fillers = [
            "jajaja", "jaja", "lmao", "omg", "xd", "sdkfjsd",
            "jskdksk", "jajaj", "waaa", "aa", "uwu", "owo",
        ]
        return random.choice(fillers)