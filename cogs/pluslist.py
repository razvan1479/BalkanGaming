"""
cogs/pluslist.py — mod „Listă +1" (înscrieri în ordine).

Flux:
  1. Admin scrie întrebarea în canal.
  2. Admin dă /start -> canalul intră în „mod listă".
  3. Oamenii se înscriu DOAR cu +1, +2, +3 ... în ordine, câte UNUL de persoană.
     Orice altceva (număr greșit, dublură, chat normal) e șters automat.
  4. Merge până la numărul maxim configurat (implicit 10).
  5. Admin dă /stop -> canalul revine la normal.

Reguli enforce-uite:
  - trebuie exact „+<următorul număr>" (ex. dacă suntem la 3, doar „+3" e valid)
  - un membru nu se poate înscrie de 2 ori
  - după maxim, nu mai e niciun număr valid -> totul se șterge până la /stop

Config (cheia „pluslist" în storage, din dashboard):
  { "max": 10, "delete_others": true, "full_message": "..." }
Starea activă (cheia „pluslist_active"): { "<channel_id>": {next, max, claimed[], by} }
"""
import re

import discord
from discord import app_commands
from discord.ext import commands

from utils import storage
from utils.perms import bot_access

_PLUS_RE = re.compile(r"^\+\s*(\d+)$")


def _cfg(gid):
    return storage.get(gid, "pluslist", {}) or {}


def _active(gid):
    return storage.get(gid, "pluslist_active", {}) or {}


def _save_active(gid, d):
    storage.set(gid, "pluslist_active", d)


