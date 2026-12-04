# Bot Discord + Dashboard

Bot modular (discord.py) cu dashboard web de configurare (Flask + login Discord),
în stilul Sir Penguin. Botul și dashboard-ul rulează din același proces.

## Funcții
- **Welcome / Goodbye** — mesaje de bun venit și de rămas bun (configurabile din dashboard)
- **Embed builder** — embed-uri salvate cu nume (din dashboard sau `/embed create`)
- **Tickete** — panou cu butoane, canale private, claim, transcript (dashboard + `/ticket_*`)
- **Giveaway** — trageri la sorți cu buton (dashboard + `/giveaway`)
- **Verificare prin reacție** — `/setupverify` (regulament + ✅ → rol)
- **Moderare / utilitare** — `/kick`, `/ban`, `/clear`, `/ping`, `/serverinfo`, `/userinfo`
- **Permisiuni / Accese** — cine poate folosi comenzile de management

## Instalare
```bash
python -m venv .venv
.venv\Scripts\activate        # Windows   (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env         # apoi completează .env
```

## Config (.env)
- `DISCORD_TOKEN` — tokenul botului (Developer Portal → Bot)
- `GUILD_ID` — serverul de test (slash commands apar instant acolo)
- `DISCORD_CLIENT_ID`, `DISCORD_CLIENT_SECRET` — pentru login pe dashboard (OAuth2)
- `DISCORD_REDIRECT_URI` — adaugă-l IDENTIC și în Developer Portal → OAuth2 → Redirects
- `FLASK_SECRET` — un șir lung random (ca să rămâi logat între reporniri)

În **Developer Portal → Bot → Privileged Intents** activează **Server Members Intent**
și **Message Content Intent**.

## Pornire
```bash
python run.py        # pornește botul ȘI dashboard-ul (http://localhost:5000)
```
Sau doar botul, fără dashboard: `python main.py`

## Cum e organizat
```
main.py              pornește botul, încarcă cog-urile, sincronizează slash commands
run.py               pornește bot + dashboard împreună
config.py            citește .env
db.py                SQLite (folosit de verificarea prin reacție)
utils/
  storage.py         depozit JSON (data/store.json) — folosit de bot ȘI dashboard
  perms.py           cine are acces la comenzile de management
  botref.py          leagă botul de dashboard (același proces)
cogs/                funcțiile botului (fiecare în fișierul ei)
dashboard/           panoul web (Flask) — app.py + templates/
data/store.json      datele salvate (NU se urcă pe git)
```

> Notă: dashboard-ul conține și paginile celorlalte module din Sir Penguin, dar sunt
> ascunse din meniu pentru că botul ăsta nu are (încă) acele funcții. Se reactivează
> ușor pe măsură ce adăugăm funcția în bot.
<!-- test auto-deploy -->