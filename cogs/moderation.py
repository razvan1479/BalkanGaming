"""Comenzi de bază de moderare: kick, ban, clear. Toate cer permisiunile potrivite."""
import discord
from discord import app_commands
from discord.ext import commands


class Moderation(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="kick", description="Dă kick unui membru.")
    @app_commands.describe(membru="Cine primește kick", motiv="Motivul (opțional)")
    @app_commands.checks.has_permissions(kick_members=True)
    async def kick(self, interaction: discord.Interaction, membru: discord.Member, motiv: str | None = None):
        if membru.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            await interaction.response.send_message(
                "Nu poți da kick cuiva cu rol egal sau mai mare decât al tău.", ephemeral=True
            )
            return
        await membru.kick(reason=f"{interaction.user}: {motiv or 'fără motiv'}")
        await interaction.response.send_message(f"👢 {membru} a primit kick. Motiv: {motiv or '—'}")

    @app_commands.command(name="ban", description="Banează un membru.")
    @app_commands.describe(membru="Cine primește ban", motiv="Motivul (opțional)")
    @app_commands.checks.has_permissions(ban_members=True)
    async def ban(self, interaction: discord.Interaction, membru: discord.Member, motiv: str | None = None):
        if membru.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            await interaction.response.send_message(
                "Nu poți bana pe cineva cu rol egal sau mai mare decât al tău.", ephemeral=True
            )
            return
        await membru.ban(reason=f"{interaction.user}: {motiv or 'fără motiv'}")
        await interaction.response.send_message(f"🔨 {membru} a fost banat. Motiv: {motiv or '—'}")

    @app_commands.command(name="clear", description="Șterge un număr de mesaje din canal.")
    @app_commands.describe(numar="Câte mesaje să șterg (1-100)")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def clear(self, interaction: discord.Interaction, numar: app_commands.Range[int, 1, 100]):
        await interaction.response.defer(ephemeral=True)
        deleted = await interaction.channel.purge(limit=numar)
        await interaction.followup.send(f"🧹 Am șters {len(deleted)} mesaje.", ephemeral=True)

    async def cog_app_command_error(self, interaction: discord.Interaction, error):
        # Mesaj prietenos când utilizatorului îi lipsesc permisiunile.
        if isinstance(error, app_commands.MissingPermissions):
            msg = "Nu ai permisiunile necesare pentru această comandă."
        else:
            msg = f"A apărut o eroare: {error}"
        if interaction.response.is_done():
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Moderation(bot))
