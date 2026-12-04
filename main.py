"""Punctul de pornire al botului. Încarcă toate cogs-urile din folderul cogs/ și pornește botul."""
import asyncio
import logging
from pathlib import Path

import discord
from discord.ext import commands

import config
import db
from utils import botref

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
# dupa basicConfig: pastram ultimele linii in memorie pentru "consola live" din dashboard
from utils import logbuffer
logbuffer.attach()

log = logging.getLogger("bot")

# Intents = ce evenimente primește botul de la Discord.
# message_content și members trebuie activate și în Developer Portal → Bot → Privileged Intents.
intents = discord.Intents.default()
intents.message_content = True
intents.members = True


class MyBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix=config.PREFIX, intents=intents)
        # agățăm botul în botref ca dashboard-ul (din același proces) să-l vadă
        botref.bot = self

    async def setup_hook(self):
        # Inițializează baza de date înainte de orice.
        await db.init_db()
        log.info("Baza de date pregătită.")

        # Încarcă automat fiecare fișier .py din cogs/ ca extensie.
        cogs_dir = Path(__file__).parent / "cogs"
        for file in cogs_dir.glob("*.py"):
            if file.name.startswith("_"):
                continue
            ext = f"cogs.{file.stem}"
            try:
                await self.load_extension(ext)
                log.info("Cog încărcat: %s", ext)
            except Exception as e:
                log.exception("Nu am putut încărca %s: %s", ext, e)

        # Sincronizează slash commands.
        if config.GUILD_ID:
            guild = discord.Object(id=config.GUILD_ID)
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            log.info("Sincronizat %d slash commands pe guild %s", len(synced), config.GUILD_ID)
        else:
            synced = await self.tree.sync()
            log.info("Sincronizat %d slash commands global (poate dura ~1h să apară)", len(synced))

    async def on_ready(self):
        log.info("Logat ca %s (ID: %s)", self.user, self.user.id)
        log.info("Pe %d servere.", len(self.guilds))


async def main():
    bot = MyBot()
    async with bot:
        await bot.start(config.TOKEN)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("Oprit manual.")
