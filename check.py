"""
Script de validación para Miku Bot.
Verifica que la configuración y dependencias estén correctas antes de iniciar.
"""

import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def check_python_version():
    if sys.version_info < (3, 12):
        print(f"❌ Python 3.12+ requerido. Tienes: {sys.version}")
        return False
    print(f"✅ Python {sys.version_info.major}.{sys.version_info.minor}")
    return True


def check_env_file():
    env_path = Path(".env")
    if not env_path.exists():
        print("❌ Archivo .env no encontrado. Copia .env.example → .env y configúralo")
        return False
    print("✅ Archivo .env encontrado")
    return True


def check_dependencies():
    deps = {
        "discord": "discord.py",
        "dotenv": "python-dotenv",
        "aiosqlite": "aiosqlite",
    }
    all_ok = True
    for module, package in deps.items():
        try:
            __import__(module)
            print(f"✅ {package}")
        except ImportError:
            print(f"❌ {package} — ejecuta: pip install {package}")
            all_ok = False

    # Opcionales
    optional = {"anthropic": "anthropic", "openai": "openai", "chromadb": "chromadb"}
    for module, package in optional.items():
        try:
            __import__(module)
            print(f"✅ {package} (opcional)")
        except ImportError:
            print(f"⚠️  {package} no instalado (opcional)")

    return all_ok


def check_config():
    try:
        from config import Config
        errors = Config.validate()
        if errors:
            for err in errors:
                print(f"❌ Configuración: {err}")
            return False
        print(f"✅ Configuración válida (proveedor: {Config.AI_PROVIDER})")
        return True
    except Exception as e:
        print(f"❌ Error en configuración: {e}")
        return False


def create_required_dirs():
    dirs = ["data", "data/chroma", "logs"]
    for d in dirs:
        Path(d).mkdir(parents=True, exist_ok=True)
    print("✅ Directorios creados")
    return True


if __name__ == "__main__":
    print("\n🎵 Verificando Miku Bot...\n")
    checks = [
        check_python_version(),
        check_env_file(),
        check_dependencies(),
        check_config(),
        create_required_dirs(),
    ]

    print()
    if all(checks):
        print("🚀 Todo listo! Ejecuta: python main.py")
    else:
        print("⚠️  Hay errores que corregir antes de iniciar")
    print()