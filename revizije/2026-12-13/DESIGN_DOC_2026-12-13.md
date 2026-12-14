# Design Doc — prijedlozi iz zimske revizije 13.12.2026

Pisano 13.12.2026 19:34. Za tebe (odluka) i za agenta koji će provoditi (nakon tvoje odluke).
Nalazi i brojke su u `REVIZIJA_2026-12-13.md`, koraci u `CHECKLIST_2026-12-13.md`, a provjere za
neovisnog agenta u `QA_2026-12-13.md`.

**Načela:**
- ništa ne ulazi u model bez tvog odobrenja (CLAUDE.md pravilo 1);
- svaka izmjena modela ide u MODEL_CHANGELOG i dobiva komentar s vremenom u kodu;
- prompt se mijenja samo u zimskoj eri;
- jednostavnije je bolje.

Razine dokaza su kao u izvještaju: činjenica / izmjereno / opis / hipoteza.

---

## P1 — Jedan pouzdan zapis "što smo igrali" (usklađenost model ↔ tiket ↔ baza)

**Problem (činjenica):**
- `analyzed_matches.predicted_winner` čuva **modelov** pick, a `ticket_matches.pick` **okladu**.
- Od 09.11. nos-autsajder je 6 puta (5 mečeva) igrao protivnika modelova picka (Kecmanović, Bergs,
  Tabilo, Humbert, Jodar ×2).
- U analizi ne postoji polje koje kaže što je igrano i zašto.
- Oznaka u snimci (`context_snapshot.nos_odluka.na_tiketu`) se prebriše kad se meč sutradan ponovno
  analizira. Kecmanović je zato nestao iz K27b (broji 4 umjesto 5).
- Listić nosove noge ispod 50% prikazuje kao "model's lean, NO SELECTION ... not backed", a to je
  netočno.

**Dokazi:**
- `skripte/r_uskladenost.py`: 8 od 358 nogu pravih tiketa razlikuje se od baze, od toga 6
  nos-autsajder;
- `r_nos_tiketi.py`: 6 tiketa;
- `r_popis_nos.py`: `na_tiketu` za Kecmanovićev meč je prazan;
- `r_prepisane_snimke.py` (provjera kritičara): **13 od 39 snimki** od 09.11. prebrisao je kasniji run,
  a 2 su izgubile oznaku tiketa (Kecmanović, Alcaraz–Cobolli). Pokvareni su i `bez_nosa_na_tiketu`
  i K27 "dodao/maknuo".

**Rješenje (prijedlog, bez diranja odluke o picku):**
1. U `analyzed_matches` dodati stupce, uz pisca koji ih puni samo jednom (prvi tiket koji sadrži
   meč) i nikad ne prepisuje:
   - `bet_pick` — igrač na tiketu ili prazno;
   - `bet_source` — `model` / `nos-autsajder`;
   - `bet_ticket_id`;
   - `bet_odds`.
   Alternativa bez migracije: prikaz (view) koji spaja `ticket_matches` s analizom po paru ±3 dana.
   Migraciju (`ALTER TABLE`) pokreće korisnik.
2. U `ticket_matches` dodati `pick_source` i `model_pick` (iz `nos_model_pick`), da noga sama kaže
   čija je.
3. Listić (`pages/1_Dnevni_Listic.py`, `utils/helpers.is_no_selection`): noga s `nos_autsajder`
   prikazuje se kao "**NOS-AUTSAJDER** (protiv modela: model je birao X uz Y%)". "NO SELECTION"
   ostaje samo za modelove pickove ispod 50%.
4. `scripts/measure_candidates.py` (K27b): nos-autsajdere brojati iz `ticket_matches` (`risk_notes`
   ili novi `pick_source`), ne iz snimke.
5. "Model statistike" dobiva dva jasno odvojena dijela: **model** (`predicted_winner`) i **oklade**
   (noge tiketa, s izvorom).
6. **Povijest tiketa se ne briše (dodano 13.12. nakon tvoje poruke).**
   - Danas ponovni dnevni run istog dana **trajno briše** raniji tiket i sve njegove noge
     (`agent/run_daily.py:1326` → `supabase_client.delete_ticket`). Ako je prvi tiket već uplaćen,
     trag nestaje.
   - Prijedlog: stari tiket se ne briše, nego dobiva status `zamijenjen` (noge ostaju). Listić
     prikazuje zadnji tiket, a statistika broji samo tikete koji nisu zamijenjeni.
   - Ponovni run ostaje dopušten (zabranu si ranije odbio). Ovo samo čuva trag.

**Očekivani učinak:**
- visok za pouzdanost podataka i točno mjerenje nosa;
- 0 za odabir picka (ništa u odluci se ne mijenja).

