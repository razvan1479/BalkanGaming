"""
cogs/kingdoms.py — panou "Alege jocul": butoane personalizabile, fiecare da un rol.

- MULTI-ROL: fiecare buton pornește/oprește rolul lui, independent. Poți alege
  mai multe opțiuni în același timp; apeși din nou ca să renunți la una.
- Totul se configureaza din dashboard: titlu, descriere, si 1-5 optiuni
  (nume + emoji + culoare buton + rol).

Butoanele sunt persistente (merg si dupa restart) prin custom_id `kingdom:<role_id>`,
tratate in on_interaction (nu depind de un View static, fiindcă sunt dinamice).
"""

import re

import discord
from discord import app_commands
from discord.ext import commands

from utils import storage
from utils.perms import bot_access

# cele 4 culori de buton permise de Discord (galben nu exista - se pune prin emoji)
STYLE_MAP = {
    "blurple": discord.ButtonStyle.primary,
    "green": discord.ButtonStyle.success,
    "red": discord.ButtonStyle.danger,
    "grey": discord.ButtonStyle.secondary,
}

# emoji custom de server: <:nume:123> sau <a:nume:123> (animat)
_CUSTOM_RE = re.compile(r"<(a?):([A-Za-z0-9_]+):(\d+)>")


def _parse_emoji(raw):
    """Accepta si emoji standard (🔴), si custom de server (<:nume:123>).
    Intoarce ceva ce merge pus pe un buton, sau None daca e gol."""
    if not raw:
        return None
    raw = raw.strip()
    m = _CUSTOM_RE.fullmatch(raw)
    if m:
        animated = bool(m.group(1))
        return discord.PartialEmoji(name=m.group(2), id=int(m.group(3)),
                                    animated=animated)
    return raw  # emoji standard (caracter unicode)


def _cfg(gid):
    return storage.get(gid, "kingdoms", {}) or {}


def _build_view(options):
    """Construieste panoul din optiunile configurate (dinamic).
    Daca un emoji e invalid, butonul apare FARA emoji (nu crapa tot panoul)."""
    view = discord.ui.View(timeout=None)
    for opt in options:
        rid = opt.get("role_id")
        if not rid:
            continue
        style = STYLE_MAP.get(opt.get("style", "grey"), discord.ButtonStyle.secondary)
        label = opt.get("label", "Regat") or "Regat"
        cid = f"kingdom:{rid}"
        btn = None
        # incercam cu emoji; daca da orice eroare, punem butonul fara emoji
        try:
            emoji = _parse_emoji(opt.get("emoji"))
            btn = discord.ui.Button(label=label, emoji=emoji, style=style, custom_id=cid)
        except Exception:
            try:
                btn = discord.ui.Button(label=label, style=style, custom_id=cid)
            except Exception:
                btn = None
        if btn is not None:
            view.add_item(btn)
    return view


class Kingdoms(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # butoanele sunt dinamice -> le tratam dupa custom_id (merge si dupa restart)
    @commands.Cog.listener()
    async def on_interaction(self, interaction: discord.Interaction):
        if interaction.type != discord.InteractionType.component:
            return
        cid = (interaction.data or {}).get("custom_id", "")
        if not cid.startswith("kingdom:"):
            return
        await self._choose(interaction, cid.split(":", 1)[1])

    async def _choose(self, interaction: discord.Interaction, role_id_str):
        guild = interaction.guild
        member = interaction.user
        cfg = _cfg(guild.id)
        options = cfg.get("options", [])
        # toate rolurile de regat configurate
        kingdom_roles = {str(o.get("role_id")) for o in options if o.get("role_id")}
        if role_id_str not in kingdom_roles:
            return await interaction.response.send_message(
                "Această opțiune nu mai există în configurare.", ephemeral=True)

        chosen = guild.get_role(int(role_id_str))
        if chosen is None:
            return await interaction.response.send_message(
                "Rolul acestei opțiuni nu mai există pe server. Anunță un admin.",
                ephemeral=True)

        # verificam ca botul poate da rolul (rolul lui trebuie sa fie mai sus)
        if chosen >= guild.me.top_role:
            return await interaction.response.send_message(
                "Nu pot atribui acest rol (e mai sus decât rolul meu). Anunță un admin.",
                ephemeral=True)

        # MULTI-ROL: fiecare buton pornește/oprește rolul lui, independent.
        # Poți avea mai multe opțiuni active în același timp.
        if chosen in member.roles:
            try:
                await member.remove_roles(chosen, reason="Alege jocul: scos")
                return await interaction.response.send_message(
                    f"Ai renunțat la **{chosen.name}**.", ephemeral=True)
            except discord.HTTPException:
                return await interaction.response.send_message(
                    "Ceva n-a mers. Mai încearcă.", ephemeral=True)

        try:
            await member.add_roles(chosen, reason="Alege jocul")
            await interaction.response.send_message(
                f"Ai ales **{chosen.name}**! ✅", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message(
                "Nu am voie să-ți dau rolul. Anunță un admin (permisiuni).", ephemeral=True)
        except discord.HTTPException:
            await interaction.response.send_message(
                "Ceva n-a mers. Mai încearcă.", ephemeral=True)

    @app_commands.command(name="panou_jocuri",
                          description="Postează panoul „Alege jocul” în canalul curent")
    @bot_access()
    async def panou_jocuri(self, interaction: discord.Interaction):
        cfg = _cfg(interaction.guild_id)
        options = [o for o in cfg.get("options", []) if o.get("role_id")]
        if not options:
            return await interaction.response.send_message(
                "Întâi configurează opțiunile din dashboard (Distracție → Alege jocul).",
                ephemeral=True)
        embed = discord.Embed(
            title=cfg.get("title", "Alege jocul"),
            description=cfg.get("description",
                                "Apasă pe butoane ca să-ți alegi jocurile care te interesează. "
                                "Poți alege mai multe — apeși din nou ca să renunți la unul."),
            color=discord.Color(0x8B5CF6))
        try:
            await interaction.response.send_message(embed=embed, view=_build_view(options))
        except discord.HTTPException:
            # cel mai des: un emoji custom de pe alt server, refuzat de Discord.
            # reincercam fara emoji-uri, ca panoul sa apara oricum.
            safe = [{**o, "emoji": ""} for o in options]
            try:
                await interaction.response.send_message(embed=embed, view=_build_view(safe))
                await interaction.followup.send(
                    "⚠️ Am postat panoul, dar **fără emoji-uri** — unul dintre ele nu e valid "
                    "(cel mai des: un emoji custom de pe alt server decât acesta). Folosește "
                    "emoji standard sau emoji custom **de pe acest server**.", ephemeral=True)
            except discord.HTTPException:
                await interaction.followup.send(
                    "Nu am putut posta panoul. Verifică emoji-urile din dashboard.",
                    ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Kingdoms(bot))
