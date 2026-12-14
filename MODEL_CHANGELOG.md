# Model Changelog

Kronologija promjena modela za generiranje tiketa (predikcija + selekcija + strategija).
Svrha: da kroz iteracije znamo ŠTO smo mijenjali, ZAŠTO, i s kojim ishodom.
Težinske verzije (brojčane) žive u Supabase `model_weights`; ovdje su prompt-pravila,
selekcijska logika i strateške odluke koje se ne vide iz baze.

Format: `datum — naslov` → što / zašto / ishod (ako je poznat).

**Referenca ulaza:** `DECISION_INPUTS.md` (od 08.08.2026 12:30) drži popis SVEGA što ulazi u
odluku o picku — prompt, deterministički kod i ono što se samo bilježi. Kad se nešto od toga
promijeni, ažurirati ondje i zabilježiti izmjenu ovdje.

**Čitljivi pregled:** `BACKLOG.md` (od 26.09.2026 19:21) — što čeka (s uvjetom i rokom) i
dnevnik napravljenog jednostavnim jezikom. Dopunjava se na kraju svake radne sesije.

---

## 2026-12-14 10:38 — Ispravci nakon neovisnog QA-a zimske revizije: odmor/opterećenje opet s ekipnim mečevima, stari tiket "zamijenjen" umjesto brisanja (B1.7), United Cup van iz sezone po imenu

**Povod:** neovisni QA agent (`revizije/2026-12-13/QA_2026-12-13.md`) dao je presudu "ne smije u master"
zbog dva propusta iz provedbe 14.12.2026 09:35. Oba su moja. Prompt i era se NE mijenjaju
(hard fc3fb0a5 / clay b513dd20 / grass a36d3ff7 ostaju).

**Što je napravljeno:**
- **Odmor i opterećenje (ozbiljno):**
  - P3 je ekipne mečeve izbacio iz `get_recent_form` prije uzimanja prvih N, pa su nestali i iz
    računa odmora: igrač s Davis Cupom prekjučer izgledao bi odmorno.
  - Sada `get_recent_form` vraća dvije liste: `matches` (forma, bez ekipnih) i `matches_all` (prvih N
    bilo kojih, kao prije 13.12.).
  - `run_daily._load_matches` uzima `matches_all` za dane odmora, mečeve i setove u 7 dana, zadnji meč,
    mečeve 3–9 dana i umor na zemlji.
  - Večernji rezultati (`feedback_analyzer`), traženje ID-a turnira i `backfill_match_stats` traže meč
    među svim mečevima.
- **B1.7 — povijest tiketa (ozbiljno):**
  - Ponovni dnevni run stari tiket više ne briše: `supabase_client.supersede_ticket` mu postavi
    status `zamijenjen` (noge ostaju) i spremi kopiju u `tickets_povijest`.
  - `get_tickets` (bez statusa) i `get_ticket_by_date` preskaču zamijenjene; `get_ticket_by_date`
    uzima najnoviji važeći tiket.
  - Izgubljene noge zamijenjenog tiketa ne dobivaju plaćenu analizu gubitka (ni u
    `regen_loss_analyses.py`). Fery zastavice broje isti meč jednom; one su samo ispis.
  - Arhiva pokazuje zamijenjene tikete zasebno; oni ne ulaze u brojke.
  - Migracija: točka (4) u bloku 13.12.2026 u `database/schema.sql` zamjenjuje CHECK statusa (+
    `zamijenjen`). Bez nje baza odbija status, a kod radi kao prije: arhiva pa brisanje, uz upozorenje.
- **Sitno:**
  - United Cup (rankId 2) prepoznaje se po imenu i ne ulazi ni u ATP ni u ukupni W-L sezone.
  - Službeni popis pickova na listiću i u arhivi nosi oznaku "🐽 NOS-AUTSAJDER".
  - Dopunjena 4 komentara bez sata.
- **Nije dirano:** grass pravilo 4 ("rest paradox") proturječi novom grass pravilu 5 (umor samo
  kontekst). Izmjena bi otvorila novu grass eru i tražila živi poziv, a do lipnja 2027 nema meča na
  travi. Upisano u BACKLOG (svibanj 2027).

**Zašto:** dogovor iz Design Doca (P1 stavka 6: stari tiket dobiva status `zamijenjen`) i korisnikova
odluka da ekipna natjecanja ne ulaze u model (forma). Umor nije model ni forma, nego fizičko stanje.

**Ishod:** oba testa prolaze, uz 14 novih provjera. Novi upiti provjereni na živoj bazi (samo
čitanje): 156 tiketa, 0 bez statusa, 0 bez `created_at`, 0 dana s dva tiketa. Ponovni QA nije pokrenut.

---

## 2026-12-14 09:35 — Provedba zimske revizije: zapis oklada i povijest tiketa (P1), dosljednost nosa (P2), ekipna natjecanja van (P3), AO snimanje (P5), zimska era prompta (P4), ATP Finals razina; NOVE ERE hard fc3fb0a5 / clay b513dd20 / grass a36d3ff7

**Povod:** zimska revizija 13.12.2026 (`revizije/2026-12-13/`) i korisnikov "kreni s implementacijom,
napravi sve što smatraš da je najbolje" (13.12.2026). Odluke: P1 najveći prioritet, P2 opcija (a) s
evidentiranim overrideom, United Cup van kao i Davis Cup, Intuicija ostaje u sjeni. Rad na grani
`zima-2026-12` (commiti 51321e8, 00b7f05, 04bd4c0, d356d94, cc505af).

**Što je napravljeno:**
- **P1 — što smo stvarno igrali** (13.12.2026 20:48):
  - noga tiketa nosi `pick_source` (model / nos-autsajder) i `model_pick`;
  - ponovna analiza više ne briše trag nosa (`nos_odluka_povijest`, `nos_na_tiketu_prvo`);
  - stari tiket se prije brisanja arhivira u `tickets_povijest`;
  - listić, arhiva, mail i write-up prikazuju "NOS-AUTSAJDER" umjesto "model's lean, NO SELECTION";
  - K27b broji iz nogu tiketa (sada 5 nogu, +3,9pp; zamrznut) + nova serija K27c od 14.12.;
  - Model statistike: oklade po izvoru;
  - migracija u `database/schema.sql`; **kod radi i prije nje**.
- **P2 — nos ne igra protiv vlastite potvrde** (20:46/20:55): nos-autsajder se ne stvara kad je nos
  modelov pick označio POTVRDI. Prekidač je `NOS_AUTSAJDER_PROTIV_POTVRDI` (False = P2 aktivan).
  Simulacija 27.09.–22.11.:
  - s P2: 28 tiketa / 7 dobitnih / ROI +23%;
  - bez P2: 33 / 8 / +40%;
  - razlika je jedan tiket, ali smjer nije u korist P2. Zapisano iskreno; mjeri se K27c.
- **P3 — ekipna natjecanja van** (20:43): Davis Cup, United Cup, BJK Cup, ATP Cup i Laver Cup.
  - `NEVER_ANALYZED_LEVELS`; `_is_main_tour` iz iste politike;
  - forma bez `rankId` 5, sezonske pobjede bez 5, TML forma bez razine D;
  - učenje nosa i Intuicije, mjerenja i Model statistike preskaču ekipne retke;
  - jedan popis imena: `utils.helpers.TEAM_EVENT_KEYWORDS`; povijest se ne briše; K14 se ne provodi.
- **P5 — Australian Open** (20:56): `market_close.yml` + termini 20:30 i 03:30 UTC (uz kašnjenje
  GitHuba hvataju dnevnu i večernju sesiju u Melbourneu). Izvan 15.01.–02.02.2027 izlaze odmah, uz 0 kredita.
- **P4 — zimska era prompta** (14.12.2026 09:29), samo brisanje:
  - blok težina van;
  - rejting (ELO/rang/omjer na podlozi) je JEDNA kategorija i u pravilu za 70%+;
  - forma × kvaliteta protivnika više nije potvrda (hard 2 i clay 1 traže obje preostale kategorije;
    izmjereno NOVO −9,0pp, STARO −4,2pp);
  - umor više nije filter, kazna ni plus (LAB 12.324: nula).
  Nove ere: **hard fc3fb0a5, clay b513dd20, grass a36d3ff7** (bile bccf4742 / 84792fca / b22b1375).
  **Jedan živi poziv** (Zverev–Medvedev, Finals SF):
  - valjan JSON iz prvog pokušaja;
  - 2.012 / 4.000 izlaznih tokena, cache 8.260;
  - pick Zverev 61 (stara analiza 58); odjeljci slijede nova pravila.
  Izlaz je u `revizije/2026-12-13/zivi_poziv/`.
- **ATP Finals vlastita razina** (09:32): do danas je tiho padao na "ATP 250". Svih 15 analiza Torina
  2026 nosi krivu razinu, a model je u promptu dobio "ATP 250". K18/K18b ga sada izuzimaju.

**Što NIJE napravljeno, s razlogom:**
- **P6 (value bonus van):** simulacija bez bonusa daje iste tikete (28/7, +23%), ali edge nogu +8,7pp
  umjesto +10,7pp. Unaprijed zapisani uvjet "jednako ili bolje" nije ispunjen, pa bonus ostaje.
- **Kazna −5 za autsajdera** ostaje.
- **P8 (LL/Q bilježenje)** i **P9 (sigurnosni pregled)** ostaju za kasnije.

**ISPRAVAK REVIZIJE 13.12.:**
- Tvrdnja "K18b PAO (30, +0,5pp) → K18 zatvoriti" bila je kriva: 7 od tih 30 bili su mečevi ATP Finala
  s krivom razinom.
- Bez njih: 23 Stockholma, **−5,3pp → K18b ČEKA (23/30)**. Odlučit će prvih 7 hard 250 pickova u
  siječnju. K18 ukupno bez Finala: −6,2pp (n=114).

**Posljedice:**
- Nova era reže korpus: K1 (prag 63) i kaznu 65–68 premjeriti nakon prvog dovršenog turnira u eri
  fc3fb0a5.
- 63%+ na hardu sada traži obje kategorije, pa će pickova iznad praga vjerojatno biti manje.
- Testovi: oba paketa prolaze (3 provjere za Davis Cup i provjera crona namjerno okrenute; žig ere
  fc3fb0a5; predložak 93 polja).
- **Korisnik treba:**
  1. pokrenuti migraciju 13.12.2026 iz `database/schema.sql`;
  2. odobriti spajanje grane u master i push. Dok push ne prođe, dnevni run radi po starom.

---

## 2026-11-08 17:29 — Zatvaranje dana: kazne, prag 63 i bodovanje ZADRŽANI (komentari u kodu), plan za prosinac, sažetak svih izmjena 08.11.; model, prompt i era NEPROMIJENJENI

**Povod:** korisnik je nakon provjere (Dodatak 2 revizije, DI "IZMJERENO 08.11.2026 17:19") rekao
"napravi to što predlažeš i zapiši u komentar i repozitorij koje smo sve promjene danas uveli".

**Što (samo zapis, nijedna brojka u kodu nije promijenjena):**
- `agent/predictor.py`, iznad `_SCOUTING_MEDLOW_PENALTY`: kazne Med-Low −4 i pojas 65–68 −5 ZADRŽANE,
  kazna za tržišnog autsajdera −5 zadržana do prosinca (danas ≈ 0: +5,4pp n=19 / −1,6pp n=44). Komentar
  je izvan teksta prompta, pa `rules_hash` ostaje isti.
- `agent/ticket_builder.py`: uz prag 63 (60–62,9 −9,0pp, n=105 → ostaje) i u `_score_combo` (simulacija
  7 inačica bodovanja s nosom: 7 od 26 dobitnih i ROI +62 do +63% u svim inačicama osim tržišne, koja je
  lošija s 6 od 26 i +50% → bodovanje ostaje).
- `agent/nos_odluka.py`, iznad `PROZOR_DANA`: stare varijable probane kao znak nosa kvare ga ili ne mijenjaju
  ništa (konsenzus −5,4pp, sezona −7,3pp, TB −3,0pp, izjednačen servis −2,7pp) → ne dodaju se.
- Novi pregled cijelog dana: `revizije/2026-11-08/SVE_PROMJENE_2026-11-08.md`. Sadrži što je uvedeno, što
  je zadržano, plan za prosinac, što gledati nakon Stockholma i kako vratiti.

**Plan za prosinac (korisnik se složio 08.11.2026), uz čišćenje prompta i simulaciju prije uvođenja:**
1. kazna za autsajdera −5 → naučeni znak nosa (`pick_autsajder` se vraća u nos, a dvostruko brojanje nestaje);
2. value bonus u `_score_combo` → maknuti ili zamijeniti znakom nosa po pojasu kvote;
3. točan H2H iz TML-a kao kandidat za znak nosa.

**Ishod:** testovi prolaze, `rules_hash` nepromijenjen. Sljedeća provjera je K27 od 09.11. (Stockholm).

## 2026-11-08 16:38 — NOS-ODLUKA: nos dobiva pravo odluke pri slaganju tiketa (korisnikova odluka, BEZ kapije) + provedba P1/P2/P3/P5/P6 revizije 08.11.; prompt i era NEPROMIJENJENI

**Povod:** korisnik je nakon revizije Pariza (`revizije/2026-11-08/REVIZIJA_2026-11-08.md`) odlučio:

> "moramo dati nosu tj. intuiciji moć da donosi odluke pri kreiranju picka ... ne zanima me ako je
> rezultat slučajan na malom uzorku ... nešto danas moramo mijenjati ... napravi predloženo".

Za Stockholm (09.11.).

**Kapija:** CLAUDE.md pravilo 1 kaže da ulazak u model uvijek odobrava korisnik. Ovdje ga je izričito
naložio i svjesno preskočio potvrdu izvan uzorka. Zato vrijedi sljedeće:

- sve se bilježi uz svaku analizu;
- računa se i "što bi tiket bio bez nosa";
- postoje prekidači za povratak bez diranja koda.

**1. NOS-ODLUKA (`agent/nos_odluka.py`, novo; nos-odluka-v1).**

- *Znakovi:* 14 znakova nos-ploče, istih definicija. Izostavljena su tri:
  - `pick_autsajder`, jer ga već kažnjava mjerena kazna −5;
  - `ozljeda_*` v2, jer je zagađen krivim igračem.

  Uz njih ide 8 novih: ozljeda v3 (pick i protivnik), jak scouting (High/Med-High), jak ELO
  (≥ +150 na podlozi), pojas 1,20–1,35, jutarnji meč (< 13 h), Nose daje strani ±5pp naspram cijene.
- *Učenje* (`nauci`, `scripts/nos_tezine.py` → `config/nos_tezine.json`):
  - podaci: naši riješeni pickovi zadnjih 60 dana;
  - ridge na "pobjeda − devigirana cijena", λ = 60 po znaku, nekažnjeni slobodni član;
  - predznak iz definicije znaka: mina ≤ 0, prilika ≥ 0, a znak krivog predznaka ispada;
  - strop ±4 po znaku, znak treba n ≥ 8.
  - GitHub uči svako jutro prije runa (novi korak u `daily_ticket.yml`, `NOS_TEZINE_PATH`). Bez toga se
    čita spremljena datoteka.
  - Danas (368 pickova 09.09.–08.11.), u bodovima:

    | znak | težina |
    |---|---|
    | jak ELO | +4,0 |
    | jak scouting | +4,0 |
    | protivnik s profilom točke 1 | +4,0 |
    | noć | +2,9 |
    | pojas 1,20–1,35 | +1,5 |
    | protivnik domaći | +0,7 |
    | mlađi pick | −3,8 |
    | novčić | −3,5 |
    | jutro | −3,3 |
    | Nose upozorenje | −3,0 |
    | pauza picka | −1,7 |
- *Odluka* (`primijeni`):
  - pouzdanost ZA TIKET = model + zbroj težina, sa stropom ±6. To pomiče prag 63, kaskadu, dnevne
    limite i bodovanje kombinacija;
  - modelova pouzdanost vraća se prije upisa u `analyzed_matches` (`vrati_model`), pa mjerenje modela
    nije prekinuto. Noga tiketa nosi pouzdanost nakon nosa;
  - zapis: `context_snapshot["nos_odluka"]` (znakovi, doprinosi, conf_model → conf_tiket, odluka,
    autsajder, `na_tiketu`, `bez_nosa_na_tiketu`).
- *Nos-autsajder:* uvjeti su:
  - Nose vidi ≥ +5pp vrijednosti na protivniku;
  - kvota protivnika je 2,00–3,50;
  - model nije uvjeren (≤ 64);
  - znakovi protivnika (bez cjenovnih) ≥ 0.

  Ishod: **najviše jedna noga po tiketu** (`ticket_builder._nos_autsajder_u_tiket`):
  - isti meč na tiketu → noga se okreće;
  - inače zamjenjuje najslabiju nogu, ili se dodaje;
  - na dane bez tiketa slaže tiket "favoriti + autsajder";
  - uvijek ista tvrda pravila (3–6 nogu, kvota 4–50, zone, jedan meč jednom).

  Recenzent tiketa tu nogu ne smije maknuti: ako je makne, ostaje predloženi tiket. U njegov prompt
  dodan je jedan redak. To NIJE prompt analize, pa `rules_hash` ostaje isti.
- *Usporedba:* `ticket_builder.predlozi_bez_pregleda` daje izbor bez nosa, bez plaćenih poziva i bez
  ispisa. Ispis runa kaže koliko je nogu nos dodao ili maknuo.
- *Refaktor:* izbor kombinacije izdvojen je iz `build_ticket` u `_select_combo`. Tijelo je premješteno
  bez izmjene logike.
- *Prekidači:* `NOS_ODLUKA_ON`, `NOS_AUTSAJDER_ON` (`config/model_config.py`).

**2. Dnevni run (`agent/run_daily.py`):**

- TML forma, Nose i nos-ploča premješteni su ISPRED tiketa, jer ih nos čita;
- Intuicija ostaje iza tiketa;
- nos-odluka ide prije `build_ticket`; oznaka tiketa i povrat modelove pouzdanosti idu nakon;
- **ispis jučerašnjih nogu** (P2): što se danas dogodilo sa svakim parom s jučerašnjeg tiketa.

**3. P1 vijesti (`agent/player_news.py`):**

- detektor ozljeda v3 (`strict_injury_v3`) ne broji naslov u kojem je još neki poznati igrač (TML
  igrači s ≥ 3 meča glavnog ždrijeba; bez gradova turnira i običnih riječi);
- kad je naš igrač sam u naslovu, riječ o tijelu broji se bilo gdje;
- "physiotherapist" nije ozljeda;
- na 10 naslova iz revizije v3 je točan u 10 od 10, a v2 u 4 od 10;
- spremaju se `injury_n3` i **svi označeni naslovi** (`inj_items`, do 30);
- v2 ostaje netaknut;
- nos-ploča uz znak ozljede sada pokazuje i naslov (definicija se ne mijenja);
- K13b je označen kao ZAGAĐEN, a nova serija K13c (v3) mjeri se od 09.11.

**4. P2 popis "samo analiza":** najprije pickovi 63+ po pouzdanosti, a ne po najvećoj kvoti
(`build_analysis_only_ticket`).

**5. P3/P6 snimka (v24):**

- `h2h`: RapidAPI H2H koji model vidi, do danas se nije spremao;
- `odds_margin_pct`, uz glasan ispis kvota bez marže;
- `context_version` 23 → 24.

**6. P5 Dnevni listić:**

- redak "Nos-odluka" po paru;
- tablica težina nosa;
- tablica autsajdera po rundi naspram kvote.

**Što NIJE mijenjano:** prompt analize i `rules_hash`, prag 63, struktura 3–6 nogu i kvota 4–50,
mjerene kazne, težine `model_weights`.

TML statistika u promptu (grana `tml-era-881d89f8`) NIJE uvedena. Izmjerena je kao šum
(+0,0028 [−0,0015, +0,0068]), a uz nos bi se izgubila i mogućnost da se razdvoji učinak dviju izmjena.
Čišćenje prompta ostaje za prosinac.

**Provjera:**

- testovi: `test_cap_and_weather.py` (nova sekcija 56, 29 provjera) i `test_provisional_schedule.py`
  — SVE PROŠLO;
- Dnevni listić prikazan bez greške (Streamlit AppTest);
- refaktor provjeren: stari `build_ticket` i novi `_select_combo` daju iste noge na 41 od 41 dana;
- pošteno izvan uzorka na Parizu (težine samo do 01.11.):
  - nos bi podigao 35 pickova, koji su prošli 24–11 (edge −1,6pp);
  - spustio bi 11 pickova, koji su prošli 5–6 (−9,0pp);
  - nos-autsajderi 2 od 4, ROI +52% (`r_nos_replay.py`).
- Simulacija toka po danima: `r_nos_tiket_sim.py`, `r_nos_varijante.py` (vidi unos ispod).

**Povratak:**

- `NOS_ODLUKA_ON = False` i/ili `NOS_AUTSAJDER_ON = False` (tiket po starom, bilježenje ostaje);
- cijela izmjena: `git revert <sha>`.

**Dopuna 08.11.2026 16:43 — izbor inačice na prijašnjim turnirima** (korisnikov zahtjev "isto napravi i
s prijašnja 3-4 turnira ... i takav nos postavi"):

`revizije/2026-11-08/skripte/r_nos_varijante.py`:

- hod naprijed 27.09.–07.11., 5 turnirskih tjedana;
- težine se uvijek uče samo prije simuliranog dana;
- 11 inačica zadanih unaprijed;
- isti `_select_combo`, bez Claudeova pregleda;
- ulog 50.

| inačica | tiketa | dobitnih | ROI | edge nogu |
|---|---|---|---|---|
| bez nosa | 17 | 5 | +24% | +5,9pp |
| v1 (prozor 60) | 29 | 8 | +63% | +12,2pp |
| **prozor 120 (odabrana)** | 26 | 7 | +62% | **+14,3pp** |
| samo autsajder | 22 | 7 | +73% | +8,9pp |
| samo pouzdanost | 28 | 6 | −10% | +6,7pp |
| samo pouzdanost, prozor 120 | 26 | 5 | −21% | +8,6pp |
| agresivnija | 29 | 8 | +67% | +9,9pp |
| opreznija | 28 | 6 | +27% | +11,6pp |
| prozor 30 | 23 | 3 | −36% | +9,2pp |

Odabran je prozor 120 (`PROZOR_DANA` 60 → 120). Ima najbolji edge nogu, a u svakom tjednu edge je
jednak ili bolji od prozora 60.

**Ograde:**

- razlike u ROI-ju drži nekoliko tiketa;
- svih 25 jedinstvenih kandidata za autsajdera pogodilo je samo 7 (ROI −28%). Simulirani tiketi
  izgledaju bolje jer su na njih ušli najjači kandidati dana (4 od 9) i jer se isti meč zna ponoviti
  dva dana;
- inačice samo s pouzdanošću daju više tiketa i lošiji ROI.

Novo učenje (753 picka, 120 dana), u bodovima:

| znak | težina |
|---|---|
| pojas 1,20–1,35 | +4,0 |
| jak ELO | +4,0 |
| noć | +3,8 |
| protivnik s profilom točke 1 | +3,7 |
| protivnik domaći | +1,8 |
| scouting | +1,0 |
| jutro | −4,0 |
| Nose upozorenje | −4,0 |
| pauza picka | −2,9 |
| mlađi pick | −2,3 |
| pojas 1,35–1,45 | −0,8 |

Praćenje: K27/K27b u DECISION_INPUTS i `measure_candidates.py`.

## 2026-11-08 12:07 — Scouting top 150: osvježeno 79 rangova (56 + 23 dopuna 12:12), tekst profila bez izmjene; model, prompt, tiket i era NEPROMIJENJENI

*Dopuna 08.11.2026 12:12 (pravilo J2, zapisano 12:10):* prvi upis dao je 26 dvostrukih rangova (npr.
Zverev i Sinner oba 1), jer je osvježio samo igrače iz naših analiza. `r_scouting_rang_tml.py`
upisao je još 23 ranga iz TML-a, i to igračima koji su igrali od 18.10., a nisu bili u našim
analizama. 55 igrača bez meča od 18.10. zadržava stari rang (Sinner: zadnji meč 12.07.), uz
oznaku "rang star" u listu Promjene. Povratak istom skriptom (`r_scouting_vrati.py` čita sve promjene).

**Povod:** revizija Pariza (`revizije/2026-11-08/REVIZIJA_2026-11-08.md`, ideja 2). Korisnik
08.11.2026: "slobodno diraj i Excel i Supabase kada napraviš update za scouting". Pravila su
zapisana prije računa: `revizije/2026-11-08/PRAGOVI_REVIZIJA_2026-11-08.md`, točka J (11:27) i
NAKNADNO J (11:53).

**Što:** `revizije/2026-11-08/skripte/r_scouting.py --primijeni`
- **Rang:** 56 profila dobilo je novi rang iz snimki dnevnog runa od 26.10. (npr. Zverev 2→1,
  Jodar 13→10, Vacherot 14→27, Rune 195→433). Rang je činjenica: kod ga ne čita, a model ga ne vidi.
- **Tekst profila: 0 izmjena.** Statistika je TML preuzet 08.11. (365 dana do 07.11., glavni ždrijeb,
  ≥ 25 mečeva, 94 igrača). Pet obrazaca je provjereno: četiri stara i novi "slabiji u dvorani"
  (pada uz ≥ 12 mečeva u dvorani, poene u dvorani ≥ otvoreni tvrdi i ≥ 55% pobjeda). Nijedna nova
  tvrdnja nije opovrgnuta, a sve oznake od 18.10. i dalje vrijede.
- **Primjer:** Musetti u dvorani ima 9–4, ali 51,0% poena naspram 52,2% na otvorenom tvrdom, pa
  tvrdnja ostaje. Za većinu ostalih ima premalo mečeva u dvorani.
- **Excel:** glavni list izvezen iz Supabasea. Listovi od 18.10. preneseni su iz kopije, a dodani su
  "Dokazi 08.11.2026" i "Promjene 08.11.2026".

**Zašto:** stari rangovi bili su od 18.10.; scouting na povijesti ne nosi ništa povrh cijene
(K17 pao), pa tekst mijenjamo samo uz izmjereno opovrgavanje.

**Povratak:** `python revizije/2026-11-08/skripte/r_scouting_vrati.py --vrati`. Kopije su u
`revizije/2026-11-08/scouting/` (Supabase JSON prije izmjene i Excel prije izmjene).

**Ishod:** nema učinka na predviđanje (rang se ne čita); testovi 2 × SVE PROŠLO.

## 2026-11-01 17:52 — Nos-ploča (znakovi prije meča, u sjeni), analiza gubitka v3 "provjera mine", prikaz na Dnevnom listiću, CLV kao mjerilo, K26; predviđanje, tiket i era NEPROMIJENJENI

**Povod:** revizija 01.11.2026 (`revizije/2026-11-01/REVIZIJA_2026-11-01.md`, skeptik SUMNJIVO —
ispravljeno prije upisa). Korisnik: "napravi P1, P2 i P2b … zapiši sve promjene … idemo se
najbolje pripremiti za Pariz". Nalazi koji su doveli do izmjene:
- naš pick je tržišni favorit u 94–96% mečeva, a "uvijek favorit" dao bi isti broj pobjeda
  (tjedan 43 = 43, NOVO 179 / 180, STARO 291 / 303);
- svaki dosad izmjereni "nos" (pouzdanost, Nose, Intuicija, rečenica agenta "samo ELO") ne zna
  više od cijene; 21 novi povijesni test korisnikovih ideja — nijedan ne tuče tržište;
- analize gubitka bile su tržišni šablon (12/12 "tržište je isto mislilo", 11/12 tablica razloga);
- CLV (pomak kvote do početka) vidi prednost od 1pp na ~11 mečeva; prvi broj od 27.10.: −0,80pp
  [−1,59, −0,01], n=26 (tržište se u prosjeku miče OD naših pickova).

**Što je promijenjeno:**
- **P2 — nos-ploča** (`agent/nos_ploca.py`, novo, nos-ploca-v1): 17 znakova vidljivih PRIJE meča za
  naš pick (novčić 1,65+, pojas 1,35–1,45, pick autsajder, tanki ELO < 50, profil točke 1 — elitni
  povrat + slab servis u dvorani, za pick i protivnika, domaći/susjed, mlađi pick 4+ god. u
  R128/R64 ili od QF, prava ozljeda v2, pauza 21+, Nose, noćna), svaki s vrstom (mina / prilika /
  opis) i razinom dokaza. `agent/run_daily.py`: računa se NAKON tiketa, iza Nosea, u try/except,
  upisuje se samo u `context_snapshot["nos_ploca"]` (~190 znakova po meču).
- **CLV** (`agent/clv.py`, novo): isto pravilo kao `scripts/clv_report.py` (par ±1 dan, zadnja snimka
  ≤ 4 h prije početka, medijan kladionica), kao čiste funkcije; provjereno — daje istih −0,80pp
  na istih 26 pickova. `database/supabase_client.py`: `get_rows_for_nos_ploca` (samo potrebna polja
  snapshota preko JSON putanja) i `get_market_lines_between` — oba samo čitaju.
- **P1 — analiza gubitka v3 "provjera mine"** (`agent/feedback_analyzer.py`): u MATCH FACTS maknut
  redak s edgeom pojasa kvote, dodana "rečenica o cijeni" (jedina tržišna rečenica) i redak o
  zatvaranju (CLV); novi blok NOSE BOARD (znakovi ovog meča + njihova bilanca na pobjedama I
  porazima u istom pojasu cijene); novi redoslijed: cijena → provjera mine → zatvaranje → priča
  meča → pouka za nos → izmjena samo uz [GATE PASSED]. Iz baznih stopa maknuta tablica razloga
  poraza (36/30/12%); pojasevi se ne raspravljaju osim ako su na ploči; na ALREADY MEASURED dodano
  izmjereno 01.11. Kočnice ostaju (četiri oznake, "cause" ograničen, kontrolna tablica,
  "No model change"). Prompt PREDVIĐANJA nije diran.
- **P2b — Dnevni listić** (`pages/1_Dnevni_Listic.py`): redak 🐽 po paru (znakovi s razinom dokaza;
  za nogu čiji se pick razlikuje od zadnje analize ploča se računa za pick s tiketa) i tablica svih
  znakova s bilancom (dosad / od 02.11.).
- **K26** (`scripts/measure_candidates.py`, DI K26, pragovi zapisani prije prvog podatka): probir po
  CLV-u na prvih 40, odluka po ishodu na prvih 150 po znaku. Usput: `load_rows` sada dohvaća i
  `tournament`.
- **Testovi:** novih 32 provjere (sekcija 55); tri stare provjere svjesno prepravljene (pojas u
  MATCH FACTS i "PRICE BAND STRUCTURE" — korisnikova odluka); 958 + 279 OK.

**Što NIJE mijenjano:** prompt predviđanja (era hard **bccf4742**, `rules_hash` netaknut — test),
težine (v18), prag 63, odabir tiketa i struktura 3–6 / 4–50, Nose, Intuicija, `context_version`.

**Ishod:** za model očekivano nula (ploča je u sjeni); svrha je da "nos" od Pariza skuplja znakove na
pobjedama i porazima jednako, s cijenom kao sucem. Prva presuda K26 po cijeni (CLV) realno za 4–6
tjedana za česte znakove; po ishodu (150) tek u proljeće 2027.

## 2026-10-26 20:01 — Snimanje zatvarajućih kvota: termin 08:30 UTC i prozor 4 h (GitHub kasni 2–4 h); model, prompt, tiket i era NEPROMIJENJENI

**Povod:** korisnik je predložio da "Market Close Capture" pokreće ručno 3–4 min prije dnevnog
runa. Provjereno 26.10.2026: dnevni run sam dohvaća i sprema iste kvote (`agent/run_daily.py`
~339–349), a `market_lines` čita samo `scripts/clv_report.py`, pa bi ručna snimka uz tiket bila
ista snimka dvaput (25. i 26.10. tako pokrenuto: 0 spremljenih redaka). Korisnik posao ne želi
ukinuti; od tri ponuđene opcije odabrao je "B" (automatski, ranije, širi prozor).

**Što je promijenjeno (samo mjerni alat):**
- `.github/workflows/market_close.yml`: cron `30 17` → `30 8` (UTC); zadani prozor 2,5 → 4 h
  (ručni unos i rezerva za zakazani run); obrazloženje s brojkama u zaglavlju.
- `scripts/capture_market_close.py`: `DEFAULT_MAX_HOURS` 2.5 → 4.0; `scripts/clv_report.py`:
  napomena za strogo zatvaranje (`--max-hours 2.5`).
- `test_provisional_schedule.py`, odjeljak 13: čuva novo stanje (isti prozor na sva tri mjesta)
  i provjerava filtar na izmišljenim mečevima, bez mreže i kredita.

**Zašto (izmjereno):**
- GitHub zakazani run kasni 2–4 h: 19.–25.10. zadano 17:30 UTC, start 19:37–21:38 UTC (medijan
  ~3 h); stari termini 16:30/20:30/00:30 kasnili su 2–6 h. Od 18.10. spremljeno je 0 redaka.
- Raspored 26.10. (Basel/Beč, 11 mečeva 12:30–19:00 UTC): stari termin hvata 0 mečeva, novi 5–6
  uz kašnjenje 2–4 h (najmanje 3 uz kašnjenje 0 ili 6 h).
- Krediti isti: 3 po aktivnom turniru po pokretanju, plaća se dohvat. Stanje 26.10.: 477/500.

**Ishod:** za model očekivano nula (kretanje linije 5× izmjereno kao nula, DI); svrha je da CLV
podaci budu prave završne cijene. Provjera: prvi zakazani run 27.10.2026 (~11:30–13:30 po našem),
ispis "Zapisano N redaka, M meceva". Za Australian Open termin opet treba pomaknuti. Testovi
926 + 279 OK; `rules_hash` netaknut.

## 2026-10-25 11:49 — Revizija Lyon/Bruxelles/Almaty provedena: vijesti (detektor v2, panel), analiza gubitka, K13b/K18b; predviđanje i odabir tiketa NEPROMIJENJENI

**Povod:** revizija 25.10.2026 (`revizije/2026-10-25/REVIZIJA_2026-10-25.md`, skeptik SUMNJIVO —
ispravljeno prije upisa). Korisnik: "provedi sve što smatraš korisnim … commitaj i pushaj".

**Što je promijenjeno:**
- **Vijesti — strogi detektor ozljeda v2** (`agent/player_news.strict_injury`): riječ o tijelu
  ≤ 4 riječi od prezimena; odustajanje samo iza prezimena; "retire" samo uz riječ meča, nikad uz
  umirovljenje karijere; bez kladionica. Bilježi se UZ stari (`inj2`, `injury_n2`, `inj_v: 2`
  unutar `p*_gnews`), od prvog runa 26.10.2026. Stari `inj`/`injury_n` (K13) netaknut.
- **Dnevni listić — panel vijesti:** ESPN/BBC dohvat maknut (izmjereno 33% točnih i svježih;
  "Fils" je pogađao "Monfils"). Panel čita već spremljene Google News naslove i prikazuje samo
  "priče" i stvarne ozljede iz zadnja 3 dana (`player_news.display_items`). Na tjednu 19.–25.10.:
  50 naslova za 30 od 154 igrača, od toga 3 ozljede.
- **Analiza gubitka** (`agent/feedback_analyzer.py`): brojke pojaseva kvote maknute iz statičke
  tablice (proturječile su živim brojkama; ostaju nazivi i uputa da se citira samo živa brojka iz
  MATCH FACTS); "pojas nije faktor koji smo pogriješili"; novi blok ALREADY MEASURED (13–14 od 17
  "Worth measuring" prijedloga bilo je već izmjereno); K18 redak osvježen; bez statistike meča
  model dobiva izričito "NOT AVAILABLE" i zabranu nagađanja.
- **Mjerila** (`scripts/measure_candidates.py`): K13b i K18b (pragovi u DI zapisani 25.10. 11:46,
  prije podataka); presuda "prvih N" po stabilnom poretku (datum, vrijeme analize); uz K18 i K10
  ispisuje se odluka.
- **K18 i K10 okinuti, NE uvode se** (odluka po preporuci; oba nalaza su isti tjedan).
- `.claude/skills/mjerenje`: pravilo poretka za "prvih N" i vrijeme u docstringu samo iz `date`.

**Što NIJE mijenjano:** prompt predviđanja (era hard **bccf4742**, clay 84792fca, grass b22b1375),
težine (v18), prag 63, tiket 3–6 / 4–50, Nose, Intuicija. P6 (forma × kvaliteta i umor više nisu
potvrda) čeka zimsku pauzu — sada bi nova era resetirala mjerenja koja teku (K22, K24, K5/K10), a
izmjerene koristi nema. Testovi: 926 + 271 OK (19 novih).

**Ishod:** K13b i K18b čekaju prve podatke (0/30). Pazi: prvi run s detektorom v2 je 26.10.; ako
Google News ne odgovori, zapis je `{"error"}` kao i dosad.

## 2026-10-18 17:34 — Prelazak modela na TML servis/povrat (12 mj.) IZMJEREN i NIJE UVEDEN; implementacija na grani; novi kandidat K25 (samo glavni ždrijeb)

**Povod:** korisnik je odobrio novu eru i prelazak na TML zadnjih 12 mjeseci, uz jedan plaćeni
probni poziv, ali "ako rezultati i provjere opravdavaju promjenu". Kriteriji zapisani prije
računanja: `revizije/2026-10-18/PRAGOVI_C_TML_PROMPT_2026-10-18.md` (16:25).

**Što je napravljeno:** cijela nova era (881d89f8) — servis/povrat iz TML-a 12 mj. povučeno prema
karijeri (K = 1.500), izmjereni hold, pragovi preslikani po kvantilima (zemlja 4,5pp), pričuva,
scouting bez starih brojki, testovi — i jedan plaćeni probni poziv (prošao: valjan JSON, 2.299 /
4.000 tokena, brojke 12 mj.). Sve je sačuvano na lokalnoj grani **`tml-era-881d89f8`**
(commit 54590fb); u `master` nije ušlo ništa od toga.

**Zašto NIJE uvedeno (izmjereno):**
- po slovu kriterija čistih 12 mj. je LOŠIJE od karijere na 2024–26 (log-gubitak 0,6593 naspram
  0,6529) → "prelazak se ne radi". Mješavina je odabrana po tumačenju, bez vlastitog praga;
- skeptik PADA: mješavina naspram karijere na 2024–26 +0,0028 [−0,0015, +0,0068] — u šumu; po
  godinama +0,009 / +0,011 / +0,008 / +0,005 / −0,005 (2026.);
- uzrok: kad bar jedan igrač ima > 50% servisnih poena iz Challengera/kvalifikacija (48,5%
  mečeva, ~45% naših), mješavina je lošija od karijere (−0,020 u 2025–26). Postotci protiv
  slabijih protivnika nisu usporedivi s Tourom;
- na istim mečevima (437) 58,3% → 59,3%: šum.
Provjera kritičara ponovljena istim skriptama (`revizije/2026-10-18/skripte/skeptik_tml/`).

**Novi kandidat K25 (DI):** TML samo glavnog ždrijeba, 12 mj. povučeno prema karijeri glavnog
ždrijeba. Na viđenim podacima bolje svake godine (+0,013 do +0,019, i 2026.), ali to je naknadni
rez — prag za potvrdu zapisan 17:34 prije gledanja: test A na godinama 2010–2019 (odmah, besplatno)
i test B na budućim mečevima (n ≥ 700, ~prosinac). Tek kad oba prođu → prijedlog nove ere.

**Nose:** dodatak 16:53 (Nose na mješavini) POVUČEN prije ijednog podatka; Nose ostaje na TML-u
12 mj. (15:47), uz napomenu da su ti ulazi na 2024–26 slabiji od karijere (`nose_karijera` se
bilježi usporedno).

*Era bccf4742, odabir, tiket i Nose nepromijenjeni.* Testovi na `master`: 907 + 271 prolaze.

---

## 2026-10-18 15:47 — TML forma 12 mj. prati se uz RapidAPI; Nose uživo na TML ulazima; prompt nepromijenjen

Korisnik (18.10.): "može, napravi, pratit ćemo i jedno i drugo". Uz to je prenio prijedlog
drugog modela: ne mijenjati izvor za model prije provjere pokrivenosti, usporedivosti, svježine
i pričuve. Provjere su napravljene (`revizije/2026-10-18/skripte/b_tml_provjera.py`):
- pokrivenost: 99–100% igrača i mečeva od 01.08. (nakon boljeg uparivanja imena: Munar, Merida,
  Bu);
- usporedivost: servis +1,0pp (r 0,83), povrat −4,5pp (r 0,81) naspram RapidAPI-ja, odnosno
  −2,2pp naspram ponderiranog RapidAPI povrata;
- svježina: tablica do 18.10. (uključuje cijeli Šangaj), zadnji meč igrača medijan 7–8 dana;
- pričuva: bez TML-a za oba igrača ostaje RapidAPI karijera, uz oznaku izvora.

**Što je napravljeno:**
- `scripts/update_tml_form.py` gradi `config/tml_forma_12m.json` (788 igrača): glavni ždrijeb,
  Challengeri, kvalifikacije i turniri u tijeku, 365 dana. Pokvarene vrijednosti i duplikati
  turnira u tijeku se preskaču.
- `daily_ticket.yml` je osvježava prije svakog runa (`continue-on-error`; pričuva je spremljena
  datoteka).
- `agent/tml_forma.py` čita tablicu (uparivanje imena, prag 300 + 300 poena).
- `run_daily` nakon tiketa bilježi `p1_tml12` / `p2_tml12` uz RapidAPI vrijednosti.
- Nose koristi TML kad ga imaju oba igrača (prosjek povrata 0,3762, isto kao na povijesti), a
  karijernu varijantu bilježi usporedno (`nose_karijera`, ne ulazi u K24).

**Zašto prompt NIJE prebačen:** pravila u promptu imaju apsolutne pragove podešene na napuhanu
RapidAPI skalu (npr. povrat "oko 42%"). Zamjena brojki bez novog podešavanja pomaknula bi
ponašanje neizmjereno (upozorenje zapisano 07.08.2026 uz kvar povrata), a izmjena teksta traži novu eru i
jedan živi plaćeni poziv. To je zasebna odluka; podaci za nju se od danas skupljaju.

*Era bccf4742 nepromijenjena; odabir i tiket nepromijenjeni.* Testovi: odjeljak 53 (14 provjera).

---

## 2026-10-18 15:46 — Povijesni podaci osvježeni (tennis-data 2026 do 06.10., TML do 14.10.), Intuicija prior, K21/K23 međustanje

- *Što:*
  - Korisnik je ručno skinuo novi `.cache/tennis-data/2026.xlsx` (do 06.10.2026; Pinnacle nakon
    13.09. nema, pa vrijedi prosjek kladionica).
  - TML (stats.tennismylife.org) preuzet svjež; stare datoteke su u
    `.cache/prije_osvjezavanja_2026-10-18/`.
  - LAB obnovljen (`lab_data.py`, `lab_features.py`): 12.472 meča s cijenom, 99,7% spojeno.
  - Intuicija prior ponovno naučen po zapisanom postupku (`scripts/intuicija_prior.py`): 12.434
    meča, λ = 1000, r +0,034 (bilo +0,036). Pomak je neznatan; kapija K20 nedirnuta.
- *K21:* `r_lab2.py --od=2026-09-14`, 112 novih mečeva, uvjet n = 9 od 150 → ČEKA.
- *K23:* `r_lab3.py --od=2026-09-14`, nova opcija koja mjeri samo mečeve od datuma. S1 n = 4,
  dubina 4+ n = 1 → ČEKA (2027.).
- *Ne mijenja:* prompt, odabir, tiket.

---

## 2026-10-18 12:55 — Revizija Šangaja, drugi dio: Nose u sjeni, bonus za konsenzus van, analiza gubitka popravljena, scouting (1 tekst + rangovi)

Izvještaj: `revizije/2026-10-18/REVIZIJA_B_2026-10-18.md`; pragovi zapisani prije računanja:
`revizije/2026-10-18/PRAGOVI_B_2026-10-18.md` (12:20; NAKNADNO 12:22 i 12:52). Korisnik je
odobrio opcije 1a, 2a i 3a ("kreni"). **Prompt predikcije NIJE diran — era ostaje `bccf4742`;
težine ostaju v18; prag 63, 3–6 noga i kvota 4–50 nepromijenjeni.**

**1. Bonus za konsenzus kladionica UGAŠEN (`ticket_builder._CONSENSUS_GAP_BONUS` 4.0 → 0.0).**
- *Što:* kod (`_consensus_gap_pp`, zbrajanje u `_score_combo`) ostaje; stara vrijednost je u
  `_CONSENSUS_GAP_BONUS_DO_18_10`, pa je povratak jedna konstanta. Signal se i dalje bilježi i
  mjeri (`measure_candidates.py`, KONS "UKLONJEN 18.10. (prati se)").
- *Zašto:* nalaz s Cincinnatija/US Opena (+10,5pp, n=61) na novim podacima se nije ponovio: od
  08.09. gap ≥ +1pp n=40, −0,4pp ±13,9. Kriterij od 08.09. ("ispod nule → maknuti") ispunjen je
  po slovu skripte.
- *Očekivani učinak:* ~nula (Odds API ne pokriva ATP 250). Simulacija od 08.09. (ispravak
  15:06: prag po datumu, 60 do 04.10.): bonus je promijenio kombinaciju u 3 od 9 dana i gurao
  prema duljim tiketima (3,8 naspram 3,4 noge); očekivani povrat −18,4% s njim, −17,1% bez. *Rizik:* ako je signal ipak stvaran, gubimo ~+4
  boda prednosti za rijetke Masters/GS kombinacije. *Praćenje:* KONS u `measure_candidates.py`;
  ponovni test samo uz prag zapisan unaprijed.

**2. Analiza gubitka (`feedback_analyzer._LOSS_BASE_RATES` i uputa) — kvar popravljen.**
- *Što:* tri zastarjela retka ispravljena, ne obrisana: ATP pobjede u sezoni → ZATVORENO 27.09.
  (+0,0pp na 11.139, novi mečevi r=+0,03); konsenzus → NIJE POTVRĐEN, bonus maknut 18.10.; hard
  ATP 250 → nepotvrđen kandidat (K18) s današnjim brojkama. Oznaka [SIGNAL CONFIRMED] i ostale
  zamijenjene s ČETIRI odvojena pojma po faktoru: (a) vidljivo prije meča, (b) naš zapis
  pobjede/porazi u istom uzorku, (c) prediktivna vrijednost (kapija izvan uzorka — jedina koja
  smije opravdati izmjenu; danas je nema nijedan faktor), (d) što se dogodilo u ovom meču.
- *Zašto:* stara oznaka "CONFIRMED" značila je samo povezanost u istim mečevima; od 27.09.
  dodijeljena je 6 puta bez ijedne potvrde, a 11 od 30 analiza spominjalo je ATP pobjede (5 kao
  izmjenu modela) zbog retka "the only one".
- *Ishod/praćenje:* ne dira predikciju ni eru (automatsko mijenjanje težina je ugašeno od
  05.08.). Prve nove analize gubitka (od 19.10.) provjeriti: ima li još prijedloga izmjene bez
  [GATE PASSED].

**3. Nose u sjeni (`agent/nose.py`, novi modul; `run_daily.py`; `pages/1_Dnevni_Listic.py`).**
- *Što:* četiri odvojene procjene po meču — Pick Quality (vlastita vjerojatnost + pouzdanost),
  Mine Risk (M1–M5), Upset Value (U1–U4), Ticket Suitability (UKLJUČI / UZ UPOZORENJE /
  IZBJEGAVAJ = NO PICK). Faza A čita samo teniska polja snapshota (nikad kvotu, konsenzus ni
  Intuiciju — test to provjerava), zamrzne se SHA-256 sažetkom, tek onda faza B uspoređuje s
  devigiranom cijenom. Računa se NAKON slaganja tiketa (kao Intuicija) i upisuje samo u
  `context_snapshot["nose"]` (oznaka `nose-v1`; `context_version` ostaje 23). Prikaz na Dnevnom
  listiću uz "u sjeni, nepotvrđeno" i razinu dokaza uz svako upozorenje.
- *Parametri:* W_ELO = 0,80 (procijenjeno na LAB P1 2022–23 prema ishodu); prosjek povrata na
  skali izvora 0,414; svi pragovi M/U iz PRAGOVI_B (U4 0,50, ispravak skale 12:22 prije računanja).
- *Zašto u sjeni:* LAB P2 (2024–26, neviđeno): kad Nose daje strani 5pp+ više od cijene, ta
  strana prolazi −2,3pp [−3,8, −0,8] — u pravu je bila cijena; kombinacije mina (N5 −1,0pp) i
  autsajdera (N6 −2,6pp) pale. Na našim analizama (razvojni uzorak) IZBJEGAVAJ −8,8pp ±13,5
  (n=50) — smjer hipoteze, nije dokaz.
- *Kapija K24* (DECISION_INPUTS): G1 mina, G2 vrijednost na protivniku, G3 vlastita procjena;
  probir n=60, odluka n=150 (G3 n=300). U odabir tek uz prolaz i korisnikovo odobrenje.
- *Rizik:* nula za pickove (ne čita ga ništa u odabiru). Rizik je čitateljski: upozorenje bez
  dokaza može navesti na ručni izbor — zato uz svaki "miris" stoji povijesna razina dokaza.

**4. Sažetak dana bez tiketa (B4, samo prikaz).** `build_analysis_only_ticket(..., reason)`:
"no_combo" kad mečeva ima, ali nijedna kombinacija ne prođe pravila (najčešće prag 63);
"too_few" kad mečeva nema dovoljno. Stranica Dnevni listić više ne tvrdi da je razlog uvijek
premalo mečeva.

**5. Scouting top 150 (Supabase `player_scouting` + Excel), korisnikova opcija 2a.**
- *Što:* po pravilu S (PRAGOVI_B 12:20, uz stroži uvjet NAKNADNO 12:52) jedina tekstualna
  izmjena: Atmane, uz "strong return" dodana oznaka "[18.10.2026 check: 'strong returner' NOT
  supported - return points won 31.1% (median 35.6%) ...]" (TML 365 d, 41 meč; i naš RapidAPI
  zapis od 06.09. kaže 19. percentil). Đokovićeva izmjena iz 12:50 povučena u 12:52 (0,9pp ispod
  medijana, unutar 1 standardne pogreške, izvori proturječni). Rang osvježen kod 66 igrača iz
  ATP singl liste koju bilježi dnevni run (rang kod ne čita). Razine pouzdanosti i datumi
  profila NISU mijenjani. Excel ima nove listove "Dokazi 18.10.2026" (statistika / rezultati
  Tokio-Peking-Šangaj / procjena stila — odvojeno) i "Promjene 18.10.2026".
- *Povratak:* `python revizije/2026-10-18/skripte/b_scouting_vrati.py --vrati` (kopija svih 150
  redaka i starog Excela u `revizije/2026-10-18/scouting/`).
- *Usput izmjereno (kvaliteta ulaza, nije izmjena):* RapidAPI povrat koji model vidi je +5,7pp
  iznad TML-a za zadnjih 365 dana (87 igrača; 10.–90. pct +3,5 do +8,0; servis −1,0pp).
  **Kritičar (15:04):** to NIJE sezona 2026. `get_player_stats` ne šalje sezonu, vrijednosti se
  kroz ~54 dana ne miču (medijan 0,1pp na 90 igrača), a poklapaju se s TML KARIJEROM (servis
  r=0,94). Rastav 5,6pp: +2,3 je naš neponderirani prosjek povrata (`data_fetcher.py`, poznato),
  ~0,9 prozor, ~0,6 razina, ~2,4 neobjašnjeno. Đoković: ponderirani 41,9 = TML karijera 41,8,
  zadnjih 365 dana 35,6. **Model dakle vidi karijerni servis/povrat kao da je sadašnji.**
  Prijedlog (ne proveden): izvor servisa/povrata za prompt i Nose prebaciti na TML 365 dana.

**5a. Kritičar (skeptik, 18.10. 15:04, presuda SUMNJIVO) — što je ispravljeno.**
- B4b uz kontrolu pojasa cijene +0,4pp [−0,9, +1,7] → nije trag K22 (LAB r(ELO jaz) +0,00).
- M2 nije monoton po pragu → u Noseu označen kao šum.
- Točno pravilo IZBJEGAVAJ na povijesti +1,3pp uz pojas (n=1.824) → nema potpore za minu.
- Kapija K24: presuda se zamrzava na prvih 60 / 150 / 300 i traži kontrolu pojasa (PRAGOVI_B
  NAKNADNO 15:05, prije ijednog podatka).
- Simulacija tiketa: prag po datumu (V0 sada 4/13 isto, 5/13 djelomično).
- Definicije Nosea nisu mijenjane.

**6. Mjerenja (`scripts/measure_candidates.py`):** dodani K22 (ELO i servis+povrat, 150 hard
pickova od 19.10.), K24 (Nose, pravilo u `nose.gate_status`) i L4 (upozorenje AI recenzenta,
30 novih označenih noga).

**Testovi:** `test_cap_and_weather.py` 892 OK (novi odjeljak 52, uklj. zamrzavanje kapije K24; test "konsenzus podiže
bodovanje" prepravljen da čuva novo stanje i povratnu konstantu), `test_provisional_schedule.py`
271 OK (rječnik oznaka analize gubitka prepravljen na nova četiri pojma + 3 nove provjere).
Nijedan test nije uklonjen.

---

## 2026-10-04 19:29 — Revizija azijske turneje: ELO popravak, rang iz singl liste, prag natrag na 63, analiza gubitka; K11 zatvoren

Izvještaj: `revizije/2026-10-04/REVIZIJA_2026-10-04.md`. Sve izmjene korisnik je odobrio
04.10.2026 (točke 1, 2, 4, 5; točku 3 prepustio meni). **Prompt predikcije NIJE diran — era
ostaje `bccf4742`.**

**1. ELO — dva tiha kvara (popravci, ne nalazi).**
- *Što:* `find_player_elo` uspoređuje CIJELE riječi imena bez obzira na redoslijed; prezime mora
  biti cijela riječ, a prvo slovo imena nikad ne odlučuje samo. `get_elo_cache` čita sve stranice
  (PostgREST reže na 1.000 redaka), normalizira ime i uzima NOVIJI zapis. Iz `elo_cache`
  obrisano 546 starih NBSP duplikata (sigurnosna kopija svih 1.138 redaka:
  `.cache/rev_2026-10-04/elo_cache_backup_2026-10-04.json`). Nova zaštita
  `data_fetcher.elo_implausible`: rang ≤ 100 a ukupni ELO < 1.550 → `run_daily` preskače meč
  (isto kao bez ELO-a). 10 analiza s Munarovim krivim ELO-om označeno `elo_suspect` u
  `context_snapshot`; `measure_candidates.py` ih preskače.
- *Zašto:* "Jaume Antoni Munar Clar" je u svih 10 analiza dobivao ELO "jay clarke" (1421/1397
  umjesto 1767/1748). Model je pisao o "ELO jazu 250–330 bodova" i u svih 7 riješenih mečeva
  igrao protiv Munara: 2–5, uključujući Fritz, Faria i Jacquet u Tokiju. Uz to je 535 od 546
  igrača čitalo stari ELO od 29.08. (osvježavanje 04.10. nije djelovalo).
- *Ishod:* usporedba na svih 332 igrača (`revizije/2026-10-04/skripte/r_elo_compare.py`): novo
  podudaranje mijenja SAMO 3 igrača, sva tri ispravka (Munar → jaume munar; Francisco Rocha i
  Sander Jong više ne dobivaju ELO Henriquea Roche / Jespera de Jonga). Svježi keš mijenja ELO
  268 igrača (medijan 19 bodova). Zaštita na podacima hvata samo Munara (0 lažnih na 103 igrača).

**2. Rang iz ATP singl liste (popravak).**
- *Što:* `run_daily._rank_of` — prvi izvor je `/atp/ranking/singles` (proširen na 500 igrača,
  +3 poziva po runu), profil igrača samo rezerva. Ista funkcija puni snapshot i zaštitu ELO-a.
- *Zašto:* profil je 24.–28.09. upisivao tuđi rang (Royer 548 umjesto 75, Bellucci 649/95,
  Atmane 836/92, Basilashvili 22/145, Vacherot 568/21), a 04.10. za Vacherota rang 18 uz 54 boda.
  Dva živa RapidAPI poziva 04.10. (korisnik odobrio): singl lista je točna (Vacherot 18,
  Etcheverry 30, Munar 64, Jacquet 86).

**3. Prag tiketa 60 → 63 (`TICKET_CONFIG["min_confidence"]`).**
- *Zašto:* K1 pravilo zapisano 08.09. ("60–63 ispod nule uz n ≥ 25 → natrag na 63"). Peking +
  Tokio (prvi turniri cijeli u eri bccf4742): 60–63 −17,9pp (n=26), ≥63 +12,2pp (n=17); od
  08.09. 60–63 −7,5pp (n=54). Uz to kazna 65–68 opet radi ono za što je uvedena (uz prag 60
  spušteni pickovi su opet prolazili na tiket: od 08.09. 7 nogu, −8,3pp).
- *Ograda (skeptik):* ista skupina bila je +3,1pp (30.08.) i +9,3pp (US Open) — okretanje je
  obrazac šuma, a pouzdanost ne nosi informaciju (r = −0,044, n=466). Prag mijenja UČESTALOST
  tiketa, ne edge: uz 3–6 parova i kvotu ≥ 4,0 tiket je moguć u ~4 od 17 dana (prag 60: 11).
- *Ishod:* pratiti broj dana bez tiketa i ROI tiketa; K1 se kao nalaz više ne tretira potvrđenim.

**4. Prompt analize gubitka (`feedback_analyzer`, ne dira predikciju ni eru).**
- R16/QF premješten među PALE nalaze (na ručnim rundama −1,5pp n=31, bolji od ostalih rundi);
  uz pojaseve cijene "DESCRIPTIVE ONLY, NOT A CONFIRMED RULE"; u činjenice meča dodana razina
  turnira; prag tiketa ispisuje se po datumu meča (63 / 60 od 08.09. / 63 od 05.10.).
- *Zašto:* 3 od 8 analiza gubitaka od 26.09. zvalo je R16/QF "[SIGNAL CONFIRMED]", jedna i pojas
  1,43–1,60; Fritz u Tokiju (ATP 500) opisan je kao "ATP 250".

**5. K11 zatvoren** (točku 3 korisnik prepustio meni): u zadanom roku R16+QF −1,5pp (n=31), bolji
od ostalih rundi; bez Munar analiza +1,2pp (n=29). Povijest: tržište u R16/QF nema rupu.

**Testovi:** odjeljak 51 u `test_cap_and_weather.py` (+28), revidirani testovi praga u oba paketa;
oba paketa prolaze.

---

## 2026-09-27 12:49 — Intuicija: kapija K20 na DVIJE provjere (150 pa 300); mail 15.11. i 15.01.

Korisnikova odluka prije ijedne zapisane procjene. Kriterij isti, uz manji uzorak jači dokaz
(r ≥ max(0,12; 1,96/√n): 150 → 0,16, 300 → 0,12). Pravilo na jednom mjestu
(`agent.intuicija.gate_status`); mail sa stanjem `scripts/intuicija_status_email.py` +
`.github/workflows/intuicija_status.yml` (cron 15.11. i 15.01., skripta sama provjerava datum).
Bez dnevnog maila (korisnik ne želi). Testovi: odjeljak 50 (+6). Model i tiket nepromijenjeni.

---

## 2026-09-27 12:34 — "INTUICIJA": naučeni signal u sjeni (K20); izbor tiketa i prompt NEPROMIJENJENI

**Povod:** korisnikova želja za "intuicijskom varijablom" koja se kroz vrijeme razvija i
prepoznaje dobar rizik (npr. autsajdera).

**Što je:** `agent/intuicija.py` — logistička regresija s pomakom (polazi od devigirane SuperSport
cijene, uči samo odstupanje), L2 kazna izabrana vremenskim rezom (novijih 30% provjerava); ako
nijedna jačina nije bolja od čiste cijene, sloj šuti. Prior iz povijesnog laboratorija
(`scripts/intuicija_prior.py` → `config/intuicija_prior.json`, samo koeficijenti; 12.322 meča,
r na neviđenim +0,036) + naš sloj naučen iznova u svakom dnevnom runu na svim riješenim analizama.
Ocjenjuje obje strane (normalizirano), zastavica kad bi uzela autsajdera kojeg Claude nije odabrao.

**Gdje djeluje:** `agent/run_daily.py`, blok "INTUICIJA U SJENI" — NAKON slaganja tiketa, prije
spremanja; upis u `context_snapshot["intuicija"]` (uz v23, isti prvi run kao vijesti). Greška je
glasna i zapisuje se, run ide dalje. Kapija K20 (DECISION_INPUTS), mjerenje u
`scripts/measure_candidates.py` (K20) i `scripts/intuicija_report.py`.

**Ishod pri uvođenju:** naš sloj (480 analiza) aktivan; "kako bi prošla" mjesec po mjesec r = +0,013
[−0,125, +0,151] — vještina nije dokazana; zato samo sjena.

**Dva popravka nađena testom prije uvođenja:** (1) procjene dviju strana nisu se zbrajale u 1
(Safiullin–Bu: obje negativne) → normalizacija para; (2) centriranje osobina bez presjecišta
dijelilo je učinak na pola (sintetika: +0,8 logit naučeno kao +0,4) → samo skaliranje.
Testovi: `test_cap_and_weather.py` odjeljak 50 (14 provjera). `rules_hash` nepromijenjen (bccf4742).

---

## 2026-09-27 12:17 — NOVA ERA bccf4742 (hard; clay 84792fca, grass b22b1375): domaći teren i
## statistika s turnira van odlučivanja; K15/K16/K3 zatvoreni, K5 prag n≥100 — korisnik odobrio

**Povod:** povijesni laboratorij (unos ispod, 11:59). Korisnik je prihvatio preporuke 1-3 i
odbio 4: **tiket ostaje 3-6 parova i ukupna kvota 4-50** (`TICKET_CONFIG` nije diran).

**Prompt (`agent/predictor.py`, komentar "IZMJENA PROMPTA (27.09.2026 12:13"):**
- pravilo o domaćem terenu (grass 11, clay 7, hard 11) → jedna rečenica "već je u cijeni, ne
  prilagođavaj"; brojevi pravila ostaju. Mjereno: domaći igrači −1,4pp naspram cijene
  (2.775 meča, obje polovice −); naši pickovi s protivnikom-domaćim +7,5pp (K2).
- uputa o statistici s ovog turnira ("na dubini 3+ vrijedi nekoliko bodova") → samo opis;
  r = +0,004 na 970 meča dubine 3+ → izlazi po vlastitom pragu K12. Podaci ostaju u promptu.
- iz naslova maknuti datumi i povod ("added 2026-08-04", "user's explicit instruction"...),
  "THE SINGLE MOST IMPORTANT INSTRUCTION" i "CRITICAL"; hard pravilo 2 bez relativne povijesti.
- NIJE dirano: sadržaj ostalih pravila, kapice, stupnjevanje "ispod 63%" za slabe podatke,
  težine, JSON primjer. Ništa novo nije dodano. Prompt kraći za 3.580 znakova.

**Recenzent tiketa (`agent/ticket_builder._review_ticket`):** maknut "FLAG: ... OPPONENT plays in
his own country (home crowd)" — ista politika, isti dan (inače bi živjela na drugom mjestu).

**Registar:** K2 proveden; K12 izašao iz odlučivanja; K15, K16, K3 zatvoreni; K5 prag n ≥ 100
(`scripts/measure_candidates.py`); K1 premjeriti nakon prvog turnira u eri bccf4742.

**Provjera:** oba testna paketa prolaze (era u testovima bccf4742; testovi koji su zaključavali
stari tekst K12 i naslov WIND prepisani na novo ponašanje). Jedan živi poziv (Damm–Hurkacz,
spremljeni podaci): valjan JSON iz prvog pokušaja, pet odjeljaka, 1.026 izlaznih tokena
(strop 4.000), fiksni dio prompta 8.207 tokena, domaći teren se ne spominje.

**Posljedica:** nova era reže korpus za mjerenja koja ovise o tekstu prompta (K1, K5, K8-K11);
`context_version` ostaje 23 (izmjena je u predlošku, ne u obliku snapshota).

---

## 2026-09-27 11:59 — POVIJESNI LABORATORIJ (12.324 meča) + vijesti po igraču (snapshot v23);
## prompt, odabir tiketa i era NEPROMIJENJENI (rules_hash i dalje 9696c4ee)

**Povod:** korisnik je skinuo tennis-data.co.uk 2022–2026 i tražio da se analizira sve s našim
podacima; uz to "implementiraj sve korisno iz pregleda alata" (27.09.2026).

**1. Povijesni laboratorij — samo mjerenje, ništa u modelu.** tennis-data (kvote pred početak
meča: Pinnacle do ~rujna 2025, inače prosjek kladionica) + TML (runde, statistika, povijest;
spojeno 99,7%). Pragovi zapisani prije računanja (`revizije/2026-09-27/PRAGOVI_POVIJESNI_LAB.md`,
11:33). Ishod: **nijedan od 10 kandidata ne tuče tržište** (K15 +0,0pp na 11.139 mečeva,
povijest na turniru +0,2pp na 6.198, zajednički protivnik +0,2pp na 10.661, K12 r=+0,004...).
Tržište NEMA rupu 1,35–1,60 (1,35–1,43 čak +3,7pp); Bo5 favoriti 1,30–1,50 +4,3pp (suprotno
K3). Naši pickovi naspram zatvorne cijene: edge +1,5pp [−2,9, +5,9], EV po SuperSport kvoti
−5,3%, noge pravih tiketa −3,1%. Konsenzus: edge ≈ gap, ROI tek u gap ≥ +2pp oko nule.
Puno: `revizije/2026-09-27/POVIJESNI_LAB_2026-09-27.md`; tablica u `DECISION_INPUTS.md`
("POVIJESNA PREDPROVJERA 27.09.2026"). Statusi kandidata NISU mijenjani — preporuke čekaju
korisnika. Zamka u TML-u nađena usput: za 2026. `tourney_date` je datum meča (74% turnira).

**2. Vijesti po igraču (Google News) — `context_version` 22 -> 23.** Novi modul
`agent/player_news.py`; `agent/run_daily.py` puni `gnews` za oba igrača; `agent/predictor.py`
bilježi `p1_gnews`/`p2_gnews`. Samo za mjerenje K13 (novi prag u DI). Model ih NE vidi: ključ
je `gnews`, prompt čita samo `news` — `rules_hash` provjereno nepromijenjen (9696c4ee).
Neuspjeh dohvata je `{"error": ...}`, ne prazno, i ne ruši run; ~1,2 s po igraču, keš po runu.
Testovi: `test_cap_and_weather.py` odjeljak 49 (10 provjera); verzija u oba paketa na 23.

**3. Pregled prompta prema Claudeovim uputama — samo izvještaj**
(`revizije/2026-09-27/PROMPT_AUDIT_2026-09-27.md`): pravilo 11 (domaći) i uputa o statistici s
turnira proturječe mjerenjima; prag 63% zastario na dva mjesta (kod: 60); povijest i CAPS
naglasci u tekstu prompta. Predložena izmjena NIJE primijenjena (nova era = korisnikova odluka).

**4. Radni tijek (izvan modela):** `CLAUDE.md`, skillovi `/oblikuj`, `/mjerenje` (sa
`scripts/snaga.py`), `/kraj-sesije`, subagent `skeptik` (`.claude/`).

---

## 2026-09-26 21:27 — ČIŠĆENJE PROMPTA: izmjereno kriva pravila van, odjeljci 4+5 spojeni;
## nova era d7e45052 (hard), korisnik odobrio

**Povod:** korisnikovo pitanje trebaju li odjeljci analize (rating / serve / form / matchup /
povijest / own read) ostati. Pročitano svih 55 analiza sa 6 odjeljaka od 06.09. do 26.09.

**Što je nađeno:**
- Odjeljci nisu šest varijabli nego mjesto gdje model provodi pravila i zbraja kazne u pp
  (Cerundolo–Zhou: 66 −4 R15 −3 domaći −2 "kasna runda" za prvo kolo −2 scouting −1 povijest).
- Udio teksta: own read 25,3%, matchup 20,6%, servis 17,2%, povijest 17,1%, forma 10,1%,
  rating 9,7% (prosjek 3.458 znakova po analizi).
- Model se poziva na: pravilo 16 u 65% analiza, 13 u 42%, 4 u 24%, 15 u 55%, domaći teren
  27%; povijest turnira kao usmjeren argument 58% (5x "strongest single variable"); blok o
  kasnim rundama 31%; vrijeme 85%.
- Prompt je govorio o pragu 63%, a kod od 08.09. pušta od 60. U 18 analiza model je napisao
  da pick ne ide na tiket; 12 ih je imalo 60+; od 9 nogu na tri prava tiketa (23./24./26.09.)
  5 je model sam nazvao coin-flipom ili "ispod praga".
- Međustanja kandidata izvan uzorka (od 08.09., n=27): K8 drži smjer (odjeljak povijesti s
  podatkom −8,0pp n=18, bez podatka −1,9pp n=9; prije 08.09. −7,3 / +4,7pp); K9 okrenuo
  predznak (dulji own read u pobjedama +144 znaka, r uz kontrolu cijene +0,36); K2
  protivnik-domaćin n=9, +0,7pp.
- Težine (hard v18) model ne koristi ni u jednoj od 55 analiza — ne diraju se.

**Što je promijenjeno (samo tekst prompta, `agent/predictor.py`):**
- maknut blok "TOURNAMENT HISTORY — THE STRONGEST SINGLE VARIABLE WE HAVE" → kratki blok
  "DESCRIPTION ONLY" (pao dvaput izvan uzorka: US Open r=−0,15, rujan r=−0,06);
- maknuta hard pravila 4 (tiebreak lottery), 13 (serve-dominant opponent cap) i 16
  (converged serve) — mjereno 26.08. u krivom smjeru, nikad potvrđena;
- maknut blok "LATE-ROUND PRICING DISCIPLINE" (brojke s 42,6% krivih oznaka rundi; SF/F
  poslije izmjeren pozitivno) i blok "WHEN A BIG UNDERDOG IS A LEGITIMATE PICK" (poticao
  ono što kod kažnjava); u blok o tržišnom autsajderu dodana rečenica da rezultat na podlozi,
  tie-break zapis, odmor i stil NISU razlog za odmak od cijene;
- sve rečenice o pragu/selekciji ("min 63%", "selection drops it", "Only 63%+ enters
  tickets") zamijenjene uputom da selekcija nije posao modela; zastarjele ograde u
  pravilima 1 (Fery veto) i 3 (zona 1,43-1,90) maknute;
- `key_factors` s 6 na 5 odjeljaka: 4. Matchup & conditions + 5. Tournament history →
  "4. Context"; own read je sada 5.; odjeljci 1-4 kratki. Odjeljak 2 kaže da tie-break i
  odlučujući setovi nisu argumenti; pravilo 2 i njegovi pragovi servisa ostaju.

**Namjerno nije dirano:** pravilo 11 (čeka K2), pravilo 2, težine, clay i grass pravila (van
sezone; imaju svoje rečenice o 63 — pregledati prije 2027.), ništa novo nije dodano u prompt.

**Provjera:** oba testna paketa prolaze (prilagođene provjere oznaka odjeljaka i bloka
povijesti; prag "fiksni dio 3x veći" spušten na 2x jer je fiksni dio pao s 42.228 na 32.690
znakova). Živi poziv na zapisu Damm–Hurkacz: 5 odjeljaka, ispravan JSON, keš 8.936 tokena,
odgovor 798 tokena; isti meč jutros je u prozi tvrdio "pravilo 4 veže na 62" i izbacio 68.

**Tajming:** era `bce5693b` imala je 0 analiza, pa rez korpusa nije nastao.
`rules_hash` hard **bce5693b → d7e45052 → 9696c4ee** (21:40: JSON primjer za `applied_caps` još je
navodio "rule 16" — zamijenjen s pravilom 12; d7e45052 nije imala nijednu analizu).

**Što premjeriti:** raspodjela pouzdanosti će se pomaknuti (cap-ovi su gurali dobre pickove
u 60-62). Nakon prvog dovršenog turnira u eri d7e45052 ponovno izmjeriti K1 (prag 60) i
kaznu za pojas 65-68.

---

## 2026-09-26 20:46 — DUBINSKA REVIZIJA + IMPLEMENTACIJA: kazna za autsajdera radi i bez
## konsenzusa; analiza gubitka dobiva činjenice; noge tiketa se više ne gube; nova era bce5693b

Korisnikov zahtjev: potpuna revizija Grass/Hard/Clay modela, sve analize gubitaka, tri nove
ideje, Historical Match-Up Context, scouting — pa "sve implementiraj što si predložio i što
misliš da će pomoći". Puni izvještaj s brojkama: `revizije/2026-09-26/REVIZIJA_2026-09-26.md`,
prilog (svaki gubitak i dobitak klasificiran) `revizije/2026-09-26/Revizija_2026-09-26_prilog.xlsx`,
skripte analize `revizije/2026-09-26/skripte/`.

`rules_hash` (hard) **d4f7a350 → bce5693b** (clay 8abedafa, grass eae80474). Snapshot v21 → **v22**.

### Polazna brojka

Naši pickovi su i dalje jednaki tržištu: 64,1% naspram 64,7% devigirane cijene (−0,6pp, n=451);
hard −1,0pp (n=357). Tiketi: 55 pravih, 4 dobitna, ROI −33,1% — marža pomnožena po nogama.
Nijedna era modela (12 ih je) nije statistički različita od nule.

### 1. H1 — provjera tržišnog autsajdera radi i BEZ konsenzusa (`predictor._apply_measured_penalties`)

The Odds API nema ključeve za ATP 250 (provjereno besplatnim `/sports` pozivom). Zato od 13.09.
nijedan meč nije imao `market_p`, i kazna −5pp za tržišnog autsajdera — jedino pravilo s istim
predznakom u obje ere — **tiho nije okidala nijednom**. Oba prava tiketa 23. i 24.09. imala su
upravo takvu nogu (Shimabukuro @2,00, Sonego @2,10); obje pale.
Sada: konsenzus kad postoji, inače devigirana screenshot cijena (strogo < 50%, jer su jednake
kvote 1,85/1,85 česte i takav pick nije autsajder). Izmjereno: autsajderi bez konsenzusa −4,0pp
(n=28, ROI −10,5%), s konsenzusom −10,7pp (n=20); od 06.09. 0-5. Popravak dosega postojećeg
pravila, ne novi nalaz — zato ne ide kroz kapiju. Bilježi se `source` i `market_source`.
`run_daily` od danas GLASNO ispisuje svaki turnir bez konsenzusa. U promptu je pravilo o
autsajderu dobilo jednu rečenicu: bez konsenzusa ista provjera koristi SuperSport cijenu.

### 2. H2 — analiza gubitka dobiva ČINJENICE O MEČU (`feedback_analyzer._loss_match_facts`)

Pročitano svih 23 rujanskih analiza gubitaka (20 mečeva). **15 od 20 tvrdi nešto netočno o
samom meču**: rundu (Zheng, Lehecka, Fritz — sve R32 — opisani kao "R16/QF"), kvotu izvedenu iz
NAŠE POUZDANOSTI (Alcaraz @1,24 "u pojasu 1,35-1,43") ili iz kvote protivnika (Gea @2,25,
Cerundolo @2,30, Blockx @2,35 "u rupi 1,43-1,60"), status ("Sonego nije izdan na tiket" — bio je,
na pravom tiketu od 24.09.). Uzrok u kodu: prompt nije dobivao kvotu, rundu ni status tiketa.
Popravak od 06.09. (bazne stope) zamijenio je stari oblik naknadne pameti novim: "potvrda iz tablice".
Sada kod računa i daje kao činjenice: kvotu picka i protivnika, devig cijenu, autsajder da/ne,
pojas kvote s našim izmjerenim edgeom (`utils.helpers.band_edge_context`), konsenzus ili "nije
dostupan", rundu i njezin izvor (očišćene krive oznake = NEPOZNATO), pravi tiket ili analysis-only,
predaju. Uz to "FACT DISCIPLINE" u promptu i osvježene bazne stope (n=451) s izričito označenim
PALIM nalazima. Regenerirane su sve analize gubitaka od 29.08. (stari tekstovi sačuvani u
`revizije/2026-09-26/stare_analize_gubitaka.json`). Učinak na pickove: nula.

### 3. HITNO — noge tiketa su se gubile (`ticket_builder._leg_time`, `save_ticket_matches`)

Nađeno usput, pri provjeri Dnevnog listića: **jutrošnji pravi tiket 26.09. (Hurkacz @1,37,
Vacherot @1,85, Marozsan @1,80 = 4,56) spremljen je BEZ IJEDNE NOGE.** API-jev `timeGame` bio je
prazan u svih 570 dosadašnjih nogu; od 26.09. vraća puni ISO trenutak (24 znaka), a
`ticket_matches.match_time` je VARCHAR(20). Upis je pao, fallback isto, i sve bez traga —
tiket bi zauvijek ostao "pending", a to bi se ponavljalo svaki dan. Popravljeno: sat noge je
"HH:MM" po Zagrebu (screenshot ima prednost), tekstualna polja režu se na širinu stupca, a
neuspjeli upis sada VIČE u logu. Tri noge današnjeg tiketa vraćene su iz spremljenih analiza
(umnožak kvota točno 4,5621).

### 4. H3 — ispravci podataka i zapisa

- Båstad QF 17.07. (Darderi–Borges): u bazi poraz, stvarno Darderi 7-6(9) 6-4 → ispravljeno.
- **Trinaesti tihi ključ:** `p*_aces` u zapisu bio je 0 u 410/410 redaka (čitao
  `aces_per_match`, a funkcija vraća `aces_per_game`). Sada `p*_aces_per100`.
- **Četrnaesti:** visina/težina upisivane kao 0 umjesto praznog (50/410). "Signal visine"
  r=+0,16 bio je artefakt tih nula (bez njih r=+0,004). Sada None.
- Prompt je asove zvao "Aces/match", a brojka je asovi na 100 servisnih poena — preimenovano.

### 5. Scouting (M3)

- Iz prompta **uklonjena polja "favours / struggles against"**. Izmjereno na berbi s kvotama
  (315 igrača, 2023-2026), tip protivnika mjeren iz podataka: "muku muči s velikim serverima"
  −2,8pp ±3,1 (44 tvrdnje), "s returnerima" −1,2pp ±3,9 (30/56 u smjeru tvrdnje = novčić),
  "voli" tvrdnje idu naopako. Polja ostaju u Excelu i Supabaseu za čitanje.
- Ispravljena 4 stila koja proturječe mjerenjima (Excel + Supabase, `source_date` samo njima):
  Nakashima (bio "counter-puncher", hold 95. / povrat 14. percentil), Norrie, Giron, Wong.
- Low/Insufficient profili NAMJERNO se ne dižu (Jodar, Tien, Cobolli...) — izmjereno 17.08.
  da prolazimo bolje kad se model ne oslanja na profil.

### 6. Prikaz samo za korisnika (Dnevni listić) — ne ulazi u odluku

Po picku: naš povijesni edge u pojasu kvote i "naš dosje s igračem" (korisnikova ideja 2),
izričito označeno "model ovo NE vidi".

### 7. Kapija jednom naredbom — `scripts/measure_candidates.py`

K5, K10, K11, K17, K18, K19 i konsenzus s pragovima zapisanima PRIJE podataka. Novi kandidati:
**K17** High scouting profil našeg picka (−12,4pp, n=52, isti predznak u oba razdoblja),
**K18** hard ATP 250 (−11,2pp, n=63; bez R16/QF −11,3pp), **K19** povratak nakon pauze ≥21 dan
(tržište −1,9 / −3,3pp za ≥42 dana, negativno sve 4 godine). Nijedan NIJE u kodu.

### ODBAČENO (izmjereno danas — ne otvarati bez novih podataka)

- **Tablica promašaja po igraču** (korisnikova ideja 2, "must have"): doslovno pravilo −1,0pp
  naspram −0,4pp; višak promašaja naspram cijene r=−0,004 (n=417); postojanost igračeva ostatka
  na 11.512 tržišnih nastupa r=+0,06 / +0,14. Rublev kao tržišni favorit +3,8pp (n=113).
- **Protiv koga je gubio na turniru** (ideja 3): r=+0,04; jedina ćelija (2+ poraza kao favorit,
  −18,7pp) ima n=20.
- **Historical Match-Up Context, četvrti put** (korisnikova specifikacija): walk-forward r od
  −0,074 do +0,054, oracle r≈0; na 5.143 ATP mečeva sličnost dodaje r=+0,04 povrh samog pojasa
  cijene. 12 sličnih slučajeva = 95% interval ±27pp.
- **Sekvenca protivnika** (211 mečeva s cijenom): 1 od 8 varijanti P=0,022 (drugi servis) —
  unutar slučajnosti, samo hipoteza.
- **Ocjenjivačka tablica od 26.08.** vanuzoračno (n=148): forma×kvaliteta, ELO protivnika <1700,
  dob 4+ **PALI**; R16/QF drži (−17,5pp, n=15).
- **4e (obrnuti Fery)**: −1,9 / +3,2 / −8,7 / −0,2pp u 4 definicije → ZATVORENO.
- Statistike igrača, vrijeme (13 interakcija, 0 značajnih), kretanje kvota (četvrti put,
  r=−0,06), 276 interakcija parova (13 "značajnih" uz 13,8 očekivanih, 0 prežive BH).

### NAMJERNO NIJE NAPRAVLJENO

K5/K10 (zona 1,35-1,60 i izričit bonus po pojasu), K11 (R16/QF kazna), K17-K19 — sve čeka
kapiju; `edge_bonus` ostaje; težine netaknute (clay v17 iz auto-feedbacka → BACKLOG, prije
sezone zemlje 2027.); drugi izvor konsenzusa za ATP 250 → BACKLOG.

Testovi: odjeljak 48 u `test_cap_and_weather.py` (47 novih provjera), žig ere i verzija
zapisa u oba paketa. Oba paketa prolaze.

---

## 2026-09-26 17:04 — RUNDA JE RUČNI UNOS; GS finala vraćena u prompt; tri nove varijable;
## vremenske zone po trenutku meča; dohvat 2x brži

`rules_hash` **nepromijenjen (d4f7a350)** — predložak prompta nije diran. Snapshot v20 → **v21**.
Mijenjaju se tri ULAZA (runda, opis runde, broj finala) i dodaje bilježenje.

### 1. Runda: svi automatski načini OBRISANI, korisnik je upisuje uz screenshot

**Korisnikova odluka:** "Nemremo rundu pogodit" — od danas rundu upisuje korisnik na
stranici "Kvote sa Screenshota", u trenutku uploada: izbornik "runda za sve parove" + ispravak
po paru (za dane kad se igraju dvije runde). Već spremljenim parovima runda se može upisati
naknadno. Spremanje novih parova bez runde je odbijeno.

**Zadnji kvar koji je presudio (izmjereno danas u bazi):** Chengdu i Hangzhou (ATP 250),
24.09.2026 — **12 mečeva PRVOG dana zapisano kao "SF"** (6 + 6); 25. i 26.09. "R64" (ATP 250 nema
R64), 27.09. drugo kolo kao "R32". Metoda "iz ždrijeba" (13.09.) prvog dana nema ždrijeba, a
njene oznake nitko nije provjeravao jer su nosile `round_source="draw"` ("pouzdano"). Model je
tih 12 mečeva analizirao s kontekstom "Semifinal. Top 4 in the draw".

**Obrisano:** `data_fetcher`: `_ROUND_ID_MAP`, `_round_from_id`, `_fit_ladder`,
`get_tournament_round_map`, `resolve_round`; fixtures više ne čitaju `roundId`.
`run_daily`: `_infer_rounds`, `_verify_late_rounds`, `_apply_draw_rounds`,
`_warn_impossible_rounds`, `_count_by_tournament_day` i konstante. `ticket_builder._is_main_tour`:
zaštita koja je iz runde ("Q1"/"Q2", "R128" izvan GS-a) zaključivala da je meč kvalifikacija
(bila je mrtva od 11.08. — svaki analizirani meč nosi screenshot i izlazio je prije nje) i
`has_screenshot_odds`. `supabase_client.get_tournament_rounds`. Skripta
`scripts/backfill_rounds_from_draw.py`. `scripts/harvest_draw_stats.py` sprema sirovi `roundId`.

**Nije obrisano, namjerno:** `_label_draw_rounds` — označava runde PROŠLIH sezona (F/SF/QF/R16)
po poziciji od kraja završenog ždrijeba i hrani "povijest na turniru", naš najjači prediktor.
To nije određivanje runde meča koji analiziramo.

**Novo:** `run_daily._apply_manual_rounds` čita rundu uz par (po imenima, obje rubrike, i za par
pročitan bez sata). Par bez runde → `""`, `round_source="missing"`, glasno upozorenje u logu,
a model dobiva "Round NOT ENTERED". Interni kodovi ostaju R128…F (+RR, DC), jer ih čitaju prompt,
korpus i K11; hrvatske oznake (1/64 … Finale) su samo za prikaz (`utils/helpers.ROUND_CHOICES`).

**Usput ispravljen opis runde u promptu.** `_round_context` je rundu opisivao rednim brojem na
ljestvici R128..F, pa je PRVO kolo ATP 250 (R32) model čitao kao *"Third round. Field
significantly reduced. Top players usually through."* Sada se opisuje po broju preostalih
igrača, uz napomenu koje je to kolo na kojoj razini.

**Posljedica za mjerenja po rundi (K11):** oznake Chengdua/Hangzhoua od 24.09. do 27.09.2026
(31 redak) bile su krive — isti dan postavljene na NULL, vidi točku 9.

### 2. Karijerna finala: Grand Slam, ATP Finals i Olimpijske su TIHO ISPADALI (od 26.07.2026) — jedanaesti tihi ključ

Nađeno kad je korisnik pitao gledamo li broj GS finala. `get_player_titles` je zbrajao samo
razine 2 i 3 (ATP 250/500 i Masters); API razine vraća kao DISJUNKTNE retke, pa su GS (4),
ATP Finals (7) i OI (9) ispadali. Zverev: prompt je pokazivao **36 finala (22 osvojena)**,
stvarno ih je **45 (27)**, od toga 6 GS finala. Sheltonu je finale US Opena bilo nevidljivo.
Sada se zbrajaju sve tour-level razine, a GS finala navode se i zasebno. Uz to se finala prvi
put **bilježe** u snapshot (`p*_titles`) — u promptu su od 26.07., a nikad nisu spremljena.

### 3. Tri nove varijable — BILJEŽE SE, u prompt JOŠ NE ulaze

Korisnikov zahtjev (vidi `agent/player_context.py`): (a) omjer protiv ljevaka/desnjaka
("Zverev dominantan protiv ljevaka jer trenira s bratom"), (b) ATP pobjede u sezoni,
(c) broj GS polufinala/finala. Računa ih `agent/player_context.py` istim kodom u dnevnom runu i
u backfillu (`scripts/backfill_player_context.py`), NA DAN MEČA, sa zaštitom od curenja datuma.
Snapshot: `p1_ctx`/`p2_ctx`, `player_ctx_version`. Ruka svih igrača i protivnika: trajni keš
`player_hands.json` (2.954 igrača, od toga 1.727 s poznatom rukom, **12,7% ljevaka**; za ostale
API ruku ne zna i upisani su kao nepoznati da se ne dohvaćaju svaki dan iznova).

Provjera na stvarnom slučaju (finale US Opena 2026, stanje prije meča): Zverev protiv ljevaka
zadnje 2 godine **21-1**, protiv desnjaka 100-41; GS: Zverev 12 polufinala / 5 finala,
Shelton 2 / 0 — oba korisnikova primjera su u podacima.

**Backfill izvršen:** 664 od 669 redaka `analyzed_matches` dobilo je `p1_ctx`/`p2_ctx`
(`source: "backfill"`; 5 redaka nema nijednog igrača s ID-em). Dohvat: 287 igrača, 53.642
prošla meča, 2.954 profila, 287×4 GS zapisa — oko 5.500 API poziva od mjesečnih 75.000.

**Usput nađena greška u izvoru (dvanaesti tihi ključ):** `tournament-record` na Grand Slamu
piše `bestRound = "Winner"` i kad igrač NIJE osvojio turnir, nego se povukao nakon pobjede
(nema poraza) — 19 od 3.795 izdanja, npr. Gaston, RG 2025, prvo kolo. `bestRoundId` je
dosljedan u svih 3.795 (4 prvo kolo … 10 SF, 12 finale), pa se broji po njemu, a naslov je
ID 12 bez poraza. To je vjerojatno i porijeklo stare ograde u promptu da taj endpoint
"labels a player Winner when they did not win the title".

### 4. Mjerenje (prvi stupanj kapije) — `scripts/measure_player_context.py`

451 razriješena analiza s kvotom, sve naspram devigirane SuperSport cijene (ostatak =
pobjeda picka − tržišna vjerojatnost). Metrike zapisane prije pokretanja.

| varijabla | r(ostatak) | 95% CI | polovice | presuda |
|---|---|---|---|---|
| S1 razlika u broju ATP pobjeda u sezoni | **+0,093** (P=0,049) | [−0,00, +0,18] | +0,06 / +0,13 | **K15 — kandidat** |
| S2 razlika u postotku ATP pobjeda | +0,061 | [−0,03, +0,15] | +0,03 / +0,10 | slabije od S1 |
| G1 razlika u broju GS polufinala | −0,050 | [−0,14, +0,05] | −0,04 / −0,06 | ne prolazi |
| H1 rub po ruci protivnika (s ljevakom, n=120) | −0,103 | [−0,28, +0,07] | −0,37 / +0,15 | ne prolazi |

S1 drži smjer u sva četiri pojasa kvote (+6,1 / +5,8 / +4,7 / +10,8pp, ponderirano +6,0pp) i
uz kontrolu ELO razlike (djelomični r = +0,17); srpanj ide suprotno (−0,09, n=78). GS iskustvo
u završnicama (samo naš pick ima GS polufinale, QF/SF/F) +8,1pp, ali n=16 (bez redaka s krivom
rundom) → K16, promatranje.
Pragovi za potvrdu: `DECISION_INPUTS.md`, K15 i K16. **Ništa od ovoga ne ulazi u odluku.**

### 5. Vijesti (korisnikovo pitanje) — kanal radi, ali je prazan

Od 13.09.2026 analizirane su 43 utakmice i **nijedna nije dobila vijest** o igraču. ESPN i
BBC RSS pišu o vrhu tablice, ne o igračima ATP 250 turnira. K13 se ovim izvorom ne može
izmjeriti nikad; treba izvor po igraču. Izjave komentatora (tip "Zverev dominantan protiv
ljevaka") nikad nisu stizale do modela — i ne trebaju kao proza, ali mjerljivi dio (omjer
protiv ljevaka) od danas se bilježi.

### 6. Korisnikove odluke istog dana (odgovor na prijedloge)

- **K15 čeka potvrdu** po kapiji (analize od 27.09.2026, n≥150) — ne ulazi u odluku danas.
- **Vremenske zone popravljene** (bila znana greška od 04.08.2026 s rokom "listopad 2026").
- **Brži dohvat** podataka.
- **31 redak s krivom automatskom rundom očišćen.**

### 7. Vremenske zone: pomak se računa za trenutak meča (`local_match_time`)

`_CITY_UTC_OFFSET` (fiksni cijeli brojevi) zamijenjen je s `_CITY_TZ` (IANA zone) + pytz. Za
ostatak sezone 2026 stara mapa bi bila kriva ili prazna: Almaty (19.10.) +6 umjesto +5;
Basel, Beč (26.10.) i Pariz +2 umjesto +1 nakon promjene sata 25.10.; **Bruxelles, Lyon,
Stockholm i Torino (ATP Finals) nisu bili u mapi** — bez lokalnog sata, sesije dan/noć i
prognoze po satu meča. Usput nađene dvije tihe rupe: "monte carlo" i "rio" u mapi, a API piše
"monte-carlo" i "rio de janeiro" — ta dva turnira nikad nisu dobila lokalno vrijeme. Svi
gradovi glavnog toura iz kalendara 2026 sada su pokriveni. Adelaide daje +10,5. Utječe na
`session` i izbor prognoze (ulazi u prompt), `rules_hash` netaknut.

### 8. Brži dohvat: paralelno po igraču

Sam razmak od 0,67 s run nije usporavao (poziv ionako traje ~1,1 s), nego to što se sve
dohvaćalo jedno za drugim. Novo: `run_daily._prefetch_players` u 4 niti unaprijed puni keševe
po igraču (profil, statistika, povijest, podloge, finala, rekord i prosjek na turniru, GS);
glavna petlja je ista i čita iz keša. Razmak spušten na 0,1 s i zaštićen bravom (API dopušta
3.000/min). Rezultati turnira za prosjek s turnira dohvaćaju se jednom po turniru, ne po
igraču. **Izmjereno na istom probnom runu (10 mečeva, Claude zamijenjen): 291 s → 134 s.**

Uz to, **neuspjeh više nije "prazno"**: neuspjela stranica povijesti vraća `None` i ne kešira
se; `player_context` tada bilježi `error` umjesto sezone 0-0; neuspjeli GS zapis se ponavlja
pa javlja grešku; neuspjeli kalendar Slamova ne pamti se za cijeli run.

### 9. Očišćene krive runde (31 redak)

Chengdu i Hangzhou, 24.-27.09.2026: `round` → NULL (12 "SF", 15 "R64", 4 "R32"), stara oznaka
u `context_snapshot.round_auto_old`, `round_source = "cleared_wrong_auto"`. Time K11 i svako
mjerenje po rundi više ne vide lažna polufinala. Ponovna analiza istog meča upisat će ručnu rundu.

---

## 2026-09-19 14:07 — DRUGA kapija razina: run bez ijedne predikcije

`rules_hash` **nepromijenjen (d4f7a350)**, snapshot v20. Ovo je popravak ULAZA, ne modela —
prompt se ne dira.

### Sto se dogodilo

Run u 11:57 zavrsio je u 20 sekundi, bez ijedne predikcije:

    Filtered out 27 non-main-tour matches (Challenger/ITF/Qualifying).
    Found 25 today + 2 tomorrow -> 0 main-tour scheduled
    Screenshot-iskljucivost: zadrzano 0 od 23 screenshot parova.
    Nema nijednog meca sa screenshota — zaustavljam prije analize.

Jutarnji popravak (`tier=None`) je radio: 14 Davis Cup meceva uredno je dohvaceno i
razvrstano u razinu "Davis Cup". Ali `run_daily` je odmah iza toga imao **vlastiti,
rucno prepisan popis razina**:

    _MAIN_TOUR_LEVELS = {"Grand Slam", "ATP Masters 1000", "ATP 500", "ATP 250"}

Taj popis nitko nije dopunio. Svih 14 meceva ispalo je TU — prije dohvata podataka,
prije screenshot gatea, prije rundi. Sav ostatak jutarnjeg rada (stanje susreta, "DC"
oznaka, Davis Cup blok u promptu) bio je ispravan i **nije se ni izvrsio**.

### Zasto testovi to nisu uhvatili

Odjeljak 42 je provjeravao `ticket_builder._is_main_tour({"level": "Davis Cup"})` — i to
je prolazilo, jer je TA kapija bila ispravna. Ista politika bila je prepisana na dva
mjesta, a test je provjeravao svako mjesto ZASEBNO. Proturjecnost je bila u ODNOSU:
jedna kapija je obecavala analizu koju druga nije mogla ispuniti.

### Popravak

Politika sada zivi na JEDNOM mjestu u `config/model_config.py`, a oba popisa se iz nje
izvode:

    NEVER_ANALYZED_LEVELS = {"ATP Challenger", "ATP Qualifying", "ITF Futures"}
    ANALYSIS_LEVELS       = set(TOURNAMENT_LEVELS) - NEVER_ANALYZED_LEVELS

Izvodi se **oduzimanjem, ne nabrajanjem**, namjerno: nova razina tako sama od sebe udje
u analizu umjesto da tiho ispadne. Isto nacelo kao kod `tier=None` — kvar koji se vidi
bolji je od kvara koji se ne vidi. `ticket_builder._NON_TICKET_LEVELS` izvodi se iz
istog skupa.

Ispis pri izbacivanju sada imenuje RAZINE koje su pale, a ispis broja mecheva razvrstava
ih po razini. Da je to postojalo jutros, redak bi glasio `Filtered out 27 ... (ATP
Challenger, Davis Cup)` i kvar bi se vidio iz prvog reda loga.

### Novi test: odnos medju kapijama (odjeljak 43)

Kljucna tvrdnja, ona koja bi kvar uhvatila:

    sve sto `ticket_builder._is_main_tour` propusta, `run_daily` mora i dohvacati

Negativna kontrola provjerena: naspram starog skupa test pada, uz razliku tocno
`['Davis Cup']`. Uz to: svaka razina iz `TOURNAMENT_LEVELS` mora biti razvrstana
(nema tihih rupa), skupovi se ne preklapaju, i `_MAIN_TOUR_LEVELS` vise ne smije
postojati u kodu.

### Ispravak ranijeg komentara

Uz `DAILY_MATCH_LIMITS["Davis Cup"]` je jutros pisalo *"ovo je limit ANALIZE, ne
tiketa"*. Netocno. `DAILY_MATCH_LIMITS` cita se na jednom mjestu — `_apply_daily_limits`
u `ticket_builder`, koji reze KANDIDATE ZA TIKET, dakle vec nakon analize. Broj analiza
ogranicava iskljucivo screenshot gate. Komentar ispravljen.

### Stanje nakon popravka (provjereno na zivim podacima, 19.09. u 14:20)

    dohvaceno 27 -> kapija razina 14 (izbaceno 13 Challengera) -> screenshot gate 5

Tih 5 analizira se i prikazuje; nijedan ne ide na tiket (`DAVIS_CUP_ON_TICKETS=False`),
pa je ishod **analysis-only**, po planu. CAN-FRA je na 2-0 pa oba njegova meca nose
oznaku RIZIK od mrtvog rubbera; CZE-USA je 1-1 i ziv; CHI-ESP tek pocinje.

### Zasto samo 5 od 23 screenshot para (nije nas kvar)

Za 18 preostalih parova **nijedan igrac ne postoji u izvoru** ni na jednom od cetiri
provjerena dana (18.-21.09.). Izvor `/atp/` poznaje tocno 7 susreta, sve iz skupine
*World Group Q2*. Parovi poput Cerundolo-Erel (ARG-TUR), Fonseca-Wawrinka (BRA-SUI),
Griekspoor-Rodriguez (NED-COL) pripadaju World Group I/II, koje feed ne nosi. Provjereno
i da nije rijec o promasaju u usporedjivanju imena — trazeno je po prezimenu kroz sve
razine i sve dane.

**Otvoreno, nije popravljano:** nedjeljni rubberi jos nisu u feedu (20.09. daje samo 2
Challenger meca), pa parovi oznaceni s "ned" na screenshotu danas nemaju sto uhvatiti.
Ako feed te mecheve objavi sutra ujutro, uhvatit ce ih sutrasnji run.

---

## 2026-09-19 11:50 — PAD koji je rusio daily run; Davis Cup kao zasebna razina

`rules_hash` **adb358d0 -> d4f7a350**, `context_snapshot` v19 -> **v20**.
Rez korpusa je NOMINALAN za ATP: `davis_cup_block` se za sve osim ekipnih natjecanja
renderira u prazan string, pa je tekst koji model vidi bajt-identican prethodnoj eri.
Hash se mijenja jer hashiramo PREDLOZAK, ne renderirani prompt.

### 1. Daily run bi se danas srusio — i to nema veze s Davis Cupom

    >>> get_matches_for_date(2026-09-19)
    AttributeError: 'NoneType' object has no attribute 'lower'

`_get_tournament_level` radi `category.lower()`, a API vraca `tier = None` za **svaki**
Davis Cup turnir (provjereno na svih 7 susreta tog dana). Ta funkcija se zove iz
`get_matches_for_date`, PRVOG poziva dnevnog runa — dakle run nije "preskakao Davis Cup"
nego je umirao prije nego bi dohvatio Grand Slam i ATP mecheve. Ponavljalo bi se svaki
dan tjedna Davis Cupa.

Deseti put isti obrazac (prazan/krivi kljuc iz API-ja), prvi put GLASAN umjesto tihog.
Zasticena su oba ulaza, ne samo `category`.

### 2. Davis Cup je od danas vlastita razina

Prije bi pao na zadnji `return "ATP 250"` i tiho se pomijesao s pravim ATP 250 turnirima.
Tri mjerljive stete koje to sprjecava:

  1. Analize po RAZINI dobile bi 14 dnevnih meceva drukcijeg tipa u ATP 250 kosaru.
  2. Susret je "turnir" od 2-5 meceva, pa bi `_fit_ladder` njegove `roundId` 13/14
     mapirao u "SF"/"F" — provjereno, CAN-FRA i CZE-USA daju tocno to. Dva lazna finala
     dnevno unistila bi **K11** (rupa u R16/QF), koji reze korpus PO RUNDI.
  3. Davis Cup se mora moci odvojeno pratiti, jer mu nedostaje vecina onoga sto radi.

Runda je `"DC"`, izvan `_ROUND_ORDER`; `_infer_rounds` i `_verify_late_rounds` ju ne
diraju. `_warn_impossible_rounds` izuzima "DC" jer u susretu isti igrac LEGITIMNO igra
dva singla.

Usput popravljeno: `tier="Future"` (M15/M25) takodjer je padao na "ATP 250", pa ga
`_is_main_tour` nije hvatao. Sada je razina "ITF Futures" s limitom 0.

### 3. Sto Davis Cupu nedostaje — i zasto zato NE ide na tiket

    povijest na turniru   nas NAJJACI prediktor (r=+0,167)  -> 0 redaka od 799
    konsenzus kladionica  jedini nalaz koji je prosao kapiju -> The Odds API ga NEMA
    prosjek s turnira     K12                                -> susret ima <=2 singla, N/A
    korpus                                                   -> 0 redaka od 627

Ostaje ELO (pokrivenost **28/28** igraca, provjereno), sezonske serve/return brojke,
forma, H2H, gradja, podloga.

Prekidac `DAVIS_CUP_ON_TICKETS = False` u `config/model_config.py` — JEDNO mjesto,
`_NON_TICKET_LEVELS` se iz njega izvodi. Analiza i prikaz rade, tiket ne.

### 4. Mrtvi rubberi se RACUNAJU, ne samo spominju

`davis_cup_tie_state` broji odigrane rubbere po zemlji iz `tournament/results`.

**Moja prva procjena bila je kriva i to je poucno:** rekao sam da se petkom igraju
rubberi 1-2 pa mrtvih nema. Podaci kazu suprotno — rubberi 1-2 odigrani su u CETVRTAK,
a u petak idu parovi i rubberi 4-5. Dakle bas dani koje gledamo su najizlozeniji.
Stanje 19.09.2026 u 11:50:

    CAN-FRA  CAN 2-0  RIZIK — ako Kanada uzme parove, danasnji singlovi su mrtvi
    KOR-IND  KOR 2-0  RIZIK
    CZE-USA  1-1      zivo
    AUT-BEL  1-1 +1 par (strana neodredjena)  zivo
    CHI-ESP, GER-CRO, GBR-ECU  susret jos nije poceo

Bez racunanja bi opce upozorenje jednako pogodilo CZE-USA (posve ziv) i CAN-FRA.

OGRADA: zapis meca parova nosi `countryAcr="N/A"`, pa se pobjeda u parovima NE MOZE
pripisati zemlji. Broje se samo singlovi, parovi se prijavljuju zasebno.

BRANA: funkcija radi ISKLJUCIVO na ekipnim natjecanjima. Bez nje je na U.S. Openu vratila
"TIE ALREADY DECIDED: USA has won 3 rubbers" — brojanje po zemlji uredno se izvrti na 126
meceva i besmislica bi usla u prompt. Uhvaceno pri testiranju, test cuva branu.

---

## 2026-09-13 13:40 — K12 PROVJEREN na pobranom zdrijebu; hipoteza o dubini POTVRDJENA

`rules_hash` **b2139075 -> adb358d0**. Izmjena je BESPLATNA: era `b2139075` imala je
**0 analiza**, pa rez korpusa ne nastaje. (Ista lekcija kao 08.09.2026 — prompt se mijenja
dok era jos nema analiza.)

### Sto je test pokazao

Berba: 1.255 meceva, 28 turnira, **0 preskocenih**. Uzorak na dubini 3+ narastao s 23 na 115.

Sirovo, naspram pobjede — cist monoton gradijent, sve CI izvan nule:

    oba igraca 1 mec    n=551   r=+0,099   CI [+0,014 , +0,183]
    oba igraca 2 meca   n=262   r=+0,121   CI [+0,002 , +0,239]
    oba igraca 3 meca   n=115   r=+0,273   CI [+0,095 , +0,437]
    oba igraca 4 meca   n=41    r=+0,443   CI [+0,190 , +0,639]

Replicira u obje polovice (veliki turniri +0,362 n=43, manji +0,219 n=72).
Po kvartilima razlike na dubini 3+: gornji kvartil (+8,1pp) pobjedjuje **64%**, sve ispod
oko 35%.

Nakon kontrole cijene: dubina 3+ r=+0,160 CI [-0,088 , +0,394]; dubina 4+ r=+0,172.

### Odluka i priznanje mane

**K12 OSTAJE** — prag je glasio "r >= +0,15 i n >= 40" i ispunjen je (r=+0,160, n=51).
ALI prag je bio LOSE NAPISAN: nije trazio interval pouzdanosti, a CI prelazi nulu.
Priraštaj naspram cijene dakle NIJE dokazan. Stativa se ne pomice ni u jednom smjeru;
mana je zabiljezena. **Svaki buduci prag mora traziti i CI koji ne prelazi nulu.**

### Sto je promijenjeno u promptu

Pravilo vise ne nosi pausalno "izmjereno kao slabo" nego STVARNI gradijent po dubini,
uputu da je na 2 meca tiebreaker a na 3+ pravi dokaz, mjereni prag velicine (+8pp = 64%),
napomenu da trziste to uglavnom vec ukalkulira, i upozorenje da `bp_saved` duboko u
zdrijebu pokazuje u KRIVU stranu (-0,259 na dubini 3+, -0,585 na 4+).

### Kvar u prvoj verziji testa — vrijedi zapamtiti

`tournament/results` ima `player1Id` koji je **UVIJEK pobjednik** (1.255 od 1.255). Prva
verzija testa to nije znala, pa je ishod bio konstanta i sirova korelacija izasla tocno
`r=+0,000 P=1,000` na sva cetiri retka — nemoguc rezultat i jedini znak da nesto ne valja.
Verzija naspram cijene nije bila prazna nego GORE: mjerila je nesto sasvim drugo, a
izgledala uvjerljivo (r=-0,332 P=0,019) i vodila bi na tocno suprotan zakljucak.
**Pravilo: prije zakljucka provjeri ima li ishodna varijabla uopce varijancu.**

---

## 2026-09-13 12:50 — kretanje kvota iskopano do kraja i ODBACENO; berba zdrijeba

Nista od ovoga ne dira prompt. `rules_hash` ostaje `b2139075`.

### 1. NACIN kretanja kvote ne nosi nista — provjereni SVI obrasci

Korisnik je zatrazio da se ne gleda samo neto pomak nego i broj pomaka, kolebljivost i
obrazac "spusti se pa se digne", i to po SVAKOJ kladionici. Provjereno je sve.

Opseg podataka (da se poslije ne kaze "premalo"): 30.350 redaka, 50 kladionica, 192
dogadjaja, 15.08.-11.09.2026; **6.028 serija po (dogadjaj, kladionica) s 3+ snimke,
od kojih se 90% barem jednom pomakne.**

    naspram ostatka nakon pocetne cijene (n=108 dogadjaja s ishodom):
    neto pomak       r=-0,092 P=0,371      najveci izlet   r=-0,101 P=0,321
    broj pomaka      r=-0,029 P=0,757      udio preokreta  r=+0,169 P=0,081
    kolebljivost     r=-0,051 P=0,625

**Po kladionici** (min 25 meceva): 48 kladionica s dovoljnim uzorkom, **nijedna s
P<0,05**, a slucajno bi se ocekivalo 2,4. Dobili smo MANJE naizgled znacajnih rezultata
nego sto bi cisti sum dao. Sharp nisu iznimka (najbolji smarkets r=+0,127 P=0,230).

**Po pojasu nase kvote:** sest testova, jedan ispao P=0,03 (nasa strana 68%+, r=-0,382,
n=33). Nije nalaz — uz sest testova jedan ispod 0,05 ocekivan je u ~26% slucajeva, a
predznak je naopak: tvrdio bi da prolazimo LOSIJE kad se cijena pomakne prema nama.

Zajedno s ranijim nalazom istog dana (zavrsna cijena nije bolja od pocetne ni na n=67 s
pravim tajmingom) tema je zatvorena. **Iz trzista koristimo i radi samo jednokratni
konsenzus.** Obrazlozenje je zapisano u `ticket_builder` iznad konsenzusnog bonusa.

### 2. Drugi izvor kvota — ODGODJEN korisnikovom odlukom

Predlozen radi otpornosti (konsenzusni bonus visi o jednom izvoru), ne radi novog signala.
Nakon nalaza gore argument je jos slabiji. Otvoriti samo ako Odds API zaigra.
Priznato u komentaru: prijedlog je bio prejak kad je iznesen.

### 3. `scripts/harvest_draw_stats.py` — berba statistike CIJELOG zdrijeba

Sluzi jednoj svrsi: odluci o **K12**. Prag zapisan jutros trazi n>=40 na dubini 3+, a iz
`analyzed_matches` imamo 23 — jer ta tablica drzi samo mecheve koje smo MI analizirali.
`tournament/results` daje sve odigrane mecheve turnira:

    dubina                      sada    nakon berbe
    2+ meca (nas prag)            69         260
    3+ meca (QF nadalje)          23         114
    4+ meca (SF/F)                 -          41

Cijena ~1.255 poziva (~14 min). Sprema se u lokalni JSON, **bez nove Supabase tablice** —
podatak sluzi jednokratnoj odluci. Produkcija i dalje vuce statistiku uzivo i ne cita tu
datoteku; nijedan pick se ne mijenja. Poravnanje ide kroz `get_match_stats_aligned`, koji
odbija nedokazive zapise.

---

## 2026-09-13 12:20 — DVIJE NOVE VARIJABLE ULAZE U ODLUKU; nova era `b2139075`

`rules_hash` **6ca9a0ab -> b2139075** (hard), `fc9e42e2 -> 03ff79e9` (clay),
`4857944d -> 3457b2e3` (grass). `context_snapshot` v18 -> **v19**.
Ovo je REZ KORPUSA — analize prije i poslije nisu izravno usporedive.

### 1. Prosjek post-match statistike NA OVOM TURNIRU -> odjeljak forme

Novi redak u bloku svakog igraca:

    THIS TOURNAMENT so far: over 6 matches here: serve pts won 70.5%, 1st serve in 68.1%,
    aces/100 serve pts 12.7, BP saved 70.4%, BP converted 41.8%

Izvor je `tournament/results` + `h2h/match-stats`, kesirano po (turnir, igrac). Vazno:
ovo NE ovisi o tome jesmo li mec analizirali — vuce CIJELI put igraca kroz turnir. Za
Sheltona danas to znaci i mec s Hurkaczem, koji u nasoj bazi ne postoji.

**ZASTO ULAZI IAKO JE IZMJERENO KAO NULA.** Isti dan (10:44) izmjereno je na n=127 da
razlika u tim prosjecima ne predvidja ishod (serve_won r=+0,008 P=0,924; ace_rate -0,097;
bp_saved -0,004), a naspram devigane cijene sve tri glavne mjere idu u krivu stranu.
Korisnik je nakon tog nalaza svejedno zatrazio uvodjenje, uz obrazlozenje da razlika
postaje vidljiva tek u QF/SF, kad iza igraca stoje 3-4 meca.

**Taj prigovor je legitiman i mjerenje ga ne pobija:** 58 od 127 slucajeva imalo je samo
JEDAN raniji mec, a dubina 3+ imala je n=23. Mjerenje dakle nije imalo snagu bas ondje
gdje korisnik tvrdi da signal zivi. Varijabla ulazi, ali ogradjena:

  1. `min_matches=2` — ispod dva meca prosjek je jedan mec, dakle sum. U R128/R64 stoji N/A.
  2. Prompt izricito kaze da je varijabla IZMJERENA kao slaba, da vrijedi najvise par
     postotnih bodova, da se razlika ignorira ako nije velika (servis <4pp, asovi <3),
     i da protivnici nisu isti — uz popis protivnika koji se cuva.
  3. Sve se biljezi u snapshot v19 PO DUBINI (`p*_tourn_form_matches`), da se hipoteza
     moze provjeriti umjesto ponavljati.

### 2. Vijesti o ozljedama -> od danas UTJECU na odluku

Polje `news` bilo je u promptu od pocetka, ali kao pozadina, i k tome prazno jer je kanal
bio mrtav do jutros. Od danas prompt ima izricito pravilo: kad redak imenuje stvaran
fizicki problem jednog od DVA igraca, model to smije pretociti u pouzdanost, i to jace ako
problem dira udarac koji odlucuje bas taj matchup (zglob ili rame protiv velikog servera,
koljeno ili gleznjaj protiv grindera).

Tri ograde u istom pravilu: vijest o trecoj osobi ne znaci nista; puki izvjestaj o
rezultatu ne znaci nista; **tisina NIJE pozitivan signal** (model ne smije zakljuciti da
je igrac bez vijesti u dobroj formi). Uz to mu je receno da taj redak nikad ne sadrzi
kvote ni prognoze — sto je i istina, zbog `_NEWS_EXCLUDE` uvedenog u 11:55.

### Kako cemo znati je li bilo vrijedno

Snapshot v19 nosi sve sto treba. Za 2-3 dovrsena turnira usporediti:
  - ishod po DUBINI prosjeka (2 meca / 3 / 4+) naspram devigane cijene — je li korisnikova
    hipoteza o QF/SF tocna;
  - mecevi s nepraznim `p*_news` naspram onih bez, uz kontrolu cijene.
Ako se na dubini 3+ pokaze ista nula kao na plitkom uzorku, varijabla izlazi.

---

## 2026-09-13 11:55 — vijesti: ODBIJEN sedmi odjeljak, zabranjen trzisni jezik,
## dodan panel za citanje

`rules_hash` ostaje `6ca9a0ab`. Nista od ovoga ne dira prompt.

### 1. "Odjeljak s vijestima" u `key_factors` — ODBIJEN, uz mjereni razlog

Korisnikov prijedlog: uz rating / serve / form / matchup / tournament history / own read
dodati sedmi odjeljak koji sazima sto pisu BBC i ESPN.

Prvo izmjereno koliko taj kanal uopce nosi. Razvrstanih 66 stavki oba feeda:

| vrsta | udio | ocjena |
|---|---|---|
| rezultati ("Zverev storms into semi-finals") | 61% | vec imamo u podacima o formi |
| kolumne, boja turnira | 29% | bez informacije |
| trziste i prognoze | 5% | **stetno** |
| umor i raspored | 5% | vec mjerimo (dani odmora, sat meca) |
| ozljede | 2% | **jedina kategorija s neovisnim mehanizmom** |

Sedmi odjeljak bio bi dakle prazan gotovo uvijek, a kad ne bi bio, uglavnom bi nosio
naraciju. To se poklapa s vec izmjerenim K8: slotovi 4 i 5 prazni su cetvrtinu vremena, i
kad su prazni **prolazimo bolje** (+5,3 do +12,6pp uz kontrolu cijene). Dodatni kontekst
se trosi na obrazlozenje picka, ne na provjeru. Uz to bi izmjena promijenila `rules_hash`
i prerezala korpus.

Provjera pokrivenosti (da odbijanje ne bude nagadjanje): feedovi **dobro** pokrivaju nase
igrace — 32 od 66 stavki spominje nekoga iz korpusa. Problem nije pokrivenost nego vrsta
sadrzaja.

### 2. Trzisni jezik u vijestima — ZABRANJEN (rupa nastala i zatvorena istog dana)

Filtar ozljeda uveden jutros propustao je naslov:

> "**Against the odds**: Rybakina's unexpected US Open title — from a questionable
> **injury** status to world No. 1"

Sadrzi "injur", pa prolazi; nosi "odds" i cijeli okvir "protiv ocekivanja trzista". To je
tocno ono sto je 08.09.2026 izmjereno kao stetno (konsenzus bez naseg praga ROI +11,3%,
uz conf>=63 pada na -2,2%, uz conf>=65 na -7,7%): cim model vidi trzisno misljenje,
njegov confidence postaje odjek cijene.

Uveden `_NEWS_EXCLUDE` (odds, favourite/favorite, experts' pick, who will win, prediction,
betting, bookmaker, tipped to). **Zabrana ima prednost pred kljucnim rijecima** — stavka
koja spominje i ozljedu i kvote se odbacuje. Radije izgubiti pravu vijest nego pustiti
cijenu u prompt. Ucinak danas: 3 stavke odbacene, ostala 1 cista vijest o ozljedi.

### 3. Panel s vijestima na Dnevnom listicu — za COVJEKA, ne za model

Korisnik zeli vidjeti sto pise, i to je besplatno. `pages/1_Dnevni_Listic.py` dobio je
expander koji za svakog igraca s listica pokazuje naslove oba feeda, s poveznicama.
Filtar je ondje NAMJERNO siri nego u promptu — covjek sam procjenjuje sto je vazno.
Panel izricito pise "model ovo NE vidi". Kesiran 30 minuta.

---

## 2026-09-13 10:44 — tri pokvarena ULAZA popravljena; `rules_hash` NEPROMIJENJEN

`rules_hash` ostaje **`6ca9a0ab`** — predlozak prompta nije diran. Mijenjaju se
VRIJEDNOSTI koje u njega ulaze. `context_snapshot` ide s v17 na **v18** i biljezi odakle
svaka od te tri vrijednosti dolazi, da se korpus prije i poslije moze posteno usporediti.

### 1. Runde: `roundId` je RELATIVAN PO TURNIRU, a mi smo ga citali kao globalnu konstantu

Izmjereno po mecu naspram stvarnog zdrijeba: **16 od zadnjih 40 analiza (40%) imalo je
krivu rundu.** Obrazac je pravilan — prvi dan svake runde tocan, drugi dan napuhan:

| datum | mec | nasa oznaka | tocna |
|---|---|---|---|
| 09-10 | Zverev - Van De Zandschulp | F | QF |
| 09-09 | Shelton - Alcaraz | SF | QF |
| 09-08 | Zverev - Darderi | F | R16 |
| 09-07 | Khachanov - Tien | QF | R16 |
| 09-06 | Zverev - Tabilo | SF | R32 |
| 09-04 | Zverev - Halys | QF | R64 |

Uzrok nije brojanje nego mapa. `_ROUND_ID_MAP` pretpostavlja 1=R128 ... 7=F. Stvarnost:

    U.S. Open (zdrijeb 128)   4=R128(64)  5=R64(32)  6=R32(16)  7=R16(8)  9=QF(4)  10=SF(2)
    Cassis Challenger (32)    4=R32(16)   5=R16(8)                        9=QF(4)  10=SF(2)  12=F(1)

Isti `roundId=4` znaci R128 na jednom turniru i R32 na drugom. **Nijedna fiksna mapa ne
moze biti tocna.** `_infer_rounds` je popravljao samo dane gdje broj meceva prelazi
fizicki maksimum — velike dane spasio, tanke propustio.

**Rjesenje:** `data_fetcher.get_tournament_round_map` izvodi mapu iz `tournament/results`
tako da broji meceve po `roundId` (64->R128, 32->R64, ... 1->F), sidreci se na najnizi
`roundId` s cistom potencijom dvojke pa hodajuci ljestvicom. Sidrenje na najnizi cini
postupak otpornim na nepotpune runde — Seville Challenger ima R16 sa 7 umjesto 8 meceva
i svejedno se ispravno razrijesi.

**Provjereno:** 9 turnira (US Open + 8 Challengera) daju ispravnu mapu; ponovna obrada
svih dana US Opena kroz novi put daje **47 tocnih, 0 krivih**, ukljucujuci danasnje
finale (`roundId=12`, koji stara mapa pretvara u besmisleno "R12").

Mecevi rijeseni iz zdrijeba nose `round_source="draw"` i `_infer_rounds` /
`_verify_late_rounds` ih vise NE DIRAJU. Obje heuristike ostaju kao fallback za prvi dan
turnira, kad `results` jos nema nijedan odigran mec.

**Zasto je ovo vise od kozmetike:** runda ULAZI u prompt i u svaku retrospektivnu analizu.
Nalaz "rupa u R16/QF" iz revizije 26.08.2026 mjeren je na 40% krivim oznakama i mora se
premjeriti.

### 2. Visina/tezina/ruka: osmi tihi null kljuc

`get_player_info` je citao `p.get("height")` i `p.get("heightCm")` — **oba su None za
svakog igraca**, provjereno 10 od 10. Polje je vracalo prazan string od prvog dana, a
`weight` i `plays` ondje nisu ni postojali kao kljucevi. Podatak je cijelo vrijeme bio u
`data.information`.

Posljedica: `{p1_build}` u promptu punio se iskljucivo iz Excela (`player_scouting`), a
ondje je **18 od 150 redaka** bez visine — i to bas najvaznija imena:

> Alcaraz, Sinner, Djokovic, Rune, Bublik, Mpetshi Perricard, Diallo, Korda, Davidovich
> Fokina, Molcan, Shevchenko, Moutet, Dzumhur, Nava, Quinn, Majchrzak, Giron, Safiullin

Za njih je model citao "Build: N/A" iako je podatak bio besplatno dostupan u pozivu koji
smo ionako radili. Put `information.*` otkriven je jos 22.08.2026, ali je iskoristen samo
za rucno punjenje Excela — nikad spojen u pipeline.

Popravljeno na dva mjesta: `get_player_info` sada vraca `height_cm`/`weight_kg`/`plays`,
a `_format_build(sc, api)` uzima scouting pa pada na zivi API. Provjereno: **8 od 10
testiranih igraca prelazi iz "N/A" u puni opis**, dva koja su podatak imala ostaju ista.

### 3. Vijesti: deveti tihi null kljuc

`get_atp_injury_news()` je scrapeao dvije stranice koje se danas renderiraju
JavaScriptom, pa je BeautifulSoup vidio samo navigaciju. Zivi poziv 13.09.2026 10:44:
`len(...) == 23`, tj. doslovno "Nema dostupnih vijesti." Polje `news` u promptu bilo je
prazno **otkad je uvedeno**.

Povod: pred Shelton-Alcaraz (09.09.2026) mediji su raspravljali hoce li Alcarazov zglob
izdrzati Sheltonov servis. Shelton je bio na 4,10 i prosao. Ta informacija nije mogla
doci do modela.

Prebaceno na dva RSS feeda provjerena uzivo (ESPN 11 stavki, BBC 55). Stari HTML izvori
su MAKNUTI, ne zadrzani — davali su nulu i samo skrivali kvar. Funkcija od danas VICE
kad ne dobije nista; tiho vracanje prazne vrijednosti drzalo je ovaj kvar skrivenim.
Kljucne rijeci suzene jer je `"out of"` hvatao "Out of this world!".

### 4. `value_bet` / `edge_bonus`: dokumentirano, NE mijenjano

Korisnik je primijetio da su pickovi s `value_detected=true` prosli 11/20 (55%), a oni
bez 72/95 (76%). Brojke su tocne, ali razlika je **cijena, ne kvaliteta** — vidi K10 u
`DECISION_INPUTS.md`. Stratificirano po pojasima kvote razlika je −1,2pp uz CI koji uredno
prelazi nulu. Kod je dokumentiran, ponasanje nepromijenjeno, pitanje upisano u registar.

Usput utvrdjeno: sortiranje kandidata po `_is_value_pick` je **inertno** — ne bira nista.

### 5. Tri hipoteze izmjerene i zatvorene

Prosjek post-match statistike na turniru (n=127, svih 8 mjera nula), kretanje linije
(n=149, i n=67 s pravim tajmingom, nula), i drugi AI model kao recenzent. Sve u
`DECISION_INPUTS.md`, odjeljak "IZMJERENO I ZATVORENO 13.09.2026".

---

### 6. Povijest ispravljena, i nalaz o R16/QF prvi put posteno izmjeren

`scripts/backfill_rounds_from_draw.py` ispravio je **414 redaka**, 0 neuspjelih.
Provjera nakon upisa: **523 tocnih, 0 krivih** (prije: 414 krivih od 523 = 79,2%).

Sidrenje ljestvice moralo je biti prepravljeno usred posla. Prvi pokusaj ("uzmi prvi
`roundId` s cistim brojem meceva") polomio se na zdrijebovima s bye-ovima, gdje dvije
uzastopne runde imaju ISTI broj meceva — Cincinnati (96) je dobio "F" s DVA meca.
Uhvatila ga je zdravorazumska provjera prije upisa, ne test. Ispravno sidrenje
(`_fit_ladder`) proba sva poravnanja, odbacuje svako gdje je broj odigranih meceva veci
od punog broja te runde, i medju preostalima bira ono s najvise tocnih pogodaka.
Provjereno na 28 turnira (GS 128, Masters 96, ATP s bye-ovima, 48-draw, Challengeri 32).

Na ispravljenim oznakama nalaz o R16/QF **prezivljava i replicira**:

    R16+QF       n=71   WR 53,5%   ROI -22,0%   reziduum -10,7pp
    sve ostalo   n=356  WR 66,9%   ROI  -1,7%   reziduum  +2,0pp
    razlika -12,7pp   P=0,036   bootstrap 95% CI [-24,8 , -0,9]

Stara brojka na pokvarenim oznakama bila je -13,3pp — prakticki ista. Upisano kao **K11**
s pragom za potvrdu. U kod NE ide dok ne prodje kapiju.

---

## 2026-09-08 12:07 (cetvrta izmjena istog dana) — oznake slotova 4/5 uskladene;
## odbijen "market research" odjeljak; K8 i K9 upisani u registar.

`rules_hash` mijenja se s `61999517` na **`6ca9a0ab`**.

### 1. Proturjecje u oznakama slotova — popravljeno

U promptu su stajale DVIJE razlicite upute o slotovima 4 i 5:

| izvor | slot 4 | slot 5 |
|---|---|---|
| specifikacija (KEY_FACTORS FORMAT) | Matchup & conditions | Tournament history & context |
| JSON primjer koji model prepisuje | Style matchup | Fatigue & conditions |

Primjer je bio zaostatak od prije 22.08.2026, kad su ta dva slota preslozena. Izmjereno na
146 analiza od 22.08.: model je uglavnom slusao specifikaciju (slot 4 tocan u **141/146**,
slot 5 u **144/146**), ali su 2-3 analize po slotu slijedile zastarjeli primjer.

**Zasto odmah, a ne "pri sljedecem dodiru prompta":** era `61999517` u tom trenutku nije
imala **nijednu** analizu (provjereno u bazi) — nijedan run nije prosao kroz nju. Popravak
zato NE reze korpus. Odgadjanje bi znacilo drugu promjenu hasha kasnije, koja bi ga rezala.

### 2. "Market research" odjeljak — ODBIJEN, uz mjereni razlog

Korisnikov prijedlog: dodati u dnevnu analizu odjeljak o kvotama drugih kladionica.
Odbijeno jer bi razbilo ono sto je danas uvedeno:

    konsenzus podupire pick, BEZ naseg praga    n=61  ROI +11,3%
    isto, ali uz conf >= 63                     n=37  ROI  -2,2%
    isto, ali uz conf >= 65                     n=30  ROI  -7,7%

Signal radi samo dok je **odvojen** od nase procjene. Da model vidi konsenzus, njegov
confidence postao bi djelomicno odjek trzista, a bonus u `_score_combo` zbrajao bi istu
informaciju dvaput. Obrazlozenje je zapisano u kodu iznad `_CONSENSUS_GAP_MIN`, zajedno s
uvjetom pod kojim se odluka smije preispitati.

### 3. Izmjereni odjeljci — dva nova kandidata, NIJEDAN proveden

Na 529 rijesenih tiket-nogu:

| slot | 'no data' | prisutan |
|---|---|---|
| Rating | 0,0% | uvijek |
| Serve/return | 1,1% | uvijek |
| Form vs opponent quality | 0,0% | uvijek |
| Matchup & conditions | **23,8%** | uvijek |
| Tournament history | **26,8%** | uvijek |
| Own read | 3,7% | samo 297/529 (57%) |

**K8** — kad slotovi 4 i 5 kazu "no data", pick prolazi BOLJE, uz kontrolu cijene:
+5,7pp (1,30-1,50), +5,7pp (1,50-2,00), +5,3pp (2,00+) za slot 4; +7,3 / +6,7 / +12,6pp za
slot 5. Konfaund runde provjeren i ne objasnjava nalaz.

**K9** — "Own read" je jedini slot gdje je DULJE = GORE (956 znakova u pobjedama naspram
1024 u porazima; ostali slotovi imaju +7 do +29 u pobjedama). Ograda: duljina moze biti
proxy za tezinu meca, sto NIJE kontrolirano.

Oba su nadjena na jednom korpusu, a stopa replikacije nam je 1 od 6. Pragovi za potvrdu
zapisani su u `DECISION_INPUTS.md` **prije** podataka. Nista nije provedeno.

**Testovi:** odjeljak 38 provjerava da ovi zapisi OSTANU u kodu — nalaz koji nije zapisan
na mjestu gdje ce ga netko traziti izgubljen je, a vec smo vise puta ponavljali ista
mjerenja.

---

## 2026-09-08 12:07 (treca izmjena istog dana) — ELO: neprekidni razmak u imenima

**Popravljen nalaz od 29.08.2026 13:11 koji je cekao kraj US Opena.** `rules_hash` ostaje
`61999517` — prompt nije diran.

**Kvar:** svih 578 imena u `elo_cache` sadrzi neprekidni razmak (U+00A0) umjesto obicnog.
Provjereno 08.09. na zivoj stranici Tennis Abstracta da dolazi **iz izvora**
(`'Jannik Sinner'`, `'Alex De Minaur'`), a `get_text(strip=True)` u scraperu cisti
samo rubove imena. Ponovno pokretanje `update_elo_cache.py` NE bi pomoglo — upisalo bi ista
imena.

**Posljedica:** korak 1 (tocno podudaranje imena) nije pogadjao **nikad, ni za jednog
igraca, od uvodjenja**. Sve je spasavao korak 2 (prezime) ili 3. Korak 3 prihvaca i puko
podudaranje POCETNOG SLOVA (`k.startswith(first[0])`), pa je "Dali Blanch" dobivao ELO
"Darwin Blancha".

**Izmjerena steta prije popravka:** tocno JEDAN igrac s krivim ELO-om (Dali Blanch 1403,4
umjesto 1253,7). Ostali su se rjesavali tocno, ali **slucajno** — po redoslijedu kandidata.
19 prezimena u cacheu dijele 2+ igraca, a 22 od nasih 326 igraca pada u tu zonu.

**Ucinak popravka:**

    korak 1 (tocno ime):  prije 0 od 326 (0%)  ->  nakon 281 od 326 (86%)
    igraca s promijenjenim ELO-om: 1 (Dali Blanch)
    igraca na zadanih 1500: 36, nepromijenjeno (nisu u Top 578 — Challenger/ITF)

**Popravljeno na OBA mjesta:** citac (`find_player_elo._normalize`) i pisac
(`update_elo_cache.py`). Citac zato sto popravlja i postojeci kes bez ponovnog skidanja;
pisac zato sto vlastito pravilo iz ranijih kvarova kaze da se provjeri i pisac, ne samo
citac. Usput normalizirani i visestruki razmaci (`" ".join(s.split())`).

**Tajming:** namjerno u praznom prozoru — US Open je zavrsio, sljedeca dva dana nema
meceva glavnog toura, pa nijedan run ne stoji preko izmjene.

**Zapazeno, NIJE mijenjano:** korak 3 je opcenito labav (`k.startswith(first[0])` prihvaca
bilo koje ime na isto slovo). Sada je manje izlozen jer korak 1 hvata 86%, ali ostaje
kandidat za pooštravanje ako se pojavi novi slucaj.

**Testovi:** odjeljak 37 (14 provjera), ukljucujuci regresiju na dijakritiku i crtice te
provjeru da nepoznat igrac i dalje pada na 1500.

---

## 2026-09-08 12:07 (druga izmjena istog dana) — PROMPT PODIJELJEN NA SYSTEM I USER
## RADI KESIRANJA; uklonjena mrtva varijabla `ranking_trend`.

**`rules_hash` mijenja se s `a0424315` na `61999517`.** Ovo je jedina izmjena danas koja
dira tekst koji model čita — jutarnja revizija (struktura tiketa, prag, konsenzus, runde)
prompt nije dirala.

---

### 1. Zašto: 80% prompta se plaćalo iznova na svakoj analizi

Prompt je do danas bio jedna korisnička poruka koja je **počinjala podacima o meču**, pa
nije imala fiksni prefiks koji bi se dao kesirati. Izmjereno na stvarnom pozivu:

| dio | tokena |
|---|---|
| fiksne upute + pravila podloge (hard) | **10.974** |
| podaci o meču | 2.805 |

Uz 20-40 analiza po runu, tih ~11.000 tokena plaćalo se 20-40 puta.

### 2. Što je napravljeno

Predložak je razdvojen na dvoje:

- `_ANALYSIS_SYSTEM_TEMPLATE` — fiksne upute, jedini placeholder `{surface_specific_rules}`.
  Šalje se kao `system` blok s `cache_control: ephemeral`.
- `ANALYSIS_PROMPT_TEMPLATE` — samo podaci o meču (97 placeholdera).

`system` je odabran umjesto prvog bloka korisničke poruke jer je prirodan prefiks i ne može
se slučajno razbiti ubacivanjem podatka ispred njega.

### 3. Provjereno ŽIVIM pozivom (dva uzastopna poziva)

```
poziv 1:  zapisano u keš 10.974 | pročitano 0      | JSON parsiran: da
poziv 2:  zapisano u keš 0      | pročitano 10.974 | JSON parsiran: da
```

Ušteda u naplativim ulaznim tokenima (keš-pisanje 1,25×, keš-čitanje 0,1×):

| analiza po runu | bez keša | s kešom | ušteda |
|---|---|---|---|
| 10 | 137.790 | 51.087 | **62,9%** |
| 20 | 275.580 | 62.057 | **67,7%** |
| 30 | 413.370 | 129.694 | **68,6%** |
| 40 | 551.160 | 173.331 | **68,5%** |

Ranija procjena u memoriji bila je −43%; stvarna je ušteda veća jer je fiksni udio (80,4%)
bio podcijenjen. Keš ima klizeći prozor od 5 minuta koji se obnavlja pri svakom čitanju —
analize idu jedna za drugom pa prozor ostaje topao kroz cijeli run.

`meta` sada bilježi `cache_write` i `cache_read` po pozivu, pa se ušteda **mjeri** umjesto
da se pretpostavlja.

### 4. Što se točno promijenilo u tekstu — dokazano usporedbom

Stari predložak i novi (system + user) uspoređeni su red po red. Rezultat: **437 redaka s
obje strane, točno 5 uklonjenih i 5 dodanih**, sve namjeravane:

1. Uvod: "Evaluate the following match" → "Evaluate the match given in the next message"
2. i 3. `Ranking trend` maknut iz oba bloka igrača
4. "risk_notes against your key_factors and the data above" → "…and the match data"
5. "Read the Wind figure in Conditions above" → "…in the Conditions section"

Točke 4 i 5 su bile nužne: upute sada dolaze PRIJE podataka, pa je "above" pokazivalo u
krivi smjer. Namjerno su zamijenjene formulacijom **bez** riječi above/below, da se ne
razbiju pri sljedećem preslagivanju.

**Sve ostalo je znak po znak isto — promijenjen je samo redoslijed.**

### 5. Jedini stvarni rizik: redoslijed

Upute su prije dolazile POSLIJE podataka, sada dolaze PRIJE. To je standardna i općenito
preporučena struktura, ali jest promjena konteksta u kojem model radi. **Pratiti prvih
20-30 analiza** — posebno raspon pouzdanosti i udio `NO SELECTION`. Ako se ponašanje
vidljivo promijeni, era `61999517` je jasno odvojena u `context_snapshot` pa se usporedba
sa `a0424315` može napraviti egzaktno.

### 6. `ranking_trend` — uklonjen, ne napunjen

Nalaz od 29.08.2026 13:11: polje **nikad** nije imalo vrijednost — u kodu nije postojalo
nijedno mjesto koje ga postavlja, pa je model od uvođenja čitao doslovno `Ranking trend: N/A`.
Šesti slučaj iste obitelji tihih praznih polja.

Izmjereno 08.09. prije odluke:

- **naši podaci to ne mogu dati** — medijan raspona zabilježenih rangova po igraču je
  **6 dana**, nijedan igrač nema 28+, a ATP ljestvica se mijenja tjedno;
- **`/atp/ranking/singles` ignorira `date` i `rankDate`** — uvijek vraća tekuću listu;
- **"Get Player Ranking History" je na drugom hostu** (404 na našem).

Da se napuni, trebala bi tjedna snimka ljestvice i 6-8 tjedana čekanja prije prvog mjerenja.
Prior je slab: ELO se mijenja poslije svakog meča i imamo ga po podlozi (težina 19),
`recent_form` nosi 17, a već šaljemo `form_5`, `form_10`, `form_trend`, `avg_opp_elo`.
Rang po konstrukciji kasni do 52 tjedna. **Odluka: maknuto.**

---

**Testovi:** novi odjeljak 36 (27 provjera). Odjeljak 31 (provjera placeholdera u oba
smjera) proširen je da pokriva OBA predloška — inače bi tiho prestao provjeravati ono zbog
čega postoji. Žig ere je izvučen u konstantu `_ERA_RULES_HASH` (bio je upisan doslovno na
14 mjesta u dva paketa), s poviješću era u komentaru.

**Što NIJE dirano:** težine (v18), pravila podloge, sve determinističke provjere i kazne,
struktura tiketa i konsenzusni bonus iz jutarnje izmjene.

---

## 2026-09-08 12:07 — REVIZIJA HARD MODELA NA KRAJU US OPENA: struktura tiketa,
## prag pouzdanosti, tržišni konsenzus u bodovanju, dva popravka oznaka rundi.

**Povod:** korisnikov zahtjev nakon što su svi tiketi u zadnje vrijeme išli u analysis-only,
uz prijavu da su oznake rundi na US Openu pokvarene (isti dan viđeni QF, SF i F) i traženje
da se iz odds-API podataka izvuče nešto s predikcijskom vrijednošću.

`rules_hash` OSTAJE `a0424315` — prompt nije diran ni jednim slovom. Sve izmjene su u
kodu koji provodi selekciju i u ulaznim podacima. Obrazac "prompt bilježi, kod provodi".

---

### 1. Struktura tiketa: 3-6 parova, kombinirana kvota 4,0-50,0 (bilo 4-6 / 6,0-40,0)

Korisnikova odluka. Simulacija na 36 stvarnih dana od 04.08.2026 (302 razriješene analize,
ulog 50 po tiketu), kroz **stvarni** `_find_best_combination` i `_score_combo`:

| postavka | dana | W | L | ROI | raspodjela nogu |
|---|---|---|---|---|---|
| 4-6 para, 6-40, conf 63 (staro) | 9 | 0 | 9 | **-100,0%** | 4×7, 5×2 |
| 3-6 para, 4-50, conf 60 (novo) | 20 | 3 | 17 | **-34,6%** | 3×14, 4×5, 6×1 |
| isti raspon uz stari prag 63 | 14 | 2 | 12 | -37,5% | 3×8, 4×4, 5×2 |
| 3-6 para, 3-50, conf 60 | 24 | 5 | 19 | -29,1% | 3×22 |
| 2-6 para, 2,5-50, conf 60 | 28 | 7 | 21 | -30,7% | 2×24 |
| 1 par (najbolji dnevni) | 35 | 23 | 12 | -6,9% | 1×35 |

Novi raspon je bitno bolji od starog (−100% → −34,6%), ali **nije pozitivan**. Bodovanje
stvarno preferira manje nogu — trojac je izabran 14 od 20 dana, što je i bila namjera.

**ISPRAVAK VLASTITE RANIJE BROJKE:** prva skica simulacije imala je `break` nakon prvog
broja nogu koji dade valjanu kombinaciju; stvarni kod ga nema (prolazi sve od max do min i
bira po bodovima). Ta je skica davala −67,9% za novu postavku i +4,3% za jedan par — oboje
netočno. Točno je −34,6% i −6,9%. **Nijedna struktura tiketa sama po sebi nije pozitivna**,
uključujući pojedinačnu okladu. Jedina pozitivna skupina u cijelom paketu je tržišni
konsenzus (točka 3 niže). Buduća mjerenja ove vrste moraju ići kroz pravi kod.

### 2. Prag pouzdanosti 63 -> 60

Pojedinačne oklade ravnim ulogom, isto razdoblje:

    conf >= 63 (stari prag)  n=185  63,2%  ROI -12,5%  bootstrap CI [-22,8%, -2,4%]
    conf 60-63               n= 84  70,2%  ROI  +4,7%
    conf 63-65               n= 97         ROI  -8,4%
    conf 65-68               n= 45         ROI -35,4%

Interval za `conf>=63` NE prelazi nulu — jedini statistički čvrst nalaz u paketu, i
negativan je. Prag 63 je aktivno birao skupinu koja gubi. Nije spušten ispod 60: pojas
58-60 je bučan i split-half mu okreće predznak (-5 / +11).

Ovo je TREĆA neovisna potvrda nalaza iz memorije "confidence je mrtva varijabla"
(17.08. Brier gori od konstante; 26.08. parcijalna korelacija; sada ROI po pojasu).

### 3. NOVO — tržišni konsenzus ulazi u bodovanje kombinacija

**Prvi signal u projektu koji je prošao dvostupanjsku kapiju iz `DECISION_INPUTS.md`**
(nađen na Cincinnatiju, potvrđen na US Openu, oba neovisno pozitivna).

Mjeri se razlika između konsenzusa ~47 kladionica (`market_p`, već poravnat na našeg
player1 u `agent/market.py:find_for_pair` — poravnanje provjereno 08.09.) i devigirane
SuperSport cijene, u postotnim bodovima, za NAŠ PICK.

    gap >= +1pp   n= 61 | pogodak 83,6% | edge +10,5pp | ROI +11,3%
    gap <  +1pp   n=108 | pogodak 62,0% | edge  -2,0pp | ROI  -9,2%

    bootstrap 95% CI za edge (gap>=+1): [+0,93pp, +19,20pp]  -> NE prelazi nulu
    permutacijski test na razliku edgea:  P = 0,036
    kontrola cijene (isti pojas kvote):   +8,3 / +10,6 / +15,3 / +44,9pp -> zbirno +21,6pp
    podjela po datumu:                    +11,5% i +11,1%
    po turniru:                           US Open +11,8% (n=47), Cincinnati +9,5% (n=14)
    pokrivenost:                          100% analiza od 30.08.2026

**Izvedeno kao BONUS u `_score_combo`, NE kao tvrdi filtar.** Tri ograde, zapisane i u kodu:
1. Monotonost nije čista — pojas `gap <= -1pp` ide +6,8pp (n=21), a -1..-0,3 ide -10,9pp.
2. n=61 je malo, a prag +1pp odabran gledajući podatke. Osjetljivost: +0,5 -> +6,1%,
   +1,0 -> +11,3%, +1,25 -> +17,4%, +1,5 -> +8,7%, +2,0 -> +7,8%. Svi pozitivni, vrh bučan.
3. NA TIKETU NIJE DOKAZAN: simulacija 3-6 parova uz uvjet `gap>=+1` daje samo 3-4 dana s
   dovoljno kandidata (0W). To NIJE dokaz da ne radi — uzorak je premalen za bilo kakav
   zaključak u bilo kojem smjeru.

Prag za sljedeću odluku: ako se do kraja listopada 2026 skupi 60+ pickova uz `gap>=+1` i
skupina ostane iznad +5pp edgea -> razmotriti podizanje u tvrdi uvjet. Ako padne ispod
nule -> maknuti bonus.

**Usput izmjereno i ODBAČENO:** raspon među kladionicama (`market_spread`) ne nosi ništa
(r=+0,015, P=0,844); uski i široki raspon daju +0,9% i -5,2%.

### 4. Bodovanje kombinacija: dvije stvari koje su radile PROTIV mjerenja

- `weakest_penalty`: faktor 1,5 -> 0,6, sidro 68 -> 63. Kazna je gurala izbor prema visokoj
  pouzdanosti, a to je upravo skupina koja gubi (65-68 ide -35,4%). Sidro 68 značilo je da
  je SVAKI pick ispod 68 kažnjen, uključujući najbolji pojas 60-63.
- `extra_penalty`: sidro 4 -> `TICKET_CONFIG["min_matches"]`. Uz staru fiksnu četvorku
  trojac bi dobio SKRIVENI BONUS od +3 boda ((3-4)*3 = -3), što nije bila namjera.

### 5. Oznake rundi — dva popravka

**Stanje prije (izmjereno na bazi 08.09.2026 12:07):**

    US Open 2026:   R64 69 (smije 32) | R32 27 (16) | R16 11 (8) | QF 5 (4) | SF 4 (2)
    Cincinnati:     R16 21 (8) | SF 5 (2) | F 3 (1)
    Winston-Salem:  R16 34 (8) | QF 10 (4)

**(a) Dvostruko brojanje pri ponovnom pokretanju** — `_verify_late_rounds` spajao je
`db_history` s današnjim mečevima bez uklanjanja duplikata, pa se meč koji je raniji run
istog dana već upisao brojao dvaput i spuštao za jednu rundu (izmjereno na Winston-Salemu
28.08.: Buse-Bonzi SF->QF, Duckworth-Fery F->SF). Sada se retci iz baze koji se poklapaju
s današnjima po (datum + oba prezimena) preskaču. Bilo označeno "POPRAVAK ZA POSLIJE US
OPENA" — US Open je gotov.

**(b) Grand Slam prvo kolo je R128, ne R64** — ždrijeb od 128 igra prvo kolo kroz 2-3 dana
s ~21 mečom dnevno; 21 <= 32 (dnevni maksimum za R64), pa je `_infer_rounds` oznaku
propuštao kao moguću. Nemoguća postaje tek zbrojena kroz turnir. Provjera na razini turnira
proširena je s F/SF/QF na cijelu ljestvicu, ali SAMO za Grand Slam — jedina razina gdje
veličina ždrijeba ne varira (uvijek 128). ATP 250/500/Masters se u ranim rundama i dalje
NE diraju.

**(c) Usput zatvorena stavka "ZA REVIZIJU" od 07.08.2026** — ljestvice u `_infer_rounds`
mogle su vratiti ISTU oznaku koja je maloprije proglašena nemogućom (npr. 6 mečeva
označenih QF: `n >= 4` vraćalo je opet QF). Sada izvedena runda mora biti strogo ranija.

### 6. Uklonjena tiha nedosljednost

`_clay_fatigue_ok` je imao hardkodiran prag `63.0` uz docstring koji ga zove "tiketni prag".
Spuštanjem praga na 60 postao bi kriva konstanta; sada čita `TICKET_CONFIG["min_confidence"]`.
Clay-only, hard se time ne dira.

---

**Testovi:** `test_cap_and_weather.py` odjeljak 35 (24 provjere) pokriva sve gore navedeno,
uključujući regresijske testove za oba kvara rundi i provjeru da `rules_hash` ostaje
`a0424315`. Dva testa koja su čuvala STARE vrijednosti (prag 63, granice 4-6/6-40) i jedan
u `test_provisional_schedule.py` koji je tvrdio da tržište ne dira selekciju ažurirani su
na novo stanje — ostaviti ih bilo bi da paket tvrdi nešto što više nije istina.

**Što NIJE dirano:** prompt, težine (v18), `_HARD_GS_MIN_CONF` (65 — 63-65 je najgori GS
pojas, -10,3pp), `_UNDERDOG_MIN_ODDS` (2,00), `_EDGE_CAP`/`_UNDERDOG_EDGE_CAP`, oprezna
zona 1,43-1,60 i njezino ograničenje na 1 pick po tiketu.

---

## 2026-09-06 11:20 — REVIZIJA SVIH OTVORENIH ZAPISA U KODU: pet zatvoreno,
## dva bila napravljena a vodila se kao odgodjena, pet ostaje otvoreno.

**Povod:** korisnikovo pitanje jesmo li ikad prosli kroz sve komentare tipa "premjeriti
kasnije" koje smo ostavljali po kodu. Nismo — ovo je prvi sustavni prolaz.

Pronadjeno je 20 takvih zapisa. Svaki mjerljiv je izmjeren na danasnjem korpusu (n=414).

### ZATVORENO — izmjereno i PALO

**1. Interakcija temperatura x servisna prednost** (`predictor.py`, zapisano 26.08.)
Izgledalo je dramaticno: hladno 73,1% sa servisnom prednoscu naspram 50,0% bez, toplo
51,3% naspram 73,1% (obrnut predznak). Tada neprovjerljivo jer je starija polovica imala
n=4. Sada n=236 i split-half je moguc:

    1. polovica (07.-25.08.):    hladno 66% / 53%  |  toplo 51% / 75%   <- obrat postoji
    2. polovica (25.08.-06.09.): hladno 74% / 67%  |  toplo 67% / 64%   <- obrata NEMA

Obrat u toplom urusio se s (51 naspram 75) na (67 naspram 64). **Ne replicira se.**

**2. Mentalna izdrzljivost / povratak iz zaostatka** (`predictor.py`)
Prvo mjerenje: 75,0% (n=20) naspram 68,6% (n=51), ali trebalo je harvestati povijest.
Sada izvedeno iz `player_match_history`: 374 meca s 3+ seta, 136 igraca, 368 nasih pickova
s izracunljivim udjelom povrataka.

    r(postotak povrataka naseg picka, edge) = -0,059  P=0,259  n=368
    cesto se vraca (50%+):  n=193  edge -1,6pp
    rijetko:                n=175  edge +5,0pp

Smjer je **obrnut** od prvog nalaza i nije znacajan. Ovo ujedno zatvara korisnikov
prijedlog od 06.09. da se u Bo5 gleda "koliko se puta vratio od 0-1 ili 0-2".

**3. Hold jaz >= +7pp** (`predictor.py`, kazna razmatrana 17.08. i NIJE uvedena)
Bilo 47,8% (n=23) naspram 71,4% (n=56), P=0,046. Sada n=59:

    vodi 7pp+   n=59 | edge -3,1pp P=0,611   |   split-half -11,6pp pa +5,1pp
    vodi 3-7pp  n=66 | edge -2,5pp
    izjednaceno n=84 | edge +4,4pp

Predznak se okrece. **Dobro sto kazna nije uvedena** — bio bi cetvrti nalaz koji pada.

### ZATVORENO — izmjereno, ishod NEUTRALAN

**4. Visoke kvote na hardu** (`ticket_builder.py`, `_UNDERDOG_MIN_ODDS = 2.00`)
Ograda je glasila: od 36 pickova >=2,00 u sezoni samo 1 je hard, pa za hard nemamo dokaza.
Sada ih ima 25:

    hard >= 2,00     n=25 | stvarno 44,0% | trziste 43,7% | edge +0,3pp | P=0,980
    hard 1,75-2,00   n=45 | edge +3,1pp
    clay >= 2,00     n= 7 | edge +14,2pp  |  grass >= 2,00  n=3 | edge -5,5pp

Tocno na cijeni. Granica 2.00 ostaje jer nema dokaza ni za pomicanje gore ni dolje.

### DJELOMICNO ZATVORENO

**5. Protivnikovo opterecenje x runda** (`run_daily.py`)
Dio o RANIM rundama potvrdio se u smjeru "protivnik koji je igrao nije problem", ali je
razlika sada +1,0pp umjesto zabiljezenih +6 do +10pp — dakle blizu nule.
R16/QF i dalje ima **n=10** i ostaje nemjerljiv. Stavka OSTAJE otvorena.

### BILA NAPRAVLJENA, A VODILA SE KAO ODGODJENA

Dvije stavke iz zapisa od 29.08. bile su **ucinjene istog dana**, a komentar ih je do danas
vodio kao "ODGODJENO na poslije US Opena":

- **prikaz imena picka iz baze** — `utils.helpers.pick_ledger` postoji i koristi se u
  `pages/1_Dnevni_Listic.py`, `pages/2_Arhiva.py` i `utils/email_sender.py`
- **`confidence < 50` kao "no selection"** — `MIN_PICK_CONFIDENCE = 50.0` i
  `is_no_selection()` postoje i provode se kroz `_conf_floor_ok`

Obje su sada oznacene kao ucinjene, uz zadrzan izvorni tekst radi traga.

### JOS OTVORENO (s razlogom)

| stavka | gdje | zasto ceka |
|---|---|---|
| `ranking_trend` nikad nije popunjen | `predictor.py` | popraviti ili maknuti — oboje mijenja prompt |
| pristranost `return_won` (+2,33pp) | `data_fetcher.py` | pragovi pravila 13 ugadjani PROTIV nje |
| `_CITY_UTC_OFFSET` (14/37 gradova krivo) | `data_fetcher.py` | rok listopad 2026. |
| oznake rundi plutaju (`_verify_late_rounds`) | `predictor.py`, `config` | dvostruko brojanje danasnjih meceva |
| grass mrtva zona 1,43-1,60 | `ticket_builder.py` | revalidirati prije iduce trave |
| pravilo 11 (domaci teren) | `ticket_builder.py` | kandidat K2, mijenja `rules_hash` |
| prompt tvrdi zonu 1,43-1,90, kod ima 1,43-1,60 | `ticket_builder.py` | kandidat K5, mijenja `rules_hash` |

### PRAVILO KOJE IZ OVOGA SLIJEDI

Zapis "premjeriti kasnije" bez datuma i praga nije obveza nego biljeska. Od danas svaki
takav zapis mora nositi **sto se mjeri, na kojem uzorku i koji je prag** — isto sto kapija
trazi od kandidata (`DECISION_INPUTS` sekcija 0). Zapisi bez toga su se ovdje pokazali kao
najskuplji: dva su cekala tri tjedna nakon sto su vec bila rijesena, a tri su drzala ziva
ocekivanja koja su danas pala iz prvog mjerenja.

8 novih check-ova (sekcija 34) koji paze da zatvorena stavka nosi **ishod**, a otvorena
ostane vidljivo otvorena.

---

## 2026-09-06 10:55 — ANALIZA GUBITAKA I KRETANJA KVOTA: tri nova kandidata,
## cetiri odbacena nalaza. Nista nije uslo u kod osim baznih stopa.

**Povod:** korisnikovo pitanje jesmo li ista naucili iz analiza gubitaka od 30.08. i
ima li signala u kvotama drugih kladionica koje prikupljamo preko Odds API-ja.

### ANALIZE GUBITAKA OD 30.08. (n=25)

Oznake koje je agent sam dao: CONTRADICTED 25, CONFIRMED 21, NOT CONFIRMED 17,
INSUFFICIENT 5. Ali kad se izvuce sto je stvarno proglaseno POTVRDJENIM uzrokom, ostaju
**tri tvrdnje**, od kojih su dvije isti mec: forma protiv elitnih protivnika (1x) i
kalibracija po rundi R16/QF (2x, isti mec).

**Jedini obrazac koji se ponavlja je R16/QF** — izmjereno -4,8pp (n=72, P=0,398), uz
poznato da su oznake rundi ~43% krive. Preslabo za bilo kakav zahvat.

**Problem poslusnosti:** prompt izricito kaze da je "No model change justified by this
match" najcesce tocan odgovor. **17 od 25 analiza ipak je predlozilo izmjenu.** Kontrolna
tablica dodana danas u 10:27 trebala bi to smanjiti; provjeriti na iducim analizama.

### ZASTO SMO FULALI — struktura cijene, ne statistika igraca

Usporedba 27 promasaja i 77 pogodaka na US Openu: razlikuju se SAMO cijena (1,54 naspram
1,39, P=0,020), trzisna vjerojatnost (P=0,033), ELO jaz (P=0,099) i rank jaz (P=0,088).
Servis, hold, return, forma, umor, kvaliteta protivnika i povijest turnira su **ravni**.

Ispod toga stoji stvarni kvar:

    pojas kvote      staro (do 29.08.)   US Open      cijeli korpus
    1,20-1,30            +6,0pp           +23,2pp        +8,8pp
    1,35-1,43            -6,1pp           -17,8pp        -7,9pp   <- NIJE u kodu
    1,43-1,60           -12,1pp           +16,4pp        -9,4pp   <- oprezna zona

**Oprezna zona pocinje na 1,43, a rupa pocinje na 1,35.** -> kandidat K5.

Pet gubitaka na US Openu ispod kvote 1,20 (Musetti 1,04, Jodar 1,06, Fritz 1,12,
Djokovic 1,15, Fils 1,18) izgleda dramaticno, ali na 53 takva meca idemo 83,0% naspram
ocekivanih 85,3% — **varijanca, ne obrazac**.

### KRETANJE KVOTA — najcisci negativan nalaz dosad

167 meceva, 2-8 snimaka po mecu, 50 kladionica.

    r(pomak cijene kroz dan, pobjeda)              = +0,077  P=0,321
    r(pomak cijene kroz dan, EDGE naspram cijene)  = +0,007  P=0,927

Drugi red je pravo pitanje. **Kad se uzme u obzir zavrsna cijena, pomak ne dodaje nista.**
Sirova korelacija s pobjedom postoji samo zato sto pomak korelira s cijenom. Medijan pomaka
je +0,22pp — trziste se kroz dan jedva mice. Skupine nisu monotone (mirno trziste je
najbolje, +10,7pp), dakle nema mehanizma.

Potvrdjeno usput: nas model 10pp+ IZNAD trzista ide -7,0pp, ISPOD trzista +6,1pp — pravilo
koje je vec u promptu i drzi se.

### NOVI KANDIDATI (DECISION_INPUTS 0a) — nista od ovoga NIJE u kodu

- **K5 oprezna zona treba od 1,35**: pojas 1,35-1,43 nosi n=53, -7,9pp, isti predznak u
  obje ere. PRAG: na iducem turniru -5pp ili gore uz n>=20.
- **K6 siroko neslaganje kladionica + kvota 1,40+**: n=27, +29,0pp, P=0,002; split-half
  +13,1/+16,8, bootstrap [+3,5, +25,0]. **ALI nemonotono** (usko +3,8, srednje -10,2,
  siroko +15,0) i jedan od dvadesetak testova na istom skupu. PRAG trazi I monotonost.
- **K7 sharp naspram konsenzusa**: +6,2 / +0,4 / -6,4pp, monotono ali r=+0,028 i rep n=17.

### ODBACENO MJERENJEM

kretanje kvote kroz dan (r=+0,007), broj snimaka po mecu (nemonotono, "6+" je zamjena za
vaznost meca), kratke kvote kao problem (varijanca), R16/QF kao uzrok (P=0,398 uz 43%
krivih oznaka rundi).

### JEDINA IZMJENA KODA

`_LOSS_BASE_RATES` dobio je tablicu **strukture pojasa cijene** i izricitu zabranu
objasnjenja "trziste se pomaknulo protiv nas" (uz brojku P=0,927). Cilj: da analiza gubitka
prestane optuzivati servis i formu za mec koji je jednostavno bio u nasem najgorem pojasu
cijene. 13 novih check-ova (sekcija 33).

**K6 NIJE implementiran iako je P=0,002** — po kapiji uvedenoj isti dan to je otkrice, ne
nalaz. Zaobici kapiju na prvoj jakoj brojci znacilo bi da je nemamo.

---

## 2026-09-06 10:27 — PRVA VANUZORACNA PROVJERA: dva pravila uklonjena, kapija uvedena,
## scouting azuriran. `rules_hash` NETAKNUT (a0424315).

**Povod:** US Open je dao 104 nove razrijesene analize — prvi uzorak koji NIJE koristen za
pronalazenje ijednog naseg pravila. To je prva prava provjera onoga sto smo uveli 30.08.

### POLAZNA BROJKA — model je bolji nego ikad

    US Open: 77/104 = 74,0% | trziste ocekivalo 69,2% | edge +4,8pp (P=0,290)

Prvi put smo iznad trzista na ozbiljnom uzorku. Ali nijedan tiket nije izasao.

### NALAZ 1: tri pravila od 30.08. ne repliciraju se

Sva tri su pri uvodjenju imala P = 0,008 / 0,026 / 0,001.

| pravilo | ocekivano | US Open |
|---|---|---|
| tie-break vodstvo | -8,0pp | **+7,9pp** |
| Med-Low scouting | -38,7pp | **+10,7pp** |
| povijest na turniru | r=+0,167 | **r=-0,151** |

**Stopa replikacije: 0 od 3.** Zakljucak nije "prag 0,05 je prestrog" nego "ni 0,05 nije bio
dovoljan" — zato je uvedena kapija (vidi nize), a ne labaviji prag.

### NALAZ 2: analize gubitaka nemaju kontrolnu skupinu

Revizija svih 194 spremljene analize: okrivljuju ELO u 82%, formu u 79%, servis u 78%,
hold u 64%, umor u 47% slucajeva. Usporedba s pobjedama (268 pobjeda / 146 poraza):

    faktor                  pobjede   porazi        P
    ELO jaz (podloga)         145,1    107,2    0,011   <- razlikuje, i ELO NAM POMAZE
    ELO jaz (overall)         137,8     92,4    0,004   <- razlikuje, i ELO NAM POMAZE
    poeni na servisu            1,6      1,7    0,708   <- ISTO
    hold %                      3,0      3,3    0,702   <- ISTO
    return %                   -0,7     -0,9    0,682   <- ISTO
    forma 5 / forma 10          0,1/0,6  0,3/0,5 0,64/0,81  <- ISTO
    kvaliteta protivnika       85,1     76,8    0,662   <- ISTO
    dani odmora                 0,1      2,7    0,480   <- ISTO

Cetiri od pet najcesce optuzenih faktora ne razdvajaju nista, a peti (ELO) je jedini koji
radi — i to u NASU korist. To je hindsight koji smo svaki dan zapisivali kao nalaz.

### NALAZ 3: cetiri neiskoristena post-match polja, jedno vrlo jako

    omjer winneri/greske  r = +0,705  P<0,0001  n=104   <- najjaca veza u projektu
    neforsirane greske    r = -0,552
    uspjesnost na mrezi   r = +0,445
    winneri               r = +0,368

Prikazivala su se u analizi gubitaka, nikad izmjerena. Post-match su, dakle iskljucivo za
objasnjenje — ali su daleko bolje objasnjenje od servisnih postotaka.

### STO JE PROMIJENJENO

**UKLONJENO** (kod, ne prompt):
- kazna -4pp za tie-break vodstvo (`predictor._apply_measured_penalties`) — predznak se
  okrenuo izmedju dva nezavisna uzorka; `_tb_pct` i konstante zadrzani za premjeravanje
- Med-Low VETO na tiketu (`ticket_builder._scouting_ok` sada bezuvjetno True) — zbirno je
  i dalje -21,5pp, ali to nosi jedan uzorak od 18 meceva koji drugi opovrgava; veto je
  najjaci moguci zahvat i za njega n=29 s okrenutim predznakom nije dovoljno

**ZADRZANO** (izmjereno da se drzi):
- kazna -5pp za trzisnog autsajdera — **jedino pravilo s ISTIM predznakom u obje ere**
  (staro REL -15,2pp, US Open REL -6,7pp, zbirno -7,9pp)
- kazna -4pp za Med-Low profil (razmjerna, za razliku od veta)
- kazna -5pp za pojas 65-68 — na cijelom hard korpusu -18,3pp, P=0,004, n=53
- **hard GS prag 65%** — moja preporuka 06.09. da se spusti na 63 je POVUCENA prije
  implementacije. Mjerenje na svim Grand Slamovima: conf 63-65 je NAJGORA skupina
  (-10,3pp, n=32), a prag je upravo izbacuje. Spustanje bi je pustilo unutra.

**POPRAVLJENO:**
- `_LOSS_BASE_RATES` dobio kontrolnu tablicu pobjeda/poraza, popis varijabli koje NE
  razdvajaju nista, upozorenje o stopi replikacije i blok o winnerima/greskama
- omjer winneri/greske dodan kao istaknut redak u `_format_match_stats`
- tvrdnje o tie-breaku i R16/QF u baznim stopama uskladjene s novim mjerenjima

### UVEDENO: dvostupanjska kapija (DECISION_INPUTS sekcija 0)

Otkrivanje smije biti labavije nego dosad (i ispod P<0,10), ali nijedan nalaz ne ulazi u kod
bez potvrde na turniru na kojem NIJE nadjen, uz unaprijed zapisan prag. Uz postotak pogodaka
pratimo i **stopu replikacije** kao metriku zdravlja modela.

### REGISTAR KANDIDATA (DECISION_INPUTS sekcija 0a) — nista od ovoga NIJE u kodu

- **K1 pickovi ispod praga 63% tuku trziste** — jedini nalaz koji nam se REPLICIRAO:
  staro +2,5pp, US Open +11,4pp, zbirno +6,7pp (n=121) naspram -2,7pp za 63+.
  Namjerno nije implementiran isti dan kad je kapija uvedena.
- **K2 pravilo 11 (domaci teren)** ide u krivom smjeru: protivnik doma +7,5pp (n=30),
  nas pick doma +7,4pp (n=35), nitko doma -1,9pp (n=271)
- **K3 Bo5 pojas 1,30-1,50**: -12,2pp (n=26)
- **K4 winneri/greske kao PRE-match varijabla** — ceka izvor sezonskih podataka

### SCOUTING AZURIRAN (102 profila u Excelu, 103 u Supabaseu)

- u `strengths` dodan **percentil** holda i returna naspram 110 igraca koje pratimo —
  dosad je model vidio "hold 80,8%" bez ikakvog mjerila je li to dobro ili lose
- u `note` (NE ide u prompt) dodana **nasa vlastita evidencija**: koliko puta smo igraca
  pickali i s kakvim ishodom, te koliko je puta kao protivnik srusio nas pick
- **brojke u profilima NISU bile zastarjele** — medijan odstupanja izmedju upisanog i
  danasnjeg holda je 0,03pp, nijedan profil nije odstupao 1,5pp+. Osvjezavanje bi bilo
  prazan posao i nije napravljeno.
- **stilske oznake NISU mijenjane**: automatska provjera nasla je 4 "proturjecja", ali tri
  su lazna (kljucne rijeci hvataju "fast serve, NOT a big server" i Alcarazov "defense").
  Bez boljeg kriterija ne diramo.
- **pouzdanost profila NIJE dizana**: 7 Med-Low igraca ima 5+ nasih analiza, ali podizanje
  tiera mijenja ponasanje prompta i gasi kaznu — to ide kroz kapiju, ne odmah.

### ODBACENO NA TEMELJU MJERENJA (ne otvarati bez novih podataka)

- **tablica promasaja po igracu** (korisnikov prijedlog -2pp/+2pp): oba citanja mjerena
  walk-forward. Skupina koju bi pravilo kaznilo ide +2,1pp, koju bi nagradilo -0,3pp.
  Citanje "protivnik nas rusio" monotono RASTE: 0x -2,7pp, 1x +0,8pp, 2x +6,9pp, 3+x +7,4pp.
- **prag P<0,10**: na 84 testa daje 3 dodatna nalaza (dva su "razlika u visini", vec
  oborena kao r=+0,005 naspram pobjede) uz dvostruko vise ocekivanih laznih pozitiva —
  omjer stvarnih nalaza pada s ~1,8 na ~0,6.
- **prozor 2 godine za mladje**: r = +0,118 (<=24 g.) / -0,143 (25-27) / +0,085 (28+).
- **Historical Match-Up Context, treci put**: s korisnikovom tocnom definicijom
  (stil + kvota + hold) medijan je 1 slican slucaj po mecu, 31% meceva nema nijedan.
- **odvojene GS statistike**: API ih ne nudi (`surface-summary` daje po godini i podlozi).
- **distance covered**: nema ga ni na jednom endpointu.
- **Bo5 povratci 0-2**: izvedivi iz rezultata, ali imamo 75 Bo5 meceva ukupno.

### OGRANICENJE KOJE OSTAJE

`days_rest` je i dalje samo razlika DATUMA. Sat proslog meca ne postoji u izvoru —
`past-matches` vraca sve datume kao `T00:00:00.000Z`. Za sate bi trebalo graditi vlastitu
evidenciju iz `local_time` nasih analiza.

Provjera: 18 novih check-ova (sekcija 32) + 5 uskladjenih u sekciji 29.

---

## 2026-08-31 18:31 — REVIZIJA OPISA SLOJEVA ODLUKE: dva ispravka, nula promjena ponasanja.

**Povod:** korisnik je zatrazio provjeru cijelog opisa "sto ulazi u prosudbu za pick" nakon
sto se pokazalo da je jedna tvrdnja iz tog opisa bila netocna (prag Fery veta). Provjera je
napravljena protiv koda i protiv baze, sloj po sloj.

### POPRAVLJENO

**B2 — zastarjeli opis oprezne zone.** `_hard_caution_zone_count` je od 26.07.2026 u
docstringu tvrdio "1.43-1.90", a racunao po `_HARD_CAUTION_ZONE = (1.43, 1.60)`. Ponasanje
je bilo ispravno cijelo vrijeme; ispravljen je samo opis.

**B3 — dvije mrtve varijable prompta.** `p1_last_match` i `p2_last_match` su se dohvacale i
prosljedjivale u `.format()`, ali predlozak nema te placeholdere — `str.format` visak tiho
ignorira. Datum zadnjeg odigranog meca dakle NIKAD nije dosao do modela, iako smo mislili da
jest. Argumenti su maknuti (ne dodani u predlozak — to bi mijenjalo `rules_hash` usred
Grand Slama); podatak i dalje stoji u `context_snapshot`.

### ZAPISANO, NIJE DIRANO (`rules_hash` ostaje `a0424315`)

**B1 — prompt i kod ne pokrivaju isti raspon kvota.** Hard pravilo 3 govori o zoni
**1,43-1,90** i izricito tvrdi da "the ticket builder allows at most ONE hard pick from the
1.43-1.90 zone per ticket". Kod pokriva **1,43-1,60**. Model dakle dobiva netocnu informaciju
o vlastitom sustavu, a pickovi u 1,60-1,90 nemaju nikakav deterministicki backstop.
Mjerenje od 30.08. sugerira da je uzi raspon ispravniji (1,60-1,80 daje +1,5pp), pa se
uskladjuje TEKST PROMPTA. **Odgodjeno do poslije US Opena** (korisnikova odluka 31.08.2026)
jer izmjena prompta mijenja `rules_hash`.

### STO JE PROVJERENO I ISPRAVNO JE

- **predlozak**: 100 placeholdera, svi proslijedjeni, nijedan nedostajuci (AST usporedba)
- **igracka polja**: u eri v15+ (61 analiza, 22.-31.08.) svih 27 mjerenih polja popunjeno
  100% za oba igraca; jedina iznimka je poznati `ranking_trend` (0%, nema pisaca)
- **tezine**: hard v18 potvrdjen iz baze
- **deterministicki sloj**: redoslijed strop 70 -> deklarirani capovi -> mjerene kazne ->
  `fair_odds`; sve cetiri kazne prisutne
- **prag pouzdanosti se primjenjuje na 100% redaka** (provjerena sumnja da meč s nepoznatom
  podlogom zaobilazi floor — sve 525 analiza ima Hard/Clay/Grass)

### OGRADE ZABILJEZENE ISTOM PRILIKOM

- **uvjeti nisu uvijek prisutni**: na svih 20 US Open analiza vrijeme, lokalni sat i sesija
  su prazni jer je `schedule_provisional=True` (raspored za sutra nije objavljen). To je
  namjerno — lazna oznaka "day" bi po pravilu 14 smjela DIZATI pouzdanost — ali znaci da
  pravila o vjetru, vremenu i sesiji na US Openu zasad nemaju nijedan podatak.
- **`market_p` postoji na 36% analiza** u eri v15+; kazna od -5pp za trzisnog autsajdera i
  pravilo "market check" rade samo kad cijena 40+ kladionica postoji (na US Openu 100%).
- **tezine imaju tihi fallback**: ako citanje iz baze baci gresku, koristi se
  `DEFAULT_WEIGHTS` iz configa (22/20/22/17/11/4/4), sto se od v18 razlikuje u 5 od 7
  kategorija. Greska se ispise, run se nastavi.

Provjera: 11 novih check-ova, sekcija 31 u `test_cap_and_weather.py` — usporedjuje skup
placeholdera predloska sa skupom argumenata poziva i pada u OBA smjera (i na manjak, koji
bi bio `KeyError` u produkciji, i na visak, koji je tiha mrtva varijabla).

---

## 2026-08-30 12:37 — FERY VETO UKINUT. Izmjereno da je rezao našu NAJBOLJU skupinu.
## Selekcijska promjena, `rules_hash` netaknut.

**Povod:** korisnik je pitao treba li prag podignuti s 1 na 2 poraza. Prag je VEĆ bio 2
(moja ranija tvrdnja da je 1 bila je netočna), pa je pitanje postalo je li 2 uopće ispravno.
Pravilo do danas nikad nije bilo izmjereno — nastalo je 18.07.2026 iz jednog slučaja
(Arthur Fery, šest srušenih pickova u tri tjedna), a prag 2 odabran je rasuđivanjem isti dan.

**Uzorak:** 310 riješenih analiza (sve podloge), skupine su tiket-kandidati s conf ≥ 63
(n=246). Sve naspram devigirane tržišne cijene.

### NALAZ — pravilo je okrenuto naopako

    protivnik nas nije rušio     n=187 | stvarno 60,4% | tržište 63,3% | edge  -2,9pp
    srušio nas TOČNO 1x          n= 44 | stvarno 56,8% | tržište 66,9% | edge -10,1pp
    srušio nas 2+ puta           n= 15 | stvarno 93,3% | tržište 70,2% | edge +23,1pp  P=0,050

Skupina koju je veto blokirao (14 od 15) najbolja je skupina u korpusu. Skupina koju veto
nikad nije dirao ("srušio nas jednom") među najgorima je.

### KONTROLE

- **cijena**: unutar istog raspona devigirane cijene (53-85%) kontrola bez povijesti poraza
  daje **-2,8pp (n=153)**; svi kratki favoriti (devig ≥68%) daju **-8,8pp (n=60)**
- **runda**: rane runde +24,5pp (n=5), kasne +22,4pp (n=10) — nije efekt runde. Usporedba je
  posebno jaka jer kasne runde bez povijesti poraza idu **-14,7pp (n=36)** (poznata QF/SF rupa)
- **split-half po datumu**: 100% (n=7) pa 87,5% (n=8)
- **definicija pravila**: predznak isti u sve četiri varijante

        isti turnir, 14 dana:      "1 poraz" -10,1pp (n=44) | "2+" +23,1pp (n=15)
        bilo gdje, 14 dana:                  -10,9pp (n=54) |     +6,6pp (n=29)
        bilo gdje, 30 dana:                   -7,9pp (n=56) |     +7,3pp (n=36)
        bilo gdje, cijela sezona:             -5,5pp (n=59) |     +6,4pp (n=39)

### MEHANIZAM

Igrač koji je na jednom turniru srušio dva naša picka duboko je u naletu iznad vlastite
razine. Naš sljedeći pick protiv njega tada je stvarno jak igrač (kvote 1,11-1,75, tržište
mu daje 70%) i nalet završi. To je hot-hand fade koji radi ZA nas — a pravilo ga je
zabranjivalo. Isti obrazac kao nalaz od 26.08.2026: **naša pravila opreza sustavno uklanjaju
naše najbolje pickove, ne najgore** (pickovi koje su capovi gurnuli ispod praga: 11W-1L).

### PROMIJENJENO

- `ticket_builder._selection_ok` više ne zove `_opponent_beat_us`
- `_opponent_beat_us` ostaje kao promatračka funkcija (zastavice se i dalje računaju u
  `run_daily` i potrebne su za ponovnu provjeru); puni zapis mjerenja je u njezinom docstringu
- ispis u `run_daily` više ne tvrdi da pick neće ući na tiket
- ukinut je time i **posljednji deterministički hot-hand veto** — oprez u cijelosti živi u
  promptu (HARD RULES v1 pravilo 1). Obje mjere koje smo isprobali mjerile su krivu stvar:
  broj pobjeda u turniru (ukinuto 18.07.) i broj poraza koje nam je igrač nanio (danas)
- 18 novih provjera, sekcija 30 u `test_cap_and_weather.py`

### ZAŠTO UKIDANJE, A NE PRAG 3

Na pragu 3 bi od 246 kandidata bila blokirana svega 2. To je ukidanje pravila pod drugim
imenom; iskrenije je reći da pravilo ne valja.

### ODBAČENO — obrnuto pravilo

Podaci sugeriraju veto na "srušio nas TOČNO jednom" (-10,1pp, i negativno u sve četiri
definicije), ali P=0,10-0,16 i rezalo bi 18% kandidata. Premalo dokaza za novo pravilo.
Zapisano kao hipoteza u `DECISION_INPUTS.md`, nije u kodu.

### ZA PONOVNU PROVJERU NAKON US OPENA

n=15 je malen, P je točno na granici, a 12 od 15 slučajeva dolazi iz Cincinnatija i
Montreala. Verzije preko turnira (n=29-39) daju manji efekt (+6,4 do +7,3pp), pa je prava
veličina vjerojatno bliža tome nego +23pp. **Prag za povratak veta:** ako se na 30+ slučajeva
skupina "2+ poraza" spusti ispod tržišne cijene, veto se vraća.

---

## 2026-08-30 12:40 — DUBINSKA REVIZIJA HARD MODELA na ISPRAVLJENIM podacima.
## Dvije nove mjerene kazne + Med-Low veto. rules_hash NETAKNUT.

**Povod:** korisnikov zahtjev za dubinskom revizijom prije US Opena, uz izricitu napomenu
da su ranije analize radjene s krivom post-match statistikom. **Ovo je prva revizija na
punom i ispravno poravnatom korpusu** (vidi unos 11:05 istog dana).

**Uzorak:** 218 razrijesenih hard meceva s kvotama (05.-29.08.2026). Sve mjereno kao EDGE
naspram devigirane cijene (`stvarno - trzisno`), jer sirova stopa pobjede mjeri tezinu
rasporeda, ne nas doprinos.

### POLAZNA BROJKA

    SVI hard pickovi: n=218 | stvarno 60,1% | trziste 62,7% | edge -2,6pp | P=0,427

**Nemamo prednost nad trzistem, ni u jednom pojasu cijene.** To je okvir za sve ostalo:
ne trazi se "zasto smo pali", nego gdje unutar tog prosjeka postoji struktura.

### Q1 — ANALIZE GUBITAKA: sustavni hindsight, potvrdjeno brojkama

46 analiza od 05.08., od toga **45 u starom formatu** (verdiktni prompt stigao 28.08.).

    46/46 predlozilo je promjenu modela
     1/46 zakljucilo je "nema sto mijenjati"

Ako 63%-tni pick gubi 37% vremena, u ~37% slucajeva uzroka NEMA — a analiza ga je nasla
svaki put. Cetiri najcesce preporuke, testirane:

| preporuka | puta | podaci |
|---|---|---|
| vise tezine na formu/momentum | 15x | NEMJERLJIVO (formu biljezimo tek od v15) |
| gledaj tie-break zapis | 8x | **potvrdjeno, ali SUPROTNOG smjera** |
| vise tezine na umor | 7x | null (r=-0,17..0,00, P>0,3, n=37) |
| manje vjere u ELO | 7x | r=-0,009 P=0,921 |

### UVEDENO (deterministicki kod, NE prompt)

**1. Pojas pouzdanosti 65-68 -> -5pp** (`_CONF_BAND_*` u predictor.py)

    conf 60-63: n=44 | stvarno 63,6% | trziste 60,5% | edge  +3,1pp
    conf 63-65: n=96 | stvarno 60,4% | trziste 61,3% | edge  -0,9pp
    conf 65-68: n=52 | stvarno 50,0% | trziste 67,6% | edge -17,6pp  P=0,008

Najrobusniji nalaz revizije: bootstrap 95% CI **[-30,7, -4,1]** ne prelazi nulu; split-half
**-17,2pp i -17,8pp**; drzi na sva tri turnira i u ranim rundama i u R16/QF; susjedni
pojasevi uredni. Sto je posebno: ELO jaz 154 naspram 121, kvota 1,43 naspram 1,58, a
servisna prednost MANJA (0,99 naspram 2,26) — model dolazi na 65-68 na velikom rejting
jazu BEZ potvrde iz servisa. Kazna spusta 65-67 u pojas 60-63 (izmjereno +3,1pp) i time
ispod praga za tiket.

**2. Nas pick vodi u tie-break zapisu 10pp+ -> -4pp** (`_TB_LEAD_*`)

Monotono kroz svih pet pojaseva (n=210): zaostaje 20pp+ **+7,1pp**, zaostaje 5-20 +5,0,
izjednaceno -4,4, vodi 5-20 -9,1, vodi 20pp+ **-8,1pp**. r=-0,154 P=0,026, parcijalno uz
kontrolu cijene isto. Drzi u SVAKOM pojasu cijene (14,8/15,5/19,4pp) i kad oba igraca imaju
4+ tie-breakova. Trazi se 3+ tie-breaka kod oba, inace je postotak sum.

**Pravilo 16 u promptu ovo koristi u SUPROTNOM smjeru** ("ako pick ne vodi u TB i odluc.
setu, cap 62%"). Pravi popravak je izmjena pravila 16 — ali to mijenja `rules_hash` na dan
pocetka Grand Slama. Isti obrazac kao hot-hand (srpanj) i Med-Low (kolovoz):
**prompt REGISTRIRA, kod PROVODI.** Izmjena prompta ide poslije US Opena.

**3. Med-Low scouting -> VETO za tiket** (`_scouting_ok` u ticket_builder.py)

    svi Med-Low:            n=18 | stvarno 22,2% | trziste 60,9% | edge -38,7pp  P=0,001
    Med-Low + favorit 62%+: n= 9 | stvarno 11,1% | trziste 66,9% | edge -55,7pp  P<0,001

Replicira neovisno mjerenje od 17.08. (26,7%, n=15). Kazna od -4pp je red velicine
premala — ti pickovi ne gube 4pp nego 39pp. Kazna OSTAJE u prediktoru (analiza treba
brojku), veto djeluje samo na SELEKCIJU.

### UCINAK — pošteno, izvan uzorka

    kandidati za tiket (conf>=63), CIJELI korpus:
      stari:  n=162 | stvarno 59,9% | trziste 64,3% | edge -4,5pp
      novi:   n= 77 | stvarno 68,8% | trziste 64,4% | edge +4,4pp
      izbaceno: n=85 | edge -12,5pp  P=0,016

    IZVAN UZORKA (pravila iz 1. polovice -> 2. polovica, nikad vidjena):
      stari:  n=78 | edge -6,2pp
      novi:   n=38 | edge -1,0pp        poboljsanje +5,2pp

**Cijena je volumen: broj pickova se prepolovi.** Izbacena skupina je mjerljivo losa
(P=0,016), ali preostala je tek trzisno neutralna, ne pobjednicka. Ovo je skromno
poboljsanje, ne pronadjena prednost.

### ODBACENO — izmjereno pa odbaceno, da se ne ponavlja

- **Trostruke kombinacije varijabli** (korisnikov izricit zahtjev): 980 celija testirano,
  ~49 laznih ocekivano pri P<0,05; **svih 8 najjacih PADA na split-halfu**. n=218 je
  premalo za tri dimenzije. Korisnikov primjer "bolji hold + losiji ELO": n=6, nemjerljivo;
  hold uz jak ELO daje -1,3pp — **hold ne dodaje nista preko ELO-a**.
- **Kretanje kvota**: pomak r=+0,032, raspon medju kladionicama r=+0,029, najbolja kvota
  r=-0,015 (n=57). Sharp naspram prosjeka r=+0,176 P=0,191 je jedini tracak — ceka veci
  uzorak (US Open ce ga dati, `market_lines` pokriva tek 57 od 218 meceva).
- **Vrijeme kao glavni ucinak**: temp/vlaga/vjetar/tlak sve |r|<0,11, P>0,16 (n=189).
- **Temperatura x servisna prednost**: na pragu 26C snazno, na 28C se raspada -> artefakt.
- **Dob x temperatura**: najveci raspon u analizi (do 39pp) ali split-half PADA.
- **Pojedinacne serve/return varijable**: ace, 1. servis, 2. servis, tezinski return, hold
  iz BP, ukupna ucinkovitost — sve |r|<0,08.
- **Dob i visina naspram POST-MATCH statistike**: sve |r|<0,31, nijedno P<0,05.
- **Stil igre iz scoutinga**: baseliner -5,7pp, serve-led -1,3pp, all-court +1,3pp — slabo.
- **Historical Match-Up Context, drugi put**: walk-forward r=-0,016/+0,003/+0,016/-0,011
  (k=5/10/15/20). **I ORACLE verzija koja smije gledati ishode daje r=-0,034.** Susjedstvo
  je stvarno (medijan udaljenosti do 10. susjeda 0,59 naspram 1,20 za nasumican mec), ali
  nema strukture koju bi se moglo naci. Ne otvarati dok korpus ne bude 3-4x veci.

### ZA PRACENJE (hipoteze, nedovoljno dokaza)

- **Dobna razlika**: pick 4+ god stariji -12,7pp (n=29), 4+ mladji +8,5pp (n=26). Smjer se
  replicira i u mjerenju od 26.08., ali P=0,16 i obrazac nije monoton.
- **H2H / zajednicki protivnici**: nas pick bolji +9,3pp (n=26), protivnik bolji -14,4pp
  (n=23), r=+0,151 P=0,178. Smjer smislen, uzorak premalen.
- **Povijest turnira**: potvrdjuje smjer nalaza od 22.08. (+7,3 / -3,2 / -21,2pp), ali samo
  26 usporedivih meceva.
- **R16/QF rupa**: -10,4pp (n=79, P=0,057) naspram +1,3 u ranim i +3,5 u SF/F. Potvrdjuje
  nalaz od 26.08. USPRKOS poznatom kvaru s oznakama rundi — sto ga cini jacim, jer bi sum
  u oznakama efekt razrijedio.

### DEKOMPOZICIJA PORAZA — koliko je uopce nasa krivnja

    od 87 poraza:  39% TIJESNIH (pick osvojio 48%+ poena)  <- varijanca
                   36% srednjih
                   25% NADIGRANIH (<44% poena)             <- stvarni promasaj modela
    za usporedbu:  samo 14% pobjeda bilo je tijesnih

**Dvije trecine poraza nisu greska modela.** A nadigrani porazi imaju ELO jaz **120
naspram 68,7** kod tijesnih — kad nas razbiju, to je na mecevima gdje je rejting rekao
da smo znatno bolji. Isti mehanizam kao pojas 65-68.

### ISPRAVAK VLASTITE PREPORUKE

Predlozio sam "biljeziti formu/umor/kvalitetu protivnika u svaki snapshot" jer je
pokrivenost bila 17%. Provjereno: **u eri v15+ pokrivenost je 100% (61/61)** — onih 17%
odnosilo se na cijeli korpus, ciji je najveci dio stariji od v15. Nema sto popravljati,
samo cekati uzorak. US Open ce dodati ~100 redaka i formu ce uciniti mjerljivom.

### NIJE UVEDENO, PRIPREMLJENO ZA POSLIJE US OPENA

1. **Pravilo 16**: maknuti tie-break kao potvrdu (danas zaobidjeno kaznom).
2. **Pravilo 2(b)**: prosiriti na "spaseni BP" — izmjereno r=+0,831 s hold%, a post-match
   su `bp_saved` i `bp_converted` ALGEBARSKI ISTI BROJ (identicni u 198/198 meceva:
   iskoristeni BP picka = 100 - spaseni BP protivnika). Pravilo 2 trazi "dvostruku
   potvrdu", a ona se moze zadovoljiti istim podatkom u tri odijela. Hold naspram
   serve_pts_won je r=+1,000 — to je vec pokriveno revizijom od 17.08.
3. **Premjeriti Med-Low** kad se skupi 30+ pickova; ako stopa predje ~45%, veto natrag u kaznu.

### ZAMKA ZA BUDUCU ANALIZU

`rules_hash` ostaje **a0424315**, `context_version` 17, prompt netaknut. Sve tri izmjene su
u determinističkom kodu i vidljive u `measured_penalties`. Era se za buducu analizu reze po
**datumu 30.08.2026 12:40**, NE po rules_hashu — isti oprez kao 17.08.

---

## 2026-08-30 11:05 — POST-MATCH STATISTIKA: nadjena rupa u dohvatu + poravnanje
## po igracu podignuto na razinu UPISA. Backfill unatrag odradjen.

**Povod:** korisnik je pokrenuo vecernji update za finale Winston-Salema (Fery-Buse, 29.08.,
pick Fery, pobijedio Buse) i uocio da u Supabaseu nema post-match statistike, pa je i
analiza gubitka ostala bez brojki.

### DIJAGNOZA — potraga za pobjednikom imala je DVA izvora, potraga za statistikom JEDAN

`match_stats` se dohvaca samo kad je poznat `tournament_id`, a taj se citao iskljucivo iz
mape `match_to_tournament`, koja se gradi **samo iz `/atp/fixtures` feeda za zadnjih 8 dana**.
Replicirano isti dan:

    2026-08-30  meceva u feedu: 65     Fery-Buse: ne
    2026-08-29  meceva u feedu:  0     Fery-Buse: ne   <- dan finala, feed PRAZAN
    2026-08-28  meceva u feedu: 11     Fery-Buse: ne
    ...  (par ne postoji ni u jednom danu prozora)

Dakle `tournament_id = ""` -> uvjet `if tournament_id and p1_id and p2_id` pada ->
**`get_match_stats` se nikad ne pozove**. Bez greske, bez poruke. Isti mehanizam opisan jos
26.07.: fixtures je cisti raspored i za prosle dane izbacuje odigrano. Korisnik je job
pokrenuo tek sljedece jutro (08:27), kad je 29.08. vec ispao iz feeda.

**Pobjednik i rezultat (6-3 6-2) su nadjeni bez problema** — jer
`_build_season_winner_lookup` IMA rezervnu rutu (past-matches poznatog igraca -> tid).
Ali taj razrijeseni tid drzala je u lokalnoj varijabli i vracala samo mapu pobjednika.

**Podaci su postojali cijelo vrijeme.** Rucno razrijesen `tid=21348`, a
`/atp/h2h/match-stats/21348/79065/79113` vraca punu statistiku: Buse 2 asa, 37/54 prvi
servis, 4/7 break lopti, 57 poena; Fery 0 asova, spasio 3 od 7 break lopti, 36 poena.

### POPRAVAK 1 — povratni upis `tournament_id`-a (nula dodatnih API poziva)

`_build_season_winner_lookup` sada razrijeseni tid vraca u `pair_to_tid` za sve parove tog
turnira. Oba potrosaca statistike (korak 2 za `ticket_matches`, 2b za `analyzed_matches`)
time nasljedjuju rezervnu rutu besplatno — tid je ionako vec bio izracunat.

### POPRAVAK 2 — poravnanje po IGRACU podignuto s CITANJA na UPIS

Korisnikov izricit zahtjev: *"pripazi da se statistike uvijek popune za pravog igraca... to
mi se ne smije nikada zeznuti jer onda cemo raditi buduce predikcije iz krivih brojki"*.

Opasnost je stvarna i izmjerena: **endpoint ne postuje redoslijed igraca koji mu posaljemo.**
Za Fery-Buse pozvan je s (79065=Fery, 79113=Buse), a vratio `player1Stats.player1Id = 79113`
— dakle BUSEA kao "player1". Ranije mjereno na 56 mecheva: kod **24 (43%)** se redoslijed ne
poklapa s nasim.

Do sada je poravnanje postojalo **samo pri citanju** (`_format_match_stats`), dok se u bazu
spremao sirovi odgovor. Svaki buduci potrosac koji bi uzeo `match_stats["player1Stats"]` kao
"nas prvi igrac" dobio bi krive brojke u 43% slucajeva.

Sada:
- `data_fetcher.align_match_stats(stats, our_p1_id, our_p2_id)` je **jedino mjesto** koje
  poravnava. Dokazuje orijentaciju preko ID-eva i vraca `(None, razlog)` kad je ne moze
  dokazati — **nikad ne pogadja**. Odbija: nedostaju nasi ID-evi, odgovor nema ID-eve,
  skup ID-eva se ne poklapa s nasim parom (tudji mec!), djelomicno poklapanje, ista dva ID-a.
- rezultat nosi `_align` blok s dokazom (`our_p1_id`, `api_p1_id`, `swapped`, `verified`) i
  u svaki blok dodaje nedvosmislen `our_player_id` — jer zamijenjeni blok inace i dalje nosi
  kljuc `player2Id` dok stoji na mjestu `player1Stats`.
- `get_match_stats_aligned` je jedini put kojim statistika smije uci u bazu. **Sva tri**
  mjesta u `feedback_analyzer` (korak 2, korak 2b, fallback u analizi gubitka) idu kroz
  njega; test to i cuva (`"= get_match_stats(" not in source`).
- citac vjeruje `_align` kad postoji i odgovara paru; stara logika ostaje za retke spremljene
  prije 30.08. Nista se ne prepisuje unatrag.

### POPRAVAK 3 — backfill unatrag

`scripts/backfill_match_stats.py` (`--dry-run`, `--since`, `--limit`, `--table`, `--realign`).
Razrjesava tid po turniru (jednom, pa dijeli), po potrebi trazi player ID-eve za starije
retke, i sprema **samo kroz poravnati put**. ID-eve upisuje tek kad poravnanje uspije —
uspjelo poravnanje ih dokazuje, jer se skup ID-eva iz odgovora mora poklopiti s nasim parom.

**Mod `--realign`** poravnava UNATRAG retke spremljene prije 30.08. — bez ijednog API poziva, jer su statistika i ID-evi vec u bazi. ID-evi se upisuju PRIJE statistike: ako upis pukne na pola (30.08. su tri retka tako zavrsila zbog prekida veze), zelimo ostati s ID-evima bez statistike (bezopasno) umjesto sa statistikom bez ID-eva, gdje se poravnanje vise ne moze provjeriti iz samog retka.

**REZULTAT:** 

    BACKFILL (dohvat koji je nedostajao):
      upisano 83 retka | dopunjeno 78 player ID-eva | 9 ostalo bez tournament_id

    PORAVNANJE UNATRAG (0 API poziva, cisto racunanje nad vec spremljenim podacima):
      438 redaka poravnato — od toga 239 ZAMIJENJENIH strana | jos 115 ID-eva razrijeseno

    ZAVRSNO STANJE:
      analyzed_matches  239/239 sa statistikom poravnato i DOKAZANO
      ticket_matches    280/280 sa statistikom poravnato i DOKAZANO
      problematicnih redaka: 0

    KONTROLNI POKAZATELJ (citano PO POZICIJI, bez ikakvog popravljanja pri citanju):
      je li pobjednik meca imao vise ukupnih poena?
        prije zahvata:  47% da / 53% ne   <- bacanje novcica, dakle pozicijski nasumicno
        poslije:        93% da /  7% ne   <- 7% je PRIRODNA stopa u tenisu
      Ovo je najjaci dokaz da poravnanje radi: da je pokvareno, omjer bi bio ~50/50.

**Ispravak brojke iz razgovora:** prvo sam rekao "81 red bez statistike". Tocnije: 81 red u
`analyzed_matches` od 25.07., ali **78 ih uopce nema spremljene player ID-eve** (stariji od
26.07., kad su uvedeni), pa nisu popravljivi bez razrjesavanja imena u ID-eve.

### ZAMKA ZA BUDUCU ANALIZU

`rules_hash` ostaje `a0424315` — ovo je vecernji put, ne dira predikciju ni prompt.
Retci spremljeni PRIJE 30.08. nemaju `_align` blok; njima orijentaciju i dalje utvrdjuje
stara logika u `_format_match_stats` po ID-evima. Retci bez spremljenih player ID-eva
(uglavnom prije 26.07.) ne mogu se poravnati uopce i njihova se statistika namjerno
izostavlja iz analize — to je i dosad bilo tako.

---

## 2026-08-29 13:11 — REVIZIJA CIJELE BAZE pred US Open (12 tablica, svi stupci)
## Nista nije mijenjano — nalaz + popis za poslije Grand Slama.

**Povod:** korisnikov zahtjev da se poslije ~20 dana intenzivnih izmjena provjeri puni li
se sve uredno, prije pocetka US Opena (31.08.). Isti dan je rucno osvjezio ELO cache.
**Presuda: baza je zdrava, integritet besprijekoran, sve kljucno za US Open se puni.**

### STANJE PO TABLICI (29.08.2026)

| tablica | redaka | stanje |
|---|---|---|
| `analyzed_matches` | 525 | svih 23 stupca zdravo; noviji redci puniji od starih |
| `ticket_matches` | 458 | 31 stupac; 2 mrtva polja (dolje) |
| `tickets` | 88 | `reviewer_*` samo za prave tikete — ispravno |
| `elo_cache` | 578 | osvjezeno 29.08. 10:52, 554 igraca, 0 zadanih 1500 |
| `market_lines` | 14.956 | US Open pokriven s 6.193 linije, 48 kladionica |
| `model_weights` | 18 | v18 aktivna (zadnja izmjena 04.08., namjerno zamrznuto) |
| `performance_log` | 77 | zadnji zapis danas; ROI -57,7%, saldo -2.510,8 |
| `player_match_history` | 727 | `surface` 100% prazan — samo istrazivacka tablica |
| `player_scouting` | 150 | sve popunjeno, visina/tezina 88% |
| `screenshot_odds` | 2 | 1 redak po datumu, upsert po `match_date` radi |
| `tournament_history` | 799 | dopunjena danas |
| `newtable 22-08-2026 new` | 0 | prazna ljustura od 22.08., za brisanje |

### INTEGRITET — sve cisto

    duplikata (datum + par):                  0 / 525
    duplih external_match_id:                 0
    isti par dvaput u istom tiketu:           0
    ticket_matches bez tiketa (sirocad):      0
    matches_count != stvarni broj redaka:     0

12 tiket-redaka nema analizu na ISTI datum, ali svih 12 ima analizu tocno DAN KASNIJE —
poznato neslaganje naseg i API-jevog datuma, koje `find_existing_analysis` pokriva
spajanjem +-3 dana. Nije gubitak podataka.

### POTVRDA DA POPRAVCI IZ ZADNJIH 10 DANA DRZE

**Strop tokena (27.-28.08.):** NULL pickovi po datumu meca — 25.08. tri, 26.08. dva,
27.08. dva, 28.08. jedan, a onda **29., 30. i 31.08. NULA**. `analysis_failed` je 0% u
cijeloj v17 eri: nijedna analiza nije pukla otkad je popravak deployan.

**Snapshot v17:** 23 retka, **85 od 121 kljuca 100% puno**. Ostatak je uvjetan po dizajnu
(`cap_enforced`, `market_check`, `measured_penalties`, `common_opponents`, scouting polja
samo za top-150) ili objasnjen dolje.

### STO SAMO IZGLEDA KAO KVAR (da se ne istrazuje ponovno)

1. **`market_snapshot` mrtav 23.-29.08.** Nije kvar: `market_lines` pokazuje da The Odds
   API pokriva **Cincinnati do 23.08., pa nista, pa US Open od 28.08.** Winston-Salem nije
   u njihovom feedu — potvrda biljeske od 27.07. da je pokrivenost ovisna o rangu turnira.
2. **Weather/`local_time`/`session` prazni na 20 od 23 najnovije analize.** Nije regresija —
   savrseno prati `schedule_provisional`: Winston-Salem (False) ima vrijeme i vremenske
   uvjete, US Open (True) nema jer satnica jos nije objavljena.
   **OPERATIVNO: dok je raspored provizoran u trenutku jutarnjeg runa, model za taj dan
   nema ni sat meca ni vrijeme ni sesiju dan/noc.**
3. **`match_time` i `hand` 100% prazni** — oba vec dokumentirana: `timeGame` iz API-ja je
   uvijek null (zamijenjen `local_time`, 31.07.), a profil igraca uopce nema polje o ruci
   (provjereno 07.08.). Mrtvi ostaci, ne kvarovi.
4. **`player_match_history.surface` prazan** — tablicu cita samo `agent/history_features.py`,
   koji produkcija ne uvozi (postoji i test koji to cuva). Bezopasno.

### NALAZI ZA POPRAVAK — SVE ODGODJENO NA POSLIJE US OPENA

1. **`ranking_trend` nikad nije imao vrijednost — SESTI slucaj tihog praznog polja.**
   Prompt pise `Ranking trend: {p1_ranking_trend}`, a u cijelom kodu NE POSTOJI nijedno
   mjesto koje to polje postavlja — samo dva citanja s `.get("ranking_trend", "N/A")`.
   Model na svakoj analizi vidi "N/A". Ili napuniti iz izvora, ili maknuti iz prompta.
   Prethodnih pet: break lopte, dob, visina/tezina/ruka, harvest turnir+runda,
   `find_player_elo` koji vraca 1500 umjesto None.
2. **ELO podudaranje visi o rezervnoj logici.** Svih **578 imena u `elo_cache` sadrzi
   NEPREKIDNI razmak (`\xa0`)** umjesto obicnog — oduvijek, nije od osvjezenja 29.08.
   Posljedica: korak 1 u `find_player_elo` (tocno podudaranje) NE POGADJA NIKAD, ni za
   jednog igraca; sve prolazi kroz podudaranje po prezimenu. Provjereno na svih 40 igraca
   za 30.-31.08.: svih 40 nadjeno, nijedan nije pao na 1500. **Ali 19 prezimena u cacheu
   dijele 2+ igraca**, a cetvorica sutrasnjih su medju njima (Harris, Sakamoto, Paul, Wu).
   Popravak je jedan `.replace("\xa0", " ")` u `_normalize` — vraca tocno podudaranje i
   uklanja cijelu klasu rizika.
3. **Ciscenje mrtvih stupaca** `ticket_matches.match_time` i `handicap_option` (oba 0%).
4. **Brisanje prazne tablice** `newtable 22-08-2026 new`.

### OPERATIVNI NALAZ ZA KORISNIKA (29.08.)

Od 22 para uploadana u screenshotu za 30.08., analizirano ih je 20. Bez analize su ostali
**Bublik-Wolf** i **Gorzny-Collignon** — nijedan nema ijedan redak u bazi. Nisu bili u
fixtures feedu u trenutku runa (zdrijeb se jos slagao); sutrasnji run bi ih trebao pokupiti.

### SCRIPTI — nista ne treba pokretati

Automatski (GitHub Actions): jutarnji listic, vecernji rezultati, `capture_market_close.py`
triput dnevno (16:30, 20:30, 00:30 UTC).
Rucno povremeno: `update_elo_cache.py` (odradjeno 29.08.), scouting skripte (22.08.).
**Jednokratne, odradjene — NE pokretati ponovno:** `backfill_analyzed_results`,
`merge_duplicate_analyses`, `migrate_analyzed_key`, `regen_loss_analyses`.
Izvjestajna: `clv_report.py` (samo cita) — pokrenut 29.08.:

    CLV od 22.08., n=3: prosjecni +0,40pp, medijan +0,52pp, pozitivan 3/3
    Brier nase cijene 0,2125 | zavrsne linije 0,2084

n=3 je premalo za zakljucak; s US Openom i punim `market_lines` feedom brzo raste —
pokrenuti ponovno za tjedan dana.

---

## 2026-08-29 13:40 — SLUZBENI POPIS PICKOVA IZ BAZE + PRAG OD 50%
## (tocke 4 i 5 s jutrosnjeg popisa, izvedene istog dana na korisnikov zahtjev)

**Mjesto:** ista radna sesija, poslijepodne dana finala Winston-Salema.
**Povod:** korisnik je pitao zasto se 4 i 5 ne bi napravile odmah. Moja jutarnja ograda
("dira selekciju, ne pred Grand Slamom") bila je **prestroga i ispravljena je**: prag za
pravi tiket je 63% (65% na Grand Slamu), pa pick ispod 50% **nikad nije mogao doci na
listic**. Stvarni doseg je prikaz + hipotetski tiket, ne selekcija.

### 4. SLUZBENI POPIS PICKOVA — crta se IZ BAZE, ne iz teksta

Iznad write-upa (Streamlit dnevni listic, arhiva, oba HTML maila) sada stoji popis
`Picks as recorded (source: database, not the text below)`, sastavljen iz `ticket_matches`
bez ijedne rijeci koju je napisao model. Zajednicki izvor: `utils/helpers.pick_ledger`.

**U arhivi je ovo vaznije nego na dnevnom listicu:** sazetci od 29.06. i 22.08.2026 nose
krivo imenovanog pobjednika i NISU retroaktivno prepisani, pa je ovaj popis jedini pouzdan
izvor za te tikete.

### 5. PRAG OD 50% — "NO SELECTION"

`utils/helpers.MIN_PICK_CONFIDENCE = 50.0` + `is_no_selection(match)`. **Izvedeno iz
`confidence`, NIJE novi stupac** — prag je stvar politike prikaza, pa mora biti promjenjiv
bez migracije i primjenjiv unatrag na sve postojece retke.

Pick ispod 50% je logicka kontradikcija: model tvrdi da igrac na kojeg se kladimo
**vjerojatnije gubi**. Prvi put se dogodilo **29.08.2026** (Yibing Wu, 49%, kvota 1,85 uz
fair 2,04). Razrijesena povijest, 337 analiza:

    <50%    n=0     nikad prije; postalo je moguce tek 17.08.2026, kad su uvedene
                    ODUZIMAJUCE kazne (-4pp Med-Low scouting, -5pp trzisni autsajder),
                    koje se ZBRAJAJU. Wu: 58 -> 49. Vukic isti dan: 62 -> 53.
    50-54%  n=2     0 pogodaka    0,0%
    55-59%  n=11    7             63,6%
    60-64%  n=222   137           61,7%
    65%+    n=102   66            64,7%

**Sto se mijenja:** kartica i mail pisu `NO SELECTION` umjesto "to win", oznaka VALUE se
gasi (racuna se iz `fair_odds`, dakle iz iste pouzdanosti — besmislena je ispod praga),
write-up dobiva `[NOT BACKED — below the 50% floor]` uz izricitu uputu da takav mec opise
kao "the lean, but not a bet", i `_conf_floor_ok` izbacuje takav pick iz **hipotetskog**
tiketa (ondje se conf floor namjerno ne primjenjuje, pa je to bila jedina stvarna rupa).

**Sto se NAMJERNO ne mijenja:** takvi pickovi **ostaju u bazi, razrjesavaju se i broje se
u statistici modela**. Iskljuciti ih iz bodovanja znacilo bi tiho brisati vlastite najgore
odluke iz dosjea, a uzorak je i onako premalen (n=2 ispod 55%) da bismo si to smjeli
dopustiti. Oznaka govori "ovo ne bismo igrali", ne "ovo se nije dogodilo".

### PROVJERA

- **37 novih checkova**, sekcija 26 u `test_cap_and_weather.py`; obje skripte prolaze.
- Prikaz proveden na **stvarnih 12 meceva od 29.08.**: popis tocan, jedan mec oznacen,
  VALUE ugasena na njemu, popis dolazi prije proze u oba maila.
- **Zivi write-up** s novom oznakom: *"**Wu** is the model's lean on a +37-point surface
  ELO advantage, but at 49% confidence this falls below the 50% floor and is not a bet."*
  Sva ostala 11 imena tocna, 0 okretanja.

### KVAR U PRODUKCIJI ISTI DAN, 12:40 — i zasto se vise ne moze ponoviti

Nakon deploya su Dnevni listic i Arhiva pali s `ImportError` na `pick_ledger`,
`is_no_selection`, `MIN_PICK_CONFIDENCE`, dok su ostale stranice radile normalno.
Kod na GitHubu je bio ispravan i potpun — kvar je bio u nacinu na koji Streamlit
Cloud osvjezava aplikaciju:

**Stranice se pri svakoj navigaciji iznova citaju s diska, ali moduli koje uvoze ostaju
u `sys.modules` od pokretanja aplikacije.** Nova stranica je dakle trazila nova imena od
STAROG `utils.helpers` u memoriji. Stranice koje uvoze samo stara imena
(`5_Kvote_Screenshot.py`, statistika, analiza gubitaka) nisu bile pogodjene — tocno taj
obrazac je i bio dijagnoza.

Popravljeno guardom oko uvoza u obje stranice: na `ImportError` se `utils.helpers`
jednom reloada i uvoz ponovi. `helpers` je modul cistih funkcija bez stanja, pa je reload
siguran; guard se pali samo u kvaru. **Prednost pred rucnim rebootom je da se stranica
izlijeci sama, jer se sam file stranice ionako cita svjez s diska.**

**Pravilo za ubuduce: svako novo ime u `utils/helpers.py` (ili bilo kojem modulu koji
Streamlit stranice uvoze) trazi ili reboot aplikacije ili ovakav guard.** 5 checkova sa
stvarnom simulacijom kvara (imena se obrisu iz zivog modula) — sekcija 27.

### ZASTO OVO NIJE RIJESILO PRAVI PROBLEM (nastavak analize od 12:10)

Korisnik je pitao zasto agent nije jednostavno prebacio pick na Sakamota kad je vlastita
analiza zakljucno vukla na njega. Odgovor je strukturni i vrijedi ga zapisati:

**Model svoje neslaganje s vlastitim pickom moze izraziti SAMO spustanjem broja, nikad
promjenom strane.** Sva pravila su odbici i stropovi — pravilo 15 *"a deduction, not a
veto"*, pravilo 16 *"cap at 62%"*, pravilo 12 *"caps at 60%"*, Med-Low -4pp, trzisni
autsajder -5pp. **Nijedno ne kaze "onda uzmi drugoga."** Zato je Wu zavrsio na 49% umjesto
da je pick postao Walton.

Doprinose i dva dodatna mehanizma:
1. **Redoslijed kategorija usidruje na ELO.** `key_factors` slot 1 je uvijek "Rating —
   hard ELO, ranking, hard W-L". Ime se napise ondje, a preostalih pet slotova postaju
   obrana s ogradama.
2. **Trziste je zabranjeno kao ulaz** (*"a check, NEVER an input"*, 13.08.). Pravilo ima
   dobar mjereni razlog (2W-6L kad smo odstupali >10pp naviste), ali nuspojava je da je
   najjasniji signal za Sakamota bio nedostupan u trenutku biranja strane. Model ga je
   smio pogledati tek poslije i tada u `market_check` zapisao doslovno:
   *"Market prices Sakamoto as favourite (~57% implied); our model favours Vukic on
   ELO/serve gap — the concrete measured fact is Vukic's hard ELO advantage of +86.6"* —
   dakle sam potvrdio da mu je ELO jedini argument.

**Ovo ostaje NERIJESENO i ide poslije US Opena** (bivsa tocka 6): mjeriti koliko cesto
"Own read" faktor zakljucno favorizira PROTIVNIKA odabranog picka i kako takvi pickovi
prolaze. Ako je stopa gubitka visa, pravi popravak nije jos jedan odbitak nego
**dopustiti modelu da prebaci stranu**.

**Zamka:** `rules_hash` ostaje `a0424315`, `context_version` 17. Ni ova izmjena ne dira
predikciju — mijenja se sto se prikazuje i sto ulazi u hipotetski tiket.

---

## 2026-08-29 12:10 — WRITE-UP JE OKRETAO PICK: sazetak imenovao PROTIVNIKA
## kao pobjednika. Popravljeno u tri sloja (prompt + provjera + rezanje ulaza).

**Mjesto:** radna sesija na dan finala Winston-Salema, dva dana prije glavnog zdrijeba
US Opena (31.08.).
**Tema:** korisnik je na dnevnom listicu 29.08. uocio KONTRADIKCIJU — "Analysis write-up"
(Streamlit i mail) tvrdi "**Sakamoto** over Vukic" i "**Walton** over Wu", dok kartice
ispod i baza nose pick **Vukic** odnosno **Wu**.
**Odgovor korisniku:** kartice su tocne. Pickovi su Vukic i Wu; write-up je bio kriv.

### STO SE TOCNO DOGODILO

Dnevni listic nastaje iz DVA odvojena poziva modelu, a korisnik je gledao izlaz oba:

| | tko pise | izvor | gdje zavrsi |
|---|---|---|---|
| kartice (Vukic 53%, Wu 49%) | `analyze_match`, po mecu | polje `pick` | Supabase, rezolucija, bodovanje |
| "Analysis write-up" | `_generate_analysis_only_summary` | sazimanje 12 gotovih analiza | SAMO prikaz i mail |

Write-up je cisto pripovjedni sloj: ne upisuje se nigdje kao odluka, ne sudjeluje u
razrjesavanju rezultata, ne ulazi u statistiku modela.

**Uzrok je bio jedan nacin obracanja u promptu.** Usporedi dva write-upa:

- `_generate_ticket_summary` (PRAVI tiket) — nacin IZVJESTAVANJA: `"TICKET: ..."` +
  *"For each pick: one sentence explaining why it IS a good selection"*. Pick je zadan,
  model ga samo obrazlaze. **Ondje se okretanje nikad nije dogodilo.**
- `_generate_analysis_only_summary` (analysis-only) — nacin ODLUCIVANJA:
  `"AVAILABLE MATCHES: ..."` + *"For EACH match: **your pick** and the single strongest
  reason"* + *"Frame it as: **if I had to bet on these matches**..."*.

Model je dobio popis "dostupnih meceva" i pitanje "koji je tvoj pick". Pick jest bio u
prvom retku svakog unosa, ali odmah iza njega islo je ~4.800 znakova DVOSTRANOG
obrazlozenja. Model se ponasao tocno kako je zamoljen — ponovno je odlucivao — i kad su
dokazi u tekstu vukli na drugu stranu, imenovao je protivnika.

### MJERENJE (svih 88 tiketa; 415 meceva u kojima sazetak spominje oba igraca)

    stvarna okretanja: 4 / 415 (1,0%)  — SVA CETIRI na analysis-only tiketima,
                                          na pravim tiketima 0.
      29.06.2026  pick Rinderknech -> "**Tarvet** — ... override Rinderknech's ELO"
      22.08.2026  pick Safiullin   -> "**Fucsovics to win** — despite ... Safiullin"
      29.08.2026  pick Vukic       -> "**Sakamoto** over Vukic"
      29.08.2026  pick Wu          -> "**Walton** over Wu"

Nije nova greska; 29.08. je prvi put pala DVAPUT u istom danu jer je prvi put bilo punih
12 meceva u analysis-only prikazu i najvise granicnih pickova.

**Oba danasnja okretanja su bila dva picka S NAJNIZOM POUZDANOSCU u danu:**

    49,0% Wu <- okrenut | 53,0% Vukic <- okrenut | 53,0% Fearnley | 56,0% Faria
    60,0% Majchrzak | 62,0% Shapovalov | 62,0% Samuel | 63,0% Fery
    65,0% Etcheverry | 65,0% Norrie | 65,0% Tirante | 67,0% Atmane

Gdje su dokazi najravnomjernije podijeljeni, sazimatelj padne na drugu stranu.

**Velicina ulaza 29.08.:** 57.045 znakova `key_factors` (~15.900 tokena) uz strop odgovora
od 1.250 tokena za 12 recenica. Oznaka picka je JEDAN redak; obrazlozenje protiv njega
stotinu redaka.

### DRUGI, DUBLJI NALAZ — Vukic nije isti slucaj kao Wu

**Wu je cist slucaj okretanja u sazetku.** Vlastita analiza je koherentna, zadnji faktor
doslovno kaze: *"The Wu pick is taken on the slim balance of hard ELO, superior tiebreak
record, and better US Open aggregate W-L rate."* Sazimatelj je uzeo JEDAN redak iz faktora
3 (kvalitetom prilagodjena forma favorizira Waltona) i na njemu okrenuo pick.

**Vukic nije.** Ondje je i sama analiza mlaka prema vlastitom picku — zakljucni faktor kaze
*"Sakamoto's actual 3y hard record (61%) versus Vukic's (46.9%) is a stark contradiction...
form favours Sakamoto... The market pricing Sakamoto as favourite is consistent with the
hard-record evidence"* i nigdje ne brani Vukica osim kroz tie-break omjer. Model je
zadrzao Vukica jer vodi po hard ELO-u, a onda tri stranice objasnjavao zasto tom ELO-u ne
treba vjerovati (pravilo 15 mu je i samo oduzelo bodove). Sazimatelj je zapravo **vjerno
prenio ton analize** — problem je sto se ton i polje `pick` nisu slagali.
**To je zaseban problem (koherentnost picka i obrazlozenja) i NIJE rijesen ovom izmjenom.**

### STO JE NAPRAVLJENO (tri sloja, sve u `agent/ticket_builder.py`)

1. **PROMPT -> nacin izvjestavanja.** `_analysis_only_prompt` (izdvojen iz poziva da ga
   test moze citati): `"AVAILABLE MATCHES"` -> `"TODAY'S SELECTIONS (already decided)"`,
   `"your pick"` -> `"REPORT them, not re-decide them"`, maknuto `"if I had to bet"`.
   Dodano tvrdo pravilo: *"Never name the opponent as the winner... If a selection looks
   like a coin-flip, say so plainly — but the named player still stands."* Zadrzana
   ranija zabrana demonima ("the Croatian"), koja je i sama nastala iz zamjena imena.
2. **DETERMINISTICKA PROVJERA** `_writeup_flips` + jedan retry + `_repair_flips`.
   Ako sazetak tvrdi da pobjedjuje protivnik: prvo se trazi ispravak od modela, a ako i
   drugi pokusaj promasi, **zahvacena recenica se kirurski zamijeni tekstom iz baze**
   (`_deterministic_line`), uz cuvanje numeracije i ostatka proze.
   **Time kontradikcija postaje nemoguca, ne samo manje vjerojatna.**
3. **ULAZ SE REZE.** Umjesto svih sest faktora salje se pick, kvota, pouzdanost,
   value-oznaka, `risk_notes` i JEDAN faktor (`_own_read` — modelov vlastiti zakljucak,
   skracen na ~620 znakova). Izmjereno na 29.08.: **57.165 -> 11.161 znakova cijelog
   prompta, ustedа 81%**. Poziv je usput i bitno jeftiniji.

### KAKO JE PROVJERENO

- **Detekcija na cijeloj povijesti (88 tiketa):** lovi **4/4** stvarna okretanja uz
  **0 laznih**. Do te brojke se doslo kroz dvije odbacene heuristike:
  - *redoslijed imena u recenici* — 8 laznih uzbuna, sve na ISPRAVNIM recenicama s
    ustupnom uvodnom recenicom (*"Despite Bellucci's superior hold..., Baez's tiebreak
    record ... decisive"*). **Redoslijed imena NIJE signal** — zapisano da se ne ponovi.
  - *prepoznavanje imena bez cijepanja crtice i s `rstrip("'s")`* — jos 5 laznih:
    `rstrip` nije skidanje nastavka nego skupa znakova, pa je "Fils" pretvarao u "fil" i
    "Borges" u "borge". Sada se trazi TVRDNJA o pobjedniku (`X over Y`, `X to win/beat`,
    `back X`, `I'd take X`, vodeci podebljani naziv), ne poredak.
- **Zivi test na stvarnih 12 meceva od 29.08.:** svih 12 imena tocno, 0 okretanja,
  nijedan pick ne nedostaje. Vukic i Wu su sada uokvireni kao *"wins a near coin-flip,
  taken on..."* — tocno ponasanje koje je prompt trazio.
- **33 nova checka**, sekcija 25 u `test_cap_and_weather.py`. Obje test-skripte prolaze.

### ZAMKA ZA BUDUCU ANALIZU

Ova izmjena NE dira `ANALYSIS_PROMPT_TEMPLATE` ni `_HARD_RULES_V1` -> **`rules_hash`
ostaje `a0424315`**, `context_version` ostaje 17, nijedna predikcija se ne mijenja.
Ovo je iskljucivo sloj prikaza. Tiketi od 29.06. i 22.08. u bazi i dalje nose KRIVI
tekst u `ticket_summary` (nije retroaktivno prepisano) — pri citanju starih sazetaka
vjerovati polju `pick`, ne prozi.

### ODGODJENO NA POSLIJE US OPENA — **tocke 4 i 5 su ipak napravljene ISTI DAN**
### (korisnik 29.08. 13:00: "meni se to cini logicnim napraviti sada"; vidi unos 13:40)

4. **Prikaz: ime picka crtati iz baze, ne iz teksta.** U Streamlitu i mailu ispred svake
   recenice write-upa staviti podatkovnu oznaku (`Pick: Yibing Wu`). Ciste kozmetike, ali
   dira `pages/` i mail predlozak — pred Grand Slamom se prikaz ne mijenja.
5. **`confidence < 50` je logicka kontradikcija** — pick za koji model sam kaze da gubi.
   29.08. Wu 49% uz kvotu 1,85 i fair 2,04. Izmjereno na razrijesenoj povijesti:

       <50%    n=0    (nikad se prije nije dogodilo)
       50-54%  n=2    0 pogodaka   0,0%
       55-59%  n=11   7 pogodaka  63,6%
       60-64%  n=222  137        61,7%
       65%+    n=102  66         64,7%

   Kandidat za pravilo: ispod 50% mec se ne prikazuje kao pick nego kao "no selection —
   model reads this as a coin-flip against its own pick". **DIRA SELEKCIJU**, pa ide s
   mjerenjem i s razmakom od drugih izmjena.
6. **Koherentnost picka i obrazlozenja** (slucaj Vukic gore) — mjeriti koliko cesto
   "Own read" faktor zakljucno favorizira PROTIVNIKA odabranog picka i kako takvi pickovi
   prolaze. Ako je stopa gubitka visa, to je jeftin novi filter.

---

## 2026-08-28 20:21 — IDEJA "HISTORICAL MATCH-UP CONTEXT" (case-based reasoning):
## backtestirana i ODGODJENA do ~kraja 2026. Nista nije implementirano.

**Mjesto:** radna sesija uz Winston-Salem, dan prije pocetka US Opena (glavni zdrijeb 31.08.).
**Tema:** korisnikov prijedlog da se u generiranje tiketa doda SEDMA tocka — prije konacne
preporuke agent pretrazi sve nase ranije analizirane meceve u Supabaseu, nadje 5-15
povijesno najslicnijih situacija danasnjem paru i prikaze kako su TAKVI slucajevi prosli
agregatno, naspram devigirane trzisne cijene.
**Korisnikova ocjena:** "BRUTALNO KORISNO, do kraja godine bih ovo volio imati."
**Odluka:** ideja je konceptualno dobra i OSTAJE NA POPISU, ali backtest kaze da je
danas preuranjena. Ne dira se pred US Openom.

### ZASTO JE PREMISA DOBRA (ovo nije odbijanje ideje)

Korisnikove tri zastite su tocno one prave: **agregat umjesto anegdote**, **edge naspram
devigirane cijene umjesto sirovog postotka**, i **walk-forward umjesto in-samplea**.
Uocio je i nesto strukturno tocno: nas korpus ne sadrzi "sve teniske meceve" nego SAMO one
koje je nas model odabrao — pa bi takav sustav bio sloj za ispravljanje VLASTITE
pristranosti ("gdje nas model sustavno grijesi naspram cijene"), a ne predikcija tenisa.
To je upravo ono sto smo 26.08. radili rucno.

### STO IMAMO (335 razrijesenih analiza, provjereno 28.08.2026)

| znacajka za slicnost | ima | od kada |
|---|---|---|
| devigirana cijena | 307 (92%) | 28.05. |
| runda / podloga / razina | 335 (100%) | 27.05. |
| surface ELO gap | **131 (39%)** | 08.08. |
| serve/return | 139 (42%) | 07.08. |
| dob | 89 (27%) | 15.08. |
| trzisni konsenzus | 57 (17%) | 15.08. |
| **ruka (ljevak/desnjak)** | **0 (0%)** | nikad — dokumentirani bug |
| **age_gap / avg_opp_elo_5 / form_quality** | **0** | tek od 26.08. |

Kombinacije koje je korisnik izricito trazio (`age_gap + workload`,
`ELO gap + avg_opp_elo_last5`, `handedness matchup + serve profile`) imaju **nula**
razrijesenih slucajeva. Jezgra na kojoj se uopce moze graditi: **131 mec, svi hard,
unutar 20 dana.**

### BACKTEST 1 — k-NN, stroga walk-forward zastita (pool = samo raniji datumi)

Slicnost: devig cijena (tezina 2,0) + ELO jaz (1,5) + runda (1,0) + kazna za drugu podlogu
i razinu. Mjeri se predvidja li `pattern_score` (stvarno - ocekivano kod susjeda) nas
rezidual (ishod - cijena).

    uzorak A (307, sve podloge)  k=5   r=+0,002 P=0,97 | k=10 r=-0,020 P=0,74 | k=15 r=-0,051 P=0,40
    uzorak B (131, hard + ELO)   k=5   r=-0,075 P=0,48 | k=10 r=-0,238 P=0,023 | k=15 r=-0,186 P=0,077

Na velikom uzorku **nista**; bucketi nemonotoni (+0,9 / -7,8 / +4,2 / -3,6pp).
Jedini "znacajan" rezultat (B, k=10) ima tri mane:
1. **predznak je OBRNUT od premise** — kad su slicni slucajevi prosli BOLJE od cijene, mi
   zatim prolazimo -16,7pp; kad su prosli GORE, prolazimo +21,1pp. Regresija prema sredini.
   Naivna implementacija bi nas tjerala da fadeamo bas pickove koji su se spremali proci dobro.
2. nestabilan po k (-0,075 / -0,238 / -0,186) — ista bolest zbog koje je 26.08. odbacen
   nalaz "protivnik 2+ meca"
3. 6 testiranih konfiguracija -> Bonferroni 0,023 x 6 = **0,14**, nije znacajno

### BACKTEST 2 — "ORACLE" kontrola (isti k-NN, ali smije gledati BUDUCNOST)

    uzorak A, k=10 (oracle)   r = -0,101  P=0,077
    uzorak B, k=10 (oracle)   r = -0,087  P=0,32

**Cak i uz potpuno znanje buducnosti susjedstvo ne predvidja rezidual.** To iskljucuje
objasnjenje "premalo podataka, cekaj pa ce proraditi" — da struktura postoji a fali uzorka,
oracle bi je nasao. U OVOM prostoru znacajki te strukture nema.
(Susjedstvo pritom NIJE besmisleno: 10. susjed je na 0,40 odnosno 0,62 udaljenosti
nasumicnog meca, dakle mecevi se doista grupiraju — samo to grupiranje ne nosi ishod.)

### BACKTEST 3 — jednodimenzionalna verzija na NAJJACEM POZNATOM SIGNALU (runda)

Najjednostavnija moguca verzija iste ideje, bez curse-of-dimensionality: "kako su nasi
raniji pickovi prosli u OVOJ skupini rundi, naspram cijene?", walk-forward.

    min_pool=10  n=271  r=-0,030 P=0,62
    min_pool=20  n=242  r=-0,017 P=0,79
    min_pool=30  n=205  r=-0,075 P=0,29

I razlog **zasto** — ovo je najvazniji redak cijele analize:

| skupina | stvarno ostvareno | sto je povijest TVRDILA u tom trenutku |
|---|---|---|
| rane runde | +1,3pp | -4,0pp (krivi smjer) |
| **R16/QF** | **-6,6pp** | **+1,9pp (krivi smjer)** |
| SF/F | +6,2pp | +4,7pp (tocno, n=15) |

U R16/QF — skupini za koju smo 26.08. izmjerili -13,3pp (z=-2,31) — povijesni je zapis u
REALNOM VREMENU pokazivao da je sve u redu. **Signal koji retrospektivno vidimo kao najjaci
strukturni nalaz nije bio detektabilan iz vlastite povijesti dok se nije dogodio.**
Ako ne prolazi jednodimenzionalna verzija na najjacem poznatom signalu, petodimenzionalna
sigurno nece.

### DVIJE STRUKTURNE PREPREKE KOJE OSTAJU I UZ VECI UZORAK

**(a) Korpus nije homogen.** U 335 razrijesenih analiza imamo **8 razlicitih `rules_hash`
era i 12 `context_version` verzija**; najveca era je 36% korpusa. "Slican povijesni mec" iz
srpnja generiran je DRUGIM modelom. Klasicni case-based sustav pretpostavlja jednu politiku;
kod nas je nema dok mijenjamo model svakih par tjedana. Buduci pool zato treba ograniciti na
jednu eru ili je barem nositi kao znacajku.

**(b) Pokrivenost je mala.** Uz prag +-10pp: 30,5% meceva nema pool (<30 ranijih),
43,5% neutralno, 12,2% negativan i 13,7% pozitivan signal. Nova tocka bi imala sto reci na
**~26% pickova** — uz ~8 analiza dnevno to su otprilike dva picka dnevno, a nakon praga 63%
jos manje.

### KAD POSTAJE IZVEDIVO — s brojkama

    n =  15 susjeda -> SE = 12,9pp   beznadno za efekt od 10pp
    n =  50         -> SE =  7,1pp   preslabo
    n = 100         -> SE =  5,0pp   granicno upotrebljivo

- **gruba verzija** (bucketi: 3 pojasa cijene x 3 skupine rundi, ~100 po celiji) ->
  **~900 razrijesenih analiza** -> pri 8/dan otprilike **4 mjeseca**
- **pravi k-NN** s 5+ dimenzija -> nekoliko tisuca -> **godinu dana ili vise**
- uz uvjet da su `age_gap` / `avg_opp_elo_5` / `form_quality` razrijeseni (biljeze se tek od
  26.08.) -> realno **kraj 2026.**, sto se poklapa s korisnikovim rokom

### ARHITEKTURA ZA KAD DODJE VRIJEME (zapisano da se ne izmislja ispocetka)

- **znacajke i tezine:** devig cijena 2,0 (definira rezim) | surface ELO jaz 1,5 | runda 1,0 |
  `form_quality` 1,0 | `age_gap` 0,5 | razina turnira 0,5 | **podloga kao TVRDI FILTAR**, ne kazna
- **NE ukljucivati** visinu, ruku ni sezonske servisne statistike — sve tri izmjerene kao nula
  (26.08.); u k-NN-u bi samo razrijedile prostor
- **poceti s grubim celijama, ne s kontinuiranom udaljenoscu** (manje slobode = manje overfittinga)
- **prag uzorka: minimalno 50** slucajeva u celiji; ispod toga izlaz je `insufficient sample`
- **pool ograniciti na jednu `rules_hash` eru** (vidi prepreku (a))
- **izlaz:** `pozitivan / neutralan / negativan / insufficient`, s brojem slucajeva i intervalom,
  kao KONTEKST uz ostalih 6 kategorija — **nikad samostalan razlog za pick** (korisnikov uvjet)
- **prije ukljucenja OBAVEZNO ponoviti tocno ovaj walk-forward + oracle test**

### STO SE RADI UMJESTO TOGA (vec radi, besplatno)

1. `form_quality`, `age_gap`, `avg_opp_elo_5`, `matches_3_9d` se od 26.08. biljeze — bez toga
   se ovo nikad nece moci napraviti
2. revizija od 26.08. JE bila "agregat slicnih slucajeva naspram devigirane cijene", samo s
   analitickim filtrom umjesto automatike — pri n=178 to je bolja razmjena
3. ocjenjivacka tablica od 26.08. je case-based reasoning s ljudskim gateom: pragovi zapisani
   unaprijed, pa nas US Open moze demantirati

**UVJETI ZA PONOVNO OTVARANJE:** ~900 razrijesenih analiza, `age_gap`/`avg_opp_elo_5`/
`form_quality` razrijeseni na vecini njih, i pool unutar jedne ere modela. Prije implementacije
ponoviti backtest 1-3 iz ovog zapisa; ako oracle i dalje daje ~0, ideja pada definitivno.

**Nista nije implementirano. `rules_hash` a0424315, tezine v18, `context_version` 17.**

## 2026-08-28 19:58 — POPRAVAK STROPA POTVRDJEN NA ZIVOM PROMETU; nadjena greska u
## oznakama rundi. NISTA NIJE MIJENJANO — samo zapis.

Popravak od 27.08. commitan je i pushan tek danas (`051799f`). Do tada je GitHub Actions
vrtio kod star sest dana, jer Actions radi checkout `mastera` s GitHuba, a sve od 26.-27.08.
stajalo je necommitano lokalno. Zbog toga je jutarnji run (10:42) opet dao dva NULL retka.
Korisnik je navecer ponovno pokrenuo run s novim screenshotom.

### 1. PRVI ZIVI TEST POPRAVKA — RADI, I TO BAS ONDJE GDJE JE TREBALO

    Buse vs Bonzi    attempts: 2, max_tokens: 6000, output: 1724, end_turn, error: null
    Duckworth-Fery   attempts: 1, max_tokens: 4000, output: 2251, end_turn, error: null

`attempts: 2` znaci da je **prvi pokusaj (4000) pao, a ponovljeni na 6000 spasio analizu**.
To je isti mec koji je tri dana zaredom zavrsavao kao `predicted_winner = NULL`.

Redak je **izlijecen, ne udvostrucen**: `created_at` je ostao 10:42 (jutarnji upis), sadrzaj
je prepisan — upsert po stabilnom kljucu radi kako treba.

**Duckworth-Fery je potrosio 2251 izlaznih tokena** — pod starim stropom od 2600 prosao bi
za dlaku. Da je odgovor bio 15% dulji, i on bi pao. Margina je bila tanja nego sto je
izgledalo iz uzorka od cetiri mjerenja (1539-1821).

v16/v17 polja su popunjena: `age_gap` -8 / +10, `form_quality` -0,08/+0,07 i -0,43/**-0,71**,
`avg_opp_elo_5` 1687/1709 i 1647/1611. Zanimljivo za pracenje: nas pick Fery ima LOSIJI
`form_quality` od Duckwortha.

**Korpus je ostao cist** — dva vec odigrana meca (Marozsan-Duckworth, Fery-Kovacevic) nisu
prepisana; korisnik ih je izostavio iz screenshota po dogovoru. I dalje nose `ctx_v=15` i
`created 27.08`, dakle originalne predikcije nastale prije meca.

### 2. NADJENO USPUT: OZNAKE RUNDI SE POMICU KAD SE RUN POKRENE DVAPUT ISTI DAN

Korisnik je uocio da je Buse-Bonzi u bazi postao QF, a jutros je bio SF.

| mec | jutarnji run | vecernji run |
|---|---|---|
| Buse vs Bonzi (28.08) | **SF** | **QF** (spusteno) |
| Duckworth vs Fery (29.08) | **F** | **SF** (spusteno) |

**Uzrok:** `get_tournament_rounds` vraca sve retke `analyzed_matches` za turnir u zadnjih 30
dana — **ukljucujuci one koje je raniji run ISTOG DANA upisao**. `_verify_late_rounds` tu
povijest spaja s danasnjim mecevima **bez uklanjanja duplikata**, pa se svaki danas vec
analiziran mec broji DVAPUT.

Kaskada: Duckworth-Fery je u bazi bio `F` i uzivo dosao kao `F` -> dva zapisa u kategoriji
koja dopusta jedan -> jedan se spusta u SF. To gurne SF na pet zapisa (2 od 27.08. +
Buse-Bonzi dvaput + novospusteni Duckworth-Fery) -> tri najranija idu u QF, medju njima i
Buse-Bonzi.

**Oznake su bile pokvarene i UZVODNO, neovisno o ovoj gresci** — stanje baze u tom trenutku:

    QF 10 redaka (turnir smije 4) | SF 3 (smije 2) | F 0 (smije 1)

**Ironija:** ovaj put je spustanje dalo TOCAN rezultat. 28.08. su bila tri meca, a polufinala
su samo dva, pa je to doista bio QF dan; jutrosnje oznake (`SF`/`F`) bile su krive. Ali to je
sreca, ne ispravnost: hoce li se spustiti ZIVI zapis ili "fantomski" iz baze ovisi samo o
tome kojim redoslijedom `lst.sort(key=lambda x: x[0])` poreda dva zapisa s ISTIM datumom.

### 3. ZASTO TO NIJE KOZMETIKA — DVIJE POSLJEDICE

**(a) Runda ulazi u prompt** i mijenja pick. To je i razlog zasto se ne dira pred Grand
Slamom — u kodu uz `_infer_rounds` vec stoji ista ograda.

**(b) Kontaminira nalaz od 26.08.2026** da je R16+QF nasa rupa (**-13,3pp**, z=-2,31) a SF/F
nas najbolji teren (+10,9pp). Ako oznake ovako plutaju, dio "QF" redaka su zapravo
polufinala i obrnuto. **Nalaz NIJE pao** — drzi se u 3/3 turnira, u sva tri pojasa cijene i
u obje ere, i bootstrap 95% [-31,4, -2,5] ne prelazi nulu — ali od danas nosi mjerenu ogradu.
Usporedi stariju biljesku da su runde nekad bile 42,6% krive: problem nije zatvoren.

Ograda je zapisana na sva tri mjesta gdje nalaz zivi: `config/model_config.py`,
`agent/predictor.py` (blok o pravilu 1) i `agent/feedback_analyzer.py`. U feedback modulu je
**namjerno stavljena IZVAN prompt-stringa** da se tekst koji model cita ne promijeni.

### 4. STO SE PREDLAZE ZA POSLIJE US OPENA (nista nije napravljeno)

1. **Dedup u `_verify_late_rounds`** — izbaciti iz `db_history` retke koji se poklapaju s
   danasnjim mecevima po (datum + oba igraca) prije spajanja u `pool`. Sitno i cisto, ali
   mijenja rundu u promptu pa ide zasebno i s razmakom.
2. **Premjeriti R16/QF nalaz** na oznakama za koje se zna da su stabilne.
3. **Sitna dopuna dijagnostike:** `_call_analysis_model` u `meta` biljezi samo ZADNJI pokusaj
   (svaka iteracija petlje prepisuje `stop_reason`/`raw_chars`/`output_tokens`). Kod
   Buse-Bonzija zato znamo da je prvi pokusaj pao, ali ne i s kojim brojkama. Za sljedecu
   reviziju: cuvati listu po pokusaju umjesto jednog dicta.

**Nijedan pick nije diran; `rules_hash` a0424315, tezine v18, `context_version` 17.**

## 2026-08-27 18:55 — TRI OD CETIRI ANALIZE PALE NA STROPU TOKENA: dijagnoza, popravak,
## i racun troska. PROMPT NIJE DIRAN.

Korisnik je javio da je od 4 meca sa screenshota samo 1 dosao u tiket (analysis-only), a tri
su u bazi imala `predicted_winner = NULL`. Pitanje je bilo je li to namjerni mehanizam.
**Nije.** Takav mehanizam postoji (`skip_reason`) i tada u bazi ostane tekst objasnjenja;
ovdje je stajalo `"Greška analize: No JSON object found in LLM response"` — grana iznimke.

### 1. DIJAGNOZA — reproducirano, ne pretpostavljeno

Cetiri poziva s pravim promptom (27.08.2026 18:30). Jedan od cetiri:

    stop_reason : max_tokens
    usage       : 14441 ulaznih / 2600 izlaznih   <- potrosen cijeli strop
    odgovor     : 7603 znakova, BEZ ijedne viticaste zagrade
    zadnje rijeci: "...Since 61% < 63% floor... I'll report the pick and honest confidence."

Model **prvo rezonira u prozi pa tek onda pise JSON**. Kad proza pojede budzet, JSON nikad ne
pocne, `_extract_json` ne nadje ni jednu `{` i baca "No JSON object found". Preostala tri
poziva prosla su s 1723 / 1813 / 1821 izlaznih tokena — dakle nije uvijek, nego kad odgovor
slucajno ispadne dulji.

**Tocno tvoja tri meca:** Marozsan-Duckworth, Fery-Kovacevic i Bonzi-Van De Zandschulp, sva
tri "No JSON object found". Cetvrti (Cerundolo-Buse) je prosao, dobio 58% i zavrsio kao
analysis-only jer je ionako ispod praga 63.

### 2. REGRESIJA — moze joj se odrediti datum

Sve 502 analize u bazi, po tjednu:

    do 03.08.    0 / 83          17.-23.08.   1 / 31 = 3,2%
    10.-16.08.   1 / 66 = 1,5%   24.-28.08.  11 / 45 = **24,4%**

Uzrok: `context_snapshot` **v15 (22.08.)** donio je povijest na turniru, `Build:` redak i
preslozene kategorije `key_factors`. Prompt je narastao na **50.269 znakova / 14.441 tokena**,
a tipican odgovor s **4.345 na 5.854 znakova**. Strop je od 31.07. stajao na 2600.
**Ista greska treci put:** 31.07. je strop bio 1500 pa je podignut na 2600 iz istog razloga
(komentar o tome i dalje stoji u kodu). Prompt otad raste, strop nije.
**Nije od izmjena 26.08.** — greske pocinju 23.08., a v16 biljezenje se izvrsava POSLIJE
parsiranja JSON-a. Provjereno.

### 3. NAPRAVLJENA TRI POPRAVKA (korisnik odobrio 1-3, izricito odbio 4.)

1. **Strop 2600 -> 4000**, ponovljeni pokusaj 6000. Izmjereni uspjesni odgovori su
   1539-1821 tokena, pa je 4000 ~2,2x tipicno i iznad zabiljezenog zida.
   `max_tokens` se NE naplacuje — samo stvarno generirani tokeni.
2. **Jedan ponovljeni pokusaj** samo na gresci parsiranja (`ValueError`, u koji spada i
   `json.JSONDecodeError`). Mrezne greske i 429/5xx **se ne ponavljaju** — SDK to vec radi
   (`max_retries`, zadano 2), pa bi drugi puni poziv bio cisti trosak. Cuva ga test.
3. **`context_snapshot` se sada sprema i kad poziv padne.** Do danas je greska vodila ravno u
   `except`, pa je redak zavrsavao bez ELO-a, forme, kvote, vremena, `form_quality`,
   `age_gap` — a post-match statistiku je svejedno dobivao. Imali smo dakle *kako* je mec
   zavrsio bez ijednog podatka *kakvi su bili uvjeti prije njega*. Svi ti podaci su u tom
   trenutku vec bili u memoriji. `skip_reason` se NAMJERNO ostavlja prazan (to znaci
   "model je odlucio preskociti"); greska se biljezi u novom `analysis_failed`.

**NIJE napravljeno (korisnikova odluka):** skracivanje/preslagivanje prompta.

Novo: `_ANALYSIS_MAX_TOKENS`, `_call_analysis_model()` u `predictor.py`.
`context_version` **16 -> 17** (+ `analysis_call`, `analysis_failed`).
`rules_hash` **a0424315 — nepromijenjen**. Oba testna paketa prolaze (**+23 nove provjere**).

### 4. TROSAK — izracunato, ne procijenjeno

Sonnet 4.6: $3,00/1M ulaz, $15,00/1M izlaz. Izmjereno 8,4 analize dnevno (kolovoz, 28 dana).

| scenarij | $/mj | upotrebljivih/dan | $ po UPOTREBLJIVOJ |
|---|---|---|---|
| prije (strop 2600, 24,4% pada) | 17,58 | 6,0 | 0,0969 |
| **sada (4000 + retry)** | **18,18** | **8,0** | **0,0759** |

**+3,4% ukupno, -22% po analizi koju stvarno dobijes.** Prestaje i bacanje ~**$4,80 mjesecno**
na pozive koji ne vrate nista.

### 5. ZA POSLIJE US OPENA — PROMPT CACHING (najveci preostali lever)

Izmjereno `count_tokens`: od 14.441 tokena prompta **13.546 (94%) je FIKSNO** — pravila 4.792
+ fiksni tekst predloska 8.754 — a mijenja se samo **895 tokena** podataka o mecu. Taj se
fiksni dio danas placa iznova za svaki mec, ~108.000 tokena dnevno za tekst koji se ne mijenja.

    uz caching (upis 1,25x, citanje 0,10x):  $18,18 -> ~$10,45 mjesecno  (-43%)

**Zasto se ne moze sada:** caching hvata **PREFIKS**. Kod nas su podaci o mecu na pocetku a
pravila na kraju, pa fiksni blok mora ici naprijed (ili u `system`) — a to mijenja
`ANALYSIS_PROMPT_TEMPLATE`, dakle i `rules_hash`, dakle otvara novu eru modela usred
Grand Slama. Ide u paket s preslagivanjem prompta u cetiri sloja (jezgra / kontekst /
trziste / rizicne zastavice) poslije US Opena.

**POPIS ZA POSLIJE US OPENA, redom:**
1. preslagivanje prompta u cetiri sloja + **prompt caching** (isti zahvat, -43% troska)
2. ukidanje pravila 4/13/16 (sva tri izmjerena kao pogresna 26.08.)
3. ukidanje `_enforce_declared_caps` (capirani pickovi prolaze 80%, n=25, P=0,033)
4. `serve_return` s 23% nanize — tek kad se zna cime se oslobodjena tezina puni
5. `form_quality` / `age_gap` u selekciju — **samo ako prodju ocjenjivacku tablicu** iz
   zapisa 26.08.2026 15:20
6. **premjeriti bazne stope u `_LOSS_BASE_RATES`** (n bi trebao narasti na ~250-280)
7. **premjeriti tipicnu duljinu odgovora kad god se prompt prosiri** — pravilo koje smo
   naucili tek iz treceg ponavljanja istog kvara

**ODBACENO ZASAD:** `effort` "high" -> "medium" (mijenja ponasanje najvaznijeg poziva u
lancu); structured outputs (`output_config.format` ne dira tekst prompta pa `rules_hash`
ostaje, ali mijenja dekodiranje — korisnik 27.08. odlucio da se ni ne testira); Batch API
(-50% ali rezultati do 24h, a jutarnji tiket ih treba odmah).

**Nijedan pick nije diran; prompt i tezine netaknuti.**

## 2026-08-26 15:20 — FAZA 0: analiza gubitaka popravljena, kandidati se pocinju biljeziti,
## jedan nalaz PAO na provjeri robusnosti. SELEKCIJA I DALJE NIJE DIRANA.

Nastavak revizije od danas 14:01. Korisnik je odobrio tri koraka bez rizika i izricito trazio
da se **nista sto mijenja pickove ne dira**. Postovano: `rules_hash` **a0424315**, tezine
**v18**, predlozak prompta netaknut, `ticket_builder` netaknut. Oba testna paketa prolaze
(31 nova provjera).

Povod za ovakav redoslijed: korisnik je donio prijedlog drugog modela koji trazi walk-forward
backtest prije ijedne promjene. Prijedlog je uglavnom tocan, ali **walk-forward kod nas
uglavnom nije izvediv**: nas "model" je prompt koji cita LLM, a ne formula s koeficijentima.
Predikcija od 14.08. nastala je iz teksta u kojem su forma, ELO, vijesti i prognoza bili
onakvi kakvi su bili tog jutra — taj se ulaz ne moze rekonstruirati. Ako se makne pravilo iz
prompta, **ne postoji nacin da se sazna koga bi model bio odabrao**.

    promjena FILTRA u selekciji   -> mjerljiva unatrag I unaprijed (pick i dalje nastaje i sprema se)
    promjena PRAVILA u promptu    -> nemjerljiva unatrag (pick koji bi nastao ne postoji)
    promjena TEZINA               -> nemjerljiva unatrag

Zato pravi test izvan uzorka nije statisticki trik nad postojecih 178 meceva nego **sljedeci
turnir**. Uz to: podjela 100/30/30/18 dala bi testne skupine s mjernom nesigurnoscu ~9pp na
efekt od 15pp, a kronoloska podjela je kod nas istovremeno i podjela po turniru.

### 1. PROVJERA ROBUSNOSTI PRAGOVA — jedan nalaz pao, jedan se popravio

Primjedba drugog modela je bila tocna: pragovi "1700" i "2+ meca" nadjeni su NAKON gledanja
rezultata. Svaki je zato ponovno izmjeren na svim smislenim definicijama. Kriterij nije
znacajnost (na ovom uzorku je nema) nego **koliko definicija ide u isti smjer**.

| nalaz | definicija | isti smjer | medijan | ishod |
|---|---|---|---|---|
| kvaliteta protivnika | 30 (3 duljine x 5 pragova x 2 ELO-a) | **25/25** | −17,1pp | **DRZI** |
| razlika u dobi | 6 pragova (2 do 8 godina) | **6/6** | −14,0pp | **DRZI** |
| opterecenje protivnika u R16/QF | 12 (3 praga x 4 prozora) | **6/10** | −8,1pp, raspon −18,3..+10,2 | **PALO** |

**Opterecenje protivnika je palo i to je dobro.** Kombinacija "2+ meca u 3-9 dana" (35,0%,
n=20, −24,7pp) bila je NAJBOLJA od dvanaest, tj. nadjena gledanjem. Kontinuirana korelacija
unutar R16/QF: −0,007 / −0,084 / −0,176 / −0,069 za prozore 3-5 / 3-7 / 3-9 / 3-12 dana
(sve P>0,15). Da smo to jucer implementirali, implementirali bismo sum.
Ono sto JEST dosljedno (**11/11 definicija**) je da u RANIM rundama protivnik koji je igrao
nije problem nego prednost (+6 do +10pp) — interakcija s rundom postoji, ali velicina unutar
R16/QF nije stabilna. **Sama R16/QF rupa (−13,3pp, z=−2,31) time nije pogodjena** — ona ne
ovisi o opterecenju nego o rundi.

**Kvaliteta protivnika se popravila.** Provjera je pokazala da prag uopce nije potreban, i
to tocno onako kako je drugi model nagadjao ("sto su protivnici slabiji, to forma manje
vrijedi"):

    protivnici JACI od medijana    ->  r(forma zadnjih 5, pogodak) = +0,284  (P=0,017, n=70)
                                       forma <60% -> 41,2%  |  forma >=60% -> 75,5%
    protivnici SLABIJI od medijana ->  r(forma zadnjih 5, pogodak) = −0,017  (P=0,887, n=69)
                                       forma <60% -> 48,3%  |  forma >=60% -> 52,5%

Forma nosi informaciju **samo ako je zaradjena protiv pravih protivnika**. Umnozak
`forma x (prosjecni ELO protivnika − 1700)/100` hvata to u jednom broju bez ijedne granice:

    r = +0,290, P=0,0005, n=139   — najjaca pojedinacna brojka u cijeloj reviziji
    kvartili: 20,0% (n=10) | 48,3% (n=29) | 60,0% (n=55) | 73,3% (n=45)   monotono

### 2. ANALIZA GUBITAKA POPRAVLJENA (`agent/feedback_analyzer.py`)

Dosad je `_analyze_lost_match` vidio **iskljucivo jedan gubitak** + statistiku meca + vlastite
predmecne biljeske. Nikad nijedan dobitak, nikad baznu stopu. Od 20 analiza (16.-26.08.)
prezivjela je tocno jedna preporuka. Pravila 4, 13 i 16 nastala su tim postupkom.

Dodano:
- **`_LOSS_BASE_RATES`** — izmjerene bazne stope iz naseg korpusa u samom promptu: post-match
  brojke u dobitcima naspram gubitaka, 11 sezonskih statistika s korelacijama (sve nula),
  te sto je izmjereno o dvostrukim greskama, tiebreak rekordu, ELO-u po rundama i vremenu.
- **popis ulaza koje model VEC dobiva** — 10 od 20 analiza trazilo je "dodati 2. servis kao
  ulaz", a on je u promptu od pocetka. Sada u promptu izricito pise da je takva preporuka
  cinjenicna greska, ne nalaz.
- **obavezni verdikt po faktoru**: `[SIGNAL CONFIRMED]` / `[SIGNAL NOT CONFIRMED]` /
  `[SIGNAL CONTRADICTED]` / `[INSUFFICIENT DATA]` / `[POST-MATCH ONLY]`, uz obrazlozenje brojkom.
- **rijec "cause" zabranjena** osim ako je faktor bio vidljiv prije meca I bazne stope ga nose.
- **dopusteno je ne predloziti nista**: "No model change justified by this match." je potpun
  i cesto tocan odgovor. Ako se ipak nesto predlaze, mora se navesti sto to kosta kad okine
  na mecu koji bismo dobili.
- `max_tokens` 1200 -> 1600 (izlaz je strukturiraniji).

**Provjereno na stvarnom mecu** (Rottgering def. Machac, 26.08., QF Winston-Salem):
- *stara* analiza (jucer): cetiri preporuke — kazniti drugi servis, prekvalificirati odmor,
  ograniciti ELO, ponderirati velicinu TB uzorka. Sve cetiri su danas izmjerene kao neutemeljene.
- *nova* analiza: ELO u QF oznacen kao **[SIGNAL CONTRADICTED]** uz citat r=−0,033 naspram
  +0,249 u ranim rundama; hot-hand kao **[INSUFFICIENT DATA]**; slom servisa izricito oznacen
  kao "post-match description only" uz citat split-half r=+0,131 za dvostruke greske; **jedan**
  prijedlog, s navedenom cijenom.

Rizik je nulti jer je **automatsko azuriranje tezina zamrznuto od 05.08.2026** — ova analiza
ne mijenja model, samo objasnjenje koje citamo.

### 3. BILJEZENJE KANDIDATA (`context_snapshot` v15 -> **v16**)

Tri velicine koje su za analizu racunate rucno iz tri odvojena izvora sada se zapisuju uz
svaki mec. Racunaju se iz podataka koji su **vec dohvaceni** — nema novih API poziva:

    p1/p2_avg_opp_elo_5   prosjecni surface-ELO zadnjih 5 protivnika
    avg_opp_elo_5_n       used / total / defaulted po igracu
    p1/p2_form_quality    forma x kvaliteta protivnika (nalaz iz tocke 1)
    age_gap               dob p1 minus dob p2
    p1/p2_matches_3_9d    opterecenje u prozoru 3-9 dana prije meca

Nove funkcije u `run_daily`: `_avg_opponent_elo_lastn`, `_form_quality`,
`_count_matches_in_window`, `_is_default_elo`. Nijedna se ne poziva iz prompta.

### 4. USPUTNI NALAZ: `find_player_elo` ne ispusta nepoznate igrace nego im upisuje 1500

Biljeska iz 07.08. u `_avg_opponent_elo` tvrdi da se protivnici bez ELO-a "TIHO ISPUSTAJU" i
da zato prosjek ispada **previsok**. Provjereno u kodu (i uhvaceno novim testom):
`find_player_elo` na promasaj vraca `{"elo_overall": 1500, ...}`, dakle **upisuje 1500**.
Kako je tipican protivnik u nasem korpusu oko 1700, ucinak ide u **suprotnom smjeru** od
zapisanog — prosjek se vuce prema dolje. Peti slucaj tihe zadane vrijednosti u projektu
(usporedi break lopte, dob, visinu, turnir/rundu u harvestu), samo ovaj put nije `None` nego
uvjerljiv broj, sto je gore.

Izmjereno koliko je to veliko: **25 od 692 protivnika (3,6%)** nije prepoznato, i nalaz je
prakticki isti u oba nacina — `r=+0,252` (ispusti) naspram `r=+0,266` (broji kao 1500),
prag 1700 daje −19,0pp naspram −18,3pp. **Nalaz nije ugrozen**, ali se `defaulted` od danas
biljezi. `_avg_opponent_elo` **nije diran** (ide u prompt).

### 5. OCJENJIVACKA TABLICA — zapisana PRIJE US OPENA

Ovo zamjenjuje walk-forward. Brojke se zapisuju danas da se poslije ne mozemo prevariti.
Uzorak: US Open, ~60-100 analiza, sve naspram **devigirane SuperSport cijene**.

| nalaz | POTVRDJEN ako | PAO ako | sada (n=178) |
|---|---|---|---|
| kvaliteta protivnika / `form_quality` | najniza cetvrt >=8pp ispod cijene, isti smjer | razlika <3pp ili obrnut smjer | −19,0pp / r=+0,290 |
| razlika u dobi | stariji 4+ god >=6pp ispod, isti smjer | <3pp ili obrnuto | −15,4pp |
| runda R16/QF | R16/QF >=8pp ispod ostalih rundi | <3pp ili obrnuto | −13,3pp |
| opterecenje protivnika x runda | isti smjer u >=8/12 definicija | manje od toga | PALO (6/12) |
| pouzdanost (prag 63) | conf>=63 iznad conf<63 naspram cijene | ostane ispod | −4,7 naspram +2,3pp |

Nijedan prag nije "statisticka znacajnost" — na 60-100 meceva je nema i nema smisla se
pretvarati da ima. Trazi se **isti smjer i barem pola velicine**.

**OGRADA KOJU TREBA ZNATI UNAPRIJED:** US Open je Grand Slam na tri dobivena seta, a svih 178
meceva je na dva. U duzem formatu favoriti su jaci i upseta je manje. US Open je zato dobar
test za kvalitetu protivnika i dob, a **slab test za R16/QF nalaz** — do R16 se dolazi tek
oko 06.09., i to u formatu u kojem se rupa mozda i ne pojavljuje.

### 6. STO SVJESNO NIJE NAPRAVLJENO DANAS

Ukidanje pravila 4/13/16, ukidanje `_enforce_declared_caps`, smanjenje `serve_return`, dob i
kvaliteta protivnika kao filtar, jace kaznjavanje Med-Low. Svaka od tih promjena mijenja
prompt ili selekciju, nijedna se ne moze provjeriti unatrag, i **cetiri odjednom pred Grand
Slam unistavaju pripisivanje**. Projekt je na taj zid vec dvaput naletio (vidi biljesku uz
`_normalize_fair_odds`: "da je istog dana dirana i ova funkcija, ucinak dviju izmjena ne bi
se mogao razdvojiti"). Redoslijed: svaka zasebno, s razmakom, i to tek poslije US Opena —
osim eventualnog **jednog filtra u `ticket_builder`**, jer je to jedina vrsta promjene koja
ostaje mjerljiva u oba smjera.

**Promijenjeno danas:** `agent/feedback_analyzer.py` (bazne stope + verdikti + max_tokens),
`agent/run_daily.py` (4 nove funkcije + izracun v16), `agent/predictor.py` (v16 polja,
`context_version` 15->16), `test_provisional_schedule.py` (+31 provjera),
`test_cap_and_weather.py` (verzija), `DECISION_INPUTS.md` (odjeljak 3).
**Nijedan pick nije diran.**

## 2026-08-26 14:01 — DUBINSKA HARD REVIZIJA (v18 era, n=178): servisne statistike su prazne,
## rupa je u R16/QF, dob je nova varijabla. MODEL NIJE DIRAN.

Korisnik je trazio dubinsku analizu hard rezultata OD POSLJEDNJE PROMJENE HARD MODELA, s
naglaskom na (1) reviziju svih analiza gubitaka iz zadnjih 10 dana, (2) klasicne statistike
igraca, (3) matchup i sekvencijalnu formu, (4) trziste, (5) vrijeme, (6) interakcije.
Izricita uputa: **nista ne implementirati dok se nalazi ne pregledaju.** Postovano —
promijenjeni su SAMO komentari i ovaj zapis. `rules_hash` ostaje a0424315, tezine v18.

**Uzorak.** Zadnja promjena hard TEZINA je v18 (04.08.2026 09:05). Od tada: **178 rijesenih
hard analiza**, 108W-70L = **60,7%**, flat ROI -9,3%. Od toga 138 s post-match statistikom,
139 sa sezonskim statistikama oba igraca, 139 s dobi/visinom iz profila, 57 s trzisnim
konsenzusom, 54 s dvije+ snimke linije, 139 s povijescu iz `player_match_history`.
Referentna vrijednost svugdje je **devigirana SuperSport cijena** (imamo obje strane;
prosjecna marza 5,13%), ne sirova kvota — inace se svaki nalaz mijesa s razinom cijene.
Ukupno naspram te referentne vrijednosti: **-2,72pp, 95% [-9,62, +4,17]** — tj. na cijeloj
eri smo statisticki nerazlucivi od trzista.

### 1. ANALIZE GUBITAKA (20 jedinstvenih, 16.-26.08.) — sto je preporuceno i sto podaci kazu

Ucestalost preporuka: 2. servis kao zaseban ulaz 10x, dvostruke greske 9x, "ELO precijenjen"
8x, "dug odmor = hrdja" 5x, tiebreak podcijenjen 5x **naspram** tiebreak precijenjen 3x,
"model je prekrsio vlastiti cap" 4x, break lopte 4x, umor podcijenjen 3x.

| tvrdnja | provjera | ishod |
|---|---|---|
| 2. servis je SKRIVEN, agregat ga maskira | jaz na 1. servisu razdvaja 18,5pp, na 2. servisu 19,8pp, agregat 19,8pp; 2. servis je ekstremniji u 54% gubitaka i 56% dobitaka | **PALO** — nema nicega skrivenog |
| 2. servis treba dodati kao ulaz | `2nd serve pts won` je u promptu od pocetka (`predictor.py` l. 333/357) | **CINJENICNO NETOCNO** |
| dvostruke greske kao ulaz | DF naseg picka: 2,93 u dobitcima, 4,60 u gubitcima. Ali split-half po igracu r=+0,131 P=0,396; SD unutar igraca 1,64 > SD izmedju igraca 1,43 | **PALO** — DF je posljedica, ne osobina |
| tiebreak rekord podcijenjen | r(jaz TB, pogodak) = **-0,186 P=0,014 n=174**; nas pick s boljim TB rekordom 54,4% (n=57), protivnik bolji za 20pp+ -> 73,8% (n=42, ROI +14,0%); drzi se u sva tri pojasa cijene | **OBRNUTO** od tvrdnje |
| odlucujuci setovi | r=-0,045 P=0,555 n=172 | **NEMA SIGNALA** |
| ELO precijenjen | jaz <100 -> 52,2%, 100-200 -> 65,9%, 200-300 -> 72,7%. Problem nije tezina nego to sto **45% analiza ima jaz ispod 100** | **DJELOMICNO — krivo dijagnosticirano** |
| dug odmor = hrdja / umor podcijenjen | iste analize tvrde oboje. Iz povijesti: nas pick s 2+ meca u 3-9 dana 65,3%, odmorniji 47,4% (r=+0,172 P=0,049), ali pod kontrolom cijene -0,9pp naspram -8,7pp i predznak se okrece unutar pojaseva | **PROTURJECNO I SLABO** |
| model prekrsio vlastiti cap | kad kod PROVEDE cap: **20/25 = 80,0%** naspram 57,5% ostalih (P=0,033, +16,7pp naspram cijene). Kad cap ostane samo u prozi: 59,4% naspram 61,0% | **CAPOVI UKLANJAJU NASE NAJBOLJE PICKOVE** (drugo neovisno mjerenje istog, prvo 08.08.) |
| hot-hand pravilo prestrogo (analiza 20) | protivnik s 2+ meca u 3-9 dana U R16/QF: **35,0% (n=20), -24,7pp, z=-2,30**; ista situacija u ostalim rundama +10,2pp | **JEDINA POTVRDJENA PREPORUKA** |

**Strukturni uzrok:** `_analyze_lost_match` vidi iskljucivo GUBITAK + post-match statistiku +
vlastite predmecne biljeske. Nema bazne stope, nema usporedbe s dobitcima. Takav prompt
matematicki mora naci onu post-match brojku koja je u tom mecu najekstremnija i proglasiti je
uzrokom. Provjera na tekstu predmecnih analiza: nijedna kljucna rijec (umor, forma, ELO,
tiebreak, hrdja, break lopte) ne razdvaja dobitke od gubitaka na P<0,05.

### 2. KLASICNE STATISTIKE IGRACA — NULA (najvazniji nalaz)

Sezonske statistike dohvacene za svih 105 igraca iz uzorka. Kontrola drifta naspram
snapshota: srednja apsolutna razlika **0,02pp** — dakle to su tocno brojke koje je model vidio.

`r(jaz nas-protivnik, pogodak)`, n=139, sve:

    ukupni poeni na servisu   +0,006  P=0,94      povrat poena (ponderirano) -0,059  P=0,49
    poeni na 1. servisu       -0,006  P=0,95      spasene break lopte        +0,009  P=0,92
    poeni na 2. servisu       +0,024  P=0,78      iskoristene break lopte    -0,031  P=0,72
    1. servis IN %            +0,019  P=0,83      break %                    -0,052  P=0,54
    asovi po mecu             +0,010  P=0,91      hold % (izvedeno)          +0,006  P=0,95
    dvostruke greske          +0,002  P=0,98      hold iz BP podataka        +0,020  P=0,82

Srednji jazovi su identicni do druge decimale (servis +1,77 u dobitcima naspram +1,74 u
gubitcima). **Kategorija `serve_return` nosi 23% tezine i definira pragove pravila 2(b), 4,
13 i 16 — a mjeri velicinu koja u nasem uzorku ne razdvaja nista.**

Provjera samih pragova:
- **pravilo 2(b)**: |jaz servisa| <1,25pp -> 60,5%; 1,25-2,5 -> 53,1%; 2,5-5 -> 60,5%; 5pp+ -> 61,9%. Ravno.
- **pravilo 16** (konvergirani servis): ista tablica, nema stepenice na 2,5 ni na 5pp.
- **pravilo 13** (protivnik hold>=82% i nas povrat<40%): profil je pogodjen 14 puta, **71,4%
  naspram 57,6%** (s ponderiranim povratom 66,7% naspram 57,4%). Cap kaznjava skupinu koja
  prolazi BOLJE od prosjeka.
- **hold jaz >=7pp** (kandidat za kaznu iz 17.08., tada 47,8% n=23): sada **58,8% n=34**.
  Efekt je nestao. Dobro sto nije implementiran.

Kolinearnost objasnjava zasto: `r(jaz servisa, cijena) = +0,177`, `r(jaz servisa, jaz ELO) =
+0,181`. Nije rijec o "vec je u cijeni" — brojka je jednostavno slabo povezana sa svime.

**Post-match statistike** (n=138) razdvajaju dobitke i gubitke onako kako i moraju (jaz u
ukupnim poenima +13,4 naspram -9,9), ali to je opis ishoda, ne prediktor. Winners,
unforced errors, net approaches i brzine servisa su NULL u 228/228 zapisa (potvrdjeno 22.08.).

### 3. RUPA JE U SREDNJIM RUNDAMA — najjaci strukturni nalaz

| runda | pogodak | ocekivano (devig) | razlika | ROI |
|---|---|---|---|---|
| R64 | 19/30 = 63,3% | 62,8% | +0,5pp | -7,7% |
| R32 | 43/63 = 68,3% | 65,1% | +3,1pp | +1,1% |
| **R16** | **25/47 = 53,2%** | 62,3% | **-9,1pp** | -18,2% |
| **QF** | **8/20 = 40,0%** | 63,3% | **-23,3pp** | -41,9% |
| SF+F | 13/18 = 72,2% | 61,4% | +10,9pp | +11,7% |

R16+QF zajedno: 33/67 = 49,3% naspram 62,6% ocekivano = **-13,3pp, z=-2,31**, ROI -25,3%.
Ostale runde +3,7pp. Bootstrap razlike: **-17,1pp, 95% [-31,4, -2,5]**.

Prezivljava sve kontrole:
- **3/3 turnira**: Montreal -11,2pp, Cincinnati -10,6pp, Winston-Salem -17,8pp
- **obje ere**: prije 17.08. -6,4pp, od 17.08. -17,7pp
- **sva tri pojasa cijene**: -12,7 / -16,8 / -4,2pp (ostale runde +3,4 / +0,4 / +8,7)
- **oznake rundi**: samo od 08.08. (kad su oznake pouzdane) -11,8pp
- **nije razina turnira**: Winston-Salem je u nasem uzorku ISKLJUCIVO R16/QF (20+4), pa su
  "ATP 250 je los" i "R16/QF je los" ista opservacija. Bez WS-a rupa je i dalje -10,8pp.

**ELO prestaje raditi tocno ondje:**

    R16/QF     r(jaz ELO, pogodak) = -0,033 (P=0,81)   jaz 250+ -> 1/4
    R64/R32    r = +0,249 (P=0,081)                    jaz 250+ -> 4/5
    SF/F       r = +0,363 (P=0,139)                    jaz 100+ -> 6/6

Trziste u R16/QF ocekuje istih ~62,6% kao drugdje i pogadja. **Mi grijesimo, ne trziste.**

**Mehanizam (n=20, z=-2,30):** u R16/QF, kad je PROTIVNIK odigrao 2+ meca u zadnjih 3-9 dana,
prolazimo **35,0% naspram 59,7% ocekivano (-24,7pp, ROI -47%)**. Ista situacija u ostalim
rundama: **+10,2pp**. To je tocno ono sto pravilo 1 izricito zabranjuje kaznjavati
("reaching the QF normally is NOT a hot hand — do NOT penalise a player just for being deep
in the draw"). To pravilo je preneseno s trave i gline i na hardu je u srednjim rundama krivo.

### 4. POUZDANOST I PRAG 63 — prag radi u nasu stetu

| prag | pogodak | naspram cijene |
|---|---|---|
| conf >= 63 (ide na tiket) | 77/127 = 60,6% | **-4,7pp**, ROI -12,6% |
| conf < 63 (bacamo) | 31/51 = 60,8% | **+2,3pp**, ROI -0,9% |
| conf >= 65 | 28/48 = 58,3% | **-12,0pp** (z=-1,86) |

`parcijalni r(pouzdanost, pogodak | devigirana cijena) = **-0,074**` (n=178). Sirovi
`r(conf - trzisna vjerojatnost, pogodak) = -0,257 P=0,0005` izgleda dramaticno, ali pod
kontrolom razine cijene nestaje — bio je kolinearnost, ne nalaz. **Zakljucak: pouzdanost ne
nosi nista preko cijene, a prag na 63 sustavno propusta losije od onoga sto odbacuje.**
Ovo je trece neovisno mjerenje istog (17.08. Brier, 22.08. hrpa na 67, sada parcijalna r).

Kalibracija JEST ozivjela nakon 17.08. (`r(conf,win)` = -0,095 prije, **+0,283 P=0,038**
poslije; SD 1,89 -> 4,32) — mehanika radi, ali sadrzaj i dalje ne nosi informaciju preko cijene.

### 5. TRI NOVA PRE-MATCH SIGNALA (svi prezivjeli kontrolu cijene)

**A) Kvaliteta nedavnih protivnika, mjerena ELO-om.** Prosjecni hard-ELO zadnjih 5 protivnika
naseg picka (iz `player_match_history`, uz `history_features.safe_history`):

    < 1600   ->  40,0% (n=10)        >= 1700  ->  66,0% (n=100)  +2,5pp naspram cijene
    1600-1700 -> 41,4% (n=29)        <  1700  ->  41,0% (n=39)  **-19,0pp, z=-2,48**, ROI -37,1%

    r = +0,252  P=0,0028  n=139
    kontrola cijene:  <60% -21,5pp | 60-72% -20,4pp | 72%+ -2,2pp (n=4)
    kontrola runde:   rane -14,4pp | R16/QF -20,3pp | SF/F -24,8pp
    split-half:       +21,4pp i +27,2pp (obje polovice)

To je "opponent-quality-adjusted form" iz pravila 2(c) — **prompt ga ima, model ga ne
primjenjuje.** Relativna verzija (nas minus protivnikov) r=+0,179 P=0,040.

**ISPRAVAK NALAZA OD 22.08.:** ista ideja mjerena VISINOM protivnika (tada +18,0pp, r=+0,203)
sada daje r=+0,149 P=0,086, a naspram cijene samo +1,9 naspram -6,4pp. Na Winston-Salemu
(turnir izvan izvornog uzorka) r=+0,147 P=0,503 n=23 — isti smjer, bez snage. **Visina je bila
sumniji proxy za kvalitetu protivnika; ELO mjeri istu stvar bolje i stabilnije.**

**B) Razlika u dobi.** Dohvaceno iz profila za 139 mecheva (dob je od 15.08. NAMJERNO izvan
prompta — to se sada pokazuje kao greska):

    nas pick mladji 6+ god  ->  80,0% (n=15)      r(razlika u dobi, pogodak) = -0,228
    mladji 2-6              ->  68,8% (n=32)      P=0,0069  n=139   (monotono kroz 5 razreda)
    slicno                  ->  57,1% (n=35)
    stariji 2-6             ->  53,1% (n=32)      stariji 4+: 42,9% naspram 58,3% ocekivano
    stariji 6+              ->  44,0% (n=25)      = -15,4pp, z=-2,08, ROI -31,6%

    kontrola cijene:  <60% -13,1pp | 60-72% -30,3pp | 72%+ +5,4pp (n=6)
    kontrola runde:   rane -11,8pp | R16/QF -19,0pp | SF/F -13,2pp
    split-half:       -21,2pp i -24,4pp (obje polovice)
    apsolutno:        nas pick 30+ -> 41,7% (n=24), -16,0pp

Kolinearnost s cijenom r=-0,275 (starije pickove uzimamo na kracim kvotama) — kontrola je zato
nuzna i nalaz ju prezivljava. **Ograda: raspon 06.-26.08., kraj americke hard turneje —
moguce je da mjerimo sezonsku iscrpljenost veterana, a ne dob.**

**C) Scouting "Med-Low" na nasem picku.** 3/15 = **20,0% naspram 61,0% ocekivano (-41,0pp,
z=-3,31)**, ROI -63,0%. Kazna od -4pp uvedena 17.08. je premala i pogodila je samo 7 pickova.
**NIJE neovisna potvrda:** 12 od 15 slucajeva je iz razdoblja prije 17.08., dakle uglavnom isti
uzorak na kojem je nalaz i nastao. Suprotno tome, Med-High je nas najbolji razred
(44/57 = 77,2%, **+13,3pp z=+2,13**, ROI +16,9%), a "High" (De Minaur, Zverev, Fritz,
Medvedev, Musetti, Rublev) najgori: 13/24 = 54,2% naspram **72,4%** ocekivano, **-18,3pp
z=-2,07**, ROI -31,4%. Placamo ime.

### 6. TRZISTE

- **Naspram devigirane cijene po pojasu:** <55% -3,8pp | 55-65% -2,1pp | 65-75% -4,2pp |
  75%+ +0,8pp. Nigdje prednosti; najgore u sredini.
- **Kretanje linije** (54 uparena picka, dvije+ snimke): prag >0,0pp daje +16,8pp, ali
  r(pomak, pogodak) = **+0,009 P=0,948**, a na pragu >2,0pp efekt se OKRECE (-12,7pp).
  Sum oko nule — isti zakljucak kao 22.08. Hvatanje je i dalje preslabo: medijan zadnje
  snimke **9,4h prije pocetka**, samo 8,8% redaka unutar 2,5h. Tri termina (16:30/20:30/00:30
  UTC) uvedena 22.08. jos nisu dala uzorak.
- **Po kladionicama:** 45 kuca s upotrebljivim uzorkom, 4 ispod P<0,05 (slucajno ocekivano
  2,2) i **u suprotnim smjerovima** (gtbets krace = losije, matchbook krace = bolje).
  Nema signala. Trece mjerenje istog.
- **CLV** naspram konsenzusa je -3,78pp, ali to mijesa dvije kuce i nasu nedevigiranu cijenu;
  s pravim devigom razlika je unutar marze. Ne koristiti kao nalaz dok hvatanje ne bude blize.
- **Trzisni konsenzus u snapshotu** (n=57): nas pogodak 64,9% naspram ocekivanih 64,4%.
  Kazna za trzisnog autsajdera (17.08.) pogodila je 7 pickova, 2/7 — smjer dobar, uzorak nikakav.

### 7. VRIJEME, DOB I VISINA — glavni ucinci nula, jedna interakcija

Glavni ucinci (n=178): temperatura r=-0,092 P=0,22 | vlaga +0,101 P=0,18 | vjetar +0,076
P=0,31 | tlak -0,077 P=0,37. **Cetvrto mjerenje s istim ishodom — zatvoriti temu glavnih
ucinaka vremena.**

Sesija: noc 69,6% (n=46, +5,8pp) naspram dan 57,6% (n=132, -5,7pp). Unutar dnevne sesije
temperatura <26C -> 63,8%, 26-29 -> 53,3%, 29+ -> 51,7%. Ali **sesija je gotovo cijela
objasnjena rundom**: dnevni R16/QF -16,4pp (z=-2,44), nocni R16/QF -5,0pp. To je rupa iz
tocke 3, ne sesija.

**Jedina interakcija koja je izasla:** nas pick visi 5cm+ **I** temperatura >=28C ->
**3/13 = 23,1% naspram 61,3% ocekivano (-38,3pp, z=-2,87)**, ROI -68,0%; isti pick na <28C
-4,1pp (n=46); nizi pick na >=28C **+12,2pp** (n=11). Glavni ucinak visine je nula
(r=-0,096 P=0,26), pa je ovo cista interakcija. n=13 u kljucnoj celiji.

Visina i dob objasnjavaju STIL, ne ishod: r(visina, asovi)=+0,689, (visina, servis)=+0,571,
(visina, povrat)=-0,431, (visina, DF)=+0,230, (visina, 2. servis)=-0,197; r(dob, asovi)=+0,244,
(dob, servis)=+0,224, (dob, povrat)=-0,225. Sve P<0,01.

**Kompozit "stariji + visi + vise asova od protivnika":** >= +1 SD -> 51,0% naspram 62,5%
(-11,5pp), s vrucinom -34,2pp. Ali parcijalne korelacije uz cijenu: dob **-0,159**, visina
-0,102, asovi **+0,010**, kompozit -0,110. **Kompozit nije bolji od same dobi — ne raditi ga.**

### 8. SEKVENCIJALNA FORMA — korisnikova hipoteza testirana i pala

Uz zastitu od curenja (`history_features.safe_history`, n=123-139):

    "pobijedio 2+ protivnika slicnog profila, sljedeci je isti profil"  +4,8pp (n=27)
    "pobijedio slicne, sljedeci je DRUGACIJI profil"                    +6,1pp (n=32)
    "nije igrao protiv takvih, sljedeci je takav"                       -4,9pp (n=26)
    "nije igrao protiv takvih, sljedeci nije takav"                    -12,1pp (n=38)

Poredak celija ne prati hipotezu — **nema interakcije s profilom SLJEDECEG protivnika**;
sve sto se vidi je glavni ucinak kvalitete nedavnih protivnika (tocka 5A). Isto:
- **kako je pobijedio** (udio pobjeda u 2 seta, zadnje 3): 77,8% / 56,8% / 71,0% — nemonotono
- **razlika u formi zadnjih 5 iz povijesti**: r=+0,043 P=0,62 — nista
- **opterecenje** (mecevi u 3-9 dana): sirovo r=+0,172 P=0,049, ali pod kontrolom cijene
  -0,9 naspram -8,7pp i predznak se okrece u pojasu 62%+ -> **preslabo samo za sebe**
  (ali VRLO jako kao interakcija s rundom, vidi tocku 3)

### 9. POVIJEST NA TURNIRU — nalaz od 22.08. potvrdjen, ali slabiji

Prerracunato iz `tournament_history` (754 retka) na svih 178: protivnik ima bolju 42,9% (n=21),
izjednaceni 59,3% (n=91), nas pick ima bolju 68,2% (n=66). **r=+0,169 P=0,024.**
Naspram devigirane cijene efekt je manji (-13,6 / -2,6 / +0,6pp), a po rundama:
rane **+45,5pp P=0,023**, SF/F +90,0pp (n=11), **R16/QF -6,5pp**. Isti raspad u srednjim
rundama kao kod ELO-a. Varijabla je od 22.08. u promptu — ostaje, ali s tom ogradom.

### 10. STO ULAZI U SLJEDECU REVIZIJU (nista jos nije uvedeno)

Redoslijed po snazi dokaza, ne po velicini efekta:

1. **R16/QF x protivnik u ritmu** — z=-2,30, mehanizam jasan, 3/3 turnira, prezivljava cijenu
   i oznake rundi. Prvi kandidat. Zahtijeva reviziju pravila 1 na hardu.
2. **Kvaliteta nedavnih protivnika < 1700 ELO** — z=-2,48, obje polovice, sve kontrole.
   Ide u prompt kao BROJKA (`avg_opp_elo` se od v15 vec biljezi kao vrijednost).
3. **Prag 63 i pouzdanost** — parcijalni r=-0,074; prag propusta losije od onoga sto baca.
   Kandidat za ukidanje praga u korist selekcije po cijeni/filtrima.
4. **Capovi** — 80,0% kad se provedu (P=0,033), drugo mjerenje. Kandidat za UKIDANJE, ne jacanje.
5. **Razlika u dobi >= 4 god** — z=-2,08, obje polovice; ograda: samo 3 tjedna, kraj sezone.
6. **`serve_return` tezina 23%** — kandidat za smanjenje; ali tek kad se zna cime se popunjava.
7. **Med-Low kazna -4pp -> jace** — efekt ogroman, uzorak nije neovisan. Premjeriti na US Openu.

**Odbaceno / ne dirati:** tiebreak i deciding-set pragovi (pravilo 16 ide u KRIVOM smjeru),
pravilo 13 (kaznjava skupinu koja prolazi bolje), hold-jaz kazna (efekt nestao), dvostruke
greske kao ulaz, kretanje linije, razlike medju kladionicama, glavni ucinci vremena,
sekvenca "slican profil", "kako je pobijedio", kompozit stari+visoki+asovi.

**Simulacija (IN-SAMPLE, pragovi izvedeni iz istih podataka — optimisticno):** filtri
A (opp ELO<1700) + B (stariji 4+) + C (Med-Low) uklanjaju 75 pickova koji su isli
45,3% naspram 59,7% (-14,4pp, z=-2,61, ROI -28,0%); preostalih 103 ide 71,8% naspram 66,1%
(+5,8pp, ROI +4,4%). Uz conf>=63: 71,1% (n=76). **Ovo NIJE procjena buduceg ucinka.**

### 11. TIKETI

10 tiketa u v18 eri, **10 izgubljenih**, ulog 500 EUR, povrat 0. Noge na stvarnim tiketima:
20/35 = 57,1% naspram 61,3% ocekivano (-4,2pp). Noge samo u bazi: 61,5%. Razlika je unutar
suma — tiketi ne gube zbog gore selekcije nego zbog mnozenja, sto je vec izmjereno 08.08.

**Nijedan pick nije diran. `rules_hash` a0424315, tezine v18, prompt nepromijenjen.**
Analitičke skripte i sirovi ispisi nisu commitani (jednokratna analiza); brojke su ovdje.

## 2026-08-22 17:05 — CURENJE U ZNACAJKAMA IZ POVIJESTI: nadjeno, izmjereno, zatvoreno

Pri reviziji izvornog zadatka testiran je head-to-head i dao **+76pp** (vodi 96,3% n=27,
gubi 20,0% n=15), uz prezivjelu stratifikaciju po kvoti u sva cetiri pojasa. Prije prijave
pregledan je svaki slucaj rucno:

    medijan razmaka do "ranijeg" meca bio je JEDAN DAN
    2026-08-06 pick=Medvedev vs Van De Zandschulp -> "raniji" 2026-08-05 protiv istog

To nije povijest nego **ISTI MEC pod drugim datumom**. Izmjereno na 256 uparenih meceva:
nas datum = API datum u 196 (77%), nas +1 dan u 38, nas -1 dan u 19, +-2 dana u 3.
**23% meceva ima neuskladjen datum.** Uz zastitu H2H pada s +66,7pp na **+0,0pp**.

### PRODUKCIJA NIJE BILA POGODJENA — provjereno
`past-matches` vraca iskljucivo ODIGRANE meceve (0 od 727 bez pobjednika, 0 bez rezultata,
0 s datumom u buducnosti), pa `get_recent_form` u trenutku analize ne moze vidjeti ishod
meca koji tek predvidjamo. **Curenje je postojalo samo u retrospektivnoj analizi.**
Zato `get_recent_form` NIJE diran — promjena bi mijenjala pickove bez ijednog dokaza.
Isto vrijedi za `_gate_by_screenshot`, `_detect_provisional_schedule`, dohvat prekosutra i
vremensku prognozu: korisnik je izricito upozorio da je ta logika naStimana, i **nista od
toga nije dirnuto** (testovi to i provjeravaju).

### NOVO: `agent/history_features.py`
Dvostruka brava, obje nuzne:
1. **vremenska** — povijesni mec se broji tek od 3 dana prije predikcije (pokriva izmjereno
   odstupanje od +-2 dana)
2. **po paru** — mec izmedju istih igraca unutar 5 dana odbacuje se bez obzira na sve
`safe_history()` je jedini ulaz; poziv bez `as_of` baca gresku (nema tihog curenja).
Modul **nije uvezen** ni u `run_daily`, ni u `predictor`, ni u `ticket_builder`.

### REZULTATI UZ ZASTITU (izvorne stavke iz korisnikovog zadatka)

| stavka | rezultat |
|---|---|
| sekvence forme (2 pobjede protiv slicnog profila) | 52,6% naspram 64,6% — nema, predznak se okrenuo |
| kako je pobijedio (2 seta) | +8,5pp, P=0,313 — nema |
| head-to-head | +0,0pp — bio artefakt |
| umor (mecevi u 2-7 dana) | +7,2pp kontrolirano — slabo |
| **kvaliteta protivnika** | **+18,0pp kontrolirano, r=+0,203 P=0,0030, monotono kroz 4 razreda, obje polovice isti smjer** |

Kvaliteta protivnika mjerena prosjecnom visinom zadnjih 5 protivnika: 0-185cm -> 50,0%,
185-188 -> 54,7%, 188-191 -> 68,1%, 191+ -> 80,0%. Ista ideja mjerena RANGOM daje samo
+9,7pp, dakle visina nosi nesto preko ranga. **Mehanizam nije do kraja jasan — prati se,
ne koristi**, dok se ne potvrdi na turniru izvan uzorka.

### STO SE NE MOZE DOHVATITI — definitivno
- **Rally metrike**: `winners`, `unforcedErrors`, `netApproaches`, `averageFirstServeSpeed`,
  `fastestServe` postoje kao kljucevi ali su **NULL u 228 od 228 zapisa**.
- **Minute meca**: nema ih ni u jednom endpointu.
- **Putovanje / vremenska zona**: nema koordinata; `_CITY_UTC_OFFSET` je vec poznato netocan
  za 14 od 37 gradova, pa aproksimacija ne bi bila vjerodostojna.
- **Podloga povijesnih meceva**: `past-matches` nema to polje.

### POPRAVLJENO: harvest je citao krive kljuceve
`tournament` i `round_name` bili su PRAZNI u svih 727 redaka jer je skripta trazila
`tournament`/`round`/`roundName`, a API vraca **`tournamentId`** i **`roundId`** (brojeve).
Treca greska iste vrste (visina `data.height` naspram `data.information.height`, dob
`dateOfBirth` naspram `birthday`). Nakon popravka: **727/727 s turnirom i rundom, 46
turnira, 26 predaja** prepoznatih iz rezultata. Otkljucava tezinu zdrijeba i ucinak po
rundama za sljedecu analizu.

### INTERACTION EFFECTS — namjerno NIJE radjen sustavni pregled
Uz ~20 varijabli ima ~190 parova; pri P<0,05 ocekuje se ~10 laznih, a snaga za realnu
razliku je ispod 40%. Sustavan pregled na n=301 dao bi popis uvjerljivih besmislica.
Radjene su samo ciljane interakcije (vrijeme x servis, runda x sesija, povijest x runda,
povijest x trziste, i sve stratifikacije po cijeni).

**Nijedan pick nije diran. `rules_hash` ostaje a0424315.**

## 2026-08-22 15:20 — TRZISNE KVOTE: tri obrasca testirana i pala; hvatanje popravljeno

Korisnik je trazio korelaciju SVIH kladionica naspram nase screenshot kvote, na svim
dobitnim i gubitnim mecevima otkad biljezimo trziste. Uzorak: 8.528 redaka, 49 kladionica,
62 dogadjaja, 61 s dvije+ snimke, **55 razrijesenih pickova** (15.-22.08., istovremena era).

### RACUN SNAGE PRIJE IJEDNOG NALAZA
Pri n=55 imamo snagu 12% za razliku od 10pp, 36% za 20pp. Uz 49 kladionica Bonferroni prag
je P<0,00102. Ispod ~20pp smo prakticki slijepi — to treba znati prije tumacenja.

### 1. PO KLADIONICAMA: NISTA
44 kladionice s upotrebljivim uzorkom. **Nijedna ne dolazi ni do nekorigiranog P<0,05, a
slucajno bi ih se ocekivalo 2,2.** Najmanji P = 0,217. Dobiti MANJE naizgled znacajnih
rezultata nego sto slucaj proizvodi je potpis odsutnosti signala.
Post-hoc primjedba (NIJE nalaz): ostre kuce idu suprotno od mekih — Pinnacle kraci od SS
67,9% naspram duzi 59,3%, ali **+8,6pp, P=0,51**.

### 2. "SUPERSPORT KRACI OD SVIJETA" — ZATVORENO
Nalaz od 17.08. (+16,2pp) na cijelom istovremenom uzorku daje **+5,0pp, P=0,73**.
Tocno ondje gdje je vremenska kontrola predvidjala (+4,4pp na n=29). Onih +18pp bilo je
kretanje linije kroz tri sata, ne misljenje SuperSporta. **Ne otvarati ponovno.**

### 3. KRETANJE LINIJE: IZGLEDALO ODLICNO, PALO NA PRAGU
Binarno: pomak ZA pick 23/31 = 74,2% naspram PROTIV 12/24 = 50,0% (+24,2pp, P=0,064).
Ali kontinuirana korelacija je **r=+0,025, P=0,86**. Odlucujuci test — ako pomak nosi
informaciju, VECI pomak mora nositi VISE:

| prag pomaka | za | protiv | razlika |
|---|---|---|---|
| >0,0pp | 74,2% | 45,0% | **+29,2pp** |
| >0,5pp | 63,2% | 52,9% | +10,2pp |
| >1,0pp | 71,4% | 58,3% | +13,1pp |
| >2,0pp | 70,0% | 85,7% | **-15,7pp** |

Efekt je najjaci na pragu NULA i okrece se kako pomak raste — dakle sum oko nule.

### 4. ZASTO JE PAO — I TO JE NAJKORISNIJI DIO
Brier zavrsne cijene 0,1988 naspram 0,1998 pri slaganju — prakticki isto. U efikasnom
trzistu zavrsna linija jasno pobjedjuje raniju; kad ne pobjedjuje, obicno je ne mjerimo.
**Samo 5,1% snimljenih redaka bilo je unutar 2h od pocetka, medijan 9,6h, medijan razmaka
prve i zadnje snimke 26 SATI.** Cron od 17.08. bio je jedan termin u 14:30 UTC bez filtra,
a mecevi idu 15:00-03:00 UTC i dohvat vraca i sutrasnje. **Moja greska u dizajnu.**

### STO JE PROMIJENJENO
- `capture_market_close.py`: **`--max-hours` filtar (zadano 2,5h)** + `--dry-run`.
  Prazan prozor vise nije greska nego uredan izlaz.
- `market_close.yml`: jedan termin -> **tri (16:30 / 20:30 / 00:30 UTC)**, za dnevni,
  vecernji i kasni val. Trosak ~27 kredita dnevno (~800/mj od 20.000).
- **NOVO: `scripts/clv_report.py`** — ponovljiv CLV izvjestaj s intervalom pouzdanosti,
  koji sam sebe upozorava kad je zavrsna snimka daleko od pocetka.

### ZASTO CLV (korisnikovo pitanje: "kako mi koriste cijene koje ne mogu odigrati")
Korisnik s pravom kaze da screenshota u 14h i vise se ne vraca, pa cijena 1-2h prije meca
ne moze promijeniti nijedan tiket. Tocno — korist je mjerna, ne kladionicarska:

    preko ISHODA, prednost 2pp   ->  ~4.500 meceva
    preko ISHODA, prednost 3pp   ->  ~2.000 meceva
    preko CIJENE (CLV), 0,5pp    ->     ~46 meceva
    preko CIJENE (CLV), 1,0pp    ->     ~11 meceva

Uz ~15 analiza dnevno, 2.000 meceva je cetiri mjeseca. Zato smo u tri revizije zapinjali
na "uzorak je premalen".

**Vec izmjereno (na losim podacima, dakle orijentir):** prosjecni CLV **-0,53pp**, 95%
interval **-0,85 .. -0,21** — ne prelazi nulu. Trziste se u prosjeku mice OD nasih pickova.
Pickovi s CLV>0: 12/14 = 85,7%; s CLV<=0: 23/41 = 56,1%.
Ograda: nas CLV mijesa dvije kuce (kladimo se po SuperSportu, mjerimo naspram konsenzusa).

**Nijedan pick nije diran. `rules_hash` ostaje a0424315.**

## 2026-08-22 12:10 — MENTALNA IZDRZLJIVOST IZMJERENA: hipoteza pala, i to poucno

Korisnik je napravio tablicu `player_match_history`, harvest je pokrenut: **727 meceva,
723 iskoristiva, 115 igraca s >=5 meceva**. Nasih pickova s poviescu: **259** (prije: 78).

**Korisnikova hipoteza** ("gubi set, gubi i u drugom, pa na kraju dobije") **nije prosla —
sirovi efekt ide u suprotnom smjeru:**

| stopa povratka iz zaostatka | n | pogodak |
|---|---|---|
| 0-8% | 90 | **71,1%** |
| 8-15% | 50 | 64,0% |
| 15-22% | 70 | 60,0% |
| 22%+ | 49 | **57,1%** |

`r = -0,105 (P=0,092)`, monotono opadanje, drzi se u obje polovice.

**Mehanizam:** `r(stopa povratka, koliko cesto gubi PRVI SET) = +0,473 (P<0,0001)`.
Visoka stopa povratka nije oznaka cvrstine nego oznaka igraca koji **redovito zaostaje** —
da bi se vratio, prvo mora izgubiti set. Konzistentni igraci pobjedjuju u dva seta i nikad
ne udju u tu statistiku.

**A onda i to nestane pod kontrolom cijene:** efekt pada s -9,9pp na **-3,6pp** i mijenja
predznak unutar pojaseva. Isto za tiebreak rekord iz prave povijesti: sirovo +6,2pp,
kontrolirano **+2,7pp** i ravno u svakom pojasu.

**Zasto je to poucno:** ista stratifikacija po kvoti primijenjena na razliku u povijesti na
turniru daje **+17,5pp** i signal PREZIVI. Kontrola ne ubija sve redom — ubija ono sto je
bilo prerusena kvaliteta igraca. To je razlika izmedju nalaza vrijednog implementacije i
nalaza koji samo izgleda dobro.

Rezultat mjerenja upisan u `scripts/harvest_player_history.py`. Tablica ostaje i puni se —
korisna je za druge analize (sekvence forme, kvaliteta protivnika, dominacija u pobjedama).

## 2026-08-22 11:05 — IMPLEMENTIRANO svih 5 prijedloga iz analize pred Winston-Salem

Korisnik je odobrio ("napravi sve 1,2,3,4,5") i pokrenuo `ALTER TABLE` za scouting stupce.

**1. Biljezi se sve sto model vec vidi** (`context_snapshot` v14 -> **v15**): `matches_7d`,
`sets_7d`, `days_rest` (sada BROJ, ne tekst "3 days"), `avg_opp_elo` kao **VRIJEDNOST**
(dosad samo brojac!), `form_5`, `form_10`, `surface_record`, `tournament_path`, `ranking`,
`ranking_trend`, sezonski asovi, first/second serve won, visina/tezina/ruka.
Nula rizika za selekciju — otkljucava umor, opterecenje, odmor, kvalitetu protivnika i
sekvence forme za sljedecu analizu.

**2. Povijest na turniru u prompt** + nova kategorija `key_factors`. Kategorije 4 i 5
(style matchup / fatigue+conditions) **spojene u jednu** jer nijedna nije nosila mjerenu
tezinu sama za sebe (svi glavni ucinci vremena su nula), pa je oslobodjeni prostor dobila
nova kategorija **5. Tournament history & context**. Ukupno i dalje 6 kategorija, duljina
teksta priblizno ista — kako je korisnik trazio. `run_daily` racuna najdalju rundu na tom
turniru u 3 sezone za oba igraca; 0 se ispisuje kao "no trace in our records", **nikad** kao
"nikad nije igrao" (tablica drzi samo R16+ za 16 turnira).

**3. QF se OZNACAVA, ne kaznjava** (`round_is_qf`). QF 48,7% (n=39) je dosljedan kroz 3/3
ere i 3/3 pojasa cijene, ali Bonferroni za 6 rundi daje P~0,29. Prompt spominje QF unutar
pravila o povijesti (ondje se signal raspada, 2/8), ali nema determinsticke kazne.

**4. Visina/tezina/ruka u prompt kao OPIS STILA.** Redak `Build:` + pravilo koje izricito
zabranjuje "visi pobjedjuje" i nosi nulti nalaz (r=+0,005, P=0,947) uz jake stilske
korelacije (serve +0,597, return -0,458, asovi +0,317).

**5. `scripts/harvest_player_history.py`** — sirovi `past-matches` s rezultatom po setovima
u novu tablicu `player_match_history`. Dry-run: **658 jedinstvenih meceva, svi s
upotrebljivim rezultatom** (naspram 78 pickova koje smo imali za test mentalne izdrzljivosti).
Ne ulazi ni u jednu odluku.

`context_version` 14 -> **15**; `rules_hash` hard **0295e3b0 -> a0424315**
(clay 63ec7c7e, grass 6982356b). Oba testna paketa prolaze (45 novih provjera).

**Scouting:** uvoz pokrenut, 150/150 redaka, **132 s visinom/tezinom/rukom**.
`source_date` vracen na 2026-08-17 za tri retka ispravljena tada.

**TREBA JOS RUCNO** (DDL ne ide preko PostgREST-a): `CREATE TABLE player_match_history`
+ 3 indeksa — SQL je u `database/schema.sql`.

## 2026-08-22 09:24 — DUBINSKA ANALIZA pred Winston-Salem: nova varijabla nadjena, model NIJE diran

Korisnik je trazio dubinsku analizu hard rezultata s naglaskom na varijable KOJE NISU klasicne
statistike igraca. Analizirano: 301 razrijesena analiza (187 hard), 112 s post-match statistikom,
275 na turnirima s povijescu zdrijeba, 207 s visinom, 55 s cijenama 40+ kladionica.
**Selekcija, prompt i tezine NISU dirani** (korisnikova izricita uputa). Promijenjeni su samo:
scouting tablica (+3 stupca), `import_scouting.py`, `schema.sql`, i komentari s nalazima.

### NALAZ 1 — POVIJEST NA TURNIRU, RELATIVNO NA PROTIVNIKA (najjaci kandidat dosad)

| razlika povijesti (pick - protivnik) | n | pogodak | ROI |
|---|---|---|---|
| protivnik ima bolju | 35 | 45,7% | -30,2% |
| izjednaceni | 138 | 62,3% | -4,2% |
| nas pick ima bolju | 102 | **71,6%** | +1,9% |

`r = +0,167, P=0,0036, n=275`. Prezivio: stratifikaciju po kvoti (+17,5pp unutar pojasa),
po ELO razlici (+30,8pp), split-half po tri ere, i usporedbu s trzisnim ocekivanjem
(+11,3pp / -40,9pp). **Nije proxy za kvalitetu:** r s ELO razlikom +0,075 (P=0,47),
r s trzisnom vjerojatnoscu +0,145 (P=0,29). To je nova informacija, ne prepakirana stara.

**Korisnikova hipoteza o "round ceilingu" je testirana i PALA:** meč iznad vlastitog
dosadasnjeg stropa 62,3% (n=138) naspram 64,8% (n=88) na/ispod stropa, -2,5pp P=0,709.
Mehanizam nije osobni strop nego USPOREDBA s protivnikom.

**Medvedev @ Cincinnati:** u bazi 2023-2025 pojavljuje se jednom, kao porazeni u R16 2023.
Tvrdnja "nikad do osmine finala" nije tocna; tocno je da 2024. i 2025. nije dosao ni do R16.

### NALAZ 2 — QF je provalija, SF nije

QF 19/39 = **48,7%** (ROI -30,9%) naspram ranih rundi 136/208 = 65,4% i SF 19/27 = 70,4%.
Drzi se u sve tri ere i prezivljava kontrolu po kvoti u sva tri pojasa. **OGRADA:** 6
testiranih rundi -> Bonferroni P~0,29, dakle nije znacajno nakon korekcije. Vrijedan je
zbog dosljednosti, ne zbog P. U QF se i NALAZ 1 raspada (2/8), sto sugerira da je QF
kvalitativno drugacija runda.

### NALAZ 3 — visina objasnjava STIL, ne ISHOD

`r(visina, sezonski serve_pts_won) = +0,597 (P<0,0001)`, `r(visina, return_won) = -0,458`,
asovi +0,317, dvostruke greske +0,279. **ALI r(razlika u visini, pobjeda) = +0,005 (P=0,947).**
Tezina i BMI nula. Ljevak vs desnjak +6,7pp (P=0,64).

### PODATKOVNI NALAZ: visina, tezina I RUKA su oduvijek bile dostupne

Sve tri su u `data.information.{height,weight,plays}`, a citalo se `data.height` (uvijek None).
Popunjenost 92/92. **Time pada biljeska u `data_fetcher._get_age`** koja tvrdi da profil nema
podatak o ruci i da "to se ovdje NE moze popraviti - treba drugi izvor". Moze.

### STO JE TESTIRANO I PALO

Round ceiling; visina/tezina/BMI kao prediktor; vrijeme kao glavni ucinak (temperatura
r=-0,054, vlaga +0,014, vjetar +0,076, tlak -0,082, n=152); sezonske servisne razlike
(cetvrti put). **Interakcija temperatura x servisna prednost izgleda dramaticno (obrnut
predznak hladno/toplo) ali je NEPROVJERLJIVA** - vremenski podaci postoje tek od 08.2026,
starija polovica uzorka ima n=4.

### NAJVECA RUPA: sto ide u prompt a ne biljezi se

`matches_7d`, `sets_7d`, `days_rest`, `tournament_path`, `surface_record`, `form_5/form_10`,
`avg_opp_elo` (biljezi se samo BROJAC!), sezonski asovi, first/second serve won, ranking.
Korisnik je trazio analizu umora, opterecenja, odmora, kvalitete protivnika i sekvenci forme
- **nijedno se ne moze izmjeriti**, iako model sve to vidi u promptu.

### ERA v14 — prvi dojam

14/26 = 53,8% naspram 64,9% u eri v10-v13. Izgleda losije, ali razlog je zeljen: model sada
posteno ocjenjuje lose meceve nisko (9/26 ispod 63%, ranije 10/57). **Kalibracija je prvi put
monotona:** conf >=68 -> 6/6, conf 67 -> 4/8, conf <=66 -> 4/12. SD 4,98 (bilo 1,18).
**Za pratiti:** 31% analiza sada sjedi na 67 - hrpa se pomakla s 64 na 67.

### PROMIJENJENO

- `player_scouting` + Excel: **+3 stupca** (`height_cm`, `weight_kg`, `plays`), popunjeno
  132/150. Za bazu treba rucno pokrenuti 3 x `ALTER TABLE` (SQL je u `schema.sql`).
- `scripts/import_scouting.py` cita nove stupce.
- Nema novih cinjenicnih kontradikcija u profilima nakon ispravka od 17.08.
- `rules_hash` **nepromijenjen (0295e3b0)** - komentari su izvan predloska prompta.

## 2026-08-17 12:38 — SCOUTING: ispravljena tri cinjenicno netocna profila, ostalo NAMJERNO nedirnuto

Korisnik je pitao treba li nesto mijenjati u tablici od 150 profila. Izmjereno prije odgovora:

**Tablica kao cjelina ne radi nista mjerljivo.** Pickovi ciji profil prompt vidi (High /
Med-High / Med / Med-Low): **64,1%** (n=209). Pickovi bez vidljivog profila (Low /
Insufficient / nema): **63,2%** (n=38). Razlika +1,0pp, **P=0,91**.

**Kad se analiza stvarno osloni na profil, prolazi losije:**

| | n | pogodak | ROI |
|---|---|---|---|
| analiza se poziva na profil | 59 | 55,9% | -14,0% |
| analiza kaze da profila nema | 52 | **71,2%** | +8,8% |

-15,2pp, P=0,097. **Ograda:** moguce je da model poseze za profilom bas kad je nesiguran,
pa bi to bila posljedica a ne uzrok. Ni u jednom citanju to nije argument za VISE profila.

**Oznaka "clay" ne nosi informaciju na hardu:** 47 igraca oznacenih kao clay imalo je 139
nastupa na hardu u nasem korpusu i dobili su **48,2%**. Merida Aguilar je 6/7 na hardu uz
profil "Clay grinder, best: Clay" — i srusio nas je 5 puta.

**Pet TOP-50 bez profila prolazi dobro upravo takvi:** Jodar 8/10 kao nas pick, Tien 4/4 —
oboje nevidljivi promptu. Nadopunjavanje njihovih profila vjerojatno bi odmoglo.

### ISPRAVAK MOJE BROJKE OD ISTOG JUTRA

Med-Low sam u reviziji od 11:46 naveo kao **26,7% (n=15)** — mjereno iz `context_snapshota`,
dakle samo na novijim redcima. Spajanjem po imenu na cijelu povijest: **46,9% (n=32)**
naspram 67,2% za Med/Med-High/High. Razlika **-20,4pp (P=0,027)**, ne -39pp. Smjer se drzi i
i dalje je najgori razred, ali je jaz **upola manji** nego sto je jutros zapisano. Kazna od
-4pp ostaje opravdana; ocekivani ucinak je manji.

### STO JE PROMIJENJENO — tri retka, cinjenicne greske

Usporedba teksta profila s izmjerenom sezonskom statistikom (polje n=176 nastupa: medijan
poena na servisu 63,8, Q1 62,5, Q3 64,8):

| igrac | profil je tvrdio | mjereno |
|---|---|---|
| Brandon Nakashima (#32) | "serve only modest" | **67,2%** — gornji kvartil |
| Jaime Faria (#88) | "Big serve" kao prednost | **61,3%**, 1. servis 57,9% — donji kvartil |
| Martin Landaluce (#62) | "big serve for size" | **61,9%** — donji kvartil |

Faria je 17.08. izbacio Sheltona (nas pick), Landaluce nas je srusio 2x.

Ispravljeno u Excelu (izvor istine) **i** u Supabaseu. `source_date` je promijenjen **samo
tim trima redcima** (2026-08-17); ostalih 147 zadrzava 2026-08-04. Razlog: `import_scouting.py`
upisuje `--source-date` SVIM redcima, pa bi pun uvoz lazno prikazao cijelu tablicu kao
osvjezenu danas. Pouzdanosti (`confidence`) nisu dirane — to je procjena, ne cinjenica.

### STO NIJE DIRANO I ZASTO

Ostatak tablice ceka do **~17.09.2026**. Razlog je pripisivanje: model je promijenjen istoga
dana u 11:46 (strop 64->70, prebazdareni servisni pragovi, dvije mjerene kazne). Da su se
istovremeno promijenili i scouting podaci, za mjesec dana se ne bi znalo sto je od cega.
Ista disciplina zbog koje `value_bet` nije diran.

---

## 2026-08-17 11:46 — REVIZIJA NAKON 5 DANA CINCINNATIJA: pouzdanost je bila mrtva varijabla

Korpus: 247 razrijesenih analiza sa kvotom (cijela sezona), od toga **112 s cijenama 40+
kladionica** (04.-17.08., povijesne snimke Odds APIja + zive od 15.08.), 48 razrijesenih
tiketa, svih 6 gubitnickih analiza Cincinnatija, 86 meceva s post-match statistikom.

### NALAZ KOJI JE POKRENUO SVE OSTALO

Modelova pouzdanost **ne nosi informaciju o ishodu**:

| procjena | Brier |
|---|---|
| razvigana screenshot cijena | **0,2192** |
| KONSTANTA 0,64 | 0,2305 |
| modelova pouzdanost | 0,2308 |

`r(pouzdanost, ishod)` = +0,006 prije stropa (n=188), +0,021 poslije (n=59). Unutar svakog
pojasa kvota razlika prosjecne pouzdanosti izmedju pobjeda i poraza je <0,7pp i **mijenja
predznak**. Od 13.08.: 4 razlicite vrijednosti, **61% analiza na tocno 64**, SD 1,18pp.

Nizvodno je zato sve oslijepilo: prag 63% odbija 14,7% (isto kao prije stropa), rangiranje
po pouzdanosti je proizvoljno, zajednicka vjerojatnost je 0,64^k, bonus za >=72% nikad ne
okine, a **`value_bet` se svede na prag na kvoti** (fair_odds = 100/64 konstanta) — i doista
je protuprediktivan: 59,2% (n=103) naspram 67,4% (n=144), dosljedno u sve tri ere.

**Mehanizam:** `ceiling_enforced` = **0/59**. Kod nikad nije stisnuo broj — flattening je
napravio TEKST prompta. Isto se vec dogodilo jednom: Wimbledon revizija ("Version 3" u
`predictor.py`) maknula je identican cap uz obrazlozenje *"flattened every pick to 62-64%
and destroyed the model's ability to rank locks vs coin-flips"*.

### STO JE PROMIJENJENO

1. **Strop 64 -> 70 + zahtjev za RASPONOM** (`predictor.py`). Prompt sada trazi da se
   near-lock i coin-flip NE ocijene istim brojem, s eksplicitnim rasponima (70-78 dominantan,
   58-63 jedan pravi rub, 50-55 pravi coin-flip). Deklaracija (dvije mjerene potvrde +
   recenica o porazu) i dalje se trazi, ali iznad 70. Polje `above_64_basis` zadrzava ime
   radi usporedivosti era.
2. **Pragovi servisne potvrde prebazdareni** (pravilo 2b). `hold_pct` je dokazano CISTA
   preslika `serve_pts_won` (`r=+0,99998`, 0/79 odstupanja, formula `(serve-50)*1,9+55`).
   Mnozitelj 1,9 pretvara **15 stvarno velikih (>=5pp) razlika u servisu u 42 "velike"
   razlike u holdu** — 17% -> 48% meceva. Novi pragovi idu po `serve_pts_won`:
   <2,5pp nista / 2,5-5pp slaba potvrda / >=5pp puna potvrda. Prompt sada izricito kaze da
   su to jedna te ista brojka, a redak u CONDITIONS bloku je oznacen kao izveden.
3. **Dvije mjerene kazne, ODUZIMANJEM a ne capiranjem** (`_apply_measured_penalties`):
   - scouting profila NASEG picka = `Med-Low` -> **-4pp** (26,7% n=15 naspram 65,8% n=114,
     P=0,0035, Fisher=0,0048, prezivi Bonferroni x6);
   - nas pick je trzisni autsajder (de-vig konsenzus <=50%) -> **-5pp** (25,0% n=12 naspram
     70,0% n=100, razlika 45pp, P=0,002, drzi se u obje polovice).
   **Zasto oduzimanje:** glavna lekcija ove revizije je da cap stvara HRPU na jednoj
   vrijednosti i time ubija razlucivanje. Oduzimanje pomice raspodjelu i cuva poredak.
4. **Drugo hvatanje trzisnih cijena** (`scripts/capture_market_close.py` +
   `.github/workflows/market_close.yml`, cron 14:30 UTC). Ne dira nijedan pick — samo dopisuje
   retke u `market_lines` (kljuc `event_id,bookmaker,captured_at`, pa druga snimka stoji pored
   prve). Razlog u sljedecem odjeljku.
5. **Dijagnostika u `run_daily`**: ispis raspršenosti pouzdanosti (SD / broj vrijednosti /
   udio modalne) i popis primijenjenih kazni, da se ucinak vidi odmah a ne za mjesec dana.

`context_version` 13 -> **14**; hard `rules_hash` **2b08e904 -> 0295e3b0** (clay 970c9585,
grass 54915e5d). **Era se rezi po `context_version`.**

### NAJJACI NALAZ ANALIZE — I ZASTO NIJE UŠAO U SELEKCIJU

Hipoteza: kad SuperSport nasu stranu cijeni krace od ostatka svijeta, pick prolazi cesce.
Prosla je pet provjera: obje polovice (Montreal 76,2% n=21, Cincinnati 77,8% n=18),
nekoreliranost s `market_p` (r=-0,016) i s kvotom (r=-0,158), stratifikacija po `market_p`
(+15,2pp), monotonost naspram trzisnog ocekivanja, i **svih 22 kladionica** s upotrebljivim
uzorkom u istom smjeru (8 na P<0,05 naspram 1,1 ocekivane).

**Pala je na vremenskoj usklađenosti.** Povijesne snimke uzete su ~09:55 UTC, nas screenshot
dolazi ~12:00 UTC. Kako se razmak uklanja, efekt slabi:

| usklađenost | efekt | n | P |
|---|---|---|---|
| trzisna cijena ~3h starija | +18,3pp | 81 | 0,090 |
| svjezija cijena | +11,4pp | 31 | 0,540 |
| istovremeno hvatanje | **+4,4pp** | 29 | 0,793 |

Mjerili smo **kretanje linije**, ne misljenje SuperSporta. Isti obrazac kao favorit-autsajder
pristranost (14.08.: +3,95pp -> +0,97pp). Zato je uvedena tocka 4 — kretanje linije je stvaran
mehanizam, ali ga treba mjeriti namjerno, s dvije snimke. Odluka ~17.09.2026.

### PREPORUKA IZ GUBITNICKIH ANALIZA JE TESTIRANA I ODBAČENA

Svih 6 analiza gubitaka Cincinnatija konvergira na isto: *"model je pratio ELO, a servis je
pokazivao na protivnika — kazniti to."* Izmjereno na cijelom korpusu:

| skupina | n | pogodak |
|---|---|---|
| ELO i hold se slazu s pickom | 49 | 67,3% |
| ELO kaze pick, hold kaze protivnik | 16 | 68,8% |

Razlika -1,4pp, **P=0,92**. Preporuka bi pogorsala model. Prava smjernica ide obrnuto (veliki
hold jaz je upozorenje). Isto vrijedi za tiebreak, koji 3 od 6 analiza trazi kao veto: uz >=8
odigranih tiebreakova efekt potpuno nestane (66,7 / 77,8 / 66,7 / 66,7%).

**Pravilo koje iz ovoga slijedi:** feedback-petlja gleda SAMO poraze, pa svaki uzrok koji
nadje jednako je cest u pobjedama. **Nijednu preporuku iz analize gubitaka ne implementirati
bez kontrolne skupine na dobicima.**

### TIKETI GUBE NA ARITMETICI, NE NA SELEKCIJI

| uzorak | pogodak | break-even | jaz |
|---|---|---|---|
| sve razrijesene analize (n=247) | 63,97% | 64,19% | -0,22pp |
| noge na stvarnim tiketima (n=114) | 63,16% | 63,48% | **-0,32pp** |
| hard noge na tiketima (n=60) | 60,00% | 63,01% | -3,01pp |

Uz 63,2% peterac prolazi u 10,0%; odigrali smo 48 i dobili 4 (8,3%). **18 od 48 tiketa palo
je na tocno jednoj nozi.** **KOREKCIJA broja od 15.08.:** tada je zapisano "treba ~4,3pp po
nozi" — to je bio hard-only Montreal izracun. Tocna formulacija je "na granici smo, CI od
-9,5pp do +8,0pp".

### NAMJERNO NIJE DIRANO (attribution)

- **Tezine** — nijedna predmecna varijabla ne razlikuje ishod dovoljno (isto kao 13.08.).
- **Prag 63%** — remjeren 15.08. kako kod trazi, efekt oslabio.
- **`value_bet` mehanika** — uzrok je uklonjen tockom 1; da je istog dana dirana i ova
  funkcija, ucinak dviju izmjena ne bi se mogao razdvojiti. Remjeriti ~17.09.2026.
- **`ticket_builder`** — ni jedna linija; selekcija i dalje ne gleda trziste.
- **Struktura 4-6 nogu / kvota 6-40** — korisnikovo pravilo, i podaci ga ne opovrgavaju.
- **Kazna za hold jaz >=+7pp** (47,8% n=23 naspram 71,4%, P=0,046) — mehanizam je pokriven
  prebazdarenim pragovima; P=0,046 na n=23 medju desecima testova nije dovoljno za jos jedno
  oduzimanje. Biljezi se `serve_gap_raw_pp` da se moze premjeriti.

### ODBAČENO NA PROVJERI

Pojasevi kvota (**treci put**: rupa 1,50-1,65 se raspada na finijoj resetki), tiebreak rekord
(artefakt tankog uzorka), runde QF/SF/F (-5,2pp, P=0,48), ostre kuce (Brier 0,2136 — losije od
obicnog medijana **i od SuperSporta**; stoje na 1-3 cijene po mecu), EV-selekcija (4 oklade u
14 dana), filtar `market_p>=60%` za 4-6 nogu (backtest: 6 tiketa, **0 dobitnih**).
Dob izgleda dramaticno (14/14 kad je pick 2+ god mladji) ali n=21 i polje je ispravno tek od
15.08. — ne dirati prije ~30 dana.

**Poredak kvalitete prognoze (Brier, istih 112 meceva):** SuperSport 0,2085 < medijan 40+
kladionica 0,2103 < ostre kuce 0,2136 < nas model 0,2275. **Nasa vlastita screenshot cijena je
najbolja prognoza kojoj imamo pristup.**

### ZA MJERENJE ~17.09.2026

1. Raspršenost pouzdanosti na `context_version` 14 (referenca: SD 1,18 / 4 vrijednosti /
   modalna 61%). Ako ostane SD<2 i modalna >40%, izmjena nije uspjela.
2. Isporucuje li razred 65-70% svoj nominalni postotak. Ako se raspadne, vratiti strop — ali
   na 67, ne na 64.
3. `value_bet` uz raspršenu pouzdanost — je li i dalje protuprediktivan.
4. Kretanje linije iz parova snimaka u `market_lines` (treba par stotina parova).
5. Kazne: koliko cesto okidaju i kako prolaze pickovi koje su spustile ispod praga.

---

## 2026-08-15 10:12 — TRZISNI KONSENZUS: uveden kao MJERENJE; selekcija NIJE prebacena

**Korisnik je povukao vlastito pravilo** da kvota ne smije biti prediktivna varijabla i dao
punu slobodu. Kupio je The Odds API 20K plan (30 USD/mj) da se mehanizam moze provjeriti.

### Sto je izmjereno PRIJE gradnje (i zasto selekcija nije prebacena)

**1. SuperSport nije darezljiv.** Uzivo, 10 parova, konsenzus 46 kladionica:
marza SuperSporta **5,42%** naspram trzisne **5,29%**. Prakticki isto.

**2. Prilika gotovo da nema.** Kroz dva dana i 32 uparena para, **samo 3 (9%)** su imala
pozitivan EV; najbolji **+3,28%**, medijan najboljeg EV po mecu **−2,70%**.
**Uz 1-2 prilike dnevno NEMA od cega sloziti tiket od 4-6 parova** — prebacivanje selekcije
na EV danas bi znacilo nula listica. Zato se prvo skuplja uzorak.

**3. Povijesni test mehanizma je bio NEGATIVAN.** Na 12 povijesnih snimki (161 dogadjaj,
3106 oklada), meke kuce naspram ostre reference (Pinnacle/Betfair/Matchbook):

| prag EV | n | pogodak | stvarni ROI | ocekivani ROI | P |
|---|---|---|---|---|---|
| EV > +0% | 116 | 38,8% | −15,4% | +12,8% | 0,131 |
| EV > +2% | 36 | 11,1% | **−70,9%** | +39,3% | **0,011** |
| EV > +3% | 34 | 5,9% | **−86,1%** | +41,4% | **0,002** |

Ocekivani EV od +39% je besmislen — prava vrijednost je +2-5%. Takav broj znaci **pokvarenu
cijenu, ne darezljivu**: snimke su u 10:00 UTC kad je trziste tanko (min 3 kladionice), pa
"vrijednost" dolazi od zastarjelih ili suspendiranih cijena. Kontrola to potvrdjuje: ostre
kuce ondje NISU bolje od mekih (Brier 0,2241 vs 0,2212). **Zakljucak: prividna vrijednost na
tankim ranojutarnjim snimkama nije stvarna vrijednost.**

Nasuprot tome, **cisti uzivo podaci daju razumne brojke** (+1,8% i +3,3% na 22-46 kladionica),
sto upucuje da je problem bio u kvaliteti snimke, a ne u mehanizmu. Zato mjerimo dalje.

### Sto je implementirano

Novi modul **`agent/market.py`**: aktivni turnirski kljucevi (besplatan poziv), dohvat cijena,
multiplikativni de-vig, konsenzus medijanom preko kuca + zasebno preko **ostrih** (Pinnacle,
Betfair exchange, Matchbook — provjereno da regija `us` donosi Pinnacle), EV, i uparivanje
imena **presjekom tokena** (SuperSport pise "Prezime Ime", API "Ime Prezime" — uparivanje po
zadnjoj rijeci dalo je 0 od 10 parova).

`run_daily` dohvaca konsenzus i uz svaki mec biljezi `market_p`, `market_ev_p1/p2`,
`market_gap_pp`, broj kuca i marzu. `context_snapshot` **v13**.

**NISTA OD TOGA NE UTJECE NA PICKOVE:** ne ulazi u prompt (testom potvrdjeno),
`ticket_builder` ne zna za njega, `rules_hash` ostaje `2b08e904`.

### Trosak

`/sports` je besplatan; `/sports/{key}/odds` = broj regija (nama 3: eu,uk,us). Uz 1-2 aktivna
ATP turnira to je **3-6 kredita po pokretanju**, dakle ~150/mjesec od 20.000. Povijesni upit
je 10x skuplji (koristen samo za ovu provjeru, potroseno ~130).

---

## 2026-08-15 09:19 — DOB: popravljen tihi bug, ali NAMJERNO ostaje izvan prompta

**Povod:** korisnik pitao (informativno) postoji li obrazac po dobi — npr. dobivaju li igraci
24-27 cesce one od 32-35. Pri provjeri se pokazalo da **dob uopce nije prikupljana**.

**Bug:** `_get_age` je trazio `dateOfBirth` / `dob` / `birthDate` / `born`, a endpoint
`/atp/player/profile/{id}` vraca datum rodjenja pod kljucem **`birthday`**. Nijedan naziv se
nije poklopio → `None` u **svih 320 redaka** `analyzed_matches` otkad polje postoji, a u
promptu je doslovno pisalo **"Age: N/A" za svaki mec koji smo ikad analizirali**. Tiho, bez
ijedne poruke o gresci — ista vrsta greske kao break lopte 07.08.

**Popravljeno:** `birthday` dodan kao prvi kandidat. Provjereno na stvarnim odgovorima:
Nakashima 25, Norrie 30, Shelton 23, Djokovic 39.

**`hand` se NE moze popraviti:** isti profil nema polje o ruci kojom igrac igra (ni `hand`,
ni `plays`, ni `playingHand`), pa je `p1_hand` prazan string u svih 114 zapisa. Treba drugi
izvor ili se odustaje.

### Zasto dob NE ide u prompt (`_AGE_TO_PROMPT = False`)

**1. Izmjereno — dob nema prediktivnu vrijednost.** Dob je retroaktivno dohvacena za **242
meca** (sve podloge, SVI mecevi a ne samo nasi pickovi; 152 profila):

| provjera | rezultat |
|---|---|
| mladji pobjedjuje | 117-110 = **51,5%** (P=0,691) |
| razlika 1-2 g. / 3-5 / 6-8 / 9+ | 52,1% / 48,8% / 61,8% / 49,2% — nijedna P<0,22 |
| 10 dobnih duela po skupinama | **nijedan** ne prolazi prag (najbolji P=0,238) |
| **mladji vs ono sto trziste ocekuje** | 50,7% naspram **50,8%** → **−0,1pp, P=1,000** |
| samo razlike 6+ godina | +2,2pp, P=0,751 |

Zadnji red je presudan: **trziste dob vec ima u cijeni**, nema ostatka za iskoristiti. Isti
zakljucak kao za sve ostale predmecne varijable iz revizija 13.08. i 15.08.

**2. Atribucija.** 15.08. traje dogovoreno mjerenje ucinka stropa 64% (korisnik: cekamo 4-5
dana Cincinnatija prije ijedne izmjene modela). Pustanje nove varijable u prompt usred tog
prozora pokvarilo bi upravo ono sto mjerimo.

Dob se od danas **biljezi** u `context_snapshot` i bit ce dostupna za buduce analize bez
rucnog dohvata. Za ukljucivanje u prompt dovoljno je `_AGE_TO_PROMPT = True`.

**Zapis:** `context_version` 11 → **12**, novo polje `age_in_prompt`. **`rules_hash` ostaje
`2b08e904`** (predlozak prompta netaknut) — eru rezati po `context_version`, ne po hashu.

---

## 2026-08-14 11:02 — NEOBJAVLJEN RASPORED ZA SUTRA: bez uvjeta i bez oznake dan/noc

**Povod (korisnikovo zapazanje):** kad kladionica jos nema raspored za sutra, ne ostavlja
termin praznim nego cijeli dan nabije na jedan placeholder sat. Model tada cita prognozu za
krivi sat i svrsta vecernje meceve u "day" — a oboje zavrsi u `analyzed_matches` kao da je
izmjereno, pa truje bas one podatke na kojima ucimo model.

**Dokaz, dva korisnikova screenshota istog jutra (14.08.2026):**

| rubrika | parova | termini |
|---|---|---|
| "danas" (14.08) | 22 | 17:00 x5, 18:10 x5, 19:20 x6, 20:30 x4, 01:00, 02:10 |
| "sutra" (15.08) | 10 | **17:00 x10** |

Prvi je stvaran objavljen raspored, drugi je placeholder.

**Pravilo:** ako 4+ meceva jednog turnira dijeli NAJRANIJI termin **sutrasnje** liste, cijela
sutrasnja lista tog turnira ide bez vremenskih uvjeta i bez oznake dan/noc.

**Zasto samo "sutra":** rubrika "danas" se uvijek lijepi svjeza, s objavljenim rasporedom
(korisnikova odluka). Podatak to potvrdjuje — gornji stvarni raspored za 14.08 ima 5 meceva u
prvom terminu, pa bi detekcija vezana na podatak umjesto na rubriku ubila weather za svih 22
meca kojima je sat bio tocan. **Prvotni prijedlog (detekcija po obliku podatka, bez obzira na
rubriku) je zato odbacen**, kao i predlozeni dodatni prag "udio >=50%" — rubrika ga cini
nepotrebnim. Isti par sutra dolazi pod "danas" i tada dobiva pravi sat i pravu prognozu, pa se
za ucenje modela nista trajno ne gubi.

**Prag 4+** je korisnikova odluka (prvo predlozio 3+, pa podigao) kao ograda prema danima kad
je sutrasnji raspored ipak objavljen i vise terena stvarno krece istovremeno.

**Sto se tocno mijenja za oznaceni mec:**

- prognoza se **uopce ne dohvaca** — preskacu se OBA poziva, i satni i grubi fallback po danu
  (da se preskocio samo prvi, kod bi tiho pao na drugi i spremio dnevni prosjek kao izmjeren)
- `weather`, `local_time`, `session` u snapshotu ostaju prazni, a ne priblizni
- u prompt ide recenica koja kaze ZASTO podatka nema i da izostanak nije prednost ni za koga
- `wave_first` ostaje prazan umjesto laznog `true` (kladionica sve lista na isti sat, pa bi
  inace svi ispali "prvi val"); placeholder ne definira ni pocetak vala ostalim mecevima
- zadrzava se `scheduled_local_time` (sto je kladionica tvrdila) i `time_source`

**Zasto i dan/noc, ne samo uvjeti:** `session` po pravilu 14 smije **dizati** pouzdanost, dok
uvjeti smiju samo spustati. Da su maknuti samo uvjeti, u promptu bi ostala ona od dvije
varijable koja moze napraviti vecu stetu. Na sutrasnjoj listi bi svih 10 meceva dobilo `day`.

**Mec i dalje ide u analizu i smije na tiket** — gubi samo uvjete i sat.

**Zapis:** `context_snapshot` **v11** + `schedule_provisional` i `scheduled_start_source_date`.
**`rules_hash` se NIJE promijenio** (`2b08e904`) jer je predlozak prompta netaknut — mijenja se
samo vrijednost koja se u njega ubacuje. Era se zato **ne smije rezati po hashu, nego po
`context_version` >= 11**. Ista zamka kao kod `_BP_TO_PROMPT` 08.08.2026.

**Provjereno na stvarnim podacima:** od 32 uploadana para oznaceno je tocno 10 sutrasnjih,
nijedan od 22 danasnjih. Novi test `test_provisional_schedule.py` (25 asercija).

---

## 2026-08-13 12:47 — PUNA REVIZIJA NAKON MONTREALA (84 rijesene analize)

Revizija prije pocetka Cincinnatija. Korpus: **92 Montreal analize, 84 rijesene, bazna stopa
61,9%**; 51 mec sa statistikom poravnatom po player ID; 18 analiza gubitaka; 12 razlicitih dana.

### NALAZ 1 (najvazniji): nijedna predmecna varijabla ne razlikuje pobjedu od poraza

Korelacija s ishodom, n=84:

| varijabla | r | p |
|---|---|---|
| trzisna kvota (koju iskljucujemo) | **+0,181** | 0,096 |
| **nasa pouzdanost** | **-0,147** | 0,179 |
| ELO razlika (ukupni) | +0,141 | 0,197 |
| razlika u poenima na servisu (sezona) | **+0,041** | 0,773 |
| razlika u povratu / holdu / asovima | +0,02..+0,04 | >0,75 |

U MECU servis odlucuje sve (poeni na servisu <-> ishod **r=+0,660**, primljene BP/100
**r=-0,551**, asovi r=+0,064 dakle nista). Ali SEZONSKA razlika u servisu ne predvidja tko
ce bolje servirati:

    u mecu, poeni na servisu:                 SD = 8,0pp  (102 nastupa)
    tipicna sezonska razlika medju igracima:       2,5pp  (61 igrac)
    -> sum je 3,2x veci od signala

**Posljedica:** popravci `return_points_won` (+2,33pp) i `hold_pct` (x1,9) POVUCENI su s
popisa prioriteta — ispravljali bi mjerenje velicine cija je prediktivna snaga r=0,04.
**Tezine NISU mijenjane** iz istog razloga: preraspodjela postotaka medju varijablama s
r=0,02-0,14 je preraspodjela suma.
Ograda: uz n=84 pouzdano se hvata tek r~0,21; slabiji stvarni efekti mogli su promaknuti.

### NALAZ 2: kalibracija je dobra OSIM iznad 64%

| model tvrdi | stvarno | razlika | n | ROI |
|---|---|---|---|---|
| <60% | 78,6% | +18,8 | 14 | +18,4% |
| 63-64% | 62,5% | **-0,7** | 40 | -2,5% |
| **65-67%** | **50,0%** | **-16,1** | 20 | **-34,8%** |
| ukupno | 61,9% | -1,3 | 84 | -6,9% |

Ovo ISPRAVLJA nalaz od 08.08. ("monotono obrnuto iznad 61%"): glavni razred 63-64% je na
n=40 gotovo savrseno kalibriran. Problem je koncentriran u 65-67%.
**Bez tog razreda cijeli korpus ide s -6,9% na +1,8% ROI.**

### PROMJENA A — strop pouzdanosti na 64% (`_enforce_confidence_ceiling`)

Uzrok je strukturni: ljestvica se zasici oko 67%, pa "67%" nije izjava o jakom uvjerenju nego
udaranje u strop. U tom je razredu nas broj **prosjecno 10,7pp ISPOD trzisne cijene** (17 od
20 pickova), dakle birali smo teske favorite a ocjenjivali ih nize od trzista.

Provjerio sam sve podjele tog razreda i **nijedna ga ne spasava** (unutar 10pp od trzista
3W-5L; vise od 10pp ispod 6W-5L). Zato NIJE uveden mjereni kriterij "dodatne potvrde" nego
DEKLARACIJA: iznad 64% model mora ispuniti `above_64_basis` s (a) najmanje DVIJE neovisne
mjerene potvrde koje sadrze BROJKU, iz razlicitih kategorija, i (b) jednom recenicom sto bi
moralo biti istina da pick izgubi. Inace kod tvrdo spusta na 64 i biljezi `ceiling_enforced`.
Ista mehanika koja vec radi kod `_enforce_stated_caps` (capirani 12W-3L u Montrealu).
Strop se primjenjuje PRIJE capova, da nizi cap ne bude ponisten.

### PROMJENA B — trzisna cijena kao PROVJERA, nikad kao ulaz

Korisnikova odluka: kvota i dalje NE ulazi u procjenu vjerojatnosti. Novo je da je model
VIDI (kao implicirani postotak, ne kvotu) i mora popuniti `market_check` kad se razidje za
vise od 10pp.

Povod: pickovi gdje smo bili vise od 10pp IZNAD trzista isli su **2W-6L (ROI -52,5%)**, a oni
unutar 10pp 36W-21L (ROI 0,0%). Veliko razilazenje prema gore bilo je upozorenje o NAMA, ne
otkrice o trzistu. Prompt to izricito kaze i trazi imenovanu mjerenu cinjenicu za svaki
veliki razmak.

### PROMJENA C — runde na razini TURNIRA (`_verify_late_rounds`)

Korisnik uocio da su neki mecevi oznaceni SF a bili su QF. Provjera: u Montrealu **10 mecheva
oznaceno "SF"** (turnir ih smije imati 2), 11 "QF" (smije 4), 65 "R32" (smije 16); Shelton i
Nakashima pojavljuju se u "SF" po TRI puta. Rekonstrukcija iz redoslijeda mecheva pokazala je
da je **51 od 92 oznake (55%) kriva**.

Zasto `_infer_rounds` (07.08.) to nije uhvatio: grupira po (turnir, DATUM, runda) i ispravlja
tek kad broj prijedje maksimum. Svaki je dan imao TOCNO 2 "SF" — za jedan dan moguce, kroz
turnir nije, a jedan run vidi samo 2-3 dana. Novo: `db.get_tournament_rounds` dovlaci povijest
turnira, pa se ukupni broj provjerava kroz sve dane; visak se spusta za jednu rundu, zadrzavaju
se NAJKASNIJI (prava zavrsnica je na kraju). Na Montrealu: **SF 10->2, QF 11->4, oba bez
ijednog ponovljenog igraca.**
OGRANICENO NA F/SF/QF namjerno — ondje je ukupan broj nedvosmislen bez obzira na velicinu
zdrijeba. Verzija koja je dirala i rane runde spustila je 30 mecheva u nepostojeci "R128".
Rane runde ostaju krive i to se bez punog zdrijeba ne da popraviti.

**Posljedica za ranije nalaze:** sve sto smo zakljucili "po rundama" stajalo je na ovim
oznakama. Usporedba: po API oznakama QF 40,0% / SF 70,0%; po rekonstruiranim QF 62,5% /
SF 66,7%.

### Sto je jos izmjereno, a NIJE mijenjano

- **Kvote:** 1,43-1,60 ROI **-18,9%** (n=22), 1,60-1,90 **+14,1%** (n=23) — potvrdjuje
  suzavanje zone od 08.08. Iznad 1,90 sada 3W-6L; korisnik zeli prostor za 2,00+, ali jedini
  dokaz koji imamo ide suprotno. Ne mijenjano.
- **Statistika meca (n=51):** dvostruke greske su SADA znacajne (-1,7, p=0,019; nisu bile na
  n=42), asovi i dalje nisu nista (p=0,636). Vise breakova od protivnika 27W-1L, manje 1W-19L.
- **Provjera onoga sto smo pustili 08.08.:** sezonski `bp_saved` predvidja in-match obranu s
  r=+0,02, `bp_converted` s r=-0,29 — dakle break-lopta prosjeci NE predvidjaju ponasanje u
  mecu. Jedini koji predvidja je `serve_points_won` (r=+0,54, p=0,004). Era s BP u promptu
  10W-4L (+10,1% ROI) ali n=14, P=0,588 — ne dokazuje nista.
- **Vrijeme:** oblacno 17W-3L (85,0%, P=0,037) ali nosi ga samo **5 dana**; kisa 7W-9L. I dalje
  neupotrebljivo.
- **Analize gubitaka: 18/18** imenuje servis/hold, 17/18 break lopte, H2H 2/18, scouting 0/18.
- **Supabase je cist:** 0 duplikata, 0 pobjednika koji nisu igrac, 0 neslaganja
  `prediction_correct`, 0 sirocadi, 0 neslaganja `matches_count`, performance_log konzistentan.
- **Scouting Excel <-> Supabase:** 150 igraca, **0 razlika u sadrzaju**; lookup nalazi i imena
  s crticom (Auger-Aliassime, Struff) preko fuzzy podudaranja.

### Scouting — nalazi, NIJE mijenjano (ceka korisnika)

- **Brandon Nakashima** — profil kaze *"serve only modest"*, a sezonski ima **67,2% poena na
  servisu** (medijan polja 63,5%, medju 5 najboljih od 61) i 9,6 asova/100; u Montrealu 70,9%
  i 10,7 asova po mecu, polufinale. Jedino jednoznacno proturjecje.
- **Pet igraca iz TOP 50 nema profil** (Low/Insufficient se uopce ne prikazuju modelu):
  Cobolli (9), **Tien (16)**, Vacherot (19), **Jodar (25)**, Fery (36). Tien i Jodar su igrali
  polufinale Montreala; njihovi profili doslovno kazu *"2026 breakout -> VALIDATE"*.
- Provjereni i ODBACENI kao nedovoljno potkrijepljeni: Griekspoor (profil "+servis", sezonski
  64,8% iznad medijana — dva losa meca nisu dokaz), Navone (profil tocno navodi servis kao
  slabost, 58,2% najnize u polju), Landaluce, Paul, Fearnley.

**`rules_hash` (hard): 0477edbb -> 2b08e904.** `context_version` 9 -> 10.

---

## 2026-08-11 18:44 — Screenshot-iskljucivost prepisana: gate po PARU, ne po danu

**Incident.** Korisnik je 11.08. uploadao 4 montrealska cetvrtfinala pod "danas" i nista pod
"sutra". Listic je izasao s **3 Cincinnati KVALIFIKACIJSKA meca i 1 Montrealom — sve cetiri
noge s datumom 12.08.**, dana bez ijednog screenshota. Nijedan od korisnikova 4 para nije bio
na listicu. To krsi njegovo apsolutno pravilo: nikad par koji nije na screenshotu.

### Tri kvara

1. **Gate se aktivirao PO DANU, samo za datum koji ima vlastiti screenshot.**
   `gate_active = (d == today_str and gate_today) or (d == tomorrow_str and gate_tomorrow) ...`
   Upload samo "danas" -> `gate_tomorrow` False -> **svaki sutrasnji mec prolazi neprovjeren.**
2. **Bez ijednog screenshota `return matches`** -> prolazi SVE. Tako je run u 15:08 istog dana
   analizirao **21 kvalifikacijski mec (21 Claude poziv)** na praznoj tablici.
3. **`_is_main_tour` je R128-zastitu primjenjivao samo na ATP 250/500**, pa je
   `ATP Masters 1000` + `R128` (Cincinnati kvalifikacije) prosao kao glavni zdrijeb.

### Popravak

**Jedno pravilo bez iznimaka:** mec prolazi ako i samo ako je njegov PAR na screenshotu
(danas u sutra); nema screenshota -> ne prolazi nista. Nestali su `gate_today`,
`gate_tomorrow`, `always_gated_dates`, usporedba datuma i `return matches` fallback — sve
zakrpe na simptom. Potpis funkcije vise ni ne prima datume.

**ZASTO PO PARU** (korisnikovo objasnjenje): SuperSport stavlja meceve koji pocinju poslije
ponoci (01:00, 02:00) pod **"DANAS"**, jer se sutra vise ne moze kladiti na odigrano. API
takav mec datira SUTRASNJIM danom. Provjera po datumu ga promasi; provjera po imenima ga
hvata. Potvrdjeno na stvarnim podacima 11.08.: od 4 uploadana para njih **2 (Mensik/Shelton,
Merida/Tien) API datira 12.08.** — oba prolaze, dok svih 21 Cincinnati pada.

- **Rani izlaz** kad nema nijednog screenshot para: run stane prije ELO-a, kvota, vremena i
  Claude analize umjesto da potrosi pozive na meceve koji ionako ne smiju proci.
- **R128-zastita prosirena** s 250/500 na sve osim Grand Slama. Masters je od 2025. zdrijeb od
  96 — R128 ondje ne postoji; GS je jedini gdje je to prava prva runda. Screenshot override
  (`has_screenshot_odds`) i dalje nadjacava round-tag.
- **Upozorenje za nenadjen par NIJE dodano** (korisnikova odluka): obrnuti smjer je cesci i
  benigan — kad je mec jednostran SuperSport ne ponudi kvotu na obje strane pa par ne udje na
  screenshot, a takav pick ionako pada na pragu 1,06. Zapisano kao komentar da se ne
  "popravlja" ono sto nije pokvareno.

### Sto NIJE dirano

**Vrijeme pocetka meca sa screenshota** — provjereno: `find_screenshot_time` trazi par po
imenima kroz sve screenshot dane i izvrsava se POSLIJE gatea, pa nijedan sat ne moze nestati.
Testirano i prebacivanje preko ponoci: screenshot 11.08. + "sri 01:00" -> 12.08. 01:00 Zagreb.
Takodjer nedirnuti: prozor dohvata (danas+sutra+prekosutra), prag 1,06, pragovi/tezine/pravila.

### Ciscenje baze

Obrisan listic `2ab399ee` (pending, kvota 9,20, 4 noge) i **21 Cincinnati kvalifikacijska
analiza** — potonje bi ih vecernji update razrijesio i uveo u hard kalibracijski korpus kao
obicne pickove. Oboje uz sigurnosnu kopiju prije brisanja.

**Ocekivana posljedica:** vise analysis-only dana. To je smisao izmjene, ne kvar.

---

## 2026-08-08 11:35 — PUNA HARD REVIZIJA (90 rijesenih analiza)

Ovo je revizija koju je `run_daily` trazio svaki dan od 18.07. (okidac na 30 rijesenih hard
pickova; danas ih je 90). Okidac je premjesten na sljedeci prag (180) da ne postane sum.

**Korpus:** hard od 01.08.2026, **90 analiza / 78 rijeseno / bazna stopa 60,3%**; 42 meca sa
statistikom poravnatom na nas pick preko player ID-a; 16 analiza gubitaka.

### A — UKLJUCENO, ne dira izbor igraca

- **ELO u `context_snapshot` (v9).** `elo_ranking` nosi 19% tezine na hardu, a ELO se nigdje
  nije zapisivao — korelacija "ELO <-> ishod" doslovno se nije mogla izracunati. Biljeze se
  sirove ocjene, ocjena po podlozi i RAZLIKA (ono sto model zapravo koristi).
- **Broj protivnika u `avg_opp_elo`** (`_avg_opponent_elo_n`). Protivnici bez ELO-a se tiho
  ispustaju, a nedostaju sustavno slabiji, pa prosjek ispada previsok. Vrijednost je
  NEPROMIJENJENA; biljezi se samo koliko ih je uslo, da se pristranost moze izmjeriti.
- **`PYTHONUNBUFFERED=1`** u workflow — logovi vise ne kasne u nakupinama.
- **Hard okidac utisan** s 30 na 180; dnevni ispis sada javlja stanje korpusa umjesto da vristi.

### B — UKLJUCENO, mijenja izbor igraca

- **Break lopte idu u prompt** (`_BP_TO_PROMPT` False -> True). Do 07.08. su bile `None` zbog
  krivih naziva API polja; model ih nikad nije vidio. Dokaz (n=42): tko napravi vise breakova
  od protivnika ide **21W-1L**, tko manje **1W-17L**; nas pick u porazima prima **8,6** break
  lopti naspram **5,0** u pobjedama (p=0,002); "primljene BP" je najjaca pojedinacna
  korelacija s ishodom (**r=-0,44, p=0,002**), dok iskoristivost vlastitih prilika NIJE
  znacajna (r=+0,19, p=0,250). Svih **16/16** analiza gubitaka imenuje servis/hold.
  Zakljucak: gubimo jer nasem igracu servis bude napadnut, ne jer propusta prilike.
- **Zona opreza suzena 1.43-1.90 -> 1.43-1.60.** Stara zona spajala je dvije suprotne
  polovice (n=84, nefiltrirano tiketom): 1.43-1.60 ROI **-13,4%**, 1.60-1.90 ROI **+6,5%**
  (jedini pozitivan raspon). Pravilo "max 1 po tiketu" guslo je bas ono sto donosi novac i
  uzrokovalo analysis-only 04.08. Nijansa koja se ne smije procitati krivo: postotak pogotka
  je u zoni i izvan nje PRAKTICKI JEDNAK (60,4% vs 61,1%, Fisher p=1,000) — razlika je u
  CIJENAMA, ne u kvaliteti pickova.

**ZAMKA:** `rules_hash` se ovim NIJE promijenio (0477edbb) jer tekst prompta nije diran.
Eru prije/poslije break lopti rezati po **`context_snapshot.bp_in_prompt`** (False do
08.08. 11:35) ili po `context_version` (8 -> 9), NIKAKO po hashu.

### C — NIJE mijenjano, ceka veci uzorak

- **Prag selekcije 63%.** Kalibracija je iznad 61% monotono OBRNUTA: deklarirano 58-60% ->
  stvarnih 84,6% (n=13); 63-64% -> 57,1% (n=35); 65-67% -> **52,2%** (n=23, ROI -29,9%).
  Nasa pouzdanost korelira s ishodom **negativno** (r=-0,18), a trzisna kvota **pozitivno**
  (r=+0,15) — suprotni predznaci su nalaz. `cap_enforced` pickovi idu **12W-2L (85,7%)**.
  Najveci potencijalni dobitak i najveci rizik; n=78 je premalo za prag na kojem stoji
  cijela selekcija.
- **Ispravci `return_points_won` (+2,33pp) i `hold_pct` (x1,9).** Oba su tocna, ali oba
  guraju model prema VISE opreza — a oprez je vec prejak. Idu tek zajedno s pragom.
- **Tezine.** `serve_return` (23%, najveca) mjeri se kroz pokvarene posrednike; dizanje ili
  spustanje broja prije popravka mjeri krivo ravnalo. `fatigue_injuries` (12%) nema signala
  (1. mec 62,0% n=50, 2. mec 70,0% n=10; svjeziji 58,3% vs protivnik svjeziji 60,0%), ali ga
  10/16 analiza gubitaka krivi u SUPROTNIM smjerovima — to je sum, ne losa kalibracija.
- **Pravila u promptu formulirana kroz kvote** ("late-round picks at odds <= 1.60"). Model
  kvotu NE VIDI (jedino `_odds_alert` pri omjeru >=6:1), pa su mu ta pravila neprovediva —
  u najgorem slucaju ga navode da cijenu pogadja iz vlastite pouzdanosti. Treba ih prepisati
  u jezik koji ima pred sobom; svaka izmjena teksta mijenja pickove pa ide u isti paket.

### D — NIJE mijenjano, i ne planira se

- **`_UNDERDOG_EDGE_CAP = 28` ostaje.** Ne brani veliku kvotu nego preveliko NESLAGANJE s
  trzistem. Dokumentirano: Collignon @2,82 uz conf 71 (35,5pp) izgubio, @2,79 uz conf 64
  (28,2pp) dobio — dva dana razmaka, isti igrac. Problem je bila glasnoca, ne cijena.
- **`_UNDERDOG_MIN_ODDS = 2.00` ostaje.** Na hardu imamo cetiri picka >=2,00 u cijeloj
  sezoni (2W-2L, ROI 0,0%) — nema dokaza ni za popustanje ni za pooostravanje.
- **Vremenske zone** (rok listopad), **tlak** (n=8), **LATE-ROUND pravilo** (krive oznake
  rundi), **rubni slucaj ljestvice rundi**, **mrtva zona na travi** — svi cekaju svoj uvjet.

### Kvaliteta match stats varijabli (odgovor na korisnikovo pitanje)

Od 398 igracevih nastupa: 13 polja popunjeno 100% (asovi, dvostruke greske, servis, sve
cetiri break-lopta velicine). Sedam polja (`winners`, `unforcedErrors`, brzine servisa,
izlasci na mrezu) popunjeno je 32,7% — i to **iskljucivo za Wimbledon (65/65), 0/134 na svim
ATP turnirima**. Nije kvar: slamovi imaju bogatiji feed. Na hard sezoni se nikad nece pojaviti.

Trebaju li nam: na Wimbledon uzorku `winneri - UE` razdvaja jako (+10,9, p<0,001), ali
korelira **r=+0,46** s razlikom u breakovima koju vec imamo za svaki mec, a sve su to
POSTMECNE velicine — za predikciju bi trebao sezonski prosjek po igracu, kojeg API ne nudi
ni u jednom endpointu. **Preporuka: ne traziti vanjski izvor.**
Sporedno: asovi na TRAVI razdvajaju (p=0,005), na hardu ne (p=0,392) — trag za grass reviziju.

### Odbaceni prijedlog (da se ne predlaze ponovno)

"Primljene break lopte na 100 servisnih poena" kao nova predmecna varijabla — izmjereno na
16 igraca, korelacija sa `serve_points_won` je **r=-0,99**. Prakticki linearna preslika, nula
nove informacije. Ne fali nam varijabla; fali postovanje prema sumu (SD unutar meca je 7,9pp,
a pragovi pravila razlucuju na 1,6-2,6pp).

### Zasto usporedba starog i novog modela NIJE moguca

Cetiri ere po `rules_hash`: `023d06d4`/v14 (n=4), `2e455012`/v14 (n=19, 57,9%),
`612a7b17`/v18 (n=39, **66,7%**), `0477edbb`/v18 (n=16, **50,0%**). Stari vs novi: 56,5% vs
61,8%, Fisher **p=0,800**.
**Ali usporedba je zbunjena rundama:** `612a7b17` je 100% R32, a `0477edbb` je QF 8 / R16 4 /
R32 4 — usporedjujemo razlicite runde, ne razlicite modele. Uz to su se tezine v14->v18
promijenile ISTOG DANA kad i pravila (tezine 04.08. 09:05, pravila 13:28), pa se ni to dvoje
ne da razdvojiti. Zakljucak: na ovom uzorku se ne moze utvrditi je li model bolji ili gori.

---

## 2026-08-07 (c) — Natpisi podloge u selekciji + dvije stavke na popis za reviziju

**Povod:** pregled GitHub Actions logova od 27.07. (potpun run) i 02.08. (prekinut run) na
korisnikov zahtjev. Pipeline je ispravan; nista u logici nije mijenjano.

### Popravljeno: dva zaostala natpisa podloge (samo ISPIS, nula utjecaja na pickove)

Confidence floor prosiren je na hard 18.07., ali dva ispisa nose natpise iz doba kad je
vrijedio samo za travu i zemlju:

- skupni ispis je i na hard kartici pisao **"Grass/clay disciplina"** — log od 27.07. tako
  javlja "Grass/clay disciplina: izbaceno 8 pickova" na kartici koja je bila cijela hard;
- value-override je hard pick nazivao **"grass"**, jer je jedini izbor bio
  `"clay" if _is_clay(p) else "grass"`.

Ponasanje je oba puta bilo ispravno (`_needs_conf_floor` pokriva sve tri podloge) — krivo se
samo zvalo, sto zbunjuje pri citanju logova. Uveden `_surface_label()` koji vraca
grass/clay/hard/'?', a skupni ispis sada i razlaze broj po podlozi
("izbaceno 4 ... — clay 1, grass 1, hard 2").

### Sto je log POTVRDIO, a vec je bilo popravljeno

- **Pravilo 12:** 27.07. je izbacilo OSAM meceva, a obrazlozenja modela pokazuju da bi sedam
  od njih po pravilu od 06.08. (strogo 0/3) ostalo u igri — ukljucujuci jedan gdje je model
  napisao *"Brooksby 2/3 borderline"* i svejedno primijenio cap. Samo Norrie/Kovacevic je
  bio stvarno 0/3 na obje strane. To je 23% kartice (`Valjane predikcije: 23/31`).
- **Runde:** `Round fix: Montreal (2026-08-03) — R16 -> R32 (22 matches)` i
  `Washington — R12 -> F` — oba obrasca popravljena 07.08.
- **Vrijeme:** `Montreal (2026-08-03): Humidity 98% (forecast)` — neusklaen sat, popravljeno 04.08.
- **Prekid 02.08.:** `timeout-minutes` 20 -> 35, popravljeno istog dana.

### Dodano na popis za reviziju (zapisano uz kod, NIJE implementirano)

0. **Ljestvica procjene runde moze vratiti istu nemogucu oznaku.** Pragovi (`>= 4`, `>= 8`)
   ukljucuju i maksimum runde ISPOD, a do procjene se dolazi samo kad je n VECI od maksimuma
   trenutne oznake — dakle prava runda je nuzno ranija. Pogodjeni slucajevi: ATP 250/500
   oznaka `QF` uz n=5..7 vrati `QF`; oznaka `R16` uz n=9..15 vrati `R16`; sve razine oznaka
   `SF` uz n=3 vrati `SF`. Steta je ogranicena — ne stvara novu krivu oznaku, samo ne popravi
   staru. Popravak ("inferred mora biti strogo ranija runda od current_round") mijenja rundu
   koja ide u prompt, dakle i pickove. Biljeska stoji uz ljestvice u `_infer_rounds`.

1. **`PYTHONUNBUFFERED=1`** u workflow. Python puferira stdout pa se ispis pojavljuje u
   nakupinama (27.07.: 4,5 minute tisine pa sve odjednom). Kad je run 02.08. prekinut na 20
   minuta, iz loga se NIJE moglo vidjeti gdje je zapeo — timeout je podignut zakljucivanjem,
   ne mjerenjem. Biljeska stoji u `.github/workflows/daily_ticket.yml`.
2. **Broj protivnika u `_avg_opponent_elo`.** Protivnici bez ELO-a se tiho ispustaju, a oni
   koji nedostaju sustavno su SLABIJI (kvalifikanti, challengeri, wildcardi izvan
   `elo_cache`; nekoliko desetaka `ELO MISS` po runu). Prosjek zato ispada PREVISOK, pa igrac
   koji je punio omjer protiv slabe konkurencije izgleda kao da je pobjedjivao jake — a to je
   bas nas "kvalitetom prilagodjen" signal forme. Velicina ucinka je NEPOZNATA jer ne
   biljezimo koliko je protivnika uslo u prosjek. Biljeska stoji uz funkciju.

### Izmjereno usput (n=325 razrijesenih nogu, sve podloge) — NISTA nije mijenjano

Tocnost pickova **60,9%**; za nulu uz prosjecnu kvotu 1,60 treba **62,6%**. Manjak je 1,7pp,
ROI po ravnom ulogu -5,2%. Po razredima kvota nijedna razlika nije znacajna (svi P > 0,13),
ukljucujuci ">1,90 nosi +11,9% ROI" (P=0,558) — smjer se poklapa s nalazom s trave i zemlje,
dokaz nije.

Tiketi: 4 para 2W-19L, 5 parova 1W-14L, 6 parova 1W-7L; ukupno 4W-41L (-43%). Noge su blizu
nule, tiketi gube 43% — razlika je mnozenje blago negativnog ruba kroz 4-6 nogu, dodatno
pogorsano time sto noge dijele turnir i uvjete pa padaju zajedno. Ilustracija iz loga: tiket
od 27.07. imao je **5 od 6 tocnih pogodaka i svejedno propao** (Tommy Paul @1,35).
Ovo je odluka o strategiji (broj parova / minimalna kvota), ne kod — ceka korisnika.

---

## 2026-08-07 (b) — Break lopte nikad nisu stigle do modela + servis/povrat u snapshot

**Povod:** korisnik odobrio biljezenje `hold_pct` / `return_pct` / `serve_points_won` uz
pitanje moze li se to uopce izvuci iz API-ja. Provjera sirovog odgovora otkrila je vecu stvar.

### NALAZ: `break_points_saved` i `break_points_converted` UVIJEK su bili None

`get_player_stats` je citao `breakPointOf` / `breakPointSave` / `breakPoint`, a API vraca
`breakPointFacedGm` / `breakPointSavedGm` / `breakPointChanceGm` / `breakPointWonGm`.
`.get()` na nepostojeci kljuc vraca None bez greske, pa je prompt od prvog dana ispisivao
doslovno **"BP saved: None | BP converted: None"** za oba igraca. Nista to nije javljalo.

Zasto je to skupo: analiza Montreala istog dana pokazala je da break lopte odlucuju mec —
tko napravi vise breakova od protivnika ide **14W-1L**, tko manje **1W-12L**; nas pick u
porazima prima **8,8** break lopti naspram **5,5** u pobjedama (p=0,028), dok razlika u
iskoristenosti vlastitih prilika nije znacajna (p=0,380). Jedina varijabla koja cisto
razdvaja pobjede od poraza bila je jedina koju model nije vidio.

**Nazivi popravljeni, ali prompt NAMJERNO ostaje nepromijenjen** — zastavica
`predictor._BP_TO_PROMPT = False`. Otvaranje tog podatka mijenja pickove, a model je zamrznut
radi cistog pripisivanja do revizije 08.-09.08. Vrijednost se od danas biljezi i mjeri.
Na reviziji je to izmjena jedne linije.

### Dvije pristranosti u postojecim brojkama (utvrdjeno, NIJE mijenjano)

**1. `return_points_won` sustavno precjenjuje za +2,33pp.** Racuna se kao NEPONDERIRANI
prosjek povrata na 1. i 2. servis, a prvi servis nosi ~60% return-poena i povrat je ondje
bitno tezi (~31% naspram ~51%). Izmjereno na 14 igraca: raspon +2,0 do +2,7, uvijek isti smjer.
Pravilo 13 ima pragove na 40%, "unutar 1pp od 42%", 43-45% i 45%+ — koraci od 1pp na velicini
pomaknutoj za 2,3pp. Rulu je 02.08. dodan "sliding threshold" bas jer se *"defused by a hair
in THREE straight losses"*; dokumentirani primjer u samom pravilu je "De Minaur 42.5%", a
njegov stvarni ponderirani povrat je **40,3%**.

**2. `hold_pct` je proxy s mnoziteljem 1,9.** API ne daje broj gem-ova na servisu (provjereno
na sirovom odgovoru), pa se pravi hold% ne moze izracunati — korisnikova pretpostavka bila je
tocna. Posljedica mnozitelja: prompt vidi razliku gotovo dvostruko vecu nego sto jest, pa
pragovi stvarno znace: "hold gap >= 3pp" -> 1,58pp poena na servisu, ">= 5pp odlucujuci" ->
2,63pp, "protivnik drzi >= 82%" -> 64,2% poena na servisu. Izmjereno na 58 nastupa u Montrealu:
prosjek 62,5%, **SD 7,9pp**. Pravila razlucuju na razlikama 3-5x manjima od sluma unutar meca.

Obje vrijednosti ostaju nepromijenjene u promptu jer su pragovi pravila empirijski ugadjani
PROTIV njih; ispravak broja bez ponovnog ugadjanja pragova pomaknuo bi ponasanje u
neizmjerenom smjeru. Ispravljene verzije (`return_points_won_weighted`, `hold_pct_from_bp`)
se od danas biljeze usporedno.

### context_snapshot v8 (samo biljezenje, nula dodatnih API poziva)

Po igracu: `serve_pts_won`, `hold_pct`, `hold_pct_from_bp`, `return_won`,
`return_won_weighted`, `bp_saved`, `bp_converted`, `first_serve_pct`; plus `bp_in_prompt`.
Sve dolazi iz `get_player_stats` koji se ionako vec poziva.

Svrha: bez ovoga se ne moze izmjeriti KOLIKO CESTO pravila 13 i 16 uopce okinu ni kako prolaze
pickovi na koje su okinula — a to je preduvjet za bilo kakvu odluku o pragovima na reviziji.

---

## 2026-08-07 — Duplikati analiza, runde, ELO trag (revizija evidencije, ne modela)

**Povod:** korisnik je u Supabaseu uocio da su neki Montreal mecevi oznaceni QF, a vecina
R32, iako je rijec o istoj rundi. Provjera je otkrila da je pogresna runda simptom, a ne
uzrok.

### 1. Duplikati: 22,6% korpusa bila je ista utakmica upisana dvaput

`stable_match_key` (uveden 31.07. protiv reciklaze API ID-a) sadrzi **datum**, a datum nije
stabilan. Mecevi se dohvacaju za danas+sutra(+prekosutra), pa isti mec prvo vidimo pod
provizornim datumom, a idui dan pod stvarnim — API ga pomakne kad se raspored slegne ili kad
padne kisa. Kljuc se promijeni, upsert promasi postojeci redak, nastane drugi zapis.
Oba zatim budu razrijesena istim pobjednikom jer `_build_season_winner_lookup` trazi po
imenima, bez datuma.

Izmjereno: **45 parova, 90 od 399 redaka**; kod 44 od 45 oba retka razrijesena istim
pobjednikom. Svih 45 unutar 3 dana, nijedan izvan.

**Popravak:** `find_existing_analysis` (±3 dana, korisnikov prag) trazi postojeci zapis prije
upisa; ako ga nade, zadrzi njegov `external_match_id` a osvjezi `match_date` na noviji (to je
datum kad je mec stvarno odigran, a na njega vezemo vrijeme i uvjete). Identitet meca je od
sada trojka (turnir, par igraca, ±3 dana); `external_match_id` je samo ID retka.
Povijest ociscena skriptom `scripts/merge_duplicate_analyses.py` (399 -> 354 retka,
sigurnosna kopija prije brisanja).

**Ishod na brojke:** hard 66W-39L (62,9%) -> **52W-30L (63,4%)**;
Montreal 49W-33L (59,8%) -> **38W-24L (61,3%)**, n 82 -> 62.

**ISPRAVAK NALAZA OD 06.08.:** prva, gruba deduplikacija (zadrzi najraniji redak) pokazala je
da `cap_enforced` pada s 11W-1L na 8W-1L i da P raste s 0,034 na 0,104. **To je bilo krivo.**
Pravilo "zadrzi najraniji" arbitrarno je bacalo bas one retke koji nose `cap_enforced` (raniji
redak je stariji `context_version` i nema to polje). Nakon ispravnog spajanja (zadrzi bogatiji
+ dopuni polja iz blizanca) ostaje **12 razlicitih meceva, 11W-1L, P=0,034** — nalaz od 06.08.
stoji nepromijenjen, kao i "pravilo 12: 6 puta, 6W-0L". Korpusne brojke iznad jesu bile
napuhane; ovaj konkretni nalaz nije.

### 2. Runde: tri neovisna kvara

Prije popravka **170 od 399 redaka (42,6%)** sjedilo je u grupi (turnir, runda) gdje isti
igrac igra vise puta — fizicki nemoguce. Samo "Montreal R32": 97 redaka, 68 ponovljenih
igraca (Hurkacz "R32" 03., 04., 05. i 07.08.). Runda ide ravno u prompt i nosi vlastita
pravila (LATE-ROUND PRICING DISCIPLINE, hot-hand), pa je kriva oznaka mijenjala pickove.

- **(a)** `_infer_rounds` je grupirao po (turnir, datum) i uzimao `group[0]["round"]` kao rundu
  cijelog dana. Dan legitimno nosi dvije runde (Wimbledon 02.07. R64+R32, Bastad 13.07.
  R32+R16, Montreal 06.08. R32+QF), a kad bi ispravak okinuo, prepisao bi **cijelu grupu**
  jednom oznakom i unistio manjinu koja je bila tocna. Sada se grupira po
  **(turnir, datum, runda)**.
- **(b)** Ljestvica za Masters stajala je na `n >= 8 -> R32`, bez precki R64/R128. Masters je
  od 2025. zdrijeb od 96 s 12 dana igre, gdje prve dvije runde imaju po 32 meca — otud dan s
  28 meceva kao "R32". Dodane precke R64/R128 (i R32 za ATP 250/500, R128 za GS).
  Ogranicenje: broj meceva ne razlikuje 1. od 2. runde u zdrijebu od 96, obje imaju 32.
- **(c)** Od uvodenja screenshot-gatea 27.07. brojanje se radilo na **filtriranom** skupu —
  gate je na liniji prije `_infer_rounds`. Ako screenshotas 12 od 16 meceva, procjena runde
  racunala je 12. Sada `_count_by_tournament_day` broji **prije** gatea.
- **(d)** `_warn_impossible_rounds` ispisuje upozorenje kad isti igrac igra vise puta u istoj
  (turnir, runda). Ne ispravlja nista — samo vice. Ovaj obrazac bio je jedini pouzdan trag da
  su oznake krive, a nista ga nije ispisivalo.

**Povijesni redci se NE ispravljaju** — prava runda se ne da pouzdano rekonstruirati (nedostaju
nescreenshotani mecevi, ima slobodnih prolaza). Nakon spajanja duplikata udio nemogucih grupa
pao je s 42,6% na 31,1%; ostatak je stvarna pogresna oznaka.
**Posljedica: nalaz "QF/SF/F kratke kvote gube -10,2% ROI" stoji na tim oznakama i treba ga
ponovno izmjeriti na cistom uzorku.**

### 3. ELO cache: nije se znalo koliko je star

`upsert_elo_cache` nikad nije postavljao `updated_at`, a `DEFAULT NOW()` okida samo pri
INSERT-u — pa je stupac biljezio kad je igrac **prvi put videN**, ne kad je ELO osvjezen.
521 od 567 redaka nosilo je 31.05. Sada se upisuje izrijekom, a dnevni run ispisuje
"ELO cache osvjezen prije N dana" s podsjetnikom preko 7 dana. `elo_ranking` nosi 19% tezine
na hardu, pa je slijepa tocka bila skupa.

### 4. `tournament_history` dodana u schema.sql

Tablica je u Supabaseu postojala (668 redaka) ali je nije bilo u shemi — podizanje baze od
nule ostavilo bi model bez povijesti zdrijebova. Postojeca instanca ne treba nista.

### Namjerno NIJE dirano

- **Prosirenje prozora razrjesavanja (8 dana).** 119 analiza nikad nije dobilo ishod, ali sve
  su iz svibnja/lipnja/srpnja i API ih vise nema; iz kolovoza nijedna nije zaglavljena.
  Promjena bez dobitka.
- **Nista sto mijenja pickove.** Model ostaje zamrznut do revizije; brojke na kojima bi se
  promjena opravdavala bile su napuhane, pa se prvo cisti evidencija, pa mjeri.

---

## 2026-08-06 — Pravilo 12 uskladjeno s kodom (0/3, ne "1/3 ili losije")

**Povod:** puna analiza dobitaka i gubitaka za Montreal na korisnikov zahtjev, prva koja je
koristila novopopravljenu statistiku meca i `context_snapshot` v7.

**Korpus:** Montreal 02.-06.08., **73 razrijesene analize, 44W-29L (60,3%)** — ukljucujuci
meceve koji nikad nisu dosli na tiket, dakle nepristran uzorak.

### NALAZ: nasa vlastita pravila opreza izbacivala su POBJEDNIKE

Kad kod prisilno spusti pouzdanost na cap koji je model sam proglasio (`cap_enforced`), ti
pickovi idu **11W-1L (91,7%)** naspram bazne stope 63,5% na hardu. **P(X>=11 | p=0,635) =
0,034.** Svih 12 clampanih zavrsi ispod 63%, dakle svi ispadnu iz selekcije — nije rijec o
dva nalaza nego o jednom: unutar iste skupine ispod praga, clampani idu 11W-1L, neclampani
2W-1L.

Po pravilima: **12 (oba igraca u padu) 6 puta, 6W-0L**; 13 dvaput (1W-1L); 16 dvaput (2W-0L);
15 i 4 po jednom (2W-0L).

**Mehanizam.** Prompt je trazio "1/3 ili losije", a kod (`_is_declining`) strogo 0/3. Ta
razlika NIJE bila slucajna: korisnik ju je uocio 20.07. kad je siri prag izbacivao 43%
ponedjeljkovih parova, pa je KOD zategnut, a u changelogu je zapisano da je "1/3 ili losije"
**neprovjerena generalizacija**. Prompt je tada namjerno ostavljen siri. Posljedica: model se
sam capira na sirem kriteriju i spusti pick ispod 63, pa ga selekcija odbaci **prije nego kod
uopce dobije priliku primijeniti svoj strozi prag**. Sest puta u tri dana, svih sest pobijedilo.

**Izmjena:** hard pravilo 12 sada trazi **strogo 0/3 za oba igraca**, uz izricitu recenicu da
1/3 NE okida. Clay i grass NAMJERNO ostaju siri — za njih nemamo mjerenje, a izmjena bi im
promijenila `rules_hash` usred hard sezone. Revidirati kad te podloge dodju na red.

### Ostali nalazi — zabiljezeni, NISU implementirani

- **Pouzdanost je na vrhu anti-prediktivna:** ispod 63 -> 86,7% (n=15), 63-64 -> 56,8%
  (n=37), **65+ -> 47,6% (n=21)**. Na punom hard korpusu 65+ ide 14W-13L, P=0,09.
- **Mecheve odlucuju BREAK LOPTE, ne servis** (n=26 sa statistikom): iskoristene BP 47,9%
  (dobitci) vs 31,5% (gubici) = 16,4pp razlike; spasene BP 59,5% vs 47,9% = 11,6pp. Sve
  servis-metrike su ispod 6pp, a dvostruke greske ne razlikuju NISTA (4,6 vs 4,4). Model
  tezi servisu (`serve_return` 22%) a o break loptama zna samo posredno. Nije ugradivo
  izravno (BP je ishod, ne predmecni podatak) — treba bolji predmecni proxy za clutch.
- **Kvote:** 1,60-1,90 -> 65,2%, ROI **+13,5%** (potvrdjuje nalaz od 05.08.); <1,43 -> 68,0%
  ali ROI -13,6%; **>1,90 -> 2W-6L, ROI -52,5%** — sto PROTURJECI sezonskom nalazu da su
  underdogovi profitabilni. Taj je nalaz bio s trave i zemlje (n=36); ovo je prvi pravi hard
  uzorak (n=8) i ide suprotno. Ne dirati nista dok se ne skupi vise.

### Sto se IZRIJEKOM ne tvrdi

**Vremenski nalazi su na ovom uzorku bezvrijedni.** Vlaga >=62% -> 70,8%, hladnije -> 76,5%,
vjetar >=15 km/h -> 76,5%. Zvuci uvjerljivo, ali svih 39 meceva dolazi iz **pet dana** —
dakle pet neovisnih vremenskih situacija, ne 39 — a te su tri varijable i medjusobno vezane
(hladno-vlazno-vjetrovito je jedno stanje). Isti tip konfundiranja koji je 04.08. vec jednom
proizveo prividan signal. Brzina terena je neupotrebljiva: svih 39 meceva oznaceno "fast".

**Ishod:** 8 novih asercija (ukupno 120), ukljucujuci provjeru da se prag u promptu i u kodu
(`_is_declining`) sada stvarno poklapaju, te da clay/grass NISU dirani.

---

## 2026-08-05 (najkasnije) — Analiza gubitka NIKAD nije vidjela statistiku meca (BUG)

**Povod:** korisnik trazio provjeru generira li vecernja analiza gubitka zakljucke na temelju
statistike meca (dvostruke greske, break lopte, postotak drugog servisa) ili samo rezultata.

**Nalaz: nije — i to od uvodjenja.** `_format_match_stats` je vracala PRAZAN STRING za svaki
mec. Dva tiha neslaganja imena:
  - trazila je `stats["player1"]` / `["p1"]`, a podaci dolaze pod `player1Stats`;
  - trazila je snake_case (`double_faults`, `break_points_saved`), a API vraca camelCase
    (`doubleFaults`, `breakPointSavedGm`).
Nijedno polje se nije poklopilo, pa se vracalo "". Provjereno na stvarnom zapisu: izlaz
duljine 0. Statistika se uredno dohvacala i spremala (171 mec u bazi) — samo nikad nije
dosla do Claudea. To objasnjava zasto su analize bile opcenite ("servis je popustio") umjesto
konkretne ("iskoristio 2 od 9 break lopti").

**DRUGI BUG, otkriven pri popravku prvog — statistike su bile pripisane KRIVOM IGRACU.**
Redoslijed igraca u statistici ne prati nas: od 56 meceva koji imaju oba podatka, kod **24
(43%)** se `player1Stats.player1Id` ne poklapa s nasim `player1_id`. Da je popravak samo
preslikao polja po poziciji, analiza bi u gotovo pola slucajeva dobila ZAMIJENJENE brojke i
izvela samouvjereno pogresan zakljucak — mjerljivo gore nego bez statistike. Sada se
poravnava po ID-u; kad se ID-evi ne poklapaju ni u jednom smjeru, ili kad nasih ID-eva nema,
blok se **namjerno izostavlja** umjesto da se pogadja (115 starijih zapisa bez ID-eva).

**Uz to:** racunaju se postoci (API daje "35 od 59", model bolje rezonira s "59,3%"), a
polja koja su kod ovog izvora cesto null (winners, unforced errors, izlasci na mrezu)
izostavljaju se umjesto da se ispisuje "N/A | N/A".

### Zamrznuto automatsko azuriranje tezina (opcija B, korisnikova odluka)

Analize gubitaka hrane `_maybe_update_weights`, koja mijenja ZIVE tezine. Kako su analize od
sada bitno bogatije, prijedlozi tezina bi se mogli promijeniti — a model je istog dana
zamrznut 3-4 dana radi ciste atribucije. Zato je uveden prekidac
`WEIGHTS_AUTO_UPDATE_ENABLED = False`: analize se i dalje generiraju i spremaju u punom
obliku, ali se tezine ne miču. **ODMRZAVANJE: vratiti na True nakon revizije ~08.-09.08.2026.**
To je jedini prekidac — nema drugih mjesta koja diraju tezine.

### player1_id / player2_id u analyzed_matches

Spremaju se pri generiranju analize, gdje ih ionako vec imamo — **nula dodatnih API poziva**.
Bez njih se post-match statistika ne moze dohvatiti za meceve koji NISU bili na tiketu, a to
je veci dio korpusa (384 analize naspram 334 tiketna zapisa), niti se moze provjeriti
poravnanje igraca. Trazi `ALTER TABLE` (vidi schema.sql); `save_analyzed_match` ima
defenzivni fallback pa spremanje ne pada dok se ne pokrene.

**Ishod:** 13 novih asercija (ukupno 108) — ukljucujuci zamijenjen redoslijed koji se
ispravlja po ID-u, odbijanje kad se ID-evi ne poklapaju, i provjeru da je zamrzavanje aktivno.
Popravak provjeren na stvarnim podacima: blok se sada generira za 56/56 meceva koji imaju
ID-eve (prije 0/171).

### Regeneracija starih analiza (isti dan, korisnikov zahtjev)

Sve postojece analize gubitaka napisane su bez statistike, pa su bile opcenite. Regenerirano
je **19 analiza + 2 kopirane** (`scripts/regen_loss_analyses.py`), tocno one kojima se blok
sa statistikom stvarno moze sastaviti; preostalih 105 namjerno preskoceno jer im regeneracija
ne bi promijenila nista (nemaju spremljenu statistiku ili nemaju ID-eve).

**Korisnikova briga oko recikliranja ID-eva — provjerena i rijesena.** Bojazan je legitimna
jer se *fixture* ID-evi dokazano recikliraju (bug 31.07.). Provjera na nasim podacima: 66
igraca kroz 12 dana, **nijedan ID nije promijenio igraca** (66 ID-eva ↔ 66 imena, nula
sudara u oba smjera), a 10 od 10 ID-eva spremljenih prije 11 dana i danas se razrjesava u
istog igraca. Dakle recikliraju se ID-evi MECEVA, ne igraca.
Neovisno o tome, regeneracija ne radi **nijedan API poziv**: cita iskljucivo spremljenu
`match_stats` i spremljeni `player1_id`, a oboje je zabiljezeno u ISTOM trenutku, pa je
poravnanje interno konzistentno bez obzira sto API kasnije radi.

**Usput popravljeno:** vecernji update je statistiku uvijek dohvacao IZNOVA preko
`name_to_id`/`match_to_tournament`, a oboje se gradi iz DANASNJEG rasporeda — za mec od
prije tjedan dana ti igraci i turnir vise nisu u feedu, pa je `stats` ispadao prazan i
analiza je i dalje ostajala bez brojki. Sada spremljena statistika ima prioritet, a dohvat
je fallback.

**Primjer ucinka** (Atmane-Draper, 04.08.): stara analiza je nagadjala ("vjerojatno je
popustio pod opterecenjem"); nova navodi da je Draper iskoristio 2 od 9 break lopti (22,2%)
naspram Atmaneovih 3 od 4 (75%), uz 50,7% prvog servisa — dakle konkretan, provjerljiv uzrok.

### Brzine servisa + statistika za NE-tiketne meceve (korisnikov zahtjev, isti dan)

**Brzine servisa** — revizija svih polja koja API vraca (342 igraceva zapisa iz 171 meca)
pokazala je da je svih 13 polja koja koristimo popunjeno **100%**, a neiskoristene su bile
tocno tri: prosjecna brzina 1. i 2. servisa te najbrzi servis (popunjenost ~38%, samo turniri
s mjeracima). To je **korisnikova ideja br. 6 iz srpnja**, tada odbacena uz biljesku da
"brzina servisa nije dostupna ni na jednom endpointu" — sto je bilo tocno ZA PREDIKCIJU
(prije meca je ne mozemo znati), ali POSLIJE meca postoji i vec se sprema. Sada se cita;
redak se izostavlja kad podatka nema. Nista drugo u odgovoru nije neiskoristeno.

**`match_stats` u `analyzed_matches`** — do sada je post-match statistika postojala SAMO u
`ticket_matches`, dakle samo za pickove koji su prosli prag 63% i dosli na tiket. Posljedica
je bila nesimetrija koja je blokirala upravo ono zbog cega se korpus i gradi:

| | uvjeti prije meca | statistika iz meca |
|---|---|---|
| `analyzed_matches` (384) | DA | **NE** |
| `ticket_matches` (334) | NE | DA (171) |

Vlaga, tlak i vjetar zivjeli su u jednoj tablici, a asovi i break lopte u drugoj, i
preklapali se samo na tiketnim pickovima — dakle na **selektiranom i pristranom** uzorku.
Mecevi koje smo analizirali pa odbacili najvredniji su za ucenje jer pokrivaju cijeli raspon,
ne samo ono u sto smo bili sigurni.

Sada vecernje razrjesavanje upisuje statistiku i u `analyzed_matches`. Cijena: **jedan API
poziv po razrijesenom mecu (~10-18 po veceri), nula Claude poziva** — onih ~20 centi po
vrtnji trosi Claude, a ovo ga ne dira. Trazi `ALTER TABLE` (schema.sql);
`save_analyzed_match_stats` je namjerno ODVOJEN od upisa ishoda pa razrjesavanje prolazi i
dok stupac ne postoji — ishod je vazniji od statistike.

---

## 2026-08-05 (kasno) — Tlak u zapis (context_snapshot v7)

**Povod:** korisnikov prijedlog da se biljezi i atmosferski tlak, radi kasnije korelacije sa
stilom igre i statistikom meca.

**Sto:** `weather_pressure_hpa` (na razini mora) i `weather_pressure_ground_hpa` (prizemni,
gdje ga API daje) ulaze u `context_snapshot`. Na visinskim turnirima (Bogota, Quito, Gstaad)
te se dvije brojke bitno razlikuju, a visina je ono sto vec imamo u `altitude`.
**SAMO SE BILJEZI — ne ulazi u prompt i ne utjece ni na jedan pick**, pa ne krsi zamrzavanje
modela dogovoreno istog dana.

**OGRADA za kasniju analizu:** "prirodni" tlak igraca NEMAMO. Iz API-ja znamo samo
nacionalnost, ne mjesto treniranja ni nadmorsku visinu doma. Mjerljivo je zasad samo tlak na
mecu i njegov odnos prema nadmorskoj visini turnira. Korisnikova hipoteza (razlika izmedju
tlaka na koji je igrac naviknut i tlaka na mecu) trazi podatak koji trenutno nemamo.

**Usput popravljeno:** fallback grana (`get_weather_for_tournament`, trenutno vrijeme) gradila
je svoj dict rucno, pa bi mecevi koji na nju padnu tiho ostali bez tlaka. Sada obje grane
koriste isti `_entry_to_weather`.

---

## 2026-08-05 — Kasnjenje kasnijih valova (+1h) i novo pravilo odabira prognoze

**Povod:** korisnikovo zapazanje da samo PRVI mecevi dana krecu po rasporedu — sve iza njih
ceka da se prethodni mec na tom terenu zavrsi.

**Pravilo (korisnikovo):** najraniji val dana ide tocno kako pise, **svi ostali dobivaju +1h**,
bez obzira koliko meceva ima u kojem terminu. Pomak vrijedi i za odabir prognoze i za oznaku
dan/noc — inace bismo tvrdili da mec igra po danu, a citali prognozu za noc.

**"Najraniji" se odredjuje po (turnir, LOKALNI DAN TURNIRA), iz stvarnog trenutka:**
- **po turniru**, jer se kasnjenje gomila unutar jednog turnira; ako Montreal krece u 17:00
  a Cincinnati u 19:00 (po Zagrebu), Cincinnatijev prvi val ne smije dobiti +1h;
- **po lokalnom danu turnira, ne po zagrebackom datumu.** Korisnik meceve iza ponoci namjerno
  sprema pod "danas" (kladionica ih tako lista, jer se sutra na njih vise ne moze kladiti).
  Za Montreal je "cet 02:10" zapravo srijeda 20:10 lokalno — zadnji mec ISTOG turnirskog dana.
  Provjereno 05.08.: svih 23 para pada u isti montrealski dan;
- **iz stvarnog trenutka, ne iz sata na ekranu** — "cet 00:00" bi kao string bio najraniji, a
  zapravo je pretposljednji. Kratica dana (uvedena 04.08.) to rjesava sama.

**Zasto NE "najranije vrijeme prije ponoci"** (korisnikova prva formulacija): za turnire na
istoku bi puklo. Melbourne je u sijecnju Zagreb +10, pa Australian Open krece u 11:00 po
Melbourneu = **01:00 po Zagrebu** — ondje su SVI mecevi "poslije ponoci", a prvi je bas taj u
01:00. Grupiranje po lokalnom danu turnira radi jednako za Montreal, Dubai i Melbourne, bez
ijedne iznimke u kodu.

**Novo pravilo odabira zapisa prognoze (korisnikovo):** OpenWeather daje zapise svaka 3 sata.
Uzima se **zadnji zapis prije meca**, a ako je mec **1 sat ili vise** nakon njega, pomak na
**sljedeci**. Korisnikov primjer: mec u 15:00 uz zapise 14:00 i 17:00 -> razlika tocno 1h ->
uzima se 17:00, iako je 14:00 "blizi". Obrazlozenje: pristranost prema kasnijem zapisu je
realnija od simetricnog zaokruzivanja kad mecevi ionako kasne. Zamjenjuje dosadasnji
"najblizi zapis". Cache kljuc sada nosi sat I minutu (18:10 i 18:30 mogu pasti na razlicite
zapise). `scheduled_local_time` i `wave_first` idu u `context_snapshot` — da se kasnije moze
izmjeriti je li pretpostavka o +1h bila dobra.

**Pomak se primjenjuje SAMO kad vrijeme dolazi sa screenshota.** Kod API-jevog sata ne znamo
u kojem je mec valu, pa se ne nagadja.

**Verificirano na stvarnim korisnikovim parovima (05.08., Montreal, 23 para):**

| termin | pomak | raspored | efektivno | sesija | zapis | vlaga | temp |
|---|---|---|---|---|---|---|---|
| sri 17:00 | ne (prvi val) | 11:00 | 11:00 | day | 11:00 | 66% | 23,6 |
| sri 18:10 | +1h | 12:10 | 13:10 | day | 14:00 | 49% | 29,9 |
| sri 19:20 | +1h | 13:20 | 14:20 | day | 14:00 | 49% | 29,9 |
| sri 20:50 | +1h | 14:50 | 15:50 | day | 17:00 | 50% | 31,2 |
| cet 00:00 | +1h | 18:00 | 19:00 | **night** | 20:00 | 71% | 24,9 |
| cet 02:10 | +1h | 20:10 | 21:10 | night | 23:00 | 75% | 23,3 |

Raspon temperature kroz dan je 23,6-31,2 C — signal koji pravilo 14 ("daytime heat speeds the
court up") dosad uopce nije vidjelo, jer je cijeli dan dobivao jedno jutarnje ocitanje.

**Ishod:** 8 novih asercija (ukupno 95) — tocno na zapisu, 30/59 min nakon (ostaje), tocno 1h
(pomak, korisnikov primjer), 1h30 i 2h (pomak), te mec prije prvog dostupnog zapisa.

---

## 2026-08-04 (najkasnije) — Screenshot je izvor istine za VRIJEME pocetka

**Povod:** korisnik poslao SuperSport screenshot koji pokazuje pocetak u 17:00 po Zagrebu,
dok je nas API tvrdio 20:00. Provjera je pokazala da je korisnik u pravu.

**Nalaz:** sluzbeni raspored turnira kaze da dnevna sesija u Montrealu pocinje **11:00 ET**
(= 17:00 po Zagrebu, tocno kako pise na screenshotu), a vecernja "not before 19:00 ET".
Nas API **nije imao nijedan mec prije 14:00 ET** — kasni oko 3 sata. Razlika NIJE konstantna
(3h00, 3h05, 3h45, 4h05 na razlicitim mecevima), pa nije rijec o pogresnoj vremenskoj zoni
koju bi se dalo ispraviti konstantom. Montreal je ljeti UTC-4 i to nas kod ima tocno.

**Dvije posljedice, obje mjerljive:**
1. **`session` (dan/noc)** iz 31.07. je bio kriv — Lehecka je po API-ju "night" (18:35 ET),
   a stvarno je dnevni mec (14:30 ET). Pravilo 14 je dobivalo krivu oznaku sesije.
2. **Izbor prognoze po satu meca** (uveden ranije istog dana) precizno je pogadjao KRIVI sat.
   Za Baeza: API 14:00 ET -> 60% vlage / 24 C; stvarno 11:00 ET -> 73% / 20,5 C.

**Izmjena:** vrijeme se sada cita SA SCREENSHOTA i ima prioritet nad API-jem — isti princip
koji vec vrijedi za kvote (18.07.) i za zdrijeb (27.07.).
- `_ODDS_EXTRACTION_PROMPT` trazi i `start_time`; kratica dana ("uto 17:00") se odbacuje,
  a ako sat nije citljiv polje se izostavlja (ne pogadja se).
- `screenshot_start_utc()` pretvara zagrebacki sat u UTC preko **pytz**, ne fiksne konstante —
  inace bi se svaki listopad pojavila tiha jednosatna greska.
- `find_screenshot_time()` trazi par kroz screenshotove SVIH dana; datum je nuzan jer sat sam
  po sebi ne odredjuje dan.
- `local_match_time()` vraca i **`local_date`** — vecernja sesija (19:00 ET) pada u sljedeci
  UTC dan, pa bi prognoza trazena po "datumu meca" pogodila krivi dan. Prognoza i cache kljuc
  sada koriste lokalni datum turnira, ne datum meca.
- `context_snapshot.time_source` ("screenshot" ili "api") — da se kasnije vidi koliko je
  analiza radilo na tocnom, a koliko na pomaknutom vremenu.
- Streamlit stranica prikazuje procitano vrijeme u obje tablice i izricito upozorava kad
  vrijeme nije procitano ni za jedan par.

**KOREKCIJA istog dana — mecevi iza ponoci.** Prvi zivi test ekstrakcije (7/7 vremena
procitano) otkrio je rupu: kladionica pod istim danom prikazuje i meceve koji pocinju iza
ponoci ("sri 00:00" u utorkovom pregledu). Korisnik ih NAMJERNO sprema pod "danas" jer ih
tako grupira i SuperSport — kladiti se na njih moze samo tog dana, sutra su vec odigrani.
**Ta konvencija spremanja se NE dira** (na njoj pociva i screenshot gate). Ali datum
spremanja tada nije datum pocetka: bez korekcije bi takav mec dobio vrijeme **24 sata
prerano**, sto je gore nego nemati vrijeme uopce. Zato ekstrakcija sada vraca i
`start_day` (kratica dana, doslovno), a `screenshot_start_utc` pomice datum naprijed do
tog dana u tjednu (dopusteno +1 ili +2 dana; dalje od toga se NE nagadja, vraca se prazno).
Provjereno na stvarnoj ekstrakciji: "sri 00:00" pod utorkom -> 18:00 ET u utorak navecer,
ispravno oznaceno kao nocna sesija.

**VAZNO za postojece podatke:** kvote spremljene prije ove izmjene nemaju `start_time`
(provjereno: 0 od 23 para za 04.08. i 0 od 9 za 05.08.). Ponovni upload iste snimke ih
nadopisuje — `save_screenshot_odds` mergea po kljucu, nista se ne gubi. Bez ponovnog uploada
pipeline pada na API-jev sat, sto je i dalje ispravno ponasanje (fallback), samo neprecizno.

**Verificirano na stvarnim mecevima** (vremena prepisana s korisnikovog screenshota):
Lehecka 18:35 ET "night" -> 14:30 ET "day" (oznaka sesije se PREOKRENE);
Baez i Hurkacz 14:00 ET / 60% vlage / 24 C -> 11:00 ET / 73% / 20,5 C.

**Ishod:** 17 novih asercija (ukupno 75) — parsiranje sata, ljetni i zimski pomak, prijelaz
preko ponoci (01:00 Zagreb = 19:00 ET PRETHODNOG dana), obrnut redoslijed igraca, odbijanje
pogadjanja kad sat nije citljiv.

---

## 2026-08-04 (kasno) — Prognoza po satu meca (BUG), ruka i common opponents u log

**Povod:** korisnikove biljeske s prijedlozima + sumnja da vlaga nije tocna ("model je za
Berrettinija rekao 99%, a ja sam na Googleu nasao 85-90%").

### A. KRITICNO: prognoza se citala za 12:00 UTC, ne za sat meca

`get_weather_for_tournament` je uzimao unos u **12:00 UTC** bez obzira kad se mec igra.
Montreal je UTC-4, pa je to **08:00 ujutro po lokalnom vremenu**. Provjereno na stvarnom
OpenWeather odgovoru za 05.08.2026:

| termin | vlaga | temperatura |
|---|---|---|
| 08:00 lokalno (sto je kod uzimao) | **68%** | **19,2 °C** |
| 14:00 lokalno (sesija meca) | 48% | 28,3 °C |
| 17:00 lokalno (sesija meca) | 52% | 28,5 °C |

**20pp greske na vlazi i 9 °C na temperaturi, uvijek u istom smjeru** — jutro je hladno i
vlazno, popodne vruce i suho.

**Tri posljedice:**
1. Pravilo 14 ("daytime heat speeds the court up") postoji od 26.07. i cijelo je vrijeme
   dobivalo jutarnju temperaturu, pa je sustavno PODCJENJIVALO vrucinu.
2. Pravila o vlazi i vjetru dodana ranije istog dana radila su na krivom ocitanju.
3. **Prekosutra je bilo najgore:** `cnt=16` je 48h, pa je zadnji dostupni unos za treci dan
   bio 08:00 ujutro — popodnevna sesija fizicki nije bila u prozoru. A treci dan dohvacamo
   tek od 01.08.

**Popravak:** nova `weather_at_match_time(city, date, local_hour, utc_offset)` bira unos
najblizi LOKALNOM satu meca. `get_forecast_series` dohvaca cijelu seriju **jednom po gradu**
(cache po procesu), pa biranje po satu ne kosta dodatne pozive — zapravo ih ima manje nego
prije. `cnt` 16 -> 40 (5 dana). Usporedjuje se LOKALNO vrijeme, ne UTC datum: vecernja
sesija u Montrealu (20:00 lok. = 00:00 UTC iduci dan) inace bi trazila unos pod pogresnim
datumom — isti cross-day problem vec dokumentiran kod screenshot gatea 27.07.
U `run_daily` je redoslijed promijenjen: lokalno vrijeme se sada racuna PRIJE prognoze.
Kad sat ili offset grada nisu poznati, NE pogadja se — vraca se stara gruba procjena.
Weather cache kljuc sada nosi i sat, pa dnevna i vecernja sesija istog turnira vise ne
dijele istu prognozu.

**Verificirano na stvarnim podacima:** mec u 14h dobiva 48% / 28,3 °C (prije 68% / 19,2 °C),
svaki sat pogadja s odstupanjem 0,0 h, a prekosutrasnje popodne je sada pokriveno.

### B. Provjera korisnikovih GitHub prijedloga — nalazi

- **`JeffSackmann/tennis_atp` i `tennis_wta` VISE NE POSTOJE.** Provjereno preko GitHub
  API-ja: Sackmann danas ima tocno jedan javni repo. Klonovi koje sam nasao zadnji put su
  azurirani 2018.
- **`Tennismylife/TML-Database`** postoji (1968-2026, 40+ stupaca), ali README tvrdi
  "updated daily" dok je zadnji commit 27.01.2026., a `2026.csv` ima 28 KB. Nije zivi izvor.
  Nama ionako ne treba — serve/return, forme i H2H vucemo iz API-ja u stvarnom vremenu.
- **Match Charting Project** je ziv (7.566 muskih meceva, 184 u 2026.), ali unakrsna
  provjera sa svih 150 nasih scouting igraca pokazuje da **pokriva bogate, ne siromasne**:
  medijan charted meceva je 196 za High profile, 58 za Med-High, 15 za Med, **9 za Med-Low i
  3 za Low**. Od 70 slabih profila samo 43% ima >=10 meceva. Konkretno za nase gubitke:
  Droguet 1 charted mec, Atmane 1, Kopriva 3, Landaluce 3. Momentum-varijabla je zato
  neizvediva kao dnevni signal. Licenca je CC BY-NC-SA (nekomercijalno) — korisnikova odluka.
- **Alati** (Qdrant, RAGFlow, Ollama, CrewAI, AutoGen, Langflow, Mem0, Instructor...):
  postoje i veliki su, ali nijedan ne rjesava nas problem — RAG nad jednim Wordom i jednim
  Excelom, orkestracija nad pipelineom koji vec radi deterministicki, lokalni modeli koji bi
  bili korak unatrag od Sonneta. Nista nije dodano. Lista "Top 10 AI GitHub Repo"
  (DeepSeek-Reasonix, QwenPaw, OmniRoute, Graphify...) ne odgovara nijednom poznatom repou.

### C. Dvije varijable u log (context_snapshot v6) — bez utjecaja na pickove

- **`p1_hand` / `p2_hand`** — ruka vec ide u prompt, ali se nikad nije spremala, pa se
  korisnikova hipoteza o ljevak-vs-desnak matchupu nije mogla ni provjeriti.
- **`common_opponents`** (korisnikov prijedlog): ako A i B nisu igrali medjusobno ali su oba
  igrala protiv istih protivnika, iz toga se izvodi relativna snaga. Racuna se iz vec
  dohvacenih zadnjih 10 meceva po igracu — **nula dodatnih API poziva**. **NE ide u prompt i
  ne utjece ni na jedan pick.** Isti standard koji je projekt vec dvaput naplatio: 31.07. bi
  auto-analiza uvela "dugi odmor = penal" i kostala nas cetiri dobitnika, a ranije danas je
  prividan signal o vlazi ispao konfundiran jednim kisnim tjednom. Prvo mjerimo, pa onda
  odlucujemo. Prva stvar koju cemo iz loga vidjeti je KOLIKO CESTO metrika uopce okine —
  dubina od 10 meceva znaci rijetko poklapanje, a prosirenje trazi vlastite API pozive i
  bit ce zasebna odluka s vlastitom cijenom.
- Dodano i `weather_forecast_local_time` + `weather_hours_off` — da se vidi za koji je sat
  prognoza vrijedila i koliko je udaljena od pocetka meca (bez toga se bug iz tocke A ne bi
  ni mogao primijetiti u podacima).

**NIJE implementirano:** MCP stilski profili (popravljaju uglavnom profile koji su vec dobri,
uz otvoreno pitanje licence), visina/dob kao izolirane varijable (korisnikova vlastita ograda
da ih model lako precijeni), i svi alati s lista.

**Ishod:** 15 novih asercija (ukupno 58) — ukljucujuci vecernju sesiju koja prelazi u iduci
UTC dan i odbijanje pogadjanja kad sat/offset nisu poznati. Verificirano i na stvarnom
OpenWeather odgovoru. Jedan bug uhvacen vlastitim testom: asercija je koristila
`w["hours_off"] or 99`, sto za tocno 0.0 daje 99 (0 je falsy).

---

## 2026-08-04 — Tvrdi clamp na cap + uvjeti se pocinju biljeziti

**Povod:** korisnik trazio analizu tri uzastopna promasena tiketa (01., 02. i 03.08.).

**Ispravak polazne pretpostavke:** vremena nastanka tiketa u bazi su UTC, a commitovi
lokalni. Preracunato, paket izmjena od 01.08. (prosireni prozor 16:07, klizni pragovi
16:37, underdog cap 16:49) usao je PRIJE sva tri tiketa (01.08. u 17:11, 02.08. u 15:22,
03.08. u 14:44 lokalno). Dakle nije "jedan stari + dva nova" — **sva tri su prvi zivi test
novog modela.** Bilanca: prije 01.08. 24 jedinstvena picka 16W-8L (66,7%), ROI -2,3%;
od 01.08. 7 jedinstvenih 3W-4L (42,9%), ROI -35,6%.

### A. Tiketi nisu bili neovisni (nalaz zabiljezen, popravak ODBIJEN)

13 legova na tri tiketa, ali samo **10 razlicitih meceva**. Tiketi 01.08. i 03.08. dijele
Kopriva-Galarneau (W) i **Berrettini-Navone (L)**; tiketi 02.08. i 03.08. dijele
Draper-Atmane. **Berrettinijev poraz je sam ubio dva tiketa.** Uz to 12 od 13 legova je
Montreal — tri "neovisna" dnevna tiketa bila su jedan ulog na jedan turnir.
Uzrok: prosireni prozor na prekosutra + `ticket_builder` nema nikakvu provjeru je li mec
vec bio na ranijem tiketu. Pojava je starija (Shelton 28.07., De Minaur i Musetti 29.07.,
Fritz 31.07. — 7 meceva na po dva tiketa), ali su svi ti duplikati dobili pa se nije vidjelo.
**Korisnik odbio dedupe:** ponekad namjerno zeli izostaviti dobar mec, pa ne zeli automatiku
koja mu to oduzima. Nalaz ostaje zapisan radi buducih revizija.

### B. Model navede cap pa ga ne primijeni — TVRDI CLAMP (implementirano)

Skeniranje svih 102 hard analize na eksplicitne formulacije odstupanja dalo je 4 slucaja,
**tri u zadnja tri dana**:

| mec | model napisao | emitirao | ishod |
|---|---|---|---|
| Jodar-Musetti 01.08. | *"rule 16's cap of 62% … is technically triggered"* | 64% | W (analysis-only) |
| Van Assche-Droguet 02.08. | *"cap at 60% is nearly triggered but … moderate rather than full penalty"* | 63% | **L** |
| Fucsovics-Moutet 03.08. | *"Cap held at 60% per rule 12 — below 63% threshold"* | 63% | **L** |
| Landaluce-Mejia 04.08. | *"start at 64% (overwhelming rating), +1pp for style"* | 65% | **L** |

Dva su cista prekrsaja: Fucsovics (risk_notes doslovno kaze da je ispod praga za tiket, broj
je tocno na pragu) i Landaluce (pravilo 2 propisuje cap 64%, model ga uzeo kao POLAZISTE i
dodao +1pp scoutinga). Ishod te cetvorke 1W-3L naspram 25W-16L (61%) za ostale hard analize
— **n=4, P≈0,15, statisticki nista**; izmjena se ne oslanja na uzorak nego na to da model
krsi vlastito pravilo, dokumentirano njegovim rijecima.

**Mehanizam — strukturirano polje, NE parsiranje proze.** Prvi pokusaj (regex nad prozom)
dao je 26 "krsenja" od kojih je vecina bila puko SPOMINJANJE capa koji ne veze
("rule 13 cap does not trigger"). Zato model sada popunjava novo JSON polje
**`applied_caps`** (`[{"rule": "16", "cap": 62}]`) s capovima koje sam smatra vezujucima, a
`_enforce_stated_caps()` spusta confidence na najnizi od njih. Proza se i dalje skenira, ali
**samo za biljezenje** (`cap_prose_mismatch`) — nikad ne spusta broj.

**Simulacija na stvarnim tiketima:** Van Assche 63->60 i Fucsovics 63->60 ispadaju, cime
tiket od 02.08. ostaje s 2 noge i **uopce se ne sastavlja** (taj je tiket izgubio 50 EUR).
Jedini dobitak koji bi clamp izbacio (Jodar 64->62) bio je na analysis-only listi — dakle
na stvarnim tiketima **nijedan dobitnik nije kostao**.

**Uz to:** pravilo 2 (hard) i sekcija SCOUTING PROFILES sada izrijekom kazu da je cap STROP,
ne polaziste — nista (scouting, stil, uvjeti, svjezina) ne smije podici capirani pick iznad
njega. Prompt takodjer navodi da "nearly/technically triggered" znaci TRIGGERED.

**Otkriveno tijekom testiranja i popravljeno:** u prvom zivom testu model je pretjerao u
drugom smjeru — deklarirao rule 12 kao vezuci cap dok je u key_factors argumentirao da NE
veze. Prompt je pooštren: ako igdje pises da pravilo "does not trigger/bind/apply", to
pravilo NE SMIJE biti u `applied_caps`, jer pretjerano deklariranje tiho brise pickove koji
nikad nisu bili capirani. Ponovni zivi test potvrdio ispravak.

### C. Vrijeme se pocinje biljeziti + smije samo HLADITI (implementirano)

Dvije nezavisne auto-analize gubitaka (Berrettini i Fucsovics) predlozile su isto pravilo:
vlaga >85% usporava teren i pomaze grinderu protiv servera. **Nije se moglo provjeriti** —
`context_snapshot` nije sadrzavao nijedno weather polje (provjereni kljucevi svih 37 hard
snapshota), iako vrijeme od pocetka ulazi u prompt.

Pokusaj mjerenja iz teksta analiza dao je prividan signal (vrijeme kao argument ZA pick =
10W-14L, 42%, naspram 58% prosjeka na hardu), ali **23 od 24 takva meca su iz jednog kisnog
tjedna u Montrealu** — potpuno konfundirano. Nije izmjereno "vrijeme steti" nego "los tjedan
u Montrealu bio je kisan". Isti tip zamke kao "dugi odmor = penal" od 31.07., koji bi nas
kostao cetiri dobitnika. **Zato NIJE uvedeno nikakvo humidity pravilo.**

Ono sto ne trazi statistiku: ista vlaga (89-92%) u istom tjednu i gradu koristena je kao
argument **ZA** jedan pick (Van Assche — "sporiji, tezi teren odgovara njegovoj igri s
osnovne crte", izgubio) i kao odbaceni **rizik** protiv drugog (Berrettini, izgubio).
Varijabla koja argumentira u oba smjera u istom tjednu je narativ, ne dokaz.

**Izmjena 1 — `context_snapshot` v5:** + `weather_temp_c`, `weather_humidity`,
`weather_wind_kmh`, `weather_condition`, `weather_forecast_for`, `venue_shielded`
(dvorana/zatvoreni krov — prognoza tada ne opisuje uvjete igre, pa se ti mecevi pri mjerenju
moraju izdvojiti), plus `cap_enforced` i `cap_prose_mismatch` iz tocke B.
`run_daily` sada uz formatirani string cuva i sirovi dict (`weather_raw_cache`).
**Zastavica "mec je poceo kasnije od zakazanog" NIJE uvedena:** API-jev `timeGame` je uvijek
null, a `date` nosi ZAKAZANI termin — stvarni pocetak nemamo ni nakon meca. Biljezi se za
koji je termin prognoza vrijedila. (Korisnik: odgode su rijetke, mecevi uglavnom krecu na
vrijeme.)

**Izmjena 2 — asimetrija (korisnik odabrao opciju B):** vrijeme, vlaga, vjetar i kisa smiju
SPUSTITI pouzdanost, ali je nikad ne smiju PODICI, dok se ne skupi mjerljivi dokaz.
Obrazlozenje: cijela povijest projekta pokazuje da PRECJENJUJEMO, pa je asimetrija koja moze
samo hladiti siguran smjer, a lako se ukine kad podaci stignu. **Izuzeti su izmjerena
"court pace this event" i lokalna sesija (dan/noc) iz pravila 14** — to su mjereni, ne
prognozirani podaci, i zadrzavaju dvosmjernu upotrebu.

### D. Provjereno i NAMJERNO nedirano

- **Tezine** — n=7 razrijesenih pickova.
- **Underdog prag 28pp** — razrijesen tocno JEDAN novi underdog pick (Fucsovics @2.00, L),
  Baez @2.00 jos visi. Uz to hard sezona kaze `value_bet=True` 5W-4L ROI **+3,3%** naspram
  `value_bet=False` 14W-8L ROI **-15,1%** — dokaz ide U KORIST underdoga, ne protiv.
- **R32 / Masters pravilo** — R32 je 2W-4L, ali to je istih tih 6 meceva, konfundirano i s
  erom i s jednim jedinim turnirom.
- **Klizni pragovi** — Van Assche sugerira rizik (klizni prag dao modelu prostor za
  "moderate rather than full penalty" umjesto tvrde skale), ali n=1.
- **Kalibracija po confidenceu** (hard, n=45): 63% -> 42,9% (n=14), 64% -> 73,7% (n=19),
  65% -> 45,5% (n=11). Nemonotono, dakle sum na malom n — NIJE osnova za izmjenu. Ono sto
  ostaje je obrazac ponasanja: u zadnja 4 dana **35% svih hard analiza zavrsi na tocno 63%**
  (prag za ulaz na tiket), naspram 20,6% kroz cijelu hard sezonu — model marginalne meceve
  gura NA prag umjesto ISPOD njega. Clamp iz tocke B djeluje upravo na to.

### E. Vjetar dobio pravilo (bio jedina nepokrivena stavka izvornog dokumenta)

**Povod:** korisnik podsjetio da je `Tennis_Surface_Analysis.docx` bitan dokument koji model
mora imati na umu. Dokument je procitan u cijelosti (40.788 znakova, 8 poglavlja) i poglavlja
4 (Hard) i 8 (Konsolidirane preporuke) usporedjena red po red s aktualnim promptom.

**Pokriveno i potvrdjeno:** sub-speed (pravilo 14, uz IZMJERENU brzinu terena), toplina i
nocne sesije (14), tiebreak/decider kao nositelji signala (31.07.), indoor kao zasebno stanje
(9), 1-2 tjedna prilagodbe nakon promjene podloge (5), jednodimenzionalni specijalisti (14),
Bo5 smanjuje varijancu upseta (8), stilski matchupovi (scouting sekcija).

**Nepokriveno — VJETAR.** Podatak je od pocetka isao u prompt (`Wind: X km/h`), ali nijedno
pravilo nije reklo modelu sto znaci; jedini spomen bio je negativan, u pravilu 9 ("indoors
there is no wind"). Posljedica vidljiva u analizi Norrie-UGC (03.08., vjetar 15,7 km/h):
model je napisao samo *"wind adds randomness"*, bez smjera.

Dokument tvrdi smjer: *"wind penalises high-margin spin games and rewards flatter, more
controlled hitting"*, a isti mehanizam potvrdjuje obrnuto u indoor poglavlju — bez vjetra
najvise dobivaju precizni agresori i flat udarci, dok heavy-topspin igraci "who rely on
wind/heat to make the ball jump lose some of that weapon".

**Novo pravilo WIND** (zajednicki template, univerzalno — fizika je cross-surface):
<15 km/h zanemari; 15-25 km/h znacajno, rizik ako je NAS PICK spin/high-margin igrac ili
cisti defanzivac bez prvog udarca; >25 km/h jako, penal jaci + tolerancija na gresku
nadjacava cistu brzinu za OBA igraca. Stil se cita iz SCOUTING PROFILES; ako stil nije
utvrdjen, pravilo se NE primjenjuje umjesto da se nagadja. **Vrijedi ista asimetrija kao za
ostale uvjete: vjetar smije samo HLADITI** — ako je nas pick flat igrac, vjetar naprosto
nije rizik za njega, sto NIJE razlog da mu se broj digne. Pragovi su iz izvornog dokumenta i
opceg teniskog znanja, **ne iz naseg korpusa** — vjetar se od danas biljezi, pa je pravilo
kandidat za reviziju kad se bude moglo testirati.

### F. Scouting: budzet ±3pp sada skalira s pouzdanoscu profila

**Povod:** korisnik podsjetio da se `ATP_Player_Scouting top150` prati u Supabaseu i da ga
model treba koristiti. Provjera stanja: tablica ima **150 redaka** (High 10, Med-High 25,
Med 45, Med-Low 50, Low 16, Insufficient 4), gate izbacuje 20, ostaje 130 upotrebljivih.
Pokrivenost u stvarnim mecevima je dobra — od 69 hard analiza sa snapshotom **54 imaju profil
za OBA igraca**, samo 3 nemaju nijedan. Pipeline dakle radi.

**Otvoreni nalaz od 31.07. koji nikad nije strukturno rijesen:** tri profila koja su se
pokazala pogresnima — Van Assche, Halys, Majchrzak — bila su **sva tri Med-Low**, i sva tri
su sudjelovala u gubicima. Tada su ispravljena ta tri konkretna profila, ali Med-Low je i
dalje prolazio gate s punim ±3pp utjecaja kao i High profil. Med-Low je trecina tablice
(50 od 150), dakle nije rubni slucaj.

**Izmjena:** budzet sada skalira s vlastitom pouzdanoscu profila — High/Med-High puni ±3pp,
Med najvise ±2pp, **Med-Low asimetricno: smije podici SUMNJU u pick, ali se nikad ne smije
citirati kao potpora za njega**. Ako pick pociva samo na Med-Low profilu, taj dokaz ne
postoji. Gate je nediran (Low/Insufficient i dalje ispadaju uz eksplicitnu "no reliable
scouting" poruku) — ovo je gradacija unutar onoga sto prolazi, ne nova zabrana.

**Zivi test oba pravila** (vjetar 28 km/h, nas pick heavy-topspin s Med-Low profilom,
protivnik flat s High profilom): model je prepoznao prag >25 km/h, kaznio spin igraca,
razlikovao High od Med-Low profila i **sam** spustio confidence na 62% — ispod praga 63,
pick ispada. Clamp nije morao intervenirati jer je model dobrovoljno postovao vlastiti cap,
sto je i bio cilj izmjene B.

**Napomena:** korpus ima 45 razrijesenih hard analiza, dakle revalidacijski okidac (prag 30)
je prekoracen — vrijedi provjeriti javlja li se u dnevnom logu.

**Ishod:** novi test suite `test_cap_and_weather.py` (26 asercija: clamp spusta / ne dira
netaknuto / graceful bez polja / besmislene vrijednosti / poredak prema fair_odds / prozna
mreza samo upozorava / prompt markeri) — sve proslo. Prompt se formatira ispravno za sve tri
podloge (nova viticasta zagrada u JSON shemi provjerena). **Dva stvarna (ne-mock) API
poziva:** Landaluce-Mejia — model deklarirao capove, clamp okinuo 64->60, pick ispao;
kontrolni poziv potvrdio da clamp ne okida kad cap ne veze.

---

## 2026-08-02 — Klizni pragovi + underdogovi vraceni u igru

**Povod:** korisnik trazio analizu hard rezultata nakon poraza De Minaura i Sheltona, i
pitao zasto na tiketu nikad nema kvote preko 2.50.

**Stanje hard sezone (n=24):** 16W-8L (66.7%), flat ROI -2.3%. Trziste je iz kvota
ocekivalo 16.7 pobjeda (69.5%), model tvrdio 15.6 (65%), dobili smo 16 — **kalibracija je
odlicna**, ali prosjecna kvota 1.474 trazi 67.8% za nulu. Savrseno kalibriran model na tim
cijenama i dalje gubi: problem nije predikcija nego cijena.

### A. Pragovi su se "za dlaku" iskljucivali (3 od 3 zadnja SF poraza)

De Minaur (return 42.5% naspram praga 42%), Shelton (Tabilov return 41.8% naspram 40%),
Norrie ("jedva presao"). Model je tvrde brojke koristio kao prekidac: 42.5 > 42 znaci rizik
nestao, confidence natrag na 65%. Greska u pravilima napisanima 31.07.

**Popravak:** pragovi u pravilima 2b, 13 i 16 sada su KLIZNI. Presao za <2pp = slaba potvrda
(max +1pp confidence); 3-5pp = djelomicna; >5pp = puna. Pravilo 13 nosi izmjerenu skalu
(42.5% -> cap ostaje 60%, 43-45% -> 63%, >45% -> cap se dize) i primjer De Minaura.

### B. Zasto nikad nema kvote >2.50 — strukturni nalaz

Sezonska raspodjela: najveci segment gubi, najskuplji je najprofitabilniji.

| Kvota | Pickova | Rezultat | ROI |
|---|---|---|---|
| 1.30-1.60 | 101 | 59W-34L | **-10.2%** |
| 2.30-2.60 | 9 | 6W-2L | **+79.4%** |
| 2.60+ | 9 | 3W-5L | +7.4% |

Uzrok: `_score_combo` je bodovao edge samo do 20pp. Pick @2.50 uz conf 63 ima 23pp -> NULA
bonusa -> optimizator ga nikad ne bira. Nije bio zabranjen, samo nikad isplativ. Uz to u
uputama nije postojalo nijedno pravilo koje agentu kaze da SMIJE podrzati underdoga.

**Popravak 1 — granica ovisi o cijeni:** favoriti (<2.00) zadrzavaju 20pp, underdogovi
(>=2.00) dobivaju **28pp**. Ista brojka znaci razlicite tvrdnje: favorit @1.50 uz conf 70
tvrdi "ovo je siguran mec" (tu smo grijesili), underdog @2.50 uz conf 63 tvrdi samo "ovo je
blize izjednacenom nego cijena". Ucinak: 32 underdog picka ulaze u bodovanje (16W-15L,
ROI +15.5%), 4 ostaju izvan (ukljucujuci dokumentirani promasaj Collignon @2.82 uz conf 71).

**KOREKCIJA istog dana (korisnikova primjedba):** prag je prvo bio 30 kako bi prosao
Collignon @2.79 (28.2pp, dobio). Provjera je pokazala da razlika 28 vs 30 dira **tocno dva
picka u cijeloj sezoni** — taj Collignon (W) i Vacherot @2.78 (void). Pomicanje praga zbog
jednog povoljnog slucaja je upravo obrazac koji ovim paketom ispravljamo kod modela; uz to
granica postoji jer smo povijesno PRECJENJIVALI value, pa je popustanje rizican smjer koji
trazi pozitivan dokaz. Vraceno na **28**. Ilustrativno: isti igrac je i promasaj i pogodak —
Collignon @2.82 uz conf 71 izgubio, @2.79 uz conf 64 dobio, dva dana razmaka. Problem nije
bio igrac nego razina uvjerenja. (Ispravak: pick @2.79 je Collignon, ne Cerundolo.)

**OGRADA za prvu hard reviziju:** od 36 pickova >=2.00 u sezoni, **23 su na travi, 12 na
zemlji i samo 1 na hardu** (Tabilo @2.00). Nalaz o profitabilnosti visokih kvota je
grass/clay dokaz — za hard nemamo gotovo nista, a hard sada igramo.

**Popravak 2 — izricito pravilo** ("WHEN A BIG UNDERDOG IS A LEGITIMATE PICK"): velik edge
je dopusten samo uz DVIJE nezavisne mjerene kategorije (servis/return >=3pp, ucinak na
podlozi, forma prilagodjena kvaliteti), uz obavezno imenovanje obiju u 6. tocki key_factors.
Ako je jedini argument rejting ili predosjecaj — ostaje nelegitimno.

### C. Late-round nalaz potvrden na drugoj podlozi, uz korekciju

Rano (R16/R32) 7/9 = 78% naspram trzisnih 73% (nadmasujemo); zavrsnice 9/15 = 60% naspram
67% (zaostajemo) — isto kao 26.07. na clay+grass. ALI na hardu su i underdogovi u
zavrsnicama negativni (2W-2L, -7.5%), dok su na clayu bili +11.2%. Prompt nosi tu korekciju.
Nista deterministicko nije uvedeno: 63% volumena nam je u zavrsnicama.

### D. Provjereno i ODBACENO

- "Veliki server uvijek pobjeduje" — Shelton je imao 90% holda i izgubio od Tabila (78.9%).
- Broj stavki u analizi — nekad je 3 stavke znacilo 50% a 5 stavki 88%, ali otkad je format
  od 31.07. propisan na 6 polja svi pickovi imaju 6, pa signal vise ne razlikuje nista.
- Los Cabos 4W-4L vs Washington 12W-4L — n=8 na slabijem polju, ne gradi se nista na tome.

**Tezine NISU dirane** (n=24, kalibracija vec dobra).

---

## 2026-08-01 — Prosireni prozor na prekosutra + dj-transliteracija + limiti 6

**Povod:** korisnik uploadao 16 parova pod "Sutra", a na listic dosao samo jedan Montreal par.

**Dijagnoza — gate NIJE bio kriv.** 13 od 16 parova zapravo se igra **prekosutra**
(Montreal glavni zdrijeb po API-jevim podacima pocinje 03.08.; ono sto se 01.08. ondje
igralo su kvalifikacije). Pipeline je dohvacao samo danas+sutra pa ti mecevi nikad nisu ni
dohvaceni. Gate je usput dokazao vrijednost unije danas+sutra od 27.07.: korisnikova 3 para
uploadana pod "Danas" API vodi pod SUTRA, i unija ih je uhvatila.
Analysis-only je bio matematicki neizbjezan: 4 meca kroz gate, Fery veto maknuo Fritza
(Nakashima nas srusio 2x u Washingtonu), ostala 3 < min 4, kombinirana kvota 2.98 << 6.0.

**Izmjena 1 — prosireni prozor:** dohvaca se i prekosutra, ali SAMO uz "sutra" screenshot, i
za taj je dan gate UVIJEK aktivan (`always_gated_dates`). Bez tog uvjeta prekosutra bi prosao
nefiltriran (nema vlastiti screenshot slot) i povukao cijeli turnir u analizu. Screenshot se
sada cita PRIJE dohvata meceva jer o njemu ovisi hoce li se treci dan dohvatiti.
Verificirano na stvarnim podacima: kroz gate prolazi **19 umjesto 4** meca — tocno svih 19
parova sa screenshota, nista izvan njega (39 -> 19).

**Izmjena 2 — dj-transliteracija:** `_strip_diacritics` je pretvarao d u "d", a API pise
"dj" (Medjedovic, Djere) — par "Cerundolo vs Medjedovic" se nije poklapao. Dodano
preslikavanje slova koja NFKD ne rastavlja (d->dj, o, ss, ae, oe, l, th). Ista transliteracija
u `_norm_player_key` da isti igrac ne dobije dva kljuca. Provjereno: 0 postojecih redaka s d.

**Izmjena 3 — dnevni limiti po turniru 5 -> 6** (Masters/500/250); GS ostaje 7/6,
Challenger/Qualifying 0; analysis-only ostaje 12.

---

## 2026-07-31 (kasno) — Scouting prosiren na ATP top 150 + ispravci profila

**Audit — tri profila su bila kriva, i sva tri su sudjelovala u gubicima:**

- **Van Assche** (bio Med-Low, "needs a weapon; tough vs big power + servers"): opovrgnuto —
  osvojio Estoril 2026 pobijedivsi Rubleva 3-6 6-3 6-4, Carreno-Bustu, Gastona i Blockxa;
  ranking #78 -> #48.
- **Halys** (bio Med-Low, best "Hard, Grass, Indoor", tough "elite returners/movers"):
  opovrgnuto na brzoj zemlji u Kitzbuhelu — srusio TRI nasa picka u tjedan dana (Navone
  7-5 6-3, a Navone je elitni clay mover; Hanfmann; Bublik) i uzeo naslov. #83 -> #52.
- **Majchrzak**: pobijedio nas pick Tommy Paul 7-5 7-6(4) uz obostrani hold ~81%.

Sistemski nalaz: sva tri su bila **"Med-Low / partial data"**, sto PROLAZI prompt gate —
najslabiji profili su ulazili kao dokaz.

**Prosirenje na top 150:** dodano 50 profila (100 -> 150). Nista se ne izmislja: profili su
IZVEDENI iz mjerenih podataka (3-godisnji surface W-L, hold%, return points won, ace rate,
surface ELO). Kvalitativni opis dodan samo za 8 igraca s provjerenim izvorom (ATP Tour bio,
Wikipedia, LTA); gdje podatka nema, pise "cannot be determined". Stil se klasificira iz
brojki s pragovima kalibriranim na stvarni raspon (hold 67-93%, return 32-47%).
Sukobi se biljeze: Arthur Gea se u ATP bio-u opisuje kao "big serve", a mjereni hold mu je
75.7% uz 44.7% return — profil nosi CONFLICT zapis i uputu da se vjeruje izmjerenom.
Skripte: `scripts/build_scouting_150.py`, `scripts/export_scouting_excel.py`
(Excel `ATP_Player_Scouting top150.xlsx`, krug radi u oba smjera).

---

## 2026-07-31 — Kalibracija spašena od tihe korupcije + 4 nova izvora signala

**Povod:** korisnik tražio analizu Tommy Paul gubitka i obrazaca prvog hard tjedna. Usput
otkriven ozbiljan bug koji je mijenjao tumačenje svega ostalog.

### A. KRITIČNO: `analyzed_matches` je bio 70% korumpiran na hardu

`actual_winner` u 56 redaka nije bio nijedan od dvojice igrača u meču — npr.
"Kamil Majchrzak vs Tommy Paul" → `actual_winner = 'Quentin Halys'` (igrač s clay turnira).

**Uzrok:** API-jev fixture `id` NIJE stabilan — s vremenom se prenamjenjuje drugom meču.
Dokaz: `id=1216` je u našoj bazi Majchrzak-Paul (28.07.), a u API-ju danas pripada meču
Echargui-Lee (25.07.). Kako se koristio kao `on_conflict` ključ pri upsertu, reciklirani ID
je prepisao imena i predikciju NOVIM mečem, dok su `actual_winner`/`prediction_correct`
ostali od STAROG. Posljedica: hard kalibracija 70,5% neispravna (55/78), hard okidač
revalidacije brojao smeće, auto-feedback učio iz izmišljenih ishoda.

**Popravak:**
- `stable_match_key()` — ključ je sada `datum|igrac_a|igrac_b` (normalizirano, sortirano),
  ovisi samo o stvarnom identitetu meča i ne može se reciklirati. Otporan na zamjenu p1/p2.
- Sanity guard u `update_analyzed_match_result()`: pobjednik MORA biti jedan od dvojice
  igrača, inače se zapis odbija uz upozorenje umjesto da tiho iskrivi korpus.
- Migracija `scripts/migrate_analyzed_key.py`: obrisano 56 korumpiranih + 67 duplikata,
  286 ključeva prepisano. Korpus poslije: **140 razriješenih (clay 91 / grass 36 / hard 13)**.
- NAPOMENA: `ticket_matches` NIJE bio pogođen (koristi insert, ne upsert) — W/L i ROI su
  cijelo vrijeme bili točni.

### B. Obrasci prvog hard tjedna (12W-5L, flat ROI +1,9%)

U **svih 5 gubitaka** rejting je bio glavni pokretač, a upozorenje uredno zapisano u
`risk_notes` pa pregaženo. 4 od 5 bila su na 63-65% — ISPOD starog praga od 66% na kojem se
double-confirmation uopće aktivirao. To je bila prava rupa.

Provjerena i **opovrgnuta** lekcija iz auto-analize Lehecka gubitka ("dugi odmor = penal"):
igrači s 23-28 dana odmora išli su **4W-1L**. Da smo je ugradili, izbacili bismo 4 dobitnika.
Zaključak: auto-analize gubitaka pišu se na n=1 i sposobne su predložiti štetne izmjene.

**Zona kvota 1.43-1.90 (max 1/tiket) validirana:** u zoni 3W-3L (50%, ROI −13,3%), izvan
zone 9W-2L (82%, ROI +10,2%). Zadržana bez izmjene.

### C. Nova/izmijenjena pravila (prompt-razina, težine NETAKNUTE)

- **Pravilo 2 prepisano**: double-confirmation sada vrijedi od **63%** (ne 66%), i tri
  kategorije su strogo odvojene — ELO + ranking + surface record su **JEDNA** kategorija
  (model ih je razbijao na više "potvrda"); serve/return se broji tek od **≥3pp hold** ili
  **≥2pp return** (Mensikov 1,2pp return "edge" bio je šum). Jedna kategorija sama prolazi
  samo ako je golema (ELO ≥250 ili record gap ≥15pp), i tada max 64%.
- **Pravilo 15 RATING-vs-REALITY**: −4pp ako naš pick ima hard win-rate ≤50% (Brooksby) ili
  protivnik ≥70% (Gea 76,7%). Odbitak, ne veto.
- **Pravilo 16 CONVERGED SERVE**: kad su hold% unutar 3pp, servis se NEUTRALIZIRA kao
  potvrda i odluku preuzimaju vlastiti tiebreak/decider recordi; cap 62% ako pick ne vodi u
  oba. Namjerno NE capira sam po sebi — Norrie (konvergiran servis, ELO 284 + forma) dobio
  je 6-1 6-0 i mora proći. Dizajn testiran: hvata 4 od 5 gubitaka, gubi 1 od 12 dobitaka.

### D. key_factors standardiziran (5 fiksnih + 1 slobodna)

Uzrok varijacije: JSON predložak je doslovno pisao `["factor1","factor2","factor3"]`.
Izmjereno: analize s 3 stavke išle su **3W-3L (50%)**, s 5+ **9W-2L (82%)**.
Sada su polja 1-5 obavezna (Rating / Serve-return / Form vs opponent quality / Style matchup
/ Fatigue & conditions) uz obavezno "no data" kad podatka nema, a **6. je slobodna** —
korisnikov zahtjev da se ne izgubi agentov vlastiti uvid; izričito potiče i argumente
PROTIV vlastitog picka.

### E. Četiri nova signala u promptu

- **Vlastiti tiebreak record** (`_tiebreak_record`) — parsiran iz score stringova koje već
  imamo, 0 API poziva. Dosad je postojao samo međusobni H2H tiebreak, koji je na n=1 šum.
- **Deciding-set record** — postojao od 18.07. samo u snapshotu, sada ulazi u prompt.
- **Brzina terena** (`get_court_pace`) — udio setova u tiebreaku po turniru, iz rezultata
  sezone koje ionako dohvaćamo. Izmjereno: Washington 15,8% (fast), Los Cabos 10,9%
  (medium), Estoril clay 7,5% (slow). Zamjenjuje dosadašnju procjenu "po reputaciji" u
  pravilu 14.
- **Lokalno vrijeme + sesija** (`local_match_time`) — `timeGame` iz API-ja je UVIJEK null,
  pa je `context_snapshot.match_time` bio prazan otkad postoji (18.07.). Pravi izvor je puni
  UTC timestamp u polju `date`; pretvara se u lokalni sat turnira preko mape gradova.
  Korisnikov nalaz: meč koji nama počinje u 4 ujutro u Washingtonu je popodnevna sesija po
  suncu — vrijeme i sesija moraju se vezati na lokalni sat, ne naš.

`max_tokens` za analizu 1500 → 2600: u dry-runu je 1 od 5 analiza pala na odrezan JSON zbog
duljeg key_factors formata (odrezan odgovor = tiho preskočen meč).
`context_snapshot` v4: + local_time, session, court_pace_label, p1/p2_tiebreak_record.

---

## 2026-07-27 — Screenshot-isključivost: mečevi izvan screenshota se izbacuju prije analize

**Povod:** korisnik pitao je li moguće da se meč izvan njegovih uploadanih screenshot
kvota ipak provuče na analysis-only ili tiket. Provjera je pokazala da JEST — i to
uživo, ne teoretski: The Odds API je taj dan vratio 28 stvarnih tržišta za Washington/
Los Cabos, uključujući mečeve koje korisnik NIJE screenshotao, s cijenama koje se za
zajedničke mečeve razlikuju od SuperSporta (npr. Arnaldi-Musetti 2.65/1.47 na screenshotu
naspram 2.42/1.69 na Odds API-ju). Dosadašnja "zaštita" počivala je isključivo na sretnoj
okolnosti da The Odds API dotad nije imao tržišta za manje clay ATP 250 turnire —
pretpostavka koja se raspala na prvom većem hard turniru. Dodatno, `build_analysis_only_
ticket` nije ni provjeravao postoji li stvarna kvota (`_pick_odds` tiho vraća 1.50 kad
kvote nema), pa je isti mehanizam prije proizveo šest lažnih Washington kvalifikacijskih
pickova (vidi zapis od 26.07.).

**Pravilo:** ako je korisnik za dan D (danas ILI sutra) uploadao barem jedan screenshot
par, SAMO ti parovi tog dana smiju dalje u obradu — svi ostali mečevi tog dana se
izbacuju PRIJE ELO/kvota/vremena/Claude analize (ne samo prije selekcije na tiket), bez
obzira što o njima kaže The Odds API ili API-jeva round-oznaka. Dan bez ikakvog uploada
ostaje nepromijenjen (Odds API fallback kao dosad).

**Cross-day nijansa (korisnikov uvid):** Washington/Los Cabos večernji mečevi znaju po
satu ispasti u idući Zagreb kalendarski dan (SAD zapadna obala ~9-10h iza), pa API zna
meč koji je korisnik screenshotao pod "danas" označiti sutrašnjim datumom. Zato provjera
imena ide preko SPOJENOG (danas+sutra) skupa, dok je UKLJUČENOST pravila i dalje po
danu — isti par ne igra dvaput unutar ta dva dana (eliminacijski turnir), pa spajanje ne
nosi rizik krivog poklapanja.

**Implementacija:** `agent/run_daily.py` — nova `_gate_by_screenshot()`, pozvana odmah
nakon učitavanja screenshot kvota, prije `_infer_rounds`. `screenshot_today`/
`screenshot_tomorrow` sada odvojeni (prije su se odmah spajali). Testirano na stvarnim
podacima 27.-28.07.: filter je uživo izbacio 5 Los Cabos mečeva koje korisnik nije
screenshotao te sezone, bez utjecaja na 27 mečeva koje jest.

---

## 2026-07-26 (kasna večer) — Hard zona ublažena po ponovnom mjerenju + model_stamp u snapshotu

**Povod:** korisnik pitao stojim li i dalje iza potpune hard zabrane 1.43-1.60 nakon
Kitzbühela/Estorila. Ponovno mjerenje po erama (dedupe, flat ROI):

| Zona | Prije 11.07. (stari model) | Clay 11.-26.07. (novi model) |
|---|---|---|
| 1.43-1.60 | 17W-15L, −19.2% | 10W-4L, **+7.8%** |
| 1.61-1.90 | 22W-24L, −16.5% | 9W-4L, **+21.9%** |

**Zaključak:** mrtva zona je bila problem STAROG modela (bez conf floora, hot-handa,
Fery veta), ne kvote same. Zabrana iz 18.07. počivala je na korpusu stare ere.

**Izmjena (korisnik odobrio):** hard "1.43-1.60 zabranjeno + 1.61-1.90 max 1" →
**jedna oprezna zona 1.43-1.90, max 1 hard pick po tiketu** (isti oblik kao clay pravilo
koje je isporučilo 72% WR). `_hard_bands_ok` uklonjen iz `_selection_ok`;
`_hard_caution_zone_count` u `_find_best_combination`. Prompt pravilo 3 ažurirano (nosi
obje ere brojki + opis novog backstopa). Grass zabrana NAMJERNO ostaje (n=33, −20.3%,
nije ponovno mjerena — grass sezona gotova; revalidirati prije iduće trave). Nuspojava:
hard tiket je sada izvediv s JEDNIM underdogom >1.90 (test: 1.35/1.40/1.55/2.10 → 6.15),
pa rizik svakodnevnog analysis-only praktički nestaje. Revalidacija na ~30 hard pickova
(okidač aktivan). Oprez: novi uzorak zone je malen (n=14/13) i s claya.

**model_stamp (context_snapshot v3):** svaka analiza sada nosi `{weights_version,
rules_hash}` — verzija aktivnih težina + md5 hash surface pravila i templatea (mijenja se
automatski sa svakom izmjenom prompta, bez ručnog održavanja). Svrha: egzaktno rezanje
kalibracijskog korpusa po erama modela umjesto rekonstrukcije iz datuma revizija.

---

## 2026-07-26 (večer) — Kalibracija proradila (bug 0/421), hard pravila 13-14, ocjena v15

**Povod:** korisnik pitao zašto je "Confidence calibration" na Model Statistike prazan, tražio
ocjenu auto-generiranih clay težina v15 i pripremu hard modela za Washington/Los Cabos (27.07.).

**Nalaz 1 — kalibracija prazna zbog stvarnog buga, ne zbog praga:** korak 2b večernjeg
updatea (18.07.) čitao je pobjednika iz `/atp/fixtures`, ali taj endpoint NIKAD ne vraća
pobjednika — čisti je raspored (provjereno sirovim odgovorom: ključevi samo
id/date/roundId/playerXId/live). Rezultat: 0/421 analiza razriješeno, kalibracijska tablica
prazna, hard-revalidacijski okidač (30 hard pickova) slijep, walkover-fallback mrtav.
Dodatni nalaz: fixtures za PROŠLE dane IZBACUJU odigrane mečeve — isti mehanizam zbog kojeg
je Kitzbühel "nestao" iz feeda 25.07.

**Popravak:** novi izvor pobjednika `/atp/tournament/results/{seasonId}` tekuće sezone
(`get_current_season_results` u data_fetcheru; 2 API poziva po turniru). Zajednički helper
`_build_season_winner_lookup` (feedback_analyzer) pronalazi tournament_id kaskadno:
fixtures par-mapa → past-matches igrača s ranking liste (traži se TOČNO meč para: datum ±2
dana I prezime protivnika — širi prozor je hvatao susjedni turnir istog igrača). Lookup puni
postojeći `fixture_winner`, pa su korak 2b i walkover-fallback proradili bez daljnjih izmjena.
Backfill (`scripts/backfill_analyzed_results.py`): razriješeno 261/421 analiza (ostatak su
kvalifikacije kojih nema u results endpointu, challengeri izvan top-500 i Citi Open koji još
nije počeo). Kalibracijski korpus sada: n=223 — bin 63-65% pogađa 64.9% (dobro kalibrirano
nakon revizija), 66-69% → 73.1%, 70%+ → 90%.

**Nalaz 2 — ocjena clay v15 (auto-feedback, 7 analiza):** zadržan bez izmjena. Opravdano:
elo −2 (gubici s gapom 60-77 bodova tretiranim kao presudnim), fatigue +2 (umor zapisan pa
pregažen u 4 gubitka), serve_return +1 (Halys 3×). Dvije dokumentirane zamjerke: trajectory
−1 počiva na tome da hot-hand sada čuva deterministički Fery-veto (a taj je 25.07. zakazao
zbog feed-rupe — sada zakrpano A1 + ovim popravkom); h2h +1 dijelom citira halucinirani
"Van Assche 2023 Estoril win" iz pred-A2 analiza. Kontekst: clay 11.-26.07. = 39W-15L
(72.2%), flat ROI +14.6%; pravi tiketi 1W-8L (akumulator-matematika, korisnikova odluka).

**Nalaz 3 — hard pravila 13 i 14 (prompt, v14 težine NETAKNUTE do prvih hard podataka):**

- Pravilo 13 SERVE-DOMINANT OPPONENT CAP: protivnik hold ≥82% + naš return <40% → cap 60%
  (destilat tri Halys poraza: Navone @1.45, Hanfmann @1.55, Bublik @1.50).
- Pravilo 14 HARD SUB-SPEED: iz Tennis_Surface_Analysis.docx ("treating all hard courts
  identically is the most common modelling error") — brzi/spori hard mijenja vrijednost
  servisa vs returna; arhetip upozorenje za jednodimenzionalne igrače uz SCOUTING PROFILE.

Provjera usklađenosti s Word dokumentom: pravila 4, 5, 6, 7, 9 + v14 balans (elo 22 =
serve_return 22) već pokrivaju "balanced blend / ranking najpouzdaniji na hardu / vrućina /
indoor amplifikacija"; jedina stvarna rupa bila je sub-speed → pokrivena pravilom 14.

**Retro-provjera scoutinga (uveden 25.07. poslijepodne, prvi live run 27.07.):** profili bi
izravno označili 3 najskuplja gubitka — Navone (tough: "Big servers") vs Halysa, Rublev
(tough: "Counter-punchers who absorb pace") vs Van Asschea, Bublik ("Very streaky") vs
Halysa; s capom −3pp sva tri padaju ispod floora 63% i ispadaju iz selekcije.

---

## 2026-07-26 — Revizija po 8 korisnikovih nalaza: A (5 popravaka), B, C, D (struktura tiketa)

**Povod:** korisnik prijavio 8 točaka (neriješen rezultat, dvije sumnjive tvrdnje u analizama,
dvije hipoteze za provjeru, prijedlog nove varijable, promjena strukture tiketa). Sve je
provjereno kroz stvarne podatke prije bilo kakve izmjene; dvije hipoteze su potvrđene, jedna
opovrgnuta, tri tvrdnje o greškama potvrđene.

**Nalazi iz provjere (dokumentirano jer objašnjava SVE izmjene ispod):**

- **Bublik-Halys 25.07. nije razriješen** jer je Generali Open Kitzbühel NESTAO iz fixtures
  feeda (0 mečeva 22.-26.07.). Evening update gradi player ID-eve isključivo iz feeda → bez
  ID-eva odustaje prije nego išta pokuša. Estoril mečevi istog dana prošli normalno.
  Stvarni rezultat (past-matches): Halys 6-4 7-6(6). Upisan + generirana analiza gubitka.
- **Halys nas je srušio 3× u istom turniru** (23./24./25.07.) a Fery-veto nije upalio: ta
  tri dana bila su `analysis_only`, a `build_analysis_only_ticket` NIJE primjenjivao nijedan
  deterministički filter — ni veto, ni mrtve zone, ni conf floor. Vrijedilo je i za
  hipotetski "kad bih morao riskirati" tiket koji korisnik čita.
- **Rublev-Darderi (točka 2): potvrđeno.** Prompt je doslovno sadržavao `Luciano Darderi:
  2025 FW` (protivnik osvojio isti turnir novije) i `2024 R16: Tirante def. Rublev` (naš pick
  ispao rano zadnji put). Model je citirao samo "Rublev won this title in 2023". Nije
  halucinacija nego jednostrano citiranje dokaza koje je imao pred sobom.
- **Van Assche "2023 Estoril win" (točka 5): potvrđeno i gore.** Naša draw baza kaže
  `2023 R16: Davidovich Fokina def. Luca Van Assche` — dakle taj meč je IZGUBIO. Analiza je
  napisala da ga je dobio, a feedback model to eskalirao u "his 2023 Estoril win" (2023.
  Estoril je osvojio Ruud). Feedback prompt dotad nije imao NI draw podatke NI anti-
  halucinacijsko pravilo. Usput: Estoril draw ima samo 2022-2024, pa je
  `has_tournament_history` vraćao False svaki dan → puni re-fetch ~45 zapisa SVAKI run.
- **Shevchenko/Struff (točka 3): potvrđeno.** Tiket 19.07: `risk_notes` = "Shevchenko fresher
  (2 vs 13 rest days)" dok `key_factors` iste analize kaže "Struff's 13 days rest — fatigue
  factor favours Struff". Igrač s 2 dana odmora označen "svježijim". Ponovilo se i 20.07.
- **Točka 4 (oba igrača >120 ATP): hipoteza NIJE potvrđena.** oba ≤120: n=156, WR 63.5%,
  ROI -4.0% | jedan >120: n=44, 61.4%, -2.9% | **oba >120: n=19, 63.2%, +8.5%**. Kontrola
  prag 100 → +2.1%, prag 150 → -0.3%. Isti WR uz više kvote. Ništa nije mijenjano (korisnik
  potvrdio: "E - okej, necemo dirati nista").
- **Točka 6 (završnice): hipoteza POTVRĐENA.** QF/SF/F kvota ≤1.60: n=59, WR 66.1%,
  **ROI -10.2%** | kvota >1.60: n=21, WR 57.1%, **ROI +11.2%**. Finale je najgora runda
  (n=9, 55.6%, -27.4%). Razlika 21pp ROI-a.
- **Točka 7:** pronađen neiskorišten endpoint `/atp/player/titles/{id}` — karijerna finala
  po razini (osvojena + izgubljena), tj. koliko je finala igrao i koliko ih je zatvorio.

**Što je promijenjeno:**

**A1 — razrješavanje rezultata više ne ovisi o fixtures feedu.** `ticket_matches` dobiva
`player1_id`/`player2_id` (upisuju se pri kreiranju tiketa), a evening update koristi kaskadu
tiket → fixtures → **ATP ranking lista** (nova `df.find_player_id`, cache po procesu).
`save_ticket_matches` ima defenzivni fallback: ako stupci ne postoje, upisuje bez njih pa
spremanje tiketa nikad ne padne. Potreban ALTER TABLE (vidi schema.sql).

**A2 — feedback prompt ojačan:** dobiva draw povijest turnira + isto anti-halucinacijsko
pravilo kao analizni prompt, plus eksplicitnu uputu da `risk_notes` iz predikcije NISU
provjerena činjenica i da se proturječje s draw podacima mora prijaviti kao nalaz.

**A3 — pravilo uravnoteženog citiranja:** ako model citira turnirsku povijest u prilog svog
picka, mora prvo provjeriti istu povijest za protivnika i za vlastite nedavne neuspjehe tamo.
Uz konkretan dokumentirani primjer (Rublev/Darderi). Dodano i pravilo da se rezultat mora
čitati u ispravnom smjeru (primjer Van Assche R16).

**A4 — pravilo interne konzistentnosti:** `risk_notes` ne smiju proturječiti `key_factors`;
model mora prije vraćanja ponovno pročitati oba polja i provjeriti da ime, broj i smjer
("fresher", "better") pokazuju isto. Uz dokumentirani Shevchenko primjer.

**A5 — draw re-fetch throttle:** `has_tournament_history` više ne traži strogo prošlu sezonu
(neki turniri je u API-ju nemaju), nego bilo koju unutar 3 godine; ako su podaci stariji od
current_year-1, dopušta re-fetch **jednom tjedno** umjesto svaki dan.
`save_tournament_history` sada osvježava `fetched_at` pri svakom upsertu — bez toga throttle
nikad ne bi resetirao brojač (uhvaćeno testom).

**B — hipotetski tiket prolazi kroz `_selection_ok`.** Široka lista analiziranih mečeva
namjerno OSTAJE bez filtera (informativna), ali "kad bih morao riskirati" prijedlog sada
poštuje ista pravila kao pravi tiket. Ovo bi spriječilo trostruki Halys fade.

**C1 — karijerna finala u prompt** (`df.get_player_titles`, cache): ATP/Masters i Challenger
finala odigrana + postotak zatvaranja, uz uputu da je to podupirući faktor za QF/SF/F, ne
driver u ranim rundama.

**C2 — LATE-ROUND PRICING DISCIPLINE** (univerzalno, dokaz je cross-surface): od QF nadalje
ne napuhavati confidence heavy favoritu na temelju reputacije; dobro potkrijepljen underdog
u završnici je legitiman pick; finale je najveće-varijance runda. Uz izmjerene brojke i
eksplicitnu zaštitu da ovo NIJE poziv na slijepo favoriziranje underdoga.

**D — struktura tiketa ujednačena za sve podloge** (korisnikova odluka): **4-6 parova,
kombinirana kvota 6.0-40**. `SURFACE_TICKET_OVERRIDES` ispražnjen (clay 6.5-30 i hard max 6
ukinuti). Analysis-only ponašanje nepromijenjeno. **Napomena za buduću reviziju zapisana u
kodu:** pri našem stvarnom pogotku (~63%/pick) prag isplativosti je ~6.0 za 4 para, ~9.3 za
5 i ~14.6 za 6 parova — fiksni donji prag 6.0 znači da su tiketi s 5-6 parova pri dnu
raspona matematički nepovoljni (kandidat: min kvota koja skalira s brojem nogu).

**Ishod:** 48 novih testova (D, B, A1-A5, C1, C2) + regresija scouting i smoke suita + puni
dry-run. Jedan pravi bug uhvaćen vlastitim testom tijekom rada: A5 je prvo koristio
nepostojeći stupac `created_at` umjesto `fetched_at`.

---

## 2026-07-25 — Scouting profili (Excel) + surface-fizika destilat (Word) kao sekundarni izvor

**Povod:** korisnik priložio dva dokumenta: "ATP_Player_Scouting top100.xlsx" (100 igrača:
stil, prednosti/mane, matchupovi, uz pošten confidence sustav High→Insufficient i legendu
"analyst inference, NOT fresh research — validate before use") i "Tennis_Surface_Analysis.docx"
(fizika i taktika podloga, 30 navedenih izvora). Zatražio kritičku procjenu pa integraciju
kao SEKUNDARNI izvor istine za izjednačene mečeve.

**Procjena prije implementacije:** Word dokument neovisno POTVRĐUJE ~80% postojećih odluka
(surface ELO, indoor amplifikacija, serve težine po podlozi, tiebreak lutrija, altitude...)
— glavna stvarna rupa: model o stilu igrača zna samo ruku, a stilski matchup može pomaknuti
vjerojatnost za nekoliko pp uz isti rating (Harvard izvor u dokumentu). Excel: ~69/100
igrača upotrebljivo (Med+); 2026 tvrdnje konzistentne s NAŠIM podacima iz prve ruke (Fery
"Wimbledon run" = srušio nas 6×; Cobolli "breakout" = u našem vetu; Merida "clay craftsman"
= osvojio Umag protiv našeg picka). Za slavne igrače vrijednost je SIDRENJE (model čita
dogovorene činjenice umjesto vlastite memorije), za 2026 risere stvarna nova informacija.

**Što:**
- **Nova Supabase tablica `player_scouting`** (ključ: normalizirano ime; sadržaj: rank,
  stil, podloge, prednosti/mane, matchupovi, confidence, source_date). U schema.sql;
  postojeća instanca treba ručni CREATE TABLE (vidi upute korisniku).
- **`scripts/import_scouting.py`**: Excel → Supabase upsert; `--dry-run` mod; legende na
  dnu Excela automatski preskočene; ponovljivo za buduća osvježavanja.
- **`db.get_all_scouting()`**: jedan query po daily runu, graceful {} ako tablice nema.
- **`run_daily._find_scouting()`**: lookup po normaliziranom imenu + fuzzy fallback preko
  postojećeg `_name_match` (isti mehanizam kao screenshot kvote).
- **Prompt: nova sekcija "SCOUTING PROFILES (secondary evidence)"** sa strogim pravilima:
  max ±3pp utjecaja; tie-breaker za izjednačene mečeve; NIKAD ne nadjačava mjerene brojke;
  anti-double-counting (kvalitativni kontekst za interpretaciju brojki, ne dodatni dokaz);
  stilski matchup eksplicitno dozvoljen kao faktor uz trenutnu podlogu; **Low/Insufficient
  profili se NE ubacuju** — umjesto njih "No reliable scouting — do not fill from memory"
  (poštuje autorovu vlastitu legendu, sprječava da model rupu popuni halucinacijom).
- **Clay pravilo 11 (FAST-CLAY CONDITIONS)** — jedini destilat iz Word dokumenta koji nam
  je stvarno nedostajao: visinski/vrući clay (Madrid, Gstaad, Kitzbühel) pomiče ponašanje
  prema hard vrijednostima; veže se na postojeći Altitude kontekst. Ostatak dokumenta
  NAMJERNO nije prepisan u prompt (već pokriveno težinama/pravilima — izbjegnuto dvostruko
  brojanje istih dokaza).
- **context_snapshot v2**: + `p1/p2_scouting_confidence` — za koji mjesec mjerljivo je li
  scouting stvarno pomogao (WR sa scoutingom vs bez), isti standard kao za druge varijable.
- Scouting NEMA deterministic veto-moć (interpretacija, ne mjereni podaci) i NE ulazi u
  feedback petlju težina.

**Ishod:** 27 novih testova (parse 100/100 igrača, confidence gating, prompt pravila,
end-to-end mock s context_snapshot v2, fuzzy lookup) + regresijski smoke test svih
determinističkih filtera i prompt markera (sve prošlo) + end-to-end dry-run bez tablice
(graceful degradacija). **Čeka korisnika:** CREATE TABLE u Supabase + prvi import.

---

## 2026-07-20 — Korekcija praga: both-declining cap zategnut s "1/3 ili lošije" na strogo "0/3"

**Povod:** korisnik, gledajući stvarne ponedjeljkove (20.07.) ATP 250/500 prvokolaške
mečeve (Estoril, Kitzbühel), primijetio da bi mnogi parovi imali oba igrača na 1/3 u
zadnja 3 meča — brinuo se da će both-players-declining pravilo (jučer otvrdnuto u kod)
isključiti previše mečeva i onemogućiti sastavljanje tiketa. Predložio strožu granicu
(samo 0/3, ne "1/3 ili lošije").

**Provjera na stvarnim podacima PRIJE odluke:** od 14 main-tour mečeva 20.07., **6 (43%)**
palo bi na starom pragu — od toga samo 1 (Muller-Navone) stvarni 0/3-vs-0/3 slučaj, ostalih
5 su 1/3-vs-1/3 ili 0/3-vs-1/3 kombinacije. Dodatno: originalni dokumentirani dokaz koji je
uopće pokrenuo ovo pravilo (Butvilas-Huesler, clay rules v1) bio je baš 0/3-vs-0/3 — "1/3 ili
lošije" je bila NEPROVJERENA generalizacija u kodu, ne dokazan prag.

**Što:** `run_daily._is_declining()`: `sum(...) <= 1` → `sum(...) == 0`. Prompt-tekst
(grass rule 7, clay rule 3 — Claudeova vlastita procjena) NAMJERNO ostaje širi ("1/3 ili
lošije") — Claude i dalje smije biti oprezan kod 1/3-vs-1/3 kroz vlastiti confidence, samo
to više nije automatski tvrdi izbačaj iz tiketa. Kod i prompt sada namjerno NISU identični
(kod = dokazan slučaj, prompt = šira preporuka).

**Ishod:** ista provjera na istim 14 mečeva 20.07. nakon izmjene: samo 1/14 (7%) i dalje
pada (Muller-Navone, jedini dokazan tip slučaja) — pad s 43% na 7% isključenih. Novi
regresijski test (test_c_deterministic.py, 3b) direktno kodira ovaj scenarij (Van De
Zandschulp-Faria tip 1/3-vs-1/3 prolazi, Muller-Navone tip 0/3-vs-0/3 i dalje pada).
Regresija hard v1 + universal logging suita prošla.

---

## 2026-07-18 (osmi put) — Preporuke C, F, D iz stručnog komentara: otvrdnuta 2 pravila, kalibracijska tablica, hard okidač

**Povod:** korisnik pročitao stručni komentar + preporuke A-F iz dokumentacije sustava,
odlučio zadržati strukturu tiketa netaknutom (kvota/broj parova po podlozi ostaju kako jesu
— A i A-tipa promjene isključene), i zatražio preporuku što je odmah spremno za implementaciju.
Odabrano: C (otvrdnuti prompt-only pravila), F (kalibracijska tablica), D (hard okidač) —
odobreno "moze c f i d napravi".

**C — Both-players-declining cap i clay rest/fatigue differential otvrdnuti u kod:**
- Provjera koda PRIJE implementacije otkrila da je moja ranija tvrdnja ("sve tri podloge")
  bila netočna za drugo pravilo — ispravljeno prije pisanja koda:
  - **BOTH-PLAYERS-DECLINING CAP** (60% kad su oba igrača 1/3 ili lošija u zadnja 3 meča):
    postojao je u grass (rule 7) i clay (rule 3) promptu, NE u hardu. Logika je surface-
    neutralna (dva neizvjesna igrača = neizvjestan meč, bez obzira na podlogu) — hard
    pravila to i sama traže ("surface-independent, MUST be enforced from day one") — pa je
    `_both_declining_ok()` implementiran univerzalno, sve tri podloge, i tekst pravila
    dodan hardu (rule 12) za dokumentacijsku dosljednost.
  - **REST & FATIGUE DIFFERENTIAL** (−4pp, −6pp u Bo5, kad naš pick ima 2+ meča/7 dana I 2+
    manje dana odmora od protivnika): postojao je SAMO u clayu (rule 4), s obrazloženjem
    izričito vezanim uz clay ("rallies are the longest in tennis") — NIJE preneseno na
    grass/hard (nema dokaza), `_clay_fatigue_ok()` implementiran clay-only.
- `run_daily.py`: nove zastavice `p1/p2_declining` (iz `p1_form.get("matches")[:3]`, treba
  3+ odigrana meča) i `p1/p2_fatigue_disadvantage` (dani odmora preko novog `_rest_days()`
  helpera + `matches_7d`), postavljene po meču uz postojeće Fery-veto zastavice.
- `ticket_builder.py`: `_both_declining_ok()` (isključuje pick ako su oba igrača declining
  — 60% < 63% tiketni prag pa svejedno ne bi prošao, ovo samo jamči da eventualno
  preoptimistična procjena ne proturije) i `_clay_fatigue_ok()` (računa efektivni
  confidence umanjen za penal, zahtijeva da i tako umanjen i dalje bude ≥63%) — oba
  ožičena u `_selection_ok`.

**F — Kalibracijska tablica proširena na puni korpus, podijeljena po podlozi:**
- Otkriveno tijekom implementacije: kalibracijska tablica na "Model Statistike" stranici
  VEĆ je postojala, ali se gradila SAMO iz `ticket_matches` (uzak, selektirani uzorak —
  isti problem koji je evening update riješio za feedback petlju ranije danas, ali ova
  Streamlit tablica nikad nije ažurirana da prati tu promjenu).
- `database/supabase_client.py`: nova `get_resolved_analyzed_matches()` — čita puni
  `analyzed_matches` korpus gdje `prediction_correct` nije null.
- `pages/4_Model_Statistike.py`: kalibracijska sekcija prepisana da koristi taj korpus,
  PODIJELJENA PO PODLOZI (tabovi Sve/Clay/Grass/Hard) — izravan test je li prekalibracija
  (Nalaz 02) stvarno neovisna po podlozi, umjesto jedne kombinirane tablice koja to
  ne bi mogla pokazati. Osvježava se uživo pri svakom otvaranju stranice.

**D — Hard revalidacijski okidač:**
- `run_daily.py`, rano u `main()`: broji riješene hard picke u `analyzed_matches` (preko
  iste `get_resolved_analyzed_matches()`), javlja upozorenje u dnevnom logu čim prag 30
  bude dosegnut — umjesto oslanjanja da netko ručno primijeti.

**Ishod:** novi unit test suite (test_c_deterministic.py, 19 asercija) + F testiran
(uzorak trenutno n=0 jer se šire razrješavanje tek počelo puniti od danas — očekivano) +
regresija sva tri ranija test suita + end-to-end dry-run.

---

## 2026-07-18 (sedmi put) — Feedback model: Haiku → Sonnet, output_config effort=high

**Povod:** korisnik pitao, nakon prelaska "analysis" koraka na Sonnet, vrijedi li isto napraviti
i za večernji feedback job. Objašnjeno prije implementacije: evening posao ima dva Claude
poziva (analiza zašto smo izgubili konkretan meč, i prijedlog korekcije težina), oba tada
na Haiku, oba niskog volumena (max 5 loss-analiza + povremeni prijedlog težina tek nakon 5+
novih analiza) — pa je dodatni trošak trivijalan bez obzira na odluku. Očekivana dobit
procijenjena manjom nego kod "analysis" koraka (slobodno pisanje objašnjenja, ne kalibrirana
brojčana procjena), ali `_maybe_update_weights` izravno mijenja žive težine za sve buduće
predikcije — najveći utjecaj po pozivu u cijelom večernjem jobu. Korisnik odobrio: "moze da".

**Što:**
- `CLAUDE_MODELS["feedback"]`: `claude-haiku-4-5-20251001` → `claude-sonnet-4-6`.
- `feedback_analyzer.py` `_analyze_lost_match()`: `output_config={"effort":"high"}` dodan,
  `max_tokens` 700→1200 (margin).
- `feedback_analyzer.py` `_maybe_update_weights()`: `output_config={"effort":"high"}` dodan,
  `max_tokens` 500→900 (margin).
- `"analysis"`/`"ticket_writer"`/`"odds_extraction"` nisu dirani ovim krugom (već riješeni ili
  nepromijenjeni).

**Ishod:** mock test potvrđuje kwargs (model/effort/max_tokens) na `_analyze_lost_match`.
STVARNI (ne-mock) pozivi za OBA feedback poziva uspjeli — `_analyze_lost_match` vratio
strukturiranu analizu; `_maybe_update_weights` (DB slojevi monkeypatchani sa 6 sintetičkih
gubitaka, `save_new_weights` presretnut kao no-op da NIKAD ne dirne produkcijske težine)
proizveo koherentan, dobro obrazložen prijedlog korekcije (elo_ranking −3.0%, recent_form
+3.0%, s jasnim obrazloženjem po gubitku). Regresija sva tri ranija test suita (hard v1,
universal logging, sonnet analysis — potonji ažuriran jer je stara asercija "feedback ostaje
Haiku" sad zastarjela) prošla bez padova.

---

## 2026-07-18 (šesti put) — Analysis model: Haiku → Sonnet, output_config effort=high

**Povod:** korisnik primijetio da jezgru predikcije (pick/confidence/fair_odds po meču) radi
Haiku dok finalna holistička recenzija tiketa i write-up već koriste Sonnet — pitao je vrijedi
li podići i taj korak. Direktno povezano s nalazom iz istog dana (dokumentacijski pregled
sustava): precjenjivanje pouzdanosti (~7-16pp) otkriveno je NEOVISNO na sve tri podloge, što
sugerira svojstvo modela, ne podloge — jezgra predikcije je ujedno i najvažnija odluka u
cijelom pipelineu (sve nizvodno — filteri, kombinatorika — samo radi s brojkama koje ovaj
poziv već odluči).

**Što:**
- `CLAUDE_MODELS["analysis"]`: `claude-haiku-4-5-20251001` → `claude-sonnet-4-6` (config/model_config.py).
- `predictor.py` `analyze_match()`: dodan `output_config={"effort": "high"}` na Claude poziv,
  `max_tokens` podignut 900→1500 (margin). Korisnik izvorno tražio "high ili extra high" —
  `"xhigh"` je isproban prvo i odbijen od strane API-ja (400: "Supported levels: high, low,
  max, medium" — ovaj model nema xhigh razinu), pa je `"max"` privremeno postavljen kao
  najbliži ekvivalent, ali korisnik je eksplicitno tražio `"high"` umjesto `"max"` — to je
  finalna vrijednost.
- `"feedback"` (analiza gubitaka u feedback_analyzer.py) i `"ticket_writer"`/`"odds_extraction"`
  NISU dirani — ostaju kako jesu (feedback i dalje Haiku, ostala dva već Sonnet).
- Napomena: `CLAUDE_MODELS["analysis"]` dijeli se i s hipotetskim "kad bih baš morao riskirati"
  write-upom u `ticket_builder.py` (_generate_hypothetical_summary) — taj poziv automatski
  dobiva Sonnet kao model (bolji tekst), ali NE dobiva `effort=high` (nije dirano, ostaje
  default effort — ta odluka nije ono na što se korisnikov zahtjev odnosio).

**Ishod:** mock-testovi potvrđuju konfiguraciju i kwargs poziva; regresija starih test suita
(hard v1 + universal logging) prošla bez padova; STVARNI (ne-mock) API poziv s
`output_config={"effort":"high"}` uspio (7.4s, bez greške) — model je ispravno preskočio
namjerno oskudan testni fixture (5/7 kategorija N/A) umjesto da nagađa, dobar znak discipline
na visokom effortu. Puni end-to-end dry-run sa stvarnim podacima dana istog dana.

---

## 2026-07-18 (peti put) — 9 korisnikovih prijedloga: pregled + univerzalni fixevi + context logging

**Povod:** korisnik predložio 9 ideja za poboljšanje modela (doba dana, 3-set decider record,
ranking gap, ista nacionalnost, tiebreak favorit/outsider, brzina servisa, umor/motivacija
nakon velikog turnira, geografska greška "Molcan/Slovačka", turnirska povijest). Prije bilo
kakve implementacije napravljen je pregled po točkama kroz stvarni kod (ne pretpostavke) —
9 vs 9 kod: 1 je već potpuno implementiran (turnirska povijest, `tournament_history`), 1 je
odmah analizabilan iz postojećih podataka (tiebreak), 1 je jeftin prompt-fix (geo-greška),
1 je već testiran sa suprotnim zaključkom (ranking gap na clayu), 4 zahtijevaju novo
prikupljanje podataka prije analize (doba dana, decider record, nacionalnost, prethodni
turnir), 1 nije dostupan u trenutnom API-ju (brzina servisa km/h — nijedan endpoint koji
koristimo to ne vraća, ni live ni post-match).

**Što (korisnik odobrio cijeli paket, "univerzalno za sve podloge"):**
- **Anti-halucinacijski fix (univerzalan, shared prompt template):** nova STRICT
  ANTI-HALLUCINATION bullet zabranjuje izmišljanje geografskih/nacionalnih tvrdnji izvan
  doslovnog Country polja (npr. "susjedna država", "domaći navijači preko granice").
  Root cause NIJE bug u kodu — nema tablice granica nigdje — nego LLM slobodna asocijacija
  (Claude je u analizi tvrdio da Slovačka graniči s Hrvatskom radi "home crowd" narativa;
  ne graniči). Isti princip kao postojeća zabrana izmišljanja "title defence" (linija 131-133).
- **HOME-CROWD pravilo — parity gap otkriven i popravljen:** pravilo je već bilo izvedeno iz
  cross-surface analize (31 meč, sve podloge), ali tekst je postojao SAMO u clay promptu.
  Propagirano identično u grass i hard pravila (ista evidencija, ista formula −3pp/ispod 63%).
- **RANKING-GAP DEFLATION — grass dobiva, hard namjerno NE:** grass dobiva isti princip kao
  clay (ranking odražava SVE podloge, manje pouzdan od surface-specific ELO na specijaliziranim
  podlogama), ali iskreno označeno kao "provisional" — nema grass-specifičnih dokumentiranih
  gubitaka kao kod claya (Darderi/Khachanov/Faria). Hard NAMJERNO ne dobiva ovo pravilo — hard
  već ima suprotan, dokazan zaključak (rule 7 RANKING RELIABILITY: na hardu je ranking/ELO
  gap legitimno pouzdaniji jer je podloga neutralna) — dodavanje deflacije bilo bi
  kontradiktorno vlastitom dokazu.
- **context_snapshot logging (nova JSONB kolona, `analyzed_matches`, univerzalno sve podloge):**
  počinje se bilježiti dob, nacionalnost, vrijeme meča (već se dohvaćaju uživo, sad se i
  spremaju), plus dvije NOVE izvedene varijable — `decider_record` (Bo3 2-1 win/loss tally iz
  zadnjih odigranih mečeva, Bo5 namjerno izostavljen jer se ne može razlikovati od 3-0 sweepa
  bez podatka o formatu) i `previous_tournament_level` (tier igračevog zadnjeg odigranog
  turnira, preko novog `get_tournament_tier()` wrappera, cache-irano). Sve NE ulazi u prompt
  niti utječe na pick/confidence — čisto bilježenje dok se ne skupi uzorak za analizu.
  `context_version: 1` u JSON-u radi budućih izmjena sheme.
- **Analiza #5 (tiebreak favorit/outsider) — odmah izvedena iz postojećih podataka:**
  71 od 229 resolved ticket_matches sadrži tiebreak set. Favoriti (kvota ≤1.70) u tim mečevima:
  60.7% WR (n=61) — gotovo identično njihovom baznom WR (63.1%, n=160), nema odstupanja.
  Outsideri (kvota ≥2.00): 75.0% WR ali n=4 — statistički beznačajno, NE citirati kao nalaz.
  Zaključak: trenutno nema iskoristivog signala; treba čekati veći uzorak, posebno u
  outsider+tiebreak kutu.

**Ishod:** 27 novih unit-testova (anti-halucinacijski tekst, HOME-CROWD/ranking-gap parity,
`get_tournament_tier`, `_decider_record`/`_previous_tournament_level`, `context_snapshot`
end-to-end s mockiranim Claude odgovorom) + regresija starih 18 hard-revizijskih testova
(svi prošli) + end-to-end dry-run. **Korisnička akcija potrebna:** `context_snapshot` kolona
dodana u `schema.sql` za buduće instalacije, ali postojeća Supabase tablica treba ručni
`ALTER TABLE analyzed_matches ADD COLUMN IF NOT EXISTS context_snapshot JSONB DEFAULT '{}'::jsonb;`
u SQL Editoru prije nego se novi podaci počnu stvarno spremati.

---

## 2026-07-18 (četvrti put) — Cross-surface parity: clay hot-hand popravak + grass dead-zone + clay GS

**Povod:** korisnik pitao koja su od hard-revizijskih pravila zapravo univerzalna, ne samo
hard-specifična. Provjera koda + korpusa otkrila je tri nedosljednosti:

1. **Clay hot-hand pravilo je imalo ISTU grešku koju smo tog jutra popravili na hardu** —
   "3+ pobjede u turniru → veto" i dalje živi u clay promptu (rule 2), a to se okida na
   SVAKI meč od SF-a nadalje (3+ pobjede = SF). Za razliku od hardovog builder-level veta,
   ovo je bio samo prompt-savjet (manje opasno, ali ista logička greška), i clay se **igra
   upravo sada** (finala).
2. **Grass nema NIKAKVU zaštitu od mrtve zone kvota 1.43-1.60**, unatoč najjačem dokazu od
   sve tri podloge (n=33, 52% WR, ROI -20.3% dedupe) — jače nego evidencija koja je
   opravdala potpunu zabranu na hardu (koji ima 0 stvarnih pickova).
3. **GS prag 65% je stavljen na hard (bez dokaza)**, ali dokaz da GS podbacuje postoji na
   **clayu** (Roland Garros 54% vs ne-GS 67%), NE na grassu (Wimbledon 61% == ne-GS 61%,
   nema razlike) — pravilo je bilo na krivoj podlozi.

**Što (potvrdio korisnik — implementirati sve tri):**
- **Clay hot-hand pravilo prepisano** (isti pristup kao hard): "3+ pobjede" trigger
  zamijenjen s ciljanim uvjetom — protivnik mora biti (a) niže rangiran/slabiji clay ELO
  od našeg picka, (b) pobijedio SEEDANOG/više rangiranog igrača ovaj tjedan (pravi upset),
  i (c) naš pick je samo marginalni favorit. Dva favorita koja su normalno napredovala do
  SF/F = normalan meč, bez auto-capa.
- **Grass dead-zone ban** (`_grass_bands_ok`, nova): kvota 1.43-1.60 na grassu nikad ne
  ulazi na tiket — identičan mehanizam kao hard (`_hard_bands_ok`), ista granica.
- **Clay GS prag** (`_clay_gs_conf_ok`, nova): na clay Grand Slamu (Roland Garros) pick
  treba >=65% confidence — identičan mehanizam kao hard GS prag, primijenjen tamo gdje
  dokaz stvarno stoji. Grass GS NE dobiva ovaj prag (nema dokaza za razliku GS/ne-GS).
- Sve novo je ožičeno u `_selection_ok` (zajednički filter za sve kandidatske liste tiketa).

**Ishod:** 18 unit-testova (novi: grass dead-zone 6 scenarija, clay GS 5 scenarija, clay
prompt-tekst provjera 4 asercije) + end-to-end dry-run. Fery-veto je provjeren kao već
univerzalan (bez izmjene, `_opponent_beat_us` nema surface-provjeru).

---

## 2026-07-18 (treći put) — Fery-veto: prag 1→2 poraza, prozor 21→14 dana

**Povod:** korisnik primijetio da je Fery-veto možda prestrog — jedan poraz od nekog igrača
u turniru odmah ga trajno vetira, iako naši pickovi i onako pogađaju samo ~60% vremena
(znači i ISPRAVAN pick gubi ~40% vremena zbog normalne varijance). Jedan poraz nije pouzdan
dokaz da je taj igrač "naš problem" — dva poraza od istog igrača u istom turniru jest.

**Što (potvrdio korisnik):**
- `get_recent_lost_matches`: prozor 21→**14 dana** (i dalje pokriva puno trajanje Grand
  Slama; ATP 250/500 turniri traju ~7 dana pa je i 14 s viškom).
- `run_daily` Fery-veto logika: `beaten_us` se sada gradi preko `Counter`-a po
  (pobjednik, turnir) i u veto ulaze samo igrači sa **2+ poraza** u istom turniru
  (prije: bilo koji 1 poraz).
- `_opponent_beat_us` (ticket_builder) komentar ažuriran; sama logika nepromijenjena —
  i dalje čita p1_beat_us/p2_beat_us zastavice, samo su te zastavice sada strože postavljene.

**Ishod (stvarna provjera na Supabase, 18.07.):** stara logika (1 poraz/21 dan) vraćala je
**27 igrača** u vetu; nova logika (2 poraza/14 dana) vraća **3 igrača** (Fery, Cobolli,
Dimitrov — svi doista 2+ poraza na istom Wimbledonu). Pravi ponavljači ostaju uhvaćeni,
igrači koji su nas pobijedili samo jednom (moguća slučajnost) više se ne blokiraju. 11
unit-testova (čista logika brojanja + usporedba starog/novog praga) + end-to-end dry-run.

---

## 2026-07-18 (kasnije) — Korekcija hard revizije: ukinut duplikat + hot-hand win-count veto

**Povod:** korisnik uočio dvije greške u istodnevnoj hard reviziji (dolje):
1. **Duplikat pravilo** izbacivalo dobre mečeve — tiket legitimno pokriva danas+sutra i isti
   dobar meč se SMIJE ponoviti sljedeći dan. Ne želi to.
2. **Hot-hand veto po BROJU pobjeda je logički pogrešan**: do QF-a SVI igrači imaju 2+ pobjede
   (R32→R16→QF), do finala 4 — prag "2+ pobjede" okinuo bi veto na svaki meč završnice i
   onemogućio tiket. Broj pobjeda mjeri napredovanje, ne "vrući nalet". (Čak i motivirajući
   slučaj Merida vs Džumhur bio je FINALE — oba finalista imaju ~4 pobjede, veto ih ne razlikuje.)

**Što (potvrdio korisnik — opcija "ciljano na iznenađenja"):**
- **Duplikat pravilo UKINUTO** (`run_daily`) — vraćeno na staro, isti meč smije na uzastopne tikete.
- **Deterministički hard hot-hand veto UKINUT** (`_hard_hot_hand_ok` obrisan iz ticket_buildera;
  uklonjene i p1/p2_tourn_wins + elo/hold zastavice iz run_daily koje su ga hranile).
- **HARD RULES v1 pravilo 1 prepisano** iz "HOT-HAND VETO (2+ pobjede → skip)" u
  **"HOT-HAND CAUTION"** ciljano na PRAVI upset nalet: oprez/skip SAMO kad je protivnik
  (a) jasno niže rangiran/slabiji ELO od našeg picka, (b) pobijedio SEEDED/više rangiranog
  igrača ovaj tjedan, i (c) naš pick je tek marginalni favorit. Dva legitimna favorita u
  finalu koji su normalno napredovali = normalan meč, ne auto-skip.
- **Fery-veto OSTAJE** (`_opponent_beat_us`) — jedini deterministički hot-hand backstop,
  temeljen na STVARNOM porazu (igrač koji nas je već srušio u istom turniru), ne na brojanju.

**Ishod:** 34 unit-testa (ažurirani: hot-hand win-count veto uklonjen, potvrđeno da finalist
s 4W više ne pada automatski) + end-to-end dry-run. Sve ostale hard promjene (dead-zone ban,
mid-zona, GS 65, težine v14, evening→analyzed_matches, surface-switch) ostaju netaknute.

---

## 2026-07-18 — HARD REVIZIJA: pravila v1 + težine + selekcijska disciplina (PRIJE prvog hard picka)

**Povod:** potpuna revizija grass+clay korpusa po korisnikovoj metodologiji ("Prompt za
poboljšanje modela"), kao priprema za hard sezonu (Washington 27.07. → US Open). Korpus:
**187 unikatnih razriješenih pickova** (grass 84W-54L 61%, clay 29W-20L 59%), **33 prava
tiketa 2W-31L (ROI ≈ -28%)**, single-pick ROI grass -6.4% / clay -9.4%. Hard: **0 pickova
ikad** — v9 težine nikad testirane.

**Glavni nalazi (dedupe, isti meč na 2 tiketa brojan jednom):**
- Model zarađuje SAMO na ekstremima: teški favoriti ≤1.20 (93% grass, +3.1% ROI) i value
  underdozi >2.30 (7W-7L, +28% ROI). Sredina sustavno gubi: **1.43-1.60 najgori band
  (50% WR, ROI -24%)**, 1.91-2.30 41% WR.
- **Hot-hand fade = #1 uzrok gubitaka cross-surface**: Fery nas srušio 6× u 3 tjedna;
  sva 3 clay poraza POSLIJE revizije 11.07. imala su "opponent in run / home" u risk_notes
  — pravila su rizik registrirala ali ga NISU provodila.
- Kalibracija: deklarirani conf 63-70% vraća 55-60% (optimizam ~+7pp).
- Akumulator matematika: uz naše WR-ove **nijedan band nema EV ≥ 1.0 na kombiniranoj 6.5+**
  (najbolji ≤1.20: EV 0.70-0.83). Korisnikova odluka: struktura OSTAJE 6.5-40, hard 4-6 parova.
- GS podbacuje vs ATP 250 (clay 54% vs 67%); 42 duplikata = isti poraz rušio 2 tiketa;
  9/31 tiketa palo na točno 1 promašaju; `analyzed_matches` 419/419 bez ishoda.
- Clay post-revizija 11.07.: **8W-3L (73%), +5.9% ROI** — prvi pozitivan period (n=11, oprez).

**Što (sve implementirano 18.07., aktivno od sljedećeg runa):**
- **HARD RULES v1** u predictor promptu (10 pravila): hot-hand VETO kao mandatory skip
  (elite iznimka hard ELO ≥1900 / hold ≥88%), dvostruka potvrda za 66%+ (a/b/c hard
  kategorije), marginal-favourite reality check (1.43-1.60), TB-lutrija cap 62 (oba hold
  ≥85%), **surface-switch penalty** (clay SF/F u zadnjih 7 dana → -3pp prva 2 hard turnira;
  svježi hard specijalist → plus), heat/retirement guard (retirement zadnjih 14 dana ili
  injury news → skip), ranking-reliability (na hardu ELO/ranking legitiman uz 1 potvrdu),
  US Open prag 65%, indoor amplifikacija servisa, confidence spread honesty.
- **Ticket builder (deterministička PROVEDBA, ne samo prompt):**
  - hard dead-zone **1.43-1.60 = zabranjen na tiketu** (`_hard_bands_ok`);
  - hard mid-zona 1.61-1.90 **max 1 po tiketu** (`_hard_mid_zone_count`);
  - hard GS pick traži **conf ≥65** (`_hard_gs_conf_ok`);
  - conf floor 63 + value-override (58/12pp/max 2) **prošireni na hard**;
  - **FERY VETO (sve podloge)**: pick protiv igrača koji je nama srušio pick u istom
    turniru zadnjih 21 dan = automatski isključen (`_opponent_beat_us`; zastavice
    p1/p2_beat_us postavlja run_daily iz `ticket_matches` gubitaka).
  - **DETERMINISTIČKI HOT-HAND VETO (hard)**: protivnik s 2+ pobjede u OVOM turniru →
    pick isključen iz selekcije, osim elite iznimke (pick hard ELO ≥1900 ili hold ≥88%)
    (`_hard_hot_hand_ok`; p1/p2_tourn_wins + elite podaci iz run_daily). Dokaz potrebe iz
    dry-runa 18.07.: Haiku dao 64% Meridi protiv Džumhura na 4W/0L runu, reviewer pick
    izbacio, ali je kvota-guard (6.5 min) poništio reviewera i vratio original — prompt i
    reviewer registriraju, samo builder-veto garantirano PROVODI.
- **Duplikat pravilo (sve podloge, run_daily):** meč koji je već na jučerašnjem PRAVOM
  tiketu (ne analysis-only) ne ulazi u današnji pool — isti meč nikad na 2 tiketa.
- **Struktura (korisnikova odluka):** hard kombinirana OSTAJE 6.5-40, **4-6 parova**
  (`SURFACE_TICKET_OVERRIDES["hard"]`; "hard" substring hvata i Indoor Hard).
- **Težine hard v14** (Supabase, aktivne): elo 22, serve 22, **surface 20→17** (hard
  najmanje surface-specifičan), form 17→16, **fatigue 11→13** (US vrućina, 9 voidova u
  korpusu), h2h 4, **trajectory 4→6** (hot-hand lekcija). PROVIZORNE — prva kalibracija
  nakon Washington/Montreal tjedana.
- **Evening update sada upisuje ishode u `analyzed_matches`** (zadnjih 8 dana, 0 dodatnih
  API poziva — reuse fixture_winner lookupa): širi korpus za buduće revizije umjesto samo
  selektiranih tiket pickova.
- **Indoor Hard:** potvrđeno — isti hard model/težine (surface match "hard" substring),
  odvojeno praćenje u Loss Analysis ostaje.

**Ograde (protiv overfittinga):** hard n=0 — SVI pragovi (1900/88%, bandovi, 65 GS) su
prijenos s grass/clay i početni; >2.30 value nalaz je n=14 (ne širiti value cap); post-
revizija clay +5.9% je n=11. Prva hard revalidacija: nakon Washington/Los Cabos/Montreal.

**Ishod:** 34 unit-testa + end-to-end dry-run. Prati se.

---

## 2026-07-18 — Poklapanje inicijala kladionice ("Juan M." = "Juan Manuel")

**Povod:** daily tiket 18.07. sve kvote povukao točno OSIM Collignona (1.50 fallback umjesto
1.65). Izmjereno: Collignonovo ime se savršeno poklopilo, ali `find_match_odds` traži da se
poklope OBA igrača, a **protivnik Cerundolo nije** — kladionica je skratila srednje ime:
API "Juan Manuel Cerundolo" (3 riječi) vs screenshot "Cerundolo Juan M." ("Manuel" → "M.").
Zbog toga cijeli par propao → Collignon dobio fallback 1.50.

**Zašto Fix 2 (17.07.) to nije uhvatio:** Fix 2 je hvatao PODSKUP (screenshot ima manje
riječi, sve sadržane). Ovdje "m." ≠ "manuel" — to je INICIJAL, ne podskup.

**Što (`data_fetcher._name_match` + novi `_tokens_covered`):**
- Tokeni se čiste od točaka ("m." → "m").
- Nova pokrivenost s inicijalima: svaki token kraćeg imena mora imati jedinstven par u dužem
  — jednak ILI inicijal-prefiks ("m" ~ "manuel"). Zamjenjuje raniji čisti podskup-rule
  (podskup je sad poseban slučaj s egzaktnim poklapanjem). Prag >=2 poravnate riječi.

**Sigurnost (provjereno testovima):** braća Cerundolo se NE miješaju u stvarnom smjeru
usporedbe (API "Francisco Cerundolo" vs screenshot "Cerundolo Juan M." → False, jer nema
"juan"). Isto-prezime preko postojećeg pravila ostaje kakvo je bilo; find_match_odds ionako
traži poklapanje OBA igrača.

**Ishod:** 14 unit-testova (Cerundolo/FAA inicijali + braća-negativni + regresija Merida/
Burruchaga/Tsitsipas/Dedura) + stvarna provjera: Collignon–Cerundolo sada vraća 1.65.

---

## 2026-07-17 — Otpornost API-ja (retry) + poklapanje skraćenih imena kladionice

**Povod:** jutarnji daily run 17.07. pao je nakon 38s bez emaila. Log: `405 Client Error`
na `/atp/fixtures/2026-07-17` (prvi i kritični poziv) → 0 mečeva → tihi izlaz. Ponovni
(popodnevni) run onda je izbacio čudan analysis-only: odigrani/live mečevi u prikazu i
kvote 1.50 na većini pickova. Sve dijagnosticirano na stvarnim podacima.

**Uzroci (oba postojeća, nevezana uz izmjene od 16.07.):**
1. **Prolazni ispad API-ja rušio je cijeli run.** `_get` je ponavljao pokušaj SAMO na 429
   (rate limit); na 405/5xx je odmah vraćao None. 405 je bio kratkotrajni RapidAPI blip
   (isti endpoint vraća 200 par sekundi kasnije), ali je oborio dohvat mečeva.
2. **Skraćeno ime kladionice se nije poklapalo.** API "Daniel Merida Aguilar" (3 riječi) vs
   screenshot "Merida Daniel" (2 riječi) — `_name_match` je znao obrnut redoslijed i
   višerječna prezimena istog broja riječi, ali ne i podskup → Meridina kvota (1.55) se
   nije našla → fallback 1.50 → meč izgubi odds_available.

**Što (Fix 1 + Fix 2; Fix 3 svjesno odgođen):**
- **Fix 1 — retry na prolazne greške (`data_fetcher._get`):** 405/500/502/503/504 i mrežni
  blipovi (ConnectionError/Timeout) sada se ponavljaju do 3× uz 3s pauzu. Trajne greške
  (401 ključ, 403 kvota, 404 ne postoji) NAMJERNO fail-fast (bez retryja). Da je ovo
  postojalo, jutrošnji run bi preživio 405.
- **Fix 2 — podskup imena (`data_fetcher._name_match`):** ako su sve riječi kraćeg imena
  sadržane u dužem i dijele >=2 riječi → isti igrač. Prag >=2 sprječava lažno poklapanje.
  Postojeće prezime-pravilo (aw[-1]==bw[-1]) nepromijenjeno.

**Napomena — Problem 1 (odigrani/live mečevi u analizi) NIJE riješen ovdje:** uzrok je što
tennis API kasni (odigrane mečeve još vodi `match_winner=None, live=None` → naš filter ih
vidi kao `scheduled`). Grize samo kod popodnevnog re-runa. Korisnikovo rješenje (Fix 3:
"uzmi samo mečeve koji su na kvote-screenshotu") svjesno odgođeno — vidi [[daily-ticket-workflow]].
Fix 1 neizravno gasi korijen: ako jutarnji run preživi, nema potrebe za popodnevnim re-runom.

**Ishod:** 15 unit-testova (retry: 405→200, 5xx→200, 405×3 odustaje, 404/403 fail-fast,
ConnectionError retry; name-match: Merida podskup + negativni) + stvarna provjera da
Burruchaga–Merida sada vraća 1.55.

---

## 2026-07-16 — Screenshot = izvor istine za glavni ždrijeb + Q-tag korekcija runde

**Povod:** nastavak istrage praznog tiketa 16.07. Nakon QF fixa (dolje), Gstaad/Båstad QF
prolaze, ali **Umag i dalje ispada** — iz drugog razloga: API je Umagova četvrtfinala
(16.07.) vratio kao `roundId=9 → Q2` (kvalifikacije), iako je to glavni ždrijeb (potvrđeno
u korisnikovom screenshotu ždrijeba, kolona ČETVRTFINALE). Krivi Q2 tag radio je dvije
štete: (1) quali-guard ga izbacuje sa selekcije, (2) analiza ga dobiva kao "Round: Q2"
(round_id 9 nije u `_round_context` mapi 1–7 → fallback ispiše doslovno "Q2"), pa bi agent
QF analizirao kao kvalifikacije — točno zagađenje round-signala koji inače koristi ispravno.

**Dizajn (potvrdio korisnik — A + B1):** korisnik svaki dan screenshota SVOJE mečeve
(danas + sutra) u "kvote screenshot", a kvalifikacije prije turnira NIKAD ne screenshota,
ne stavlja na Streamlit niti pokreće daily. Zato je prisutnost screenshot kvote pouzdan,
determinístički dokaz da meč **nije** kvalifikacija.

**Što:**
- **A — selekcija (`ticket_builder._is_main_tour`):** ako meč ima screenshot kvotu
  (`has_screenshot_odds`), propušta se bez obzira na API round-tag. Namjerno IZA
  level-provjere: screenshot NE progura Challenger/ITF/Future (to je policy isključenje,
  ne API greška), nego samo zaobiđe round-based qualifying guard (R128/Q na 250/500).
- **B1 — runda (`run_daily._infer_rounds`):** Q1/Q2 grupa se i dalje ne dira OSIM ako bilo
  koji meč u njoj ima screenshot → tada se ne vjeruje Q-oznaci i runda se izvodi iz broja
  mečeva po `(turnir, dan)` (postojeći mehanizam: 4=QF, 2=SF, 1=F). Ispravlja se i `round`
  i `round_id`, pa analiza dobiva točan round-context. RR i prave kvalifikacije (bez
  screenshota) ostaju netaknute — nula regresije na ispravno označene runde.
- **Preraspodjela:** `screenshot_odds` se sada učitavaju PRIJE `_infer_rounds` (bile su
  učitane tek kasnije), i prosljeđuju u brojalicu. Svaki meč dobiva `has_screenshot_odds`
  zastavicu tijekom obrade (poseban lookup samo protiv screenshota).

**Zašto A i B1 zajedno:** B1 ispravlja rundu uzvodno (rješava i krivu analizu i selekciju
u jednom potezu), A je pojas-i-tregeri za selekciju ako Q-oznaka iz bilo kojeg razloga
preživi. Brojalica broji po turniru **i danu** odvojeno (danas QF, sutra SF se ne miješaju).

**Ograničenje:** brojalica broji samo `scheduled` mečeve — jutarnji run (svi scheduled)
daje točnu rundu; popodnevni re-run nakon što dio QF-a završi mogao bi podbrojati. Daily
ide ujutro pa je u praksi bez utjecaja. Za 100% pouzdanost budući korak = live draw endpoint.

**Ishod:** unit-testovi (6 scenarija) + end-to-end dry-run na stvarnom 16.07. — Umag QF
ulazi s ispravnom rundom.

---

## 2026-07-16 — Bugfix: qualifying guard izbacivao četvrtfinala ("QF" počinje s "Q")

**Povod:** 16.07. ujutro (četvrtak, QF dan na Båstad/Gstaad/Umag) Daily tiket vratio prazan
analysis-only email ("No main-tour matches available") iako je 13+3 mečeva prošlo filter
turnira, kvote sa screenshotova bile učitane i Claude analizirao mečeve (potvrđeno u
`analyzed_matches`). Oba jutarnja runa (07:01 i 08:38) "success" — program nije pukao,
nego je selekcija tiho izbacila sve.

**Uzrok:** qualifying guard iz clay revizije 11.07. u `_is_main_tour()` koristio je
`rnd.startswith("Q")` za detekciju kvalifikacija — a **"QF" (četvrtfinale) također počinje
s "Q"**. Na ATP 250/500 su zato SVA četvrtfinala tretirana kao kvalifikacije → nikad na
tiket, a isti filter prazni i analysis-only prikaz. R32/R16 dane (pon-sri) guard ne dira,
pa se bug pokazao tek na prvom QF danu nakon uvođenja.

**Što:** `ticket_builder._is_main_tour()` — kvalifikacija je sada `startswith("Q") and
rnd != "QF"` (Q1/Q2 i dalje blokirani, R128 guard nepromijenjen).

**Ishod:** verificirano lokalnim dry-runom na stvarnim QF mečevima 16.07.

---

## 2026-07-11 — Clay revizija: pravila v1 + težine v8 + selekcijska disciplina (prije Gstaad/Umag)

**Povod:** kompletna revizija clay modela na 32 razriješena picka (28 RG BO5 + 4 ATP 250
kvalifikacije): 17W-15L (53%) uz prosječni confidence 69% (prekalibracija −16pp), **svih 7
čistih clay tiketa izgubljeno**. Dominantan uzrok gubitaka: fade igrača s in-tournament
momentumom (8/15 — Menšik 3×, Arnaldi 2×, Fonseca 2×, Svajda). Dead zone kvota 1.50-1.90
na clayu 3/11 (27%), ista strukturna bolest kao grass. Zona confidence 66-70% pobjeđivala 38%.

**Što (potvrdio korisnik):**
- **CLAY-SPECIFIC RULES v1** u predictor promptu (clay dosad NIJE imao nijedno surface
  pravilo): dvostruka potvrda (2 od 3: clay record / hold% / quality-adjusted forma),
  hot-hand veto s elitnom iznimkom (clay ELO ≥1850 ili hold ≥85%), oba-u-padu cap 60%,
  rest differential −4pp (BO5 −6pp), ranking-gap deflacija, underdog disciplina,
  home-crowd pravilo (asimetrično: domaći protivnik −3pp / skip; naš domaći bez bonusa),
  qualifying guard, clay kalibracijski spread, BP-conversion preko aseva.
- **Ticket builder:** confidence floor 63% + value-override (58%/12pp/max 2) prošireni
  s grassa na clay; **clay raspon kombinirane kvote 6.5-30 i max 6 parova** (korisnikova
  odluka; global ostaje 6.5-40/7); max 1 clay pick u dead zoni 1.50-1.90 po tiketu;
  R128/Q na ATP 250/500 = kvalifikacije → nikad na tiket (11.07. su 4 kvalifikacijska
  meča ušla kao "ATP 250 R128", 2/4 pala); edge >20pp ne dobiva score bonus (umišljeni
  edge = naša greška, ne value — Collignon @2.82 lekcija); reviewer dobio clay checkove.
- **fair_odds popravak (sve podloge):** LLM-ov fair_odds gravitirao na ~1.52 neovisno o
  meču (12/15 clay gubitaka fair 1.51-1.54 na kvotama 1.28-2.82) → sada fair_odds =
  100/confidence u postprocessingu, value = edge ≥3pp prema stvarnoj kvoti. Edge/value
  mehanika prvi put stoji na konzistentnoj osnovi.
- **Težine v8 clay** (Supabase): elo 22→18, form 20→18, fatigue 11→12, trajectory 4→9;
  surface 20, serve 19, h2h 4 nepromijenjeni.
- **Podaci:** Country u analysis promptu (za home pravilo — nationality je već bila u
  fetchu); altitude tablica + Gstaad 1050 m i Kitzbühel 762 m, pragovi 1500/800 → 1000/600
  (Gstaad se dosad analizirao kao razina mora).

**Zašto:** vidi analizu u sesiji 11.07. — retroaktivno bi pravila eliminirala/degradirala
9-10 od 15 gubitaka uz gubitak 0-1 od 17 dobitaka. Oprez: korpus je malen (n=32) i 87%
s jednog kaotičnog RG-a — pravila su pisana kao mehanizmi (veto/cap/dvostruka potvrda),
brojčani pragovi (1850, 85%, 5pp) su početni i revidiraju se nakon Gstaad/Umag/Båstad
ciklusa. Strukturni nalazi (dead zone, overconfidence 66-70, hot-hand) neovisno potvrđeni
na grass korpusu (n=177).

**Ishod:** prati se.

---

## 2026-07-05 — Grass value-override (value smije proći ispod floora)

**Što:** Grass floor (≥63% confidence) dobio iznimku za **standout value** oklade: grass pick
ispod 63% prolazi ako je confidence ≥58% I edge ≥12pp, najviše 2 takve po listiću (top po edge-u).

**Zašto:** Osnovna filozofija je VALUE, ne lov na niske kvote. Apsolutni floor od 63% odbacivao je
odlične value oklade (npr. model 61% vs tržište 42%, edge 19pp, kvota 2.35 = +43% EV) samo zbog
niskog apsolutnog confidence-a. Edge = usporedba s tržištem → legitimna upotreba kvote, različito
od "biranja niske kvote". Omogućuje povremeni opravdani 15-25 listić.

**Rizik:** edge ovisi o kalibraciji `fair_odds` (nova od v3). Zato oprezan start: prag 12pp, kap 2,
min conf 58%. Ako se pokaže presuho → spustiti prag. Prati se.

**Ishod:** prati se.

---

## 2026-07-05 — Grass prompt v3 + spuštanje floora na 6.5

**Što:**
- Uklonjen tvrdi cap confidence-a od 64% → uvedeno **širenje** (dominantni favoriti 72-80%,
  coinflipovi <60%). Cilj: vratiti confidence kao koristan signal za rangiranje.
- Kombinirana kvota floor: **9.0 → 6.5** (raspon 6.5-40). Maknut poseban 4-mec override
  (jedinstvena, stabilna granica).
- Grass rule 10 (novo): tiebreak + serve-hold (85%+) kao ODLUČUJUĆI faktor, ne "rizik".
- Grass rule 2 pooštren: hard/clay forma se NE prenosi na travu.

**Zašto:** Post-Wimbledon analiza (n=51). Model odličan na teškim favoritima (kvota ≤1.42 → 78%),
katastrofa u "mrtvoj zoni" (1.43-1.90 → 20%; 1.43-1.60 doslovno 0/7). Confidence spljošten na
62-64% (cap ubio diskriminaciju). 9.0 floor je matematički forsirao dead-zone pickove → 3/3
prava tiketa izgubljena. Vidi memoriju `grass-model-structural-finding`.

**Ishod:** prati se. Commit `865faa6`.

---

## 2026-07-05 — Analysis-only cap 12 + hipotetski "forced risk" u mailu

**Što:** Analysis-only ograničen na max 12 mečeva (sortirano po kvoti), izbačene kvote <1.06.
Dodana email sekcija "🎯 If I had to risk it..." — najbolji 4-7 pick / 9-40 tiket kad bismo baš
morali (Claude Haiku), samo u mailu, ne u bazu.

**Zašto:** 18 mečeva u analysis-only bilo je previše; korisnik želi info "kad bih morao riskirati".

---

## 2026-06-27 — Učenje iz tipova + trajno spremanje rezultata/statistika

**Što:** Evening update sada sprema `actual_score` i `match_stats` (JSONB) za svaki razriješen
meč (pobjeda I poraz, sve podloge). Petlja za korekciju težina uči i iz DOBITAKA, ne samo gubitaka.

**Zašto:** Gradnja korpusa "hipoteza prije meča vs stvarni ishod + brojke" za buduće korekcije.
Agent je prije učio samo iz pola slike (samo gubici).

---

## 2026-06-27 — Grass težine v12

**Što:** elo_ranking 14→16, serve_return 21→23, recent_form 18→15, tournament_trajectory 8→7.
**Zašto:** Umjeren povrat prema serve/ELO (dokazani dobitni signal); "forma-preko-ELO" doktrina
iz v10/v11 sistemski gubila. (Supabase model_weights v12.)

---

## 2026-06-22 — Grass prompt v2 + težine v11 + confidence floor

**Što:**
- Grass floor u ticket builderu: grass pick mora ≥63% confidence PRIJE selekcije; ugašena
  kaskada 58/55 i edge-override ZA TRAVU (koristi modelov confidence, ne kvotu).
- Grass prompt v2: 8→9 pravila (ELO isolation, surface-weighted forma, fatigue zaoštren,
  bye=hendikep, oba 1/3 → cap 60%, conf cap 64%, honesty floor).
- Grass težine v11: elo 17→14, trajectory 4→8, fatigue 12→13, serve 22→21.

**Zašto:** 6 uzastopnih izgubljenih tiketa na travi (16-22.06). Analiza 14 gubitaka.

---

## 2026-06-16 — Grass prompt v1 + težine v10

**Što:** Prva grass-specifična prompt pravila (ELO cap 100pt, rest paradox, fatigue+momentum).
Težine v10: elo 22→17, form→19. **Zašto:** analiza 12 grass gubitaka; ELO precijenjen.

---

## 2026-06-04 — Surface-specifične težine + tournament_trajectory

**Što:** Odvojene težine po podlozi (clay/grass/hard). Dodan 7. faktor `tournament_trajectory`
(in-tournament momentum). Grass v8: serve-heavy (serve 25, surface 22).

---

## Ranije (2026-05-27 → 06-03) — Temelj

Inicijalni model, uklonjen `odds_movement` faktor (model misli neovisno o tržištu),
dodani: surface record, tournament record, quality-adjusted forma, hold%, avg opp ELO,
H2H reliability, round context, draw-history (anti-halucinacija), ELO cache.