**Rizici:**
- migracija baze — tvoj korak u SQL editoru;
- dvostruki tiket za isti meč (Jodar 18. i 19.11.) mora ostati dva retka oklade, a jedna analiza.

**Provjera:**
- `r_uskladenost.py` nakon izmjene: svaka noga s različitim pickom ima `bet_source = nos-autsajder`;
- K27b broji 5 (Kecmanović uključen);
- testovi prolaze;
- prikaz provjeren na listiću od 09.11.

---

## P2 — Nos-autsajder ne smije igrati protiv picka kojeg je isti nos potvrdio

**Problem (činjenica):**
- Nos ima dva dijela koji se ne gledaju: znakovi za modelov pick (POTVRDI / OSLABI) i Noseova
  procjena protivnika (nos-autsajder).
- U 4 od 5 slučajeva od 09.11. prvi dio je dao POTVRDI (Rune 63,8, Sonego 63,7, Musetti 62,5,
  Shelton 63,3), a drugi je igrao protivnika.

**Dokazi:**
- `r_popis_nos.py` (stupci "nos-odluka" i "na tiketu");
- ishod: nos-autsajder 2/5, modelov pick 3/5 — **premalo za presudu o ishodu**;
- kritičar: u nosovim težinama Noseovi znakovi protiv picka ("IZBJEGAVAJ", "Nose −5pp") imaju
  težinu 0, jer su pickovi koje je Nose htio izbjeći pobjeđivali češće (+19,4pp n=24; K24 G1 +5,0pp
  n=29). Nos-autsajder ipak koristi upravo Noseov sud o protivniku.

**Rješenje — ODLUKA KORISNIKA 13.12.2026: opcija (a), uz evidentirani override:**
- Nos-autsajder se **ne stvara** kad je nos-odluka za modelov pick POTVRDI (ocjena ≥ +1).
- Iznimka je moguća samo kao **izričit override**: pravilo s imenom i razlogom, upisano uz nogu
  (`ticket_matches.pick_source = 'nos-autsajder-override'` + razlog u snimci i na listiću). Bez upisanog
  razloga override ne postoji.
- Danas takvo pravilo ne postoji, pa (a) u praksi znači: nema nos-autsajdera protiv potvrđenog picka.
- Odbačene mogućnosti: (b) usporedba ocjena; (c) ostaviti kako jest.

**Očekivani učinak:** manje nos-autsajdera. Od 5 bi ostao samo Kecmanović (NEUTRALNO), pa bi tiketi
bili rjeđi (autsajder "otključava" dan). Učinak na ROI se ne zna.

**Rizici:**
- K27b se mijenja usred mjerenja, pa novu seriju treba brojati od dana izmjene (K27c);
- manje tiketa.

**Provjera:**
- simulacija hodom naprijed na svim tjednima od 09.11. (sada samo 13 dana): koliko tiketa, koje noge;
- QA test: za snimku s POTVRDI kandidat se ne stvara.

---

## P3 — Davis Cup i United Cup potpuno isključeni (tvoje odluke 13.12.)

**Odluka 13.12.2026 (druga poruka):** United Cup se isključuje iz modela, predikcija i tiketa jednako
kao Davis Cup. Povijesni podaci se čuvaju odvojeno (ne brišu se; samo se ne broje u učenju i mjerenju).
BJK Cup je ženski i nas se ne tiče, ali ga isti filter po imenu također isključuje.

**Problem (činjenica):**
- Davis Cup se analizira (plaćeni pozivi), a nikad ne ide na tiket.
- Ulazi u formu (`get_recent_form`), u sezonske pobjede (`TOUR_RANK_IDS` sadrži 5) i u TML formu
  12 mj. (Nose).
- K14 nikad nije dosegnuo 20 mečeva.

**Rješenje (jedan prekidač + filteri; povijest se ne briše):**
1. `config/model_config.py`: "Davis Cup" u `NEVER_ANALYZED_LEVELS`. Analiza, tiket i dnevni limiti
   se izvode iz tog popisa (pouka "dvije kapije, jedna politika").
2. Učenje i mjerenje preskaču Davis Cup retke: `nos_odluka.primjeri_iz_redaka`,
   `measure_candidates`, Model statistike. Intuicija to već radi.
3. Ulazi: forma i sezonske pobjede bez `rankId` 5, a TML 12 mj. bez razine "D". To je izmjena ulaza
   modela, pa ide unos u MODEL_CHANGELOG i bilješka u snimci (`context_version`).
