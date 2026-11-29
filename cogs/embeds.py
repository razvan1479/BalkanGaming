"""
cogs/embeds.py — EMBED BUILDER (portat din Sir Penguin, adaptat fără dashboard).

La Sir Penguin embed-urile se creau în dashboard. Aici le creezi cu /embed create
(un formular în Discord). Restul (send/preview/list/delete) e identic.

Date salvate (cheia "embeds" în storage):
{
  "regulament": {
    "title": "📜 Regulament General",
    "description": "**1. Dispozitii Generale**\n• Regula 1 ...",
    "color": "#1abc9c",
    "image": "https://...png|gif",
    "thumbnail": "https://...",
    "footer": "Prin participare confirmi ca accepti regulamentul."
  }
}

Comenzi (admin):
  /embed create <nume> [thumbnail]  - formular pentru a crea/suprascrie un embed
  /embed send <nume> [canal]        - posteaza embed-ul pe server
  /embed preview <nume>             - il vezi doar tu
  /embed list                       - lista embed-urilor salvate
  /embed delete <nume>              - sterge un embed
"""
import re

import discord
from discord import app_commands
from discord.ext import commands

from utils import storage
from utils.perms import bot_access


def _linkify_channels(text: str, guild) -> str:
    """Transforma #nume-canal in <#ID> ca Discord sa-l faca link clicabil."""
    if not text or guild is None:
        return text or ""

    def repl(m):
        raw = m.group(1)
        name = raw.lower().replace(" ", "-")
        ch = discord.utils.get(guild.channels, name=name) \
            or discord.utils.get(guild.channels, name=raw)
        return f"<#{ch.id}>" if ch else m.group(0)

    return re.sub(r"(?<!<)#([A-Za-z0-9_\- ]{1,90}?)(?=\s|$|[.,;:!?)\]])", repl, text)


def _color_from_hex(value: str) -> discord.Color:
    try:
        return discord.Color(int(str(value).lstrip("#"), 16))
    except (ValueError, TypeError):
        return discord.Color.blurple()


def build_embed(data: dict, guild=None) -> discord.Embed:
    """Construieste un discord.Embed dintr-un dict salvat."""
    desc = _linkify_channels(data.get("description") or "", guild) or None
    embed = discord.Embed(
        title=(data.get("title") or None),
        description=desc,
        color=_color_from_hex(data.get("color", "#5865f2")),
    )
    if data.get("thumbnail"):
        embed.set_thumbnail(url=data["thumbnail"])
    if data.get("image"):
        embed.set_image(url=data["image"])
    if data.get("footer"):
        embed.set_footer(text=data["footer"])
    if data.get("author"):
        embed.set_author(name=data["author"])
    for f in data.get("fields", []):
        embed.add_field(
            name=_linkify_channels(f.get("name", "​"), guild) or "​",
            value=_linkify_channels(f.get("value", "​"), guild) or "​",
            inline=bool(f.get("inline", False)))
    return embed


def _verify_view(data: dict):
    """Dacă embed-ul are activat butonul de verificare, întoarce un View cu un
    buton care dă rolul ales. Rolul e codat în custom_id ca să meargă și după
    restart (fără reînregistrare). Întoarce None dacă nu e activat."""
    if not data.get("verify_enabled") or not data.get("verify_role_id"):
        return None
    rid = str(data["verify_role_id"])
    label = (data.get("verify_label") or "✅ Am citit regulamentul")[:80]
    view = discord.ui.View(timeout=None)
    view.add_item(discord.ui.Button(
        label=label, style=discord.ButtonStyle.success, custom_id=f"ev:{rid}"))
    return view


