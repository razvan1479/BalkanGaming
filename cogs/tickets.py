"""
cogs/tickets.py — sistem de TICKETE (portat din Sir Penguin, adaptat fără dashboard).

Motorul e identic cu cel din Sir Penguin: panou cu butoane, canal privat per ticket,
Claim, Închide / Închide cu motiv, transcript (embed de log), /add și /remove.
Butoanele merg și după restart (custom_id cu prefix "tkt:", fără reînregistrare).

Diferența față de Sir Penguin: acolo panoul și tipurile se configurau în dashboard.
Aici le configurezi cu comenzi (un singur panou "main"):
  /ticket_log <canal>           - canalul unde se salvează logurile de închidere
  /ticket_panel_set             - formular pentru titlu/descriere/culoare/imagini panou
  /ticket_addtype ...           - adaugă un tip de ticket (buton)
  /ticket_types                 - listează tipurile
  /ticket_removetype <tip>      - șterge un tip
  /ticket_panel                 - postează panoul cu butoane în canalul curent
  /add, /remove                 - gestionezi accesul în ticketul curent

Date (cheia "tickets"):
{
  "panels": [ {id, title, description, color, image, thumbnail} ],
  "log_channel_id": "...",
  "counters": { "<type_id>": 0 },
  "types": [ {id,label,emoji,button_color,support_roles[],category_id,panel_id,
              open_message,ping_support,one_per_user,
              btn_close,btn_close_reason,btn_claim} ],
  "open": { "<channel_id>": {type_id, owner_id, number, claimed_by} }
}
"""
import time
import secrets

import discord
from discord import app_commands
from discord.ext import commands, tasks

from utils import storage
from utils.perms import has_bot_access

_COLORS = {"blurple": discord.ButtonStyle.primary, "green": discord.ButtonStyle.success,
           "red": discord.ButtonStyle.danger, "grey": discord.ButtonStyle.secondary,
           "gray": discord.ButtonStyle.secondary}


def _color_from_hex(value: str) -> discord.Color:
    try:
        return discord.Color(int(str(value).lstrip("#"), 16))
    except (ValueError, TypeError):
        return discord.Color.blurple()


def _data(gid):
    return storage.get(gid, "tickets", {}) or {}


def _save(gid, data):
    storage.set(gid, "tickets", data)


def _ensure_panels(data):
    if "panels" in data and isinstance(data["panels"], list):
        first = data["panels"][0]["id"] if data["panels"] else "main"
        for t in data.get("types", []):
            if not t.get("panel_id"):
                t["panel_id"] = first
        return data
    old = data.get("panel", {}) or {}
    data["panels"] = [{
        "id": "main",
        "title": old.get("title", ""),
        "description": old.get("description", ""),
        "color": old.get("color", "#5865f2"),
        "image": old.get("image", ""),
        "thumbnail": old.get("thumbnail", ""),
    }]
    for t in data.get("types", []):
        t.setdefault("panel_id", "main")
    return data


def _panel(data, panel_id):
    for p in data.get("panels", []):
        if p.get("id") == panel_id:
            return p
    return None


def _types_for_panel(data, panel_id):
    return [t for t in data.get("types", []) if t.get("panel_id") == panel_id]


def _type(data, type_id):
    for t in data.get("types", []):
        if t.get("id") == type_id:
            return t
    return None


def _sanitize(name: str) -> str:
    keep = "".join(c if (c.isalnum() or c in "-_") else "-" for c in name.lower())
    return keep.strip("-")[:90] or "ticket"


# ============================================================ VIEWS
def build_panel_view(types) -> discord.ui.View:
    v = discord.ui.View(timeout=None)
    for t in types:
        style = _COLORS.get(t.get("button_color", "blurple"), discord.ButtonStyle.primary)
        v.add_item(discord.ui.Button(
            label=t.get("label", "Ticket"), emoji=(t.get("emoji") or None),
            style=style, custom_id=f"tkt:open:{t.get('id')}"))
    return v