4. **United Cup (odlučeno 13.12.: VAN).**
   - Naša razina "Davis Cup" po imenu već hvata i United Cup i BJK Cup
     (`data_fetcher._get_tournament_level`), pa korak 1 isključuje i njih.
   - Razinu je razumno preimenovati u "Ekipno" da se ne zbunjuje, i u snimci voditi
     `is_team_event`.
   - Povijest (11 Davis Cup analiza iz rujna) ostaje u bazi s oznakom i ne broji se.
   - United Cup počinje krajem prosinca, pa je P3 **vremenski osjetljiv**: provesti prije prvog
     siječanjskog runa, inače se United Cup mečevi analiziraju (plaćeni pozivi).
5. K14 zatvoriti u DI ("neaktivan, Davis Cup i United Cup isključeni odlukom korisnika 13.12.2026").

**Učinak:** čistiji ulazi, manje poziva. Na pickove gotovo ništa (2–4 meča godišnje po igraču).

**Rizik:** forma pojedinog igrača se malo promijeni (npr. Davis Cup pobjede u studenom).

**Provjera:**
- run na suho s Davis Cup mečem u rasporedu: ispis "izbačen prije analize";
- `test_provisional_schedule.py` prolazi;
- forma igrača s Davis Cup mečem više ga ne broji.

---

## P4 — Zimska era prompta: samo brisanje izmjerenog krivog

**Problem (izmjereno, ranije revizije):** prompt i dalje kaže ili potiče stvari koje su izmjerene kao
nula ili krive:
1. pravilo 2: ELO, rang i omjer na podlozi broji kao neovisne potvrde, a nisu (Zverev–ADF);
2. blok težina: model ih ne koristi (0/55), a hard v18 i clay v17 nastali su iz petlje nad 10
   poraza;
3. "Average opponent ELO" kao druga potvrda: NOVO −9,0pp u istom pojasu (n=116);
4. umor kao "strong filter": 0 na 12.324 meča (U1–U7, −0,3pp), a model ga koristi u 60% analiza;
5. točan H2H iz TML-a umjesto nepotpunog RapidAPI-ja (4 od 21 analize s krivom tvrdnjom).
   **Napomena:** to je izmjena ulaza, ne teksta.

**Zašto sada:** do 29.12. nema mečeva, pa nova era ne reže nijedno mjerenje usred sezone.

**Rješenje:**
- obrisati 1–4 (bez dodavanja novog teksta);
- 5 provesti kao zamjenu izvora;
- prema pravilu 6 premjeriti duljinu odgovora naspram `_ANALYSIS_MAX_TOKENS`;
- **jedan** plaćeni probni poziv;
- nova era (`rules_hash`) i unos u MODEL_CHANGELOG.

**Učinak:** manje krivih uputa i manje šuma u pouzdanosti. **Ne očekuje se novi edge.**

**Rizik:** nova era reže korpus. K1 i kazna 65–68 moraju se premjeriti nakon prvog turnira.

**Provjera:**
- `rules_hash` promijenjen;
- probni poziv vraća valjan JSON, a duljina je ispod stropa;
- nijedna rečenica u promptu ne spominje kvote ni favorite (pravilo 6);
- testovi prolaze.

---

## P5 — Snimanje zatvarajućih kvota za Australian Open

**Problem (činjenica):**
- `market_close.yml` radi u 08:30 UTC s prozorom 4 h. U Melbourneu (UTC+11) to je 19:30–23:30, pa
  hvata samo večernju sesiju.
- AO je u siječnju jedini turnir koji Odds API pokriva.

**Rješenje:** za trajanje AO (~17.01.–01.02.2027) dva termina, ~23:30 UTC i ~06:30 UTC (≈ 10:30 i
17:30 lokalno). Nakon AO vratiti 08:30. Trošak je ~6 kredita dnevno od 500 mjesečno.

**Učinak:** CLV podaci (sudac nos-ploče) za ~100 AO mečeva umjesto ~30.

**Rizik:** GitHub cron kasni 2–4 h (memorija `market-close-capture`), pa termine treba staviti s
rezervom.

**Provjera:** prvi AO dan: redak "Zapisano N redaka, M mečeva" s M ≥ 8.

---

## P6 — Maknuti value bonus iz bodovanja tiketa

**Problem (izmjereno):**
- "Value" je prerušen prag kvote ≥ 1,66 (memorija `value-je-prerusena-cijena`) i vuče prema 1,85–1,90.
- Naš najlošiji pojas od 05.10. je 1,65–1,90: −13,6pp (n=46). Od 14.09. 1,65–1,85: −14,4pp (n=61).
- Simulacija 08.11. pokazala je da bonus **ne mijenja izbor** (nadjača ga nos).

**Rješenje:** bonus postaviti na 0 i staru vrijednost sačuvati (kao `_CONSENSUS_GAP_BONUS_DO_18_10`).
Bez pretvaranja u znak nosa.

