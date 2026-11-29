"""Încarcă setările din .env într-un singur loc, ca restul codului să le ia de aici."""
import os
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
PREFIX = os.getenv("PREFIX", "!")

_guild = os.getenv("GUILD_ID")
GUILD_ID = int(_guild) if _guild and _guild.isdigit() else None

if not TOKEN:
    raise RuntimeError(
        "Lipsește DISCORD_TOKEN. Creează fișierul .env (copiază din .env.example) "
        "și pune tokenul botului."
    )