class PlusList(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _send_final_list(self, channel, sess):
        """Postează lista finală cu cine s-a înscris, în ordine."""
        claimed = sess.get("claimed", [])
        mx = sess.get("max", 10)
        if claimed:
            desc = "\n".join(f"**+{i}** <@{uid}>" for i, uid in enumerate(claimed, 1))
        else:
            desc = "_Nu s-a înscris nimeni._"
        embed = discord.Embed(
            title=f"📋 Lista finală — {len(claimed)}/{mx} înscriși",
            description=desc, color=discord.Color.green())
        try:
            await channel.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
        except discord.HTTPException:
            pass

    @app_commands.command(name="start", description="Pornește modul listă (+1, +2, ...) într-un canal")
    @app_commands.describe(canal="Canalul unde pornești lista (gol = canalul curent)")
    @bot_access()
    async def start(self, interaction: discord.Interaction, canal: discord.TextChannel = None):
        cfg = _cfg(interaction.guild_id)
        # Prioritate: canalul din comandă > canalul din dashboard > canalul curent.
        target = canal
        if target is None:
            saved_id = cfg.get("channel_id")
            if saved_id:
                try:
                    ch = interaction.guild.get_channel(int(saved_id))
                    if isinstance(ch, discord.TextChannel):
                        target = ch
                except (ValueError, TypeError):
                    pass
        if target is None:
            target = interaction.channel
        mx = int(cfg.get("max", 10))
        active = _active(interaction.guild_id)
        active[str(target.id)] = {
            "next": 1, "max": mx, "claimed": [], "by": interaction.user.id,
        }
        _save_active(interaction.guild_id, active)
        await interaction.response.send_message(
            f"✅ **Mod listă pornit** în {target.mention}.\n"
            f"Oamenii se pot înscrie cu **+1**, **+2**, ... până la **{mx}**, "
            f"în ordine, câte unul de persoană. Orice altceva se șterge automat.\n"
            f"Se oprește singur la {mx} înscriși (cu lista finală) sau cu `/stop`.", ephemeral=True)

    @app_commands.command(name="stop", description="Oprește modul listă")
    @app_commands.describe(canal="Canalul listei (gol = canalul curent)")
    @bot_access()
    async def stop(self, interaction: discord.Interaction, canal: discord.TextChannel = None):
        target = canal or interaction.channel
        active = _active(interaction.guild_id)
        sess = active.get(str(target.id))
        if not sess:
            return await interaction.response.send_message(
                f"În {target.mention} nu era pornit niciun mod listă.", ephemeral=True)

        starter_id = sess.get("by")
        # Regula: doar cine a pornit lista o poate opri.
        # Excepție: dacă a ieșit de pe server, o poate opri oricine din staff.
        if starter_id and interaction.user.id != starter_id:
            starter_left = False
            try:
                await interaction.guild.fetch_member(starter_id)
            except discord.NotFound:
                starter_left = True
            except discord.HTTPException:
                starter_left = False  # la dubiu, nu permitem
            if not starter_left:
                return await interaction.response.send_message(
                    f"🔒 Doar <@{starter_id}> (cine a pornit lista) o poate opri. "
                    f"Dacă iese de pe server, o poate opri oricine din staff.",
                    ephemeral=True,
                    allowed_mentions=discord.AllowedMentions.none())

        active.pop(str(target.id), None)
        _save_active(interaction.guild_id, active)
        await interaction.response.send_message(
            f"🛑 **Mod listă oprit** în {target.mention}. Chat-ul e normal din nou.", ephemeral=True)
        await self._send_final_list(target, sess)

    @app_commands.command(name="lista_status", description="Vezi la ce număr a ajuns lista din acest canal")
    @bot_access()
    async def lista_status(self, interaction: discord.Interaction):
        sess = _active(interaction.guild_id).get(str(interaction.channel_id))
        if not sess:
            return await interaction.response.send_message(
                "Nu e activ niciun mod listă aici.", ephemeral=True)
        done = int(sess.get("next", 1)) - 1
        await interaction.response.send_message(
            f"📋 Înscriși: **{done}/{sess.get('max', 10)}**. Următorul valid: **+{sess.get('next', 1)}**.",
            ephemeral=True)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or message.guild is None:
            return
        active = _active(message.guild.id)
        sess = active.get(str(message.channel.id))
        if not sess:
            return  # canalul nu e în mod listă

        cfg = _cfg(message.guild.id)
        delete_others = cfg.get("delete_others", True)

        content = (message.content or "").strip()
        m = _PLUS_RE.match(content)
        nxt = int(sess.get("next", 1))
        mx = int(sess.get("max", 10))
        claimed = sess.get("claimed", [])

        valid = False
        if m and nxt <= mx:
            if int(m.group(1)) == nxt and message.author.id not in claimed:
                valid = True

        if valid:
            claimed.append(message.author.id)
            sess["claimed"] = claimed
            sess["next"] = nxt + 1
            if sess["next"] > mx:
                # lista s-a umplut -> OPRIRE AUTOMATĂ (chat normal din nou) + lista finală
                active.pop(str(message.channel.id), None)
                _save_active(message.guild.id, active)
                full = cfg.get("full_message")
                if full:
                    try:
                        await message.channel.send(
                            full, allowed_mentions=discord.AllowedMentions.none())
                    except discord.HTTPException:
                        pass
                await self._send_final_list(message.channel, sess)
            else:
                active[str(message.channel.id)] = sess
                _save_active(message.guild.id, active)
            return  # păstrăm mesajul valid

        # altfel: ștergem (număr greșit / dublură / chat normal)
        if delete_others:
            try:
                await message.delete()
            except (discord.Forbidden, discord.NotFound):
                pass

            # mesaj de ajutor, care se autoșterge după câteva secunde
            if cfg.get("show_help", True):
                if nxt > mx:
                    warn = f"{message.author.mention} lista e completă ({mx}/{mx}) — nu mai sunt locuri. 🙏"
                elif message.author.id in claimed:
                    warn = f"{message.author.mention} ești deja înscris — nu te poți înscrie de două ori. 🙂"
                else:
                    warn = (f"{message.author.mention} ca să te înscrii scrie exact **+{nxt}** "
                            f"(următorul la rând). Altceva se șterge.")
                secs = int(cfg.get("help_seconds", 5) or 5)
                try:
                    tip = await message.channel.send(
                        warn, allowed_mentions=discord.AllowedMentions(users=True))
                    await tip.delete(delay=secs)
                except discord.HTTPException:
                    pass

    async def cog_app_command_error(self, interaction: discord.Interaction, error):
        if isinstance(error, (app_commands.MissingPermissions, app_commands.CheckFailure)):
            msg = "Nu ai acces la comanda asta (doar staff-ul o poate folosi)."
        else:
            msg = f"A apărut o eroare: {error}"
        if interaction.response.is_done():
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(PlusList(bot))
