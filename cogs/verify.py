"""Verificare prin reacție: postezi regulamentul ca embed, botul pune ✅,
iar cine apasă ✅ primește rolul de acces. Dacă scoate reacția, i se ia rolul.

Mapping-ul (mesaj -> rol) e salvat în DB, deci merge și după restart la bot.
"""
import discord
from discord import app_commands
from discord.ext import commands

import db

CHECK = "✅"


class VerifyModal(discord.ui.Modal, title="Mesaj de verificare / regulament"):
    def __init__(self, cog: "Verify", channel: discord.TextChannel, role: discord.Role):
        super().__init__()
        self.cog = cog
        self.channel = channel
        self.role = role

    titlu = discord.ui.TextInput(
        label="Titlu",
        default="📜 Regulament",
        max_length=256,
    )
    text = discord.ui.TextInput(
        label="Textul regulamentului",
        style=discord.TextStyle.paragraph,
        default="Apasă pe ✅ de mai jos pentru a confirma că ai citit regulamentul "
        "și pentru a primi acces pe server.",
        max_length=4000,
    )

    async def on_submit(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title=str(self.titlu),
            description=str(self.text),
            color=discord.Color.green(),
        )
        msg = await self.channel.send(embed=embed)
        await msg.add_reaction(CHECK)
        await db.add_verify_message(msg.id, interaction.guild_id, self.role.id)
        await interaction.response.send_message(
            f"✅ Mesajul de verificare a fost postat în {self.channel.mention}. "
            f"Cine apasă {CHECK} primește rolul {self.role.mention}.",
            ephemeral=True,
        )


class Verify(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(
        name="setupverify",
        description="Postează un mesaj de regulament cu confirmare prin ✅ care dă un rol.",
    )
    @app_commands.describe(
        canal="Canalul unde postez regulamentul",
        rol="Rolul pe care îl primește cine confirmă",
    )
    @app_commands.checks.has_permissions(manage_roles=True)
    async def setupverify(self, interaction: discord.Interaction, canal: discord.TextChannel, rol: discord.Role):
        # Verific că botul poate da acest rol (rolul botului trebuie să fie DEASUPRA rolului țintă).
        me = interaction.guild.me
        if rol >= me.top_role:
            await interaction.response.send_message(
                f"⚠️ Nu pot da rolul {rol.mention} pentru că e mai sus decât rolul meu. "
                "Mută rolul botului deasupra lui în Server Settings → Roles.",
                ephemeral=True,
            )
            return
        await interaction.response.send_modal(VerifyModal(self, canal, rol))

    # ---------- evenimente de reacție (raw = merg și pe mesaje vechi, după restart) ----------

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent):
        if payload.user_id == self.bot.user.id or payload.guild_id is None:
            return
        if str(payload.emoji) != CHECK:
            return
        role_id = await db.get_verify_role(payload.message_id)
        if role_id is None:
            return
        guild = self.bot.get_guild(payload.guild_id)
        role = guild.get_role(role_id) if guild else None
        member = payload.member or (guild.get_member(payload.user_id) if guild else None)
        if role and member:
            try:
                await member.add_roles(role, reason="Verificare prin reacție")
            except discord.Forbidden:
                pass

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload: discord.RawReactionActionEvent):
        if payload.guild_id is None or str(payload.emoji) != CHECK:
            return
        role_id = await db.get_verify_role(payload.message_id)
        if role_id is None:
            return
        guild = self.bot.get_guild(payload.guild_id)
        role = guild.get_role(role_id) if guild else None
        member = guild.get_member(payload.user_id) if guild else None
        if role and member:
            try:
                await member.remove_roles(role, reason="A retras verificarea")
            except discord.Forbidden:
                pass

    async def cog_app_command_error(self, interaction: discord.Interaction, error):
        if isinstance(error, app_commands.MissingPermissions):
            msg = "Ai nevoie de permisiunea **Manage Roles** pentru asta."
        else:
            msg = f"A apărut o eroare: {error}"
        if interaction.response.is_done():
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Verify(bot))