**Učinak:** jednostavnije bodovanje. Na odabir ≈ 0.

**Rizik:** nikakav mjerljiv.

**Provjera:** `revizije/2026-11-08/skripte/r_bodovanje_sim.py` (ili kopija) na svim tjednima do
22.11.: edge nogu i ROI jednaki ili bolji.

**Kazna −5 za autsajdera:** **ostaje** (≈ 0, a pretvorba u znak nosa dodaje preklapanje s
nos-autsajderom).

---

## P7 — Čišćenje registra (bez utjecaja na model)

- **K20 = modul Intuicija** (`agent/intuicija.py`). K20 je njezin zapis u registru, tj. kapija koja
  odlučuje smije li u odluku. **Korisnik 13.12.: nastaviti razvoj i treniranje, uz iskrenu procjenu.**
  - Danas ne donosi vrijednost: vlastiti sloj šuti na 858 analiza, procjena je = cijena + prior,
    r −0,033 (n=363), 0 autsajdera.
  - Uz pravi učinak kakav prior ima na povijesti (r ≈ 0,034) šansa za prolaz na 600 procjena je 1,7%.
  - **Prijedlog:** ostaje u sjeni (jeftino, ništa ne kvari), podaci i evidencija se čuvaju, a prag K20
    se ne mijenja bez dokaza.
  - Vrijednost može dobiti samo s **novim ulazima** koje cijena nema, i to tek nakon što prođu
    povijesni LAB.
  - Na proljeće razmotriti spajanje s nos-odlukom (vidi revizija, dodatak 2): danas imamo četiri
    "nosa" (Intuicija, Nose, nos-ploča, nos-odluka) koji uče na istim podacima.
  - Mail 15.01. stiže sam.
- ~~K18 zatvoriti (K18b PAO)~~ **ISPRAVAK 14.12.2026:** K18b je bio zagađen ATP Finalima (krivo označeni kao "ATP 250"); bez njih 23/30, −5,3pp → čeka.
- **K13:** `measure_candidates.py` piše "POTVRDJEN" za zagađeni K13 (detektor v1). Promijeniti u
  "ZAGAĐEN — vidi K13c".
- **K14 zatvoriti** (P3).
- **K25 test B:** pomaknuti rok na ~kraj veljače 2027. (240 od ~700 mečeva).

**Provjera:** `measure_candidates.py` ispis odgovara DI.

---

## P8 — LL / Q / WC status: bilježiti i prikazati (bez utjecaja na odluku)

**Problem:** status igrača (lucky loser, kvalifikant, pozivnica) danas ne vidimo, a ti si ga primijetio
na rezultati.com.

**Dokaz:**
- izvedivo iz `past-matches` (`roundId` 1–3 = kvalifikacije istog `tournamentId`), stranicu već
  dohvaćamo;
- LAB: LL +0,5pp (n=527), Q +0,5pp (n=2.152, odbačeno) — **ne pobjeđuje kvotu**.

**Rješenje:** polje `p1_entry` / `p2_entry` u snimci + oznaka na listiću. Ne ulazi u prompt ni u nos.

**Učinak:** nizak (preglednost). **Rizik:** pogrešna oznaka kad API kasni s kvalifikacijama; pravilo
"izgubio zadnje kolo kvalifikacija istog turnira" je strogo.

---

## P9 — Jednokratni sigurnosni pregled

Ugrađeni `/security-review` na repozitoriju. U igri su ključevi za Supabase, RapidAPI, Odds API,
GitHub Secrets i Streamlit secrets. Cloudflare `security-audit` skill samo ako `/security-review` nađe
nešto ozbiljno.

**Učinak:** nizak do srednji. **Trošak:** tokeni jedne sesije.

---

## Što NE predlažem (i zašto)

| ideja | zašto ne |
|---|---|
| LL/Q kao znak nosa ili kazna | tržište ih cijeni točno (T1–T3) |
| brzina terena kao znak | T6a 0; T6b +2,2pp ispod praga i marže, a pola je bilo curenje |
| tie-break preokreti kao znak | postojana osobina (r +0,28), ali ne tuče kvotu: +0,2pp [−1,8, +2,3] na 1.776 mečeva (T7 odbačeno) |
| mijenjanje težina Hard modela | model ih ne koristi; nijedna alternativa nije bolja od cijene izvan uzorka |
| novi alati s popisa | nijedan ne donosi informaciju koje nema u kvoti |
| kazna −5 → znak nosa | ≈ 0, preklapanje s nos-autsajderom |
| čekanje K20 na 600 | ~2% šanse po konstrukciji |