class EmbedCreateModal(discord.ui.Modal, title="Creează / editează un embed"):
    def __init__(self, guild_id: int, nume: str, thumbnail: str | None, existing: dict | None):
        super().__init__()
        self.guild_id = guild_id
        self.nume = nume
        self.thumbnail = thumbnail
        ex = existing or {}
        self.titlu.default = ex.get("title", "")
        self.descriere.default = ex.get("description", "")
        self.culoare.default = ex.get("color", "")
        self.image.default = ex.get("image", "")
        self.footer.default = ex.get("footer", "")

    titlu = discord.ui.TextInput(label="Titlu", required=False, max_length=256)
    descriere = discord.ui.TextInput(
        label="Text", style=discord.TextStyle.paragraph, max_length=4000,
        placeholder="Poți folosi linii noi, **bold**, *italic*, și #nume-canal (devine link).")
    culoare = discord.ui.TextInput(label="Culoare hex (opțional)", required=False,
                                   placeholder="ex: 1abc9c sau #ED4245", max_length=7)
    image = discord.ui.TextInput(label="Link imagine mare jos (opțional)", required=False, max_length=500)
    footer = discord.ui.TextInput(label="Footer (opțional)", required=False, max_length=2048)

    async def on_submit(self, interaction: discord.Interaction):
        embeds = storage.get(self.guild_id, "embeds", {})
        embeds[self.nume] = {
            "title": str(self.titlu),
            "description": str(self.descriere),
            "color": str(self.culoare) or "#5865f2",
            "image": str(self.image),
            "thumbnail": self.thumbnail or (embeds.get(self.nume, {}).get("thumbnail", "")),
            "footer": str(self.footer),
        }
        storage.set(self.guild_id, "embeds", embeds)
        await interaction.response.send_message(
            f"✅ Embed `{self.nume}` salvat. Postează-l cu `/embed send {self.nume}` "
            f"sau vezi-l cu `/embed preview {self.nume}`.", ephemeral=True)