def build_ticket_controls(t) -> discord.ui.View:
    v = discord.ui.View(timeout=None)
    if t.get("btn_claim"):
        v.add_item(discord.ui.Button(label="Claim", emoji="🙋", style=discord.ButtonStyle.success, custom_id="tkt:claim"))
    if t.get("btn_close", True):
        v.add_item(discord.ui.Button(label="Inchide", emoji="🔒", style=discord.ButtonStyle.danger, custom_id="tkt:close"))
    if t.get("btn_close_reason"):
        v.add_item(discord.ui.Button(label="Inchide cu motiv", emoji="📝", style=discord.ButtonStyle.secondary, custom_id="tkt:closereason"))
    return v


class ReasonModal(discord.ui.Modal, title="Inchide ticketul"):
    reason = discord.ui.TextInput(label="Motivul inchiderii", style=discord.TextStyle.paragraph,
                                  required=False, max_length=500)

    def __init__(self, cog):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.do_close(interaction, reason=str(self.reason) or "fara motiv")


class PanelModal(discord.ui.Modal, title="Panou de tickete"):
    def __init__(self, guild_id: int, existing: dict):
        super().__init__()
        self.guild_id = guild_id
        self.titlu.default = existing.get("title", "")
        self.descriere.default = existing.get("description", "")
        self.culoare.default = existing.get("color", "")
        self.image.default = existing.get("image", "")
        self.thumbnail.default = existing.get("thumbnail", "")

    titlu = discord.ui.TextInput(label="Titlu panou", required=False, max_length=256,
                                 placeholder="ex: 🎫 Suport")
    descriere = discord.ui.TextInput(label="Descriere", style=discord.TextStyle.paragraph,
                                     required=False, max_length=4000,
                                     placeholder="Apasă un buton mai jos ca să deschizi un ticket.")
    culoare = discord.ui.TextInput(label="Culoare hex (opțional)", required=False, max_length=7)
    image = discord.ui.TextInput(label="Link imagine mare (opțional)", required=False, max_length=500)
    thumbnail = discord.ui.TextInput(label="Link thumbnail (opțional)", required=False, max_length=500)

    async def on_submit(self, interaction: discord.Interaction):
        data = _ensure_panels(_data(self.guild_id))
        # editeaza primul panou existent (ex. cel creat in dashboard); daca nu e niciunul, creeaza "main"
        panels = data.setdefault("panels", [])
        if panels:
            p = panels[0]
        else:
            p = {"id": "main"}
            panels.append(p)
        p["title"] = str(self.titlu)
        p["description"] = str(self.descriere)
        p["color"] = str(self.culoare) or "#5865f2"
        p["image"] = str(self.image)
        p["thumbnail"] = str(self.thumbnail)
        _save(self.guild_id, data)
        await interaction.response.send_message(
            "✅ Panoul a fost salvat. Adaugă tipuri cu `/ticket_addtype`, apoi "
            "postează-l cu `/ticket_panel`.", ephemeral=True)


