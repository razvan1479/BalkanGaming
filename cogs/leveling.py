"""
cogs/leveling.py — sistem de NIVELURI / XP (stil MEE6/Arcane), configurabil din dashboard.

- Membrii primesc XP când scriu (cu anti-spam: un câștig o dată la `cooldown` secunde).
- Curba de nivel e ca la MEE6: pentru a trece de la nivelul L la L+1 ai nevoie de
  5*L^2 + 50*L + 100 XP.
- La anumite niveluri primesc roluri-recompensă (ex. nivel 5 -> „Membru Activ").
- Anunț la level-up (canal + mesaj configurabile).

Config (cheia „leveling" în storage), setat din Dashboard -> Niveluri:
{
  "enabled": bool,
  "xp_min": 15, "xp_max": 25,
  "cooldown": 60,
  "multiplier": 1.0,
  "announce": "current" | "channel" | "off",
  "announce_channel_id": "...",
  "announce_message": "GG {user}, ai ajuns la nivelul {level}! 🎉",
  "no_xp_channels": ["id", ...],
  "no_xp_roles": ["id", ...],
  "stack_roles": true,                       # pastreaza toate rolurile vs doar cel mai inalt
  "rewards": [ {"level": 5, "role_id": "..."}, ... ]
}

XP-ul fiecarui membru e in cheia „levels_users": { "<user_id>": xp }.
Pentru performanta tinem XP-ul in memorie si-l salvam periodic (si la level-up).
"""
import time
import random

import discord
from discord import app_commands
from discord.ext import commands, tasks

from utils import storage
from utils.perms import bot_access


# ---------- matematica nivelurilor (ca MEE6) ----------

def xp_for_next(level: int) -> int:
    """XP necesar ca sa treci DE LA `level` LA `level+1`."""
    return 5 * level * level + 50 * level + 100


def total_xp_for_level(level: int) -> int:
    """XP total ca sa AJUNGI la `level` (de la 0)."""
    total = 0
    for i in range(level):
        total += xp_for_next(i)
    return total


def level_from_xp(xp: int) -> int:
    level = 0
    while xp >= total_xp_for_level(level + 1):
        level += 1
    return level


def _cfg(gid) -> dict:
    return storage.get(gid, "leveling", {}) or {}


