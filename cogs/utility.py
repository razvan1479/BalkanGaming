"""Comenzi utilitare simple: ping, info server, info user, avatar."""
import time

import discord
from discord import app_commands
from discord.ext import commands


class Utility(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="ping", description="Verifică dacă botul răspunde și latența.")
    async def ping(self, interaction: discord.Interaction):
        start = time.perf_counter()
        await interaction.response.send_message("Pong! 🏓", ephemeral=True)
        elapsed = (time.perf_counter() - start) * 1000
        ws = self.bot.latency * 1000
        await interaction.edit_original_response(
            content=f"Pong! 🏓\nAPI: `{elapsed:.0f}ms` · WebSocket: `{ws:.0f}ms`"
        )

    @app_commands.command(name="serverinfo", description="Afișează informații despre server.")
    async def serverinfo(self, interaction: discord.Interaction):
        g = interaction.guild
        if g is None:
            await interaction.response.send_message("Comanda merge doar pe server.", ephemeral=True)
            return
        embed = discord.Embed(title=g.name, color=discord.Color.blurple())
        if g.icon:
            embed.set_thumbnail(url=g.icon.url)
        embed.add_field(name="Membri", value=str(g.member_count))
        embed.add_field(name="Creat", value=discord.utils.format_dt(g.created_at, "D"))
        embed.add_field(name="Owner", value=str(g.owner))
        embed.add_field(name="Canale", value=str(len(g.channels)))
        embed.add_field(name="Roluri", value=str(len(g.roles)))
        embed.set_footer(text=f"ID: {g.id}")
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="userinfo", description="Afișează informații despre un membru.")
    @app_commands.describe(membru="Membrul despre care vrei info (gol = tu).")
    async def userinfo(self, interaction: discord.Interaction, membru: discord.Member | None = None):
        m = membru or interaction.user
        embed = discord.Embed(title=str(m), color=m.color)
        embed.set_thumbnail(url=m.display_avatar.url)
        embed.add_field(name="ID", value=str(m.id))
        embed.add_field(name="Cont creat", value=discord.utils.format_dt(m.created_at, "D"))
        if isinstance(m, discord.Member) and m.joined_at:
            embed.add_field(name="A intrat pe server", value=discord.utils.format_dt(m.joined_at, "D"))
        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Utility(bot))
