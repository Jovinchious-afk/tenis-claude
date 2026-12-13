# Pragovi — zimska revizija 13.12.2026 (zapisano PRIJE gledanja ishoda)

Zapisano 13.12.2026 19:00. Do ovog trenutka iz baze je pročitan samo broj analiza i tiketa
(od 08.11.: 39 analiza, 13 tiketa; od 05.10.: 306 riješenih), a iz TML-a samo zaglavlje stupaca.
Nijedan ishod niže navedenih testova nije viđen.

Razine presude (kao od 01.11.2026, `snaga-kapije`): **kandidat** (prošao prag, čeka potvrdu na novim
mečevima i tvoje odobrenje) · **odbačeno** (interval cijeli unutar ±4pp oko nule) · **nije potvrđeno**
(nije prošlo, ali interval je preširok da bi se ideja odbacila) · **opis** (brojka bez testa).

Mjera je uvijek edge = stvarni postotak pobjeda − devigirana cijena (LAB: Pinnacle, gdje ga nema
prosjek kladionica; naši pickovi: SuperSport sa screenshota). Interval 95% bootstrap po turnirima
(LAB) ili po danu (naši pickovi). "Polovice" = vremenske polovice uzorka.

Novih testova s presudom: T1, T2, T3, T6a, T6b (+ T7 samo ako podaci postoje) → **Holm korekcija
na 5–6 testova**; slučajno se očekuje ~0,3 lažna "prolaza" uz razinu 5%.

## T1 — Lucky loser (LL) u glavnom ždrijebu (korisnikova ideja, Mannarino)
- Hipoteza: igrač koji je ušao kao LL pobjeđuje RJEĐE nego što kvota kaže (smjer −).
- Uzorak: LAB, ATP glavni ždrijeb 2022.–2026. s kvotom; strana = LL (TML `winner_entry` /
  `loser_entry` = "LL"); mečevi u kojima su oba igrača LL se izbacuju; sve runde, a prvi meč LL-a
  posebno (opis).
- Snaga: očekivano n ≈ 300–500 → interval ±4,4 do ±5,7pp; uz 80% snage vidi se učinak ≥ 6pp.
- **Kandidat:** edge ≤ −3pp, interval cijeli ispod 0, obje polovice < 0 (i nakon Holma p < 0,05).
- **Odbačeno:** interval cijeli unutar [−4, +4]. Inače **nije potvrđeno**.

## T2 — Kvalifikant (Q) u glavnom ždrijebu, sve runde
- Hipoteza: Q pobjeđuje RJEĐE nego što kvota kaže (smjer −). Napomena: prvi meč Q-a već je izmjeren
  27.09. (N1b, n=560, −0,6pp, PADA) — ovo je usporedna skupina za T1, ne nova ideja.
- Isti pragovi kao T1.

## T3 — LL naspram Q u istom pojasu cijene
- Hipoteza: LL je lošiji od Q-a uz istu cijenu (smjer −; mehanizam: LL je izgubio zadnje kolo
  kvalifikacija, često ulazi bez pripreme i bez obzira na izvlačenje).
- **Kandidat:** razlika LL − Q (unutar pojasa cijene) ≤ −3pp, interval ispod 0, obje polovice < 0.
- **Odbačeno:** interval razlike unutar [−4, +4]. Inače nije potvrđeno.

## T4 — LL/Q podskupine (SAMO OPIS, bez presude)
Podloga, dvorana, broj odigranih kvalifikacijskih mečeva tog tjedna, kvaliteta protivnika (nositelj
/ top-50), dani odmora. Uz svaku brojku n i interval; nijedna podskupina ne postaje kandidat u ovoj
reviziji (premali n, višestruko testiranje).

## T5 — Prepoznavanje statusa prije meča (činjenica, ne test)
Postoji li oznaka LL/Q/WC prije meča u izvorima koje imamo (RapidAPI raspored/ždrijeb, screenshot,
naša baza). Odgovor: da / ne / djelomično, s primjerom sirovog odgovora.

## T6 — Brzina terena (profil turnira iz prethodne 3 godine)
Indeks brzine turnira = udio asova i udio osvojenih poena na servisu na tom turniru u PRETHODNE 3
sezone (strogo prije meča), naspram prosjeka istih igrača na ostalim turnirima iste podloge iste
sezone (prilagodba za sastav ždrijeba). Turniri s < 30 mečeva u 3 godine nemaju indeks.
- **T6a** Hipoteza: na brzim turnirima (gornja trećina indeksa unutar podloge) BOLJI SERVER (veći
  udio osvojenih poena na servisu u 12 mj. prije meča, razlika ≥ 2pp) pobjeđuje ČEŠĆE nego kvota kaže,
  a na sporim (donja trećina) rjeđe (smjer +, razlika brzi − spori).
  **Kandidat:** razlika edgea boljeg servera brzi − spori ≥ +3pp, interval iznad 0, obje polovice > 0.
  **Odbačeno:** interval razlike unutar [−4, +4]. Inače nije potvrđeno.
- **T6b** Hipoteza: igrač kojem "brzina odgovara" (bolji omjer osvojenih poena na turnirima iste
  brzinske trećine u 24 mj. prije meča, nego na ostalim, za ≥ 2pp više od protivnika) pobjeđuje češće
  nego kvota kaže (smjer +). Isti pragovi kao T6a (edge ≥ +3pp, interval iznad 0, polovice > 0).
