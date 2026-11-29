"""
cogs/dashboard_sync.py — tine la zi informatiile despre servere, pentru dashboard.

Botul stie numele, iconita si numarul de membri ale fiecarui server in care e.
Le scrie in store.json (cheia "meta"), iar dashboardul le citeste si le afiseaza
ca niste carduri vizuale (poza serverului + membri).

Se actualizeaza la pornire, cand intra/iese cineva si cand se schimba serverul.
"""

import time

import discord
from discord.ext import commands

from utils import storage


class DashboardSync(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def _save(self, guild: discord.Guild):
        if guild is None:
            return
        storage.set(guild.id, "meta", {
            "name": guild.name,
            "icon": guild.icon.url if guild.icon else None,
            "members": guild.member_count,
            "updated": time.time(),
        })

    def _save_channels(self, guild: discord.Guild):
        """Scrie categoriile, canalele text SI voice, pentru dropdown-urile din dashboard."""
        if guild is None:
            return
        cats, texts, voices = [], [], []
        for ch in guild.channels:
            if isinstance(ch, discord.CategoryChannel):
                cats.append({"id": str(ch.id), "name": ch.name})
            elif isinstance(ch, discord.TextChannel):
                texts.append({"id": str(ch.id), "name": ch.name,
                              "category": str(ch.category_id) if ch.category_id else None})
            elif isinstance(ch, discord.VoiceChannel):
                voices.append({"id": str(ch.id), "name": ch.name,
                               "category": str(ch.category_id) if ch.category_id else None})
        storage.set(guild.id, "channels",
                    {"categories": cats, "texts": texts, "voices": voices})

    def _save_roles(self, guild: discord.Guild):
        """Scrie rolurile serverului pentru dropdown-urile/bifele din dashboard
        (tickete, permisiuni etc.). Ordonate de sus în jos, fără @everyone sus."""
        if guild is None:
            return
        roles = []
        for r in sorted(guild.roles, key=lambda x: x.position, reverse=True):
            roles.append({
                "id": str(r.id),
                "name": r.name,
                "color": str(r.color) if r.color.value else "#99aab5",
                "position": r.position,
                "default": r.is_default(),            # @everyone
                "assignable": not r.managed and not r.is_default(),
            })
        storage.set(guild.id, "roles", {"list": roles})

    def _save_bot_servers(self):
        """Lista serverelor în care e botul (cheia 0) — folosită de pagina de start."""
        servers = [{"id": str(g.id), "name": g.name,
                    "icon": (g.icon.url if g.icon else None),
                    "members": g.member_count} for g in self.bot.guilds]
        storage.set(0, "bot_servers", servers)

    @commands.Cog.listener()
    async def on_ready(self):
        for g in self.bot.guilds:
            self._save(g)
            self._save_channels(g)
            self._save_roles(g)
        self._save_bot_servers()

    @commands.Cog.listener()
    async def on_guild_role_create(self, role):
        self._save_roles(role.guild)

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role):
        self._save_roles(role.guild)

    @commands.Cog.listener()
    async def on_guild_role_update(self, before, after):
        self._save_roles(after.guild)

    @commands.Cog.listener()
    async def on_guild_join(self, guild):
        self._save(guild)
        self._save_channels(guild)
        self._save_roles(guild)
        self._save_bot_servers()

    @commands.Cog.listener()
    async def on_guild_remove(self, guild):
        self._save_bot_servers()

    @commands.Cog.listener()
    async def on_guild_update(self, before, after):
        self._save(after)

    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel):
        self._save_channels(channel.guild)

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel):
        self._save_channels(channel.guild)

    @commands.Cog.listener()
    async def on_guild_channel_update(self, before, after):
        self._save_channels(after.guild)

    @commands.Cog.listener()
    async def on_member_join(self, member):
        self._save(member.guild)

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        self._save(member.guild)


async def setup(bot: commands.Bot):
    await bot.add_cog(DashboardSync(bot))