# ============================================================ COG
class Tickets(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.perm_sync_loop.start()

    def cog_unload(self):
        self.perm_sync_loop.cancel()

    # -------- reaplica permisiunile pe ticketele DESCHISE cand editezi un tip din dashboard --------
    @tasks.loop(seconds=10)
    async def perm_sync_loop(self):
        for guild in list(self.bot.guilds):
            data = storage.get(guild.id, "tickets", {}) or {}
            job = data.get("perm_sync")
            if not job or job.get("status") != "pending":
                continue
            data["perm_sync"] = {"status": "running"}
            storage.set(guild.id, "tickets", data)
            updated = 0
            for cid, info in list(data.get("open", {}).items()):
                channel = guild.get_channel(int(cid))
                if channel is None:
                    continue
                t = _type(data, info.get("type_id"))
                if not t:
                    continue
                for rid in t.get("support_roles", []):
                    role = guild.get_role(int(rid))
                    if role is None:
                        continue
                    try:
                        await channel.set_permissions(
                            role, view_channel=True, send_messages=True,
                            read_message_history=True,
                            reason="Rol de suport adaugat (sincronizare tickete)")
                        updated += 1
                    except discord.HTTPException:
                        pass
            data = storage.get(guild.id, "tickets", {}) or {}
            data["perm_sync"] = {"status": "done", "updated": updated}
            storage.set(guild.id, "tickets", data)

    @perm_sync_loop.before_loop
    async def _before_perm_sync(self):
        await self.bot.wait_until_ready()

    # -------- canal de ticket sters manual -> il scoatem din evidenta --------
    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel):
        try:
            data = _data(channel.guild.id)
            if str(channel.id) in data.get("open", {}):
                data["open"].pop(str(channel.id), None)
                _save(channel.guild.id, data)
        except Exception:
            pass

    # -------- dispatch butoane (merge si dupa restart) --------
    @commands.Cog.listener()
    async def on_interaction(self, interaction: discord.Interaction):
        if interaction.type != discord.InteractionType.component:
            return
        cid = (interaction.data or {}).get("custom_id", "")
        if not cid.startswith("tkt:"):
            return
        try:
            if cid.startswith("tkt:open:"):
                await self.open_ticket(interaction, cid.split(":", 2)[2])
            elif cid == "tkt:close":
                await self.ask_close(interaction)
            elif cid == "tkt:closereason":
                await interaction.response.send_modal(ReasonModal(self))
            elif cid == "tkt:claim":
                await self.claim(interaction)
            elif cid == "tkt:confirmclose":
                await self.do_close(interaction, reason=None)
            elif cid == "tkt:cancelclose":
                await interaction.response.edit_message(content="Anulat.", view=None)
        except discord.HTTPException:
            pass

    # -------- deschidere ticket --------
    async def open_ticket(self, interaction, type_id):
        guild = interaction.guild
        data = _data(guild.id)
        t = _type(data, type_id)
        if not t:
            return await interaction.response.send_message("Acest tip de ticket nu mai exista.", ephemeral=True)

        if t.get("one_per_user"):
            for cid, info in data.get("open", {}).items():
                if info.get("owner_id") == interaction.user.id and info.get("type_id") == type_id:
                    return await interaction.response.send_message(
                        f"Ai deja un ticket deschis: <#{cid}>", ephemeral=True)

        await interaction.response.defer(ephemeral=True, thinking=True)

        support_roles = []
        for rid in t.get("support_roles", []):
            role = guild.get_role(int(rid))
            if role:
                support_roles.append(role)
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True, read_message_history=True),
        }
        for role in support_roles:
            overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        category = guild.get_channel(int(t["category_id"])) if t.get("category_id") else None
        counters = data.setdefault("counters", {})
        number = counters.get(type_id, 0) + 1
        counters[type_id] = number
        name = f"{_sanitize(t.get('label','ticket'))}-{number:04d}"

        try:
            channel = await guild.create_text_channel(
                name=name, overwrites=overwrites,
                category=category if isinstance(category, discord.CategoryChannel) else None,
                topic=f"Ticket #{number} · {t.get('label')} · deschis de {interaction.user}")
        except discord.Forbidden:
            return await interaction.followup.send(
                "Nu am permisiuni sa creez canalul (am nevoie de Manage Channels).", ephemeral=True)
        except discord.HTTPException as e:
            return await interaction.followup.send(
                f"Nu am putut crea ticketul acum (`{e}`). Mai încearcă.", ephemeral=True)

        data.setdefault("open", {})[str(channel.id)] = {
            "type_id": type_id, "owner_id": interaction.user.id,
            "number": number, "claimed_by": None, "opened_ts": time.time()}
        _save(guild.id, data)

        msg = (t.get("open_message") or "Salut {user}! Echipa de suport îți va răspunde în curând.")
        msg = msg.replace("{user}", interaction.user.mention).replace("{server}", guild.name)
        p = _panel(data, t.get("panel_id")) or {}
        embed = discord.Embed(title=f"🎫 {t.get('label','Ticket')} · #{number}",
                              description=msg, color=_color_from_hex(p.get("color", "#5865f2")))
        ping = ""
        if t.get("ping_support") and support_roles:
            ping = " ".join(r.mention for r in support_roles)
        await channel.send(
            content=(f"{interaction.user.mention} {ping}").strip(),
            embed=embed, view=build_ticket_controls(t),
            allowed_mentions=discord.AllowedMentions(users=True, roles=True))

        await interaction.followup.send(f"✅ Ticket creat: {channel.mention}", ephemeral=True)

    # -------- claim --------
    async def claim(self, interaction):
        data = _data(interaction.guild_id)
        info = data.get("open", {}).get(str(interaction.channel_id))
        if not info:
            return await interaction.response.send_message("Nu pare un ticket activ.", ephemeral=True)
        if not self._is_staff(interaction, data, info):
            return await interaction.response.send_message("Doar echipa de suport poate revendica.", ephemeral=True)
        if info.get("claimed_by"):
            return await interaction.response.send_message(f"Deja revendicat de <@{info['claimed_by']}>.", ephemeral=True)
        info["claimed_by"] = interaction.user.id
        data["open"][str(interaction.channel_id)] = info
        _save(interaction.guild_id, data)
        await interaction.response.send_message(f"🙋 {interaction.user.mention} a revendicat acest ticket.")

    # -------- inchidere (confirmare) --------
    async def ask_close(self, interaction):
        data = _data(interaction.guild_id)
        if str(interaction.channel_id) not in data.get("open", {}):
            return await interaction.response.send_message("Nu pare un ticket activ.", ephemeral=True)
        v = discord.ui.View(timeout=60)
        v.add_item(discord.ui.Button(label="Da, inchide", style=discord.ButtonStyle.danger, custom_id="tkt:confirmclose"))
        v.add_item(discord.ui.Button(label="Anuleaza", style=discord.ButtonStyle.secondary, custom_id="tkt:cancelclose"))
        await interaction.response.send_message("Sigur vrei sa inchizi ticketul?", view=v, ephemeral=True)

    async def do_close(self, interaction, reason=None):
        guild = interaction.guild
        data = _data(guild.id)
        info = data.get("open", {}).get(str(interaction.channel_id))
        if not info:
            return await interaction.response.send_message("Nu pare un ticket activ.", ephemeral=True)

        if not interaction.response.is_done():
            await interaction.response.defer(ephemeral=True)

        channel = interaction.channel
        await self._save_transcript(guild, channel, data, info, reason, interaction.user)

        data.get("open", {}).pop(str(channel.id), None)
        _save(guild.id, data)
        try:
            await channel.delete(reason=f"Ticket inchis de {interaction.user}")
        except discord.HTTPException:
            pass

    async def _save_transcript(self, guild, channel, data, info, reason, closer):
        # 1) colecteaza tot istoricul mesajelor (inainte sa stergem canalul)
        messages = []
        try:
            async for msg in channel.history(limit=1000, oldest_first=True):
                messages.append({
                    "author": msg.author.display_name,
                    "author_id": str(msg.author.id),
                    "bot": bool(msg.author.bot),
                    "ts": msg.created_at.isoformat(),
                    "content": msg.content or "",
                    "attachments": [a.url for a in msg.attachments],
                    "embeds": len(msg.embeds),
                })
        except discord.HTTPException:
            pass

        t = _type(data, info.get("type_id"))
        owner = guild.get_member(int(info["owner_id"])) if info.get("owner_id") else None
        record = {
            "id": str(channel.id),
            "number": info.get("number"),
            "channel_name": channel.name,
            "type_label": (t.get("label") if t else "Ticket"),
            "owner_id": str(info.get("owner_id")),
            "owner_name": (owner.display_name if owner else str(info.get("owner_id"))),
            "claimed_by": (str(info.get("claimed_by")) if info.get("claimed_by") else None),
            "closed_by_id": str(closer.id),
            "closed_by_name": closer.display_name,
            "reason": reason or "",
            "opened_ts": info.get("opened_ts"),
            "closed_ts": time.time(),
            "messages": messages,
        }
        archive = data.get("archive", [])
        archive.insert(0, record)
        data["archive"] = archive[:100]  # pastram ultimele 100 de tickete inchise
        _save(guild.id, data)

        # 2) sumar in canalul de log (ca inainte)
        log_id = data.get("log_channel_id")
        if not log_id:
            return
        log_channel = guild.get_channel(int(log_id))
        if not log_channel:
            return
        embed = discord.Embed(title="📋 Ticket inchis", color=discord.Color.orange())
        embed.add_field(name="Ticket", value=f"#{info.get('number')} ({channel.name})", inline=True)
        embed.add_field(name="Deschis de", value=f"<@{info.get('owner_id')}>", inline=True)
        embed.add_field(name="Inchis de", value=closer.mention, inline=True)
        if info.get("claimed_by"):
            embed.add_field(name="Revendicat de", value=f"<@{info['claimed_by']}>", inline=True)
        embed.add_field(name="Mesaje salvate", value=str(len(messages)), inline=True)
        embed.add_field(name="📝 Motiv", value=reason if reason else "*(închis fără motiv)*", inline=False)
        try:
            await log_channel.send(embed=embed)
        except discord.HTTPException:
            pass

    def _is_staff(self, interaction, data, info):
        if has_bot_access(interaction):
            return True
        t = _type(data, info.get("type_id"))
        if not t:
            return False
        support = {str(r) for r in t.get("support_roles", [])}
        return bool(support & {str(r.id) for r in getattr(interaction.user, "roles", [])})

    # -------- comenzi in ticket --------
    @app_commands.command(name="add", description="Adauga un membru sau rol in ticketul curent")
    @app_commands.describe(tinta="Mention sau ID de membru/rol")
    async def add(self, interaction: discord.Interaction, tinta: str):
        await self._access(interaction, tinta, add=True)

    @app_commands.command(name="remove", description="Scoate un membru sau rol din ticketul curent")
    @app_commands.describe(tinta="Mention sau ID de membru/rol")
    async def remove(self, interaction: discord.Interaction, tinta: str):
        await self._access(interaction, tinta, add=False)

    async def _access(self, interaction, tinta, add):
        data = _data(interaction.guild_id)
        info = data.get("open", {}).get(str(interaction.channel_id))
        if not info:
            return await interaction.response.send_message("Comanda merge doar intr-un ticket.", ephemeral=True)
        if not self._is_staff(interaction, data, info):
            return await interaction.response.send_message("Doar echipa de suport poate face asta.", ephemeral=True)

        target = None
        raw = tinta.strip("<@&!#> ")
        if raw.isdigit():
            target = interaction.guild.get_member(int(raw)) or interaction.guild.get_role(int(raw))
        if target is None:
            return await interaction.response.send_message("Nu am gasit membrul/rolul. Da mention sau ID.", ephemeral=True)

        ow = discord.PermissionOverwrite(view_channel=add, send_messages=add, read_message_history=add) if add else None
        try:
            await interaction.channel.set_permissions(target, overwrite=ow)
        except discord.Forbidden:
            return await interaction.response.send_message("Nu am permisiuni sa modific canalul.", ephemeral=True)
        verb = "adaugat in" if add else "scos din"
        await interaction.response.send_message(f"✅ {target.mention} a fost {verb} ticket.")

    # ================================================= CONFIGURARE (în loc de dashboard)

    def _guard(self, interaction) -> bool:
        return has_bot_access(interaction)

    @app_commands.command(name="ticket_log", description="Setează canalul unde se salvează logurile de închidere")
    @app_commands.describe(canal="Canalul de loguri")
    async def ticket_log(self, interaction: discord.Interaction, canal: discord.TextChannel):
        if not self._guard(interaction):
            return await interaction.response.send_message("Nu ai acces.", ephemeral=True)
        data = _ensure_panels(_data(interaction.guild_id))
        data["log_channel_id"] = str(canal.id)
        _save(interaction.guild_id, data)
        await interaction.response.send_message(f"✅ Logurile de tickete vor apărea în {canal.mention}.", ephemeral=True)

    @app_commands.command(name="ticket_panel_set", description="Setează textul și aspectul panoului de tickete")
    async def ticket_panel_set(self, interaction: discord.Interaction):
        if not self._guard(interaction):
            return await interaction.response.send_message("Nu ai acces.", ephemeral=True)
        data = _ensure_panels(_data(interaction.guild_id))
        panels = data.get("panels", [])
        await interaction.response.send_modal(PanelModal(interaction.guild_id, panels[0] if panels else {}))

    @app_commands.command(name="ticket_addtype", description="Adaugă un tip de ticket (un buton pe panou)")
    @app_commands.describe(
        label="Textul butonului (ex: Reclamație, Parteneriat)",
        rol_suport="Rolul care vede și răspunde la acest tip de ticket",
        categorie="Categoria unde se creează canalele (opțional)",
        emoji="Emoji pe buton (opțional)",
        culoare_buton="Culoarea butonului",
        mesaj_deschidere="Mesajul din ticket la deschidere ({user}, {server})",
        un_ticket_per_persoana="Blochează mai multe tickete deschise simultan de aceeași persoană",
        ping_suport="Menționează rolul de suport la deschidere",
        buton_claim="Adaugă butonul Claim în ticket",
        buton_inchide_cu_motiv="Adaugă butonul Închide cu motiv",
    )
    @app_commands.choices(culoare_buton=[
        app_commands.Choice(name="Albastru", value="blurple"),
        app_commands.Choice(name="Verde", value="green"),
        app_commands.Choice(name="Roșu", value="red"),
        app_commands.Choice(name="Gri", value="grey"),
    ])
    async def ticket_addtype(
        self, interaction: discord.Interaction,
        label: str,
        rol_suport: discord.Role,
        categorie: discord.CategoryChannel = None,
        emoji: str = None,
        culoare_buton: app_commands.Choice[str] = None,
        mesaj_deschidere: str = None,
        un_ticket_per_persoana: bool = True,
        ping_suport: bool = True,
        buton_claim: bool = False,
        buton_inchide_cu_motiv: bool = False,
    ):
        if not self._guard(interaction):
            return await interaction.response.send_message("Nu ai acces.", ephemeral=True)
        data = _ensure_panels(_data(interaction.guild_id))
        type_id = secrets.token_hex(4)
        data.setdefault("types", []).append({
            "id": type_id,
            "panel_id": "main",
            "label": label,
            "emoji": emoji or "",
            "button_color": culoare_buton.value if culoare_buton else "blurple",
            "support_roles": [str(rol_suport.id)],
            "category_id": str(categorie.id) if categorie else "",
            "open_message": mesaj_deschidere or "",
            "ping_support": ping_suport,
            "one_per_user": un_ticket_per_persoana,
            "btn_close": True,
            "btn_close_reason": buton_inchide_cu_motiv,
            "btn_claim": buton_claim,
        })
        _save(interaction.guild_id, data)
        await interaction.response.send_message(
            f"✅ Tip de ticket adăugat: **{label}** (suport: {rol_suport.mention}). "
            f"Postează/actualizează panoul cu `/ticket_panel`.", ephemeral=True)

    @app_commands.command(name="ticket_types", description="Listează tipurile de tickete configurate")
    async def ticket_types(self, interaction: discord.Interaction):
        if not self._guard(interaction):
            return await interaction.response.send_message("Nu ai acces.", ephemeral=True)
        data = _ensure_panels(_data(interaction.guild_id))
        types = data.get("types", [])
        if not types:
            return await interaction.response.send_message(
                "Niciun tip configurat. Adaugă cu `/ticket_addtype`.", ephemeral=True)
        lines = []
        for t in types:
            roles = " ".join(f"<@&{r}>" for r in t.get("support_roles", []))
            lines.append(f"• **{t.get('label')}** — suport: {roles or '—'} · `id: {t.get('id')}`")
        await interaction.response.send_message("**Tipuri de tickete:**\n" + "\n".join(lines), ephemeral=True)

    @app_commands.command(name="ticket_removetype", description="Șterge un tip de ticket")
    @app_commands.describe(tip="Tipul de șters")
    async def ticket_removetype(self, interaction: discord.Interaction, tip: str):
        if not self._guard(interaction):
            return await interaction.response.send_message("Nu ai acces.", ephemeral=True)
        data = _ensure_panels(_data(interaction.guild_id))
        before = len(data.get("types", []))
        data["types"] = [t for t in data.get("types", []) if t.get("id") != tip]
        if len(data["types"]) == before:
            return await interaction.response.send_message("Nu am găsit tipul respectiv.", ephemeral=True)
        _save(interaction.guild_id, data)
        await interaction.response.send_message(
            "🗑️ Tip șters. Actualizează panoul cu `/ticket_panel`.", ephemeral=True)

    @ticket_removetype.autocomplete("tip")
    async def _type_ac(self, interaction: discord.Interaction, current: str):
        data = _ensure_panels(_data(interaction.guild_id))
        return [app_commands.Choice(name=t.get("label", t["id"])[:100], value=t["id"])
                for t in data.get("types", [])
                if current.lower() in t.get("label", "").lower()][:25]

    # -------- postare panou --------
    def _post_one_panel(self, interaction, data, p):
        types = _types_for_panel(data, p.get("id"))
        if not types:
            return None
        embed = discord.Embed(
            title=p.get("title") or "🎫 Suport",
            description=p.get("description") or "Apasa un buton mai jos ca sa deschizi un ticket.",
            color=_color_from_hex(p.get("color", "#5865f2")))
        if p.get("image"):
            embed.set_image(url=p["image"])
        if p.get("thumbnail"):
            embed.set_thumbnail(url=p["thumbnail"])
        return embed, build_panel_view(types)

    @app_commands.command(name="ticket_panel", description="Posteaza panoul de tickete in acest canal")
    @app_commands.describe(panou="Care panou (daca ai mai multe configurate)")
    async def ticket_panel(self, interaction: discord.Interaction, panou: str = None):
        if not self._guard(interaction):
            return await interaction.response.send_message("Nu ai acces.", ephemeral=True)
        data = _ensure_panels(_data(interaction.guild_id))
        panels = data.get("panels", [])
        if not panels:
            return await interaction.response.send_message(
                "Întâi creează un panou din dashboard → Tickete (sau cu `/ticket_panel_set`).",
                ephemeral=True)

        # alege ce panou(ri) postez
        if panou:
            chosen = [p for p in panels if p.get("id") == panou]
            if not chosen:
                return await interaction.response.send_message("Nu am găsit panoul ales.", ephemeral=True)
        elif len(panels) == 1:
            chosen = panels
        else:
            chosen = [panels[0]]  # implicit primul; pentru altul foloseste optiunea `panou`

        posted = 0
        for p in chosen:
            built = self._post_one_panel(interaction, data, p)
            if built:
                await interaction.channel.send(embed=built[0], view=built[1])
                posted += 1

        if posted == 0:
            return await interaction.response.send_message(
                "Panoul nu are niciun tip de ticket. Adaugă unul în dashboard → Tickete "
                "(sau cu `/ticket_addtype`).", ephemeral=True)
        extra = ""
        if not panou and len(panels) > 1:
            extra = " Ai mai multe panouri — folosește opțiunea `panou` ca să alegi care."
        await interaction.response.send_message(f"✅ Panou postat.{extra}", ephemeral=True)

    @ticket_panel.autocomplete("panou")
    async def _panel_ac(self, interaction: discord.Interaction, current: str):
        data = _ensure_panels(_data(interaction.guild_id))
        out = []
        for p in data.get("panels", []):
            label = p.get("title") or f"Panou {p.get('id')}"
            if current.lower() in label.lower():
                out.append(app_commands.Choice(name=label[:100], value=p.get("id")))
        return out[:25]


async def setup(bot: commands.Bot):
    await bot.add_cog(Tickets(bot))
