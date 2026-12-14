# Završna revizija 14.12.2026 — što je napravljeno i kako naš sustav radi

Pisano 14.12.2026 09:40. Sažetak za tebe. Detalji su u `REVIZIJA_2026-12-13.md` (nalazi),
`DESIGN_DOC_2026-12-13.md` (prijedlozi) i `MODEL_CHANGELOG.md` (14.12.2026 09:35).

> **Stanje:** sve je na grani `zima-2026-12` (5 commita). Oba testa prolaze. **Dnevni run radi po
> starom dok ne odobriš push u master.** Prije pusha pokreni migraciju u Supabaseu (dio E).

---

## A. Što je implementirano

| # | što | zašto | gdje |
|---|---|---|---|
| **P1** | **Zapis onoga što smo stvarno igrali.** Svaka noga tiketa zna čija je ("model" ili "nos-autsajder") i tko je bio modelov pick. Ponovna analiza više ne briše trag tiketa. Stari tiket se prije brisanja sprema u arhivu `tickets_povijest`. Listić, arhiva i mail pišu **NOS-AUTSAJDER** umjesto krivog "model's lean, NO SELECTION". Model statistike ima dio "oklade po izvoru". | Kecmanović i Jodar: u bazi je stajao modelov pick, a na tiketu nosov. Od 39 snimki 13 je bilo prebrisano. K27b je brojao 4 nos-autsajdera umjesto 5. | `ticket_builder`, `supabase_client`, `run_daily`, stranice, `measure_candidates`, `schema.sql` |
| **P2** | **Nos ne igra protiv picka koji je sam potvrdio** (tvoja opcija a). Nos ostaje uključen i i dalje sam stavlja autsajdera kad ga prepozna kao priliku, ali ne protiv vlastitog "POTVRDI". Prekidač je u konfiguraciji. | U 4 od 5 slučajeva nos je pick potvrdio pa igrao protivnika. | `nos_odluka.py`, `model_config.py` |
| **P3** | **Ekipna natjecanja potpuno van:** Davis Cup, United Cup, BJK Cup, ATP Cup i Laver Cup. Nema analize, tiketa ni učenja; izbačeni su i iz forme i sezonskih pobjeda. Povijest ostaje u bazi. | Tvoja odluka. | `model_config.py`, `helpers.py`, `data_fetcher.py`, `player_context.py`, `update_tml_form.py` |
| **P4** | **Zimska era prompta, samo brisanje:** (1) blok težina van; (2) ELO, rang i omjer na podlozi = jedna potvrda, ne dvije; (3) "forma × kvaliteta protivnika" više nije potvrda; (4) umor više nije kazna ni plus. | (1) model ih nije koristio; (2) rupa kod Zverev–ADF; (3) izmjereno −9 i −4pp u dvije ere; (4) 12.324 meča: nula. | `predictor.py`; nove ere hard **fc3fb0a5**, clay b513dd20, grass a36d3ff7 |
| **P5** | **Snimanje zatvarajućih kvota za Australian Open:** dva dodatna termina, aktivna samo 15.01.–02.02.2027. | Stari termin u Melbourneu hvata samo večernju sesiju. | `market_close.yml` |
| novo | **ATP Finals dobiva svoju razinu.** Do sada je tiho bio "ATP 250". | To je pokvarilo K18b (vidi D) i model je dobivao krivu razinu turnira. | `data_fetcher.py`, `model_config.py` |
| P7 | Registar: K14 zatvoren, K27b zamrznut i nova serija K27c, oznaka K13 "zagađen", **ispravak K18b**. | Čišći izvještaji. | `DECISION_INPUTS.md`, `measure_candidates.py` |

**Probni poziv nove ere** (Zverev–Medvedev, jedan plaćeni poziv): valjan JSON iz prvog pokušaja, 2.012
od 4.000 tokena. Analiza slijedi nova pravila: "jedna kategorija rejtinga, druge potvrde nema → 61%".

**Što NIJE napravljeno, i zašto:**
- **P6 (value bonus van):** simulacija bez bonusa daje iste tikete, ali edge nogu je za 2pp lošiji.
  Unaprijed zapisani uvjet nije ispunjen, pa bonus ostaje.
- **P8** (bilježiti LL/Q) i **P9** (sigurnosni pregled): nisu hitni.
- **H2H iz TML-a:** veći posao, a H2H ne pobjeđuje kvotu, pa koristi gotovo nema.