class Leveling(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.cache: dict[int, dict] = {}     # gid -> {uid(str): xp}
        self.dirty: set[int] = set()
        self.cooldowns: dict[tuple, float] = {}
        self.flush_loop.start()

    def cog_unload(self):
        self.flush_loop.cancel()
        self._flush()

    # ---------- cache ----------
    def _ensure(self, gid: int):
        if gid not in self.cache:
            self.cache[gid] = storage.get(gid, "levels_users", {}) or {}

    def _flush(self):
        for gid in list(self.dirty):
            storage.set(gid, "levels_users", self.cache.get(gid, {}))
        self.dirty.clear()

    @tasks.loop(seconds=45)
    async def flush_loop(self):
        self._flush()

    @flush_loop.before_loop
    async def _before_flush(self):
        await self.bot.wait_until_ready()

    def get_xp(self, gid: int, uid: int) -> int:
        self._ensure(gid)
        return int(self.cache[gid].get(str(uid), 0))

    # ---------- XP la mesaj ----------
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or message.guild is None:
            return
        gid = message.guild.id
        cfg = _cfg(gid)
        if not cfg.get("enabled"):
            return
        if str(message.channel.id) in [str(c) for c in cfg.get("no_xp_channels", [])]:
            return
        no_roles = {str(r) for r in cfg.get("no_xp_roles", [])}
        if no_roles & {str(r.id) for r in getattr(message.author, "roles", [])}:
            return

        uid = message.author.id
        cd = int(cfg.get("cooldown", 60))
        now = time.time()
        key = (gid, uid)
        if now - self.cooldowns.get(key, 0) < cd:
            return
        self.cooldowns[key] = now

        self._ensure(gid)
        gain = random.randint(int(cfg.get("xp_min", 15)), int(cfg.get("xp_max", 25)))
        gain = int(gain * float(cfg.get("multiplier", 1.0)))
        old_xp = int(self.cache[gid].get(str(uid), 0))
        new_xp = old_xp + gain
        self.cache[gid][str(uid)] = new_xp
        self.dirty.add(gid)

        old_level = level_from_xp(old_xp)
        new_level = level_from_xp(new_xp)
        if new_level > old_level:
            self._flush()  # salvam imediat la level-up
            await self._handle_levelup(message, cfg, new_level)

    async def _handle_levelup(self, message, cfg, new_level):
        member = message.author
        guild = message.guild

        # 1) anunt
        mode = cfg.get("announce", "current")
        if mode != "off":
            text = (cfg.get("announce_message")
                    or "GG {user}, ai ajuns la nivelul {level}! 🎉")
            text = (text.replace("{user}", member.mention)
                    .replace("{username}", member.display_name)
                    .replace("{level}", str(new_level)))
            channel = message.channel
            if mode == "channel" and cfg.get("announce_channel_id"):
                ch = guild.get_channel(int(cfg["announce_channel_id"]))
                if ch:
                    channel = ch
            try:
                await channel.send(text)
            except discord.HTTPException:
                pass

        # 2) roluri-recompensa
        rewards = sorted(cfg.get("rewards", []), key=lambda r: int(r.get("level", 0)))
        earned = [r for r in rewards if new_level >= int(r.get("level", 0)) and r.get("role_id")]
        if not earned:
            return
        stack = cfg.get("stack_roles", True)
        try:
            if stack:
                for r in earned:
                    role = guild.get_role(int(r["role_id"]))
                    if role and role < guild.me.top_role and role not in member.roles:
                        await member.add_roles(role, reason=f"Nivel {new_level}")
            else:
                highest = earned[-1]
                keep = guild.get_role(int(highest["role_id"]))
                remove = [guild.get_role(int(r["role_id"])) for r in earned[:-1]]
                remove = [x for x in remove if x and x in member.roles]
                if remove:
                    await member.remove_roles(*remove, reason="Promovare nivel")
                if keep and keep < guild.me.top_role and keep not in member.roles:
                    await member.add_roles(keep, reason=f"Nivel {new_level}")
        except discord.Forbidden:
            pass

    # ---------- /rank ----------
    @app_commands.command(name="rank", description="Vezi nivelul și XP-ul tău (sau al altui membru).")
    @app_commands.describe(membru="Al cui rank (gol = al tău)")
    async def rank(self, interaction: discord.Interaction, membru: discord.Member = None):
        m = membru or interaction.user
        gid = interaction.guild_id
        xp = self.get_xp(gid, m.id)
        level = level_from_xp(xp)
        into = xp - total_xp_for_level(level)
        need = xp_for_next(level)

        # rang (pozitie in clasament)
        self._ensure(gid)
        ordered = sorted(self.cache[gid].items(), key=lambda kv: kv[1], reverse=True)
        rank_pos = next((i + 1 for i, (k, _) in enumerate(ordered) if k == str(m.id)), len(ordered) + 1)

        filled = int((into / need) * 12) if need else 0
        bar = "█" * filled + "░" * (12 - filled)
        embed = discord.Embed(title=f"Rank · {m.display_name}", color=m.color)
        embed.set_thumbnail(url=m.display_avatar.url)
        embed.add_field(name="Nivel", value=f"**{level}**", inline=True)
        embed.add_field(name="Rang", value=f"#{rank_pos}", inline=True)
        embed.add_field(name="XP total", value=f"{xp}", inline=True)
        embed.add_field(name=f"Progres spre nivel {level+1}",
                        value=f"`{bar}` {into}/{need} XP", inline=False)
        await interaction.response.send_message(embed=embed)

    # ---------- /top ----------
    @app_commands.command(name="top", description="Clasamentul celor mai activi membri (XP).")
    async def top(self, interaction: discord.Interaction):
        gid = interaction.guild_id
        self._ensure(gid)
        ordered = sorted(self.cache[gid].items(), key=lambda kv: kv[1], reverse=True)[:10]
        if not ordered:
            return await interaction.response.send_message(
                "Încă nu are nimeni XP. Scrie prin server! 😄", ephemeral=True)
        lines = []
        medals = {1: "🥇", 2: "🥈", 3: "🥉"}
        for i, (uid, xp) in enumerate(ordered, 1):
            lvl = level_from_xp(int(xp))
            lines.append(f"{medals.get(i, f'`#{i}`')} <@{uid}> — nivel **{lvl}** ({xp} XP)")
        embed = discord.Embed(title="🏆 Top activitate", description="\n".join(lines),
                              color=discord.Color.gold())
        await interaction.response.send_message(embed=embed)

    # ---------- /xp (admin) ----------
    xp_group = app_commands.Group(name="xp", description="Gestionează XP-ul membrilor (admin)")

    @xp_group.command(name="set", description="Setează XP-ul unui membru")
    @bot_access()
    async def xp_set(self, interaction: discord.Interaction, membru: discord.Member,
                     xp: app_commands.Range[int, 0, 100_000_000]):
        gid = interaction.guild_id
        self._ensure(gid)
        self.cache[gid][str(membru.id)] = int(xp)
        self.dirty.add(gid)
        self._flush()
        await interaction.response.send_message(
            f"✅ {membru.mention} are acum {xp} XP (nivel {level_from_xp(int(xp))}).", ephemeral=True)

    @xp_group.command(name="add", description="Adaugă (sau scade cu minus) XP unui membru")
    @bot_access()
    async def xp_add(self, interaction: discord.Interaction, membru: discord.Member, xp: int):
        gid = interaction.guild_id
        self._ensure(gid)
        cur = int(self.cache[gid].get(str(membru.id), 0))
        new = max(0, cur + xp)
        self.cache[gid][str(membru.id)] = new
        self.dirty.add(gid)
        self._flush()
        await interaction.response.send_message(
            f"✅ {membru.mention} are acum {new} XP (nivel {level_from_xp(new)}).", ephemeral=True)

    @xp_group.command(name="reset", description="Resetează XP-ul unui membru la 0")
    @bot_access()
    async def xp_reset(self, interaction: discord.Interaction, membru: discord.Member):
        gid = interaction.guild_id
        self._ensure(gid)
        self.cache[gid].pop(str(membru.id), None)
        self.dirty.add(gid)
        self._flush()
        await interaction.response.send_message(
            f"✅ XP-ul lui {membru.mention} a fost resetat.", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Leveling(bot))