class Embeds(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    group = app_commands.Group(name="embed", description="Creează și postează embed-uri custom")

    @group.command(name="create", description="Creează (sau editează) un embed salvat")
    @app_commands.describe(nume="Numele embed-ului (ex: regulament)",
                           thumbnail="Link imagine mică dreapta-sus (opțional)")
    @bot_access()
    async def create(self, interaction: discord.Interaction, nume: str, thumbnail: str = None):
        embeds = storage.get(interaction.guild_id, "embeds", {})
        await interaction.response.send_modal(
            EmbedCreateModal(interaction.guild_id, nume, thumbnail, embeds.get(nume)))

    @group.command(name="send", description="Posteaza un embed salvat pe server")
    @app_commands.describe(nume="Numele embed-ului", canal="Unde sa-l postez")
    @bot_access()
    async def send(self, interaction: discord.Interaction, nume: str,
                   canal: discord.TextChannel = None):
        embeds = storage.get(interaction.guild_id, "embeds", {})
        data = embeds.get(nume)
        if not data:
            return await interaction.response.send_message(
                f"Nu exista un embed numit `{nume}`. Vezi `/embed list`.", ephemeral=True)
        target = canal or interaction.channel
        try:
            await target.send(embed=build_embed(data, interaction.guild),
                              view=_verify_view(data))
        except discord.HTTPException as e:
            return await interaction.response.send_message(
                f"Nu am putut posta embed-ul: `{e}` (verifica linkurile imaginilor).", ephemeral=True)
        extra = ""
        if data.get("verify_enabled") and data.get("verify_role_id"):
            extra = f" Butonul dă rolul <@&{data['verify_role_id']}>."
        await interaction.response.send_message(
            f"✅ Embed `{nume}` postat in {target.mention}.{extra}", ephemeral=True)

    @group.command(name="preview", description="Vezi un embed fara sa-l postezi")
    @bot_access()
    async def preview(self, interaction: discord.Interaction, nume: str):
        embeds = storage.get(interaction.guild_id, "embeds", {})
        data = embeds.get(nume)
        if not data:
            return await interaction.response.send_message(
                f"Nu exista un embed numit `{nume}`.", ephemeral=True)
        await interaction.response.send_message(embed=build_embed(data, interaction.guild), ephemeral=True)

    @group.command(name="list", description="Lista embed-urilor salvate")
    async def list_embeds(self, interaction: discord.Interaction):
        embeds = storage.get(interaction.guild_id, "embeds", {})
        if not embeds:
            return await interaction.response.send_message(
                "Niciun embed salvat. Creeaza unul cu `/embed create`.", ephemeral=True)
        names = "\n".join(f"• `{n}`" for n in embeds)
        await interaction.response.send_message(f"**Embed-uri salvate:**\n{names}", ephemeral=True)

    @group.command(name="delete", description="Sterge un embed salvat")
    @bot_access()
    async def delete(self, interaction: discord.Interaction, nume: str):
        embeds = storage.get(interaction.guild_id, "embeds", {})
        if nume not in embeds:
            return await interaction.response.send_message(f"Nu exista `{nume}`.", ephemeral=True)
        embeds.pop(nume)
        storage.set(interaction.guild_id, "embeds", embeds)
        await interaction.response.send_message(f"🗑️ Embed `{nume}` sters.", ephemeral=True)

    @group.command(name="verify", description="Pune pe un embed un buton care dă un rol (acces)")
    @app_commands.describe(nume="Embed-ul salvat", rol="Rolul primit la apăsare",
                           text_buton="Textul de pe buton (opțional)")
    @bot_access()
    async def verify(self, interaction: discord.Interaction, nume: str,
                     rol: discord.Role, text_buton: str = None):
        embeds = storage.get(interaction.guild_id, "embeds", {})
        if nume not in embeds:
            return await interaction.response.send_message(
                f"Nu există embed-ul `{nume}`. Vezi `/embed list`.", ephemeral=True)
        if rol >= interaction.guild.me.top_role:
            return await interaction.response.send_message(
                f"⚠️ Rolul {rol.mention} e mai sus decât rolul botului — nu îl pot da. "
                "Mută rolul botului deasupra lui în Server Settings → Roles.", ephemeral=True)
        embeds[nume]["verify_enabled"] = True
        embeds[nume]["verify_role_id"] = str(rol.id)
        if text_buton:
            embeds[nume]["verify_label"] = text_buton
        storage.set(interaction.guild_id, "embeds", embeds)
        await interaction.response.send_message(
            f"✅ Embed-ul `{nume}` va avea un buton care dă {rol.mention}. "
            f"Postează-l (din nou) cu `/embed send {nume}`.", ephemeral=True)

    @group.command(name="noverify", description="Scoate butonul de verificare de pe un embed")
    @app_commands.describe(nume="Embed-ul salvat")
    @bot_access()
    async def noverify(self, interaction: discord.Interaction, nume: str):
        embeds = storage.get(interaction.guild_id, "embeds", {})
        if nume not in embeds:
            return await interaction.response.send_message(f"Nu există `{nume}`.", ephemeral=True)
        embeds[nume]["verify_enabled"] = False
        storage.set(interaction.guild_id, "embeds", embeds)
        await interaction.response.send_message(
            f"Butonul de verificare a fost scos de pe `{nume}`.", ephemeral=True)

    # -------- apăsarea butonului de verificare -> dă rolul (merge și după restart) --------
    @commands.Cog.listener()
    async def on_interaction(self, interaction: discord.Interaction):
        if interaction.type != discord.InteractionType.component:
            return
        cid = (interaction.data or {}).get("custom_id", "")
        if not cid.startswith("ev:"):
            return
        rid = cid.split(":", 1)[1]
        guild = interaction.guild
        role = guild.get_role(int(rid)) if (guild and rid.isdigit()) else None
        if role is None:
            return await interaction.response.send_message(
                "Rolul de acces nu mai există — anunță un administrator.", ephemeral=True)
        member = interaction.user
        if role in getattr(member, "roles", []):
            return await interaction.response.send_message(
                f"Ai deja {role.mention} — ai acces. ✅", ephemeral=True)
        try:
            await member.add_roles(role, reason="Verificare prin buton (embed)")
            await interaction.response.send_message(
                f"✅ Gata! Ai primit {role.mention} și acces la canale.", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message(
                "Nu pot da rolul — rolul botului trebuie să fie deasupra lui în ierarhie. "
                "Anunță un administrator.", ephemeral=True)

    @send.autocomplete("nume")
    @preview.autocomplete("nume")
    @delete.autocomplete("nume")
    @create.autocomplete("nume")
    @verify.autocomplete("nume")
    @noverify.autocomplete("nume")
    async def _embed_names(self, interaction: discord.Interaction, current: str):
        embeds = storage.get(interaction.guild_id, "embeds", {})
        return [app_commands.Choice(name=n, value=n)
                for n in embeds if current.lower() in n.lower()][:25]


async def setup(bot: commands.Bot):
    await bot.add_cog(Embeds(bot))