**Iskreno o P2:** u simulaciji 27.09.–22.11. s P2 je 28 tiketa / 7 dobitnih / ROI +23%, a bez P2
33 / 8 / +40%. Razlika je jedan dobitni tiket, dakle u granicama slučajnosti, ali smjer nije u korist
P2. Uveo sam ga jer si ga izabrao i jer je logično dosljedan. Ako želiš da nos smije igrati i protiv
potvrđenog picka, to je jedan prekidač (`NOS_AUTSAJDER_PROTIV_POTVRDI = True`). Pravo mjerenje je K27c.

---

## B. Kako sustav radi — od jutra do večeri

**1. Ti (ujutro):**
- napraviš screenshot kvota sa SuperSporta i upišeš rundu uz svaki par (stranica "Kvote sa
  screenshota");
- analiziraju se **samo parovi s tvog screenshota**.

**2. Dnevni run (GitHub Actions, ručno pokrenut):**
1. **Dohvat mečeva** (RapidAPI) za danas i sutra. Razine su Grand Slam, Masters, ATP Finals, 500 i 250.
   Challengeri, kvalifikacije, Futuresi i ekipna natjecanja ne ulaze.
2. **Podaci o igračima:**
   - ELO ukupno i po podlozi (Tennis Abstract);
   - rang;
   - forma (zadnjih 5–10 mečeva, bez ekipnih);
   - omjer na podlozi;
   - servis i povrat (RapidAPI, zbroj karijere);
   - statistika s ovog turnira;
   - povijest na turniru;
   - H2H;
   - scouting profil;
   - odmor i opterećenje (samo kontekst);
   - vrijeme;
   - vijesti o ozljedama (Google News, detektor v3);
   - TML forma 12 mj. (za Nose).
3. **Analiza (Claude Sonnet, jedan poziv po meču):** model dobije sve podatke i pravila za podlogu, i
   vrati **pick, pouzdanost (0–100%) i obrazloženje** u 5 odjeljaka.
   - Kvotu vidi tek **nakon** svoje procjene, i to samo kao provjeru, nikad kao ulaz.
   - Za 63%+ mu trebaju **dvije različite potvrde** (rejting + servis/povrat).
4. **Mjerene kazne u kodu:** Med-Low scouting −4, pick koji je tržišni autsajder −5, pojas
   pouzdanosti 65–68 −5.
5. **Nos (naš "njuh"):**
   - **Nose:** vlastita procjena prije cijene; vidi li vrijednost na protivniku.
   - **Nos-ploča:** 17 znakova prije meča, npr. "novčić 1,65+", "tanki ELO", "protivnik domaći".
   - **Nos-odluka:** iz tih znakova svako jutro uči težine (zadnjih 120 dana) i pomiče **pouzdanost
     za tiket do ±6**. Pojačava kratke kvote 1,20–1,35, jak ELO i noćne mečeve, a slabi jutarnje
     mečeve i "uz upozorenje".
   - **Nos-autsajder:** najviše jedna noga na autsajdera kad Nose vidi +5pp vrijednosti na
     protivniku, kvota je 2,00–3,50, model nije uvjeren (≤ 64%) i **od 14.12. nos nije potvrdio pick**.
6. **Slaganje tiketa:**
   - pickovi s pouzdanošću za tiket ≥ **63%** (kad ih nema dovoljno, kod proba 58 pa 55);
   - **3–6 nogu**, ukupna kvota **4–50**;
   - bodovanje kombinacija: zajednička vjerojatnost + value bonus + bonus za 72+ − kazna za
     najslabiju nogu − višak nogu;
   - dnevni limiti po turniru;
   - **AI recenzent** može maknuti nogu, ali ne nos-autsajdera;
   - nema kombinacije → popis "samo analiza".
7. **Spremanje:**
   - tiket i noge (sad s izvorom);
   - analize (modelov pick);
   - snimka svih ulaza (s Intuicijom u sjeni i poviješću nosa).

**3. Večer (automatski):**
- rezultati, status tiketa (dobitan/gubitan);
- analiza gubitka s "provjerom mine";
- zatvarajuće kvote (CLV) za turnire koje Odds API pokriva, u siječnju i za Australian Open.

---

## C. Što utječe na pick, a što ne

| UTJEČE (mijenja pick, pouzdanost ili tiket) | NE UTJEČE (samo se bilježi ili opisuje) |
|---|---|
| Claudeova analiza: rejting (ELO/rang/omjer na podlozi), servis/povrat, forma, scouting, prava vijest o ozljedi, H2H uz 3+ susreta, pravila podloge | **Intuicija (K20)** — u sjeni, = cijena + malo šuma |
| mjerene kazne (Med-Low, autsajder, pojas 65–68) | tržišni konsenzus (bonus ugašen 18.10.), CLV |
| **nos-odluka** (±6) i njeni znakovi: kratka kvota, jak ELO, noć/jutro, scouting, "uz upozorenje", pauza | **težine kategorija** (od 14.12. nisu ni u promptu) |
| **nos-autsajder** (1 noga, uz pravilo P2) | **umor/odmor** (od 14.12. samo kontekst) |
| prag 63, struktura tiketa 3–6 / 4–50, bodovanje, value bonus, dnevni limiti, recenzent | brzina terena, LL/Q, tie-break preokreti — izmjereno, ne tuku kvotu |
| | Davis/United Cup (potpuno van), Challengeri, kvalifikacije |

**Najvažnija istina projekta (izmjereno 9 puta):** ništa što se da izračunati iz javne statistike ne
pobjeđuje kvotu. Agent bira gotovo kao "uvijek favorit" (od 05.10.: 197 od 306, −2,1pp od cijene).
Minus dolazi od marže na akumulatoru (~15% na 3 noge), a ne od lošeg biranja. Prednost može dati samo
informacija koju kvota nema ili dobiva kasno (prave ozljede, eventualno nos kad se dokaže).

---

## D. Što pratimo (s pragom i rokom)

| što | stanje 14.12. | kada odluka |
|---|---|---|
| **K27c** nos-autsajder pod novim pravilom | 0/30 nogu | proljeće 2027. |
| **K27** noge koje je nos dodao / maknuo | 12/40 i 1/40 | proljeće 2027. |
| **K18b** hard ATP 250 (**ispravljeno**) | 23/30, −5,3pp | siječanj (Brisbane, Hong Kong, Adelaide, Auckland) — ≤ −5pp → prijedlog "najviše 1 takva noga" |
| **K1 + kazna 65–68** | nova era fc3fb0a5 | nakon prvog dovršenog turnira 2027. |
| K5 pojas 1,35–1,43 | 60/100 | ~veljača |
| K13c ozljeda protivnika (v3) | 2/30 | proljeće |
| K19 povratak nakon pauze | 8/40 | proljeće |
| K22 ELO jaz | r +0,08, čeka +150 | proljeće |
| K24 Nose (G1/G2/G3) | 29/77/228 | 60/150/300 |
| K26 nos-ploča | CLV 40 / ishod 150 po znaku | siječanj–proljeće |
| L4 upozorenje recenzenta | 15/30 novih, −19,6pp | proljeće |
| K25 TML samo glavni ždrijeb (test B) | 240/700 | ~kraj veljače |
| K20 Intuicija | u sjeni, uči dalje | mail 15.01.2027 (šalje se sam) |

**Ispravak revizije 13.12.:** napisao sam da je K18b "pao" i da K18 treba zatvoriti. To je bilo
krivo. Od tih 30 mečeva 7 su bili ATP Finals, koji je sustav krivo označio kao "ATP 250". Bez njih
K18b čeka, i to u smjeru zabrinutosti (−5,3pp).

---

## E. Što trebaš napraviti ti

1. **Migracija u Supabaseu** (SQL Editor): pokreni blok "MIGRACIJA 13.12.2026" s kraja
   `database/schema.sql` (2 stupca, popravak starih nogu i tablica `tickets_povijest`). Kod radi i bez
   nje, ali bez nje se izvor noge vidi samo iz teksta, a arhiva tiketa se ne sprema.
2. **Napiši "push"** kad želiš da sve ovo vrijedi za dnevni run. Ja tada spojim granu u `master` i
   pushnem. **Rok: prije ~28.12.**, inače se United Cup mečevi analiziraju.
3. **Slika iz VS Codea (GitHub Copilot):**
   - to je Copilot, ne Claude Code, i ne dira naš teniski sustav;
   - **"Migrate..." za `github-mcp-server`** — neobavezno, samo ako koristiš Copilot agenta s GitHub
     alatima. U konfiguraciji nema lozinki ni ključeva (samo službena adresa), a VS Code će te jednom
     pitati za povjerenje;
   - **@mssql → Ignore:** SQL Server ne koristimo (Supabase je Postgres); 4 mssql ekstenzije možeš i
     deinstalirati;
   - **@supabase → Ignore:** Supabase ekstenzija (v0.0.13) ne treba nam; bazu čitaju skripte;
   - te Copilotove datoteke nisam dirao, jer migraciju treba napraviti njegov gumb (pretvara format i
     traži tvoju potvrdu).
4. Kad budeš htio, osvježi `2026.xlsx` s tennis-data (za LAB i K21/K23).