- Opis (bez presude): profil svakog turnira (asovi, dvostruke, 1. servis, hold, break, tie-breakovi,
  minute po gemu). Duljina izmjena NE postoji ni u jednom našem izvoru — ne izmišlja se.

## T7 — Tie-break preokreti (samo ako postoje podaci poen po poen)
- Prvo provjera izvora (TML rezultat ima samo konačni rezultat tie-breaka, npr. 7-6(5), ne tijek).
- Ako izvor s tijekom postoji: hipoteza — igrač s višim udjelom osvojenih tie-breakova nakon
  zaostatka (≥ 2 mini-brejka) u 12 mj. prije meča pobjeđuje češće nego kvota kaže (smjer +).
  Kandidat: edge ≥ +3pp, interval iznad 0, polovice > 0. Ako izvora nema: **nema testa**, odgovor je
  "ne može se izmjeriti".

## T8 — Stari kandidati na novim mečevima (novi Excel)
K21 i K23 mjere se po pragovima iz DECISION_INPUTS (bez izmjene); presuda samo ako je dosegnut
zapisani n (K21: 150 novih ATP mečeva nakon 13.09.2026).

## T9 — Usklađenost zapisa (činjenica, ne test)
Za svaku nogu tiketa od 27.07.2026: je li `ticket_matches.pick` = `analyzed_matches.predicted_winner`
istog para; razlozi razlike (nos-autsajder, ponovna analiza okrenula stranu, drugo). Broj i popis.

## T10 — Hard model: usporedba s alternativama (od 05.10.2026, naši riješeni pickovi)
Agent / uvijek tržišni favorit / Intuicija / Nose / samo ELO: postotak, edge, ROI uz SuperSport kvotu,
log-gubitak i Brier vjerojatnosti. **Alternativa je bolja** samo ako je log-gubitak bolji za ≥ 0,005
uz interval (bootstrap po danu) iznad nule I u obje polovice. Inače: nema razloga za promjenu.

## T11 — K20 metoda (matematika, ne test)
Koliki r je K20 uopće u stanju vidjeti uz n = 300 / 600 / 1.000 i koliki r ima prior na povijesti.

## T12 — Nos (K24, K26, K27, K13c)
Samo po pragovima koji su već zamrznuti u DECISION_INPUTS (`scripts/measure_candidates.py`). Bez
novih pragova.

## T7 — DODATAK 13.12.2026 19:18 (prije berbe; nijedan tijek tie-breaka još nije viđen)
Izvor postoji: RapidAPI `/extend/api/event/data/point-by-point/{igrač1}/{igrač2}?date_only=` (poveznica
`links.pointByPoint` u `past-matches`), tijek tie-breaka poen po poen. Berba: mečevi s tie-breakom
2025-01-01 – 2026-11-30 za igrače s ATP ljestvice (top 300) i igrače iz naše baze.
- **Opis:** postotak osvojenih tie-breakova po najvećem zaostatku (0, 1, 2, 3, 4+ poena) i nakon
  spašene set-lopte (protivnik na 6+ i vodi).
- **Je li to osobina igrača (postojanost):** "preokret iznad očekivanog" = osvojeni TB nakon zaostatka
  ≥ 2 poena minus prosjek svih igrača za isti najveći zaostatak. Korelacija 2025 naspram 2026 za igrače
  s ≥ 5 takvih situacija u obje godine. Ako je r < 0,10 ili interval uključuje 0 → **nije osobina**
  (sreća), test naspram cijene se radi samo kao opis.
- **Naspram cijene (T7):** mečevi glavnog ždrijeba 2026. iz tennis-data (s cijenom); za oba igrača
  udio preokreta (zaostatak ≥ 2) u 365 dana PRIJE meča, skupljen prema prosjeku (n / (n + 10)),
  najmanje 5 situacija po igraču; strana = igrač s višim udjelom. Prag kao gore: edge ≥ +3pp,
  interval iznad 0, obje polovice > 0 → kandidat; interval unutar ±4pp → odbačeno; inače nije potvrđeno.

## T7-SIM — DODATAK 13.12.2026 20:06 (korisnikov zahtjev; zapisano PRIJE ishoda T7 — berba još traje)
Radi se **samo ako T7 prođe prag** (edge ≥ +3pp, interval iznad 0, obje polovice > 0). Inače se
simulacija ne radi, a u izvještaju piše zašto.
- Uzorak: naši riješeni pickovi od 27.07.2026 (r_base, s cijenom). Osobina "preokret iznad očekivanog"
  za oba igrača iz poena po poen u 365 dana prije meča (bez zadnja 2 dana), skupljena n/(n+10), ≥ 5
  situacija po igraču. Isti izračun kao T7, bez ikakvog ugađanja.
- **Inačica A (znak nosa):** pick je "mina" kad protivnik ima osobinu veću za ≥ 5pp. Usporedba: edge
  označenih naspram ostalih pickova u istom pojasu cijene + "pickovi bez mina" naspram stvarnih.
- **Inačica B (okret):** igra se protivnik kad mu je osobina veća za ≥ 10pp i kvota ≤ 3,50.
  Usporedba sa stvarnim pickovima: pogoci, edge, ROI uz SuperSport kvotu.
- Presuda za "pomaže nosu": inačica A ili B bolja za ≥ 3pp edgea uz interval iznad 0. Inače je
  simulacija samo opis.
