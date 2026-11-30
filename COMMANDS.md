# 📖 Ghid comenzi & configurare

Toate comenzile botului, grupate pe funcții. Pentru fiecare: **ce face**, **unde** o dai, **cine** o poate folosi.

Două locuri de unde controlezi botul:
- **Dashboard** (site-ul web) — pentru configurări (welcome, embed-uri, tickete, giveaway, jocuri, culori).
- **Comenzi slash** (`/...` în Discord) — pentru acțiuni rapide și postarea panourilor.

**„Acces management"** = owner-ul botului, oricine are **Administrator** sau **Manage Server**, owner-ul serverului, sau un rol pus de tine la **Dashboard → Permisiuni**.

> ⚠️ Multe funcții au nevoie ca **rolul botului să fie deasupra** rolurilor pe care le dă (tickete, verificare, alege jocul). Îl muți din Server Settings → Roles.

---

## 🛠️ Utilitare — oricine le poate folosi
| Comandă | Ce face |
|---|---|
| `/ping` | Verifică dacă botul răspunde + latența |
| `/serverinfo` | Informații despre server (membri, roluri, canale) |
| `/userinfo [membru]` | Informații despre un membru (gol = despre tine) |

## 🔨 Moderare
| Comandă | Ce face | Cine |
|---|---|---|
| `/kick <membru> [motiv]` | Dă kick | Permisiunea **Kick Members** |
| `/ban <membru> [motiv]` | Banează | Permisiunea **Ban Members** |
| `/clear <număr>` | Șterge 1–100 mesaje din canal | Permisiunea **Manage Messages** |

## 👋 Bun venit / Rămas bun
**Configurezi din:** Dashboard → **Bun venit** / **Rămas bun** (canal, mesaj, culoare, avatar etc.).
Placeholders în mesaj: `{user}` `{username}` `{server}` `{count}`.

| Comandă | Ce face | Cine |
|---|---|---|
| `/welcome channel <canal>` | Setează rapid canalul de bun venit | Acces management |
| `/welcome test` | Trimite un mesaj de test de bun venit | Acces management |

Rămas bun n-are comandă — se declanșează singur când pleacă cineva (dacă e activat în dashboard).

## ✅ Verificare & acces (regulament cu buton)
Două variante, alegi una:

**A) Buton pe un embed (recomandat)** — configurezi din Dashboard → **Embed builder**: bifezi „Adaugă buton de acces" + alegi rolul.
| Comandă | Ce face | Cine |
|---|---|---|
| `/embed verify <nume> <rol> [text_buton]` | Pune pe un embed salvat un buton care dă un rol | Acces management |
| `/embed noverify <nume>` | Scoate butonul de verificare de pe un embed | Acces management |

**B) Verificare prin reacție ✅**
| Comandă | Ce face | Cine |
|---|---|---|
| `/setupverify <canal> <rol>` | Postează un regulament; cine apasă ✅ primește rolul | Permisiunea **Manage Roles** |

> Ca să „nu apară canalele până la verificare": la canalele ascunse pui `@everyone` → View Channel ❌ și rolul de acces → View Channel ✅. Botul doar dă rolul.

## 🧩 Embed builder
**Creezi/editezi din:** Dashboard → **Embed builder** (sau `/embed create`). Fiecare embed are un **nume** (ex. `regulament`).

| Comandă | Ce face | Cine |
|---|---|---|
| `/embed create <nume> [thumbnail]` | Deschide formular de creare/editare | Acces management |
| `/embed send <nume> [canal]` | Postează embed-ul pe server | Acces management |
| `/embed preview <nume>` | Îl vezi doar tu, fără să-l postezi | Acces management |
| `/embed list` | Lista embed-urilor salvate | Oricine |
| `/embed delete <nume>` | Șterge un embed | Acces management |

> Truc: dacă scrii `#nume-canal` în text, botul îl face link clicabil automat.

## 🎫 Tickete
**Configurezi din:** Dashboard → **Tickete** (panou, canal de loguri, tipuri de ticket cu roluri de suport). Sau din comenzi:

| Comandă | Ce face | Cine |
|---|---|---|
| `/ticket_panel_set` | Setează titlul/aspectul panoului | Acces management |
| `/ticket_log <canal>` | Canalul unde se salvează logurile de închidere | Acces management |
| `/ticket_addtype <label> <rol_suport> [...]` | Adaugă un tip de ticket (un buton) | Acces management |
| `/ticket_types` | Listează tipurile configurate | Acces management |
| `/ticket_removetype <tip>` | Șterge un tip | Acces management |
| `/ticket_panel` | Postează panoul cu butoane în canalul curent | Acces management |
| `/add <membru/rol>` | Adaugă pe cineva în ticketul curent | Staff / suport |
| `/remove <membru/rol>` | Scoate pe cineva din ticketul curent | Staff / suport |

Butoanele din ticket (Claim, Închide, Închide cu motiv) apar automat după cum le bifezi la tip.

## 🎁 Giveaway
**Rapid:** `/giveaway` (formular). **Recurente (interval/săptămânal):** din Dashboard → **Giveaway**.

| Comandă | Ce face | Cine |
|---|---|---|
| `/giveaway` | Formular: titlu, premiu, câștigători, durată, canal → pornește instant | Acces management |
| `/giveaway_start` | Postează acum un giveaway configurat în dashboard | Acces management |
| `/giveaway_end <message_id>` | Încheie acum un giveaway activ | Acces management |
| `/giveaway_reroll <message_id>` | Alege alt câștigător dintr-un giveaway încheiat | Acces management |

> `message_id`: Developer Mode ON → click dreapta pe mesaj → Copy Message ID.

## ⭐ Niveluri (XP)
**Configurezi din:** Dashboard → **Niveluri (XP)** (activare, XP/mesaj, anti-spam, anunț, roluri-recompensă la niveluri, canale fără XP).

| Comandă | Ce face | Cine |
|---|---|---|
| `/rank [membru]` | Nivelul, XP-ul și rangul tău (sau al altui membru) | Oricine |
| `/top` | Clasamentul celor mai activi membri | Oricine |
| `/xp set <membru> <xp>` | Setează XP-ul cuiva | Acces management |
| `/xp add <membru> <xp>` | Adaugă/scade XP (minus = scade) | Acces management |
| `/xp reset <membru>` | Resetează XP-ul la 0 | Acces management |

> Rolurile-recompensă (ex. nivel 5 → „Membru Activ", nivel 20 → „Veteran") le configurezi din pagina Niveluri. Rolul botului trebuie să fie deasupra lor.

## 🎮 Distracție
**Configurezi din:** Dashboard → secțiunea **Distracție**.

| Comandă | Ce face | Cine |
|---|---|---|
| `/panou_jocuri` | Postează panoul „Alege jocul" (roluri de jocuri, **multi-rol**) | Acces management |
| `/culori panou` | Postează panoul de culori la nume | Acces management |
| `/randome` | Pregătește o rundă nouă la jocul cu numere | Acces management |
| `/alege <număr>` | Alegi un număr (joc) | Oricine |
| `/rps <adversar>` | Piatră-Foarfecă-Hârtie cu cineva | Oricine |

---

## 🌐 Dashboard — ce configurezi pe fiecare pagină
| Pagina | Ce setezi |
|---|---|
| **Acasă** | Privire de ansamblu pe server |
| **Toate comenzile** | Lista completă a comenzilor (auto) |
| **Permisiuni** | Ce roluri au „acces management" la comenzi |
| **Bun venit / Rămas bun** | Canal, mesaj, culoare, avatar |
| **Embed builder** | Embed-uri salvate (+ buton de acces) |
| **Tickete** | Panou, loguri, tipuri de ticket |
| **Tickete închise** | Istoricul ticketelor închise + conversația fiecăruia |
| **Giveaway** | Giveaway-uri instant sau recurente |
| **Niveluri (XP)** | XP din mesaje, roluri-recompensă, anunțuri la level-up |
| **Alege jocul** | Butoane de roluri pentru jocuri (multi-rol) |
| **Culori la nume** | Culori pe care membrii și le aleg |
| **Joc numere / Piatra-foarfeca** | Mini-jocuri |
