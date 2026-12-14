# Backlog i dnevnik rada

Čitljiv pregled projekta: **što čeka** (s uvjetom kada se radi) i **što smo napravili** (po
danima, jednostavnim jezikom). Brojke, obrazloženja i tehnički detalji su u
`MODEL_CHANGELOG.md`; popis svega što ulazi u odluku o picku je u `DECISION_INPUTS.md`
(dalje: DI).

**Pravilo:** na kraju svake radne sesije ovdje se dopiše što smo napravili i ažurira se
popis otvorenog. Otvoreno 26.09.2026 19:21, zadnje ažurirano 14.12.2026 16:07.

**Jedna naredba za sve zakazane provjere kandidata:** `python scripts/measure_candidates.py`
(čita bazu, ništa ne mijenja; kaže za svakog kandidata ČEKA / POTVRĐEN / PAO).

---

## ČEKA — zakazane provjere

Pravilo projekta (kapija, od 06.09.2026): nijedan nalaz ne ulazi u odluku dok se ne potvrdi
na mečevima na kojima nije pronađen. Svaka stavka ima prag zapisan UNAPRIJED.

| što | kada / uvjet | ishod | gdje |
|---|---|---|---|
| **K28 — favorit cijene je podcijenjen kad ga statistika ne voli** (višefaktorski LAB 14.12.2026, kandidat; skeptik SUMNJIVO) | ~~**test A**~~ **NAPRAVLJEN 14.12.2026 15:07 (tvoje odobrenje): n=89, −0,2pp [−8,0, +7,0] → predznak NIJE ponovljen (nije potvrđeno, nije odbačeno; ROI po SuperSportu −6,1%)**; ostaje **test B**: tennis-data 2027. (kad osvježiš datoteke, ~3 sezone) ili 2010.–2021. ako ih ručno skineš | B prolazi: edge ≥ +2pp, interval iznad 0, obje polovice +, ROI po prosječnoj kvoti > 0; pada: ≤ 0. Na povijesti 2024.–26. +4,0pp (n=779), 2023. (prag unaprijed) +6,8pp (n=340), permutacija 1,9% / 0,1%. Ne ulazi u model bez tvog odobrenja | DI K28; `revizije/2026-12-14/VISEFAKTORSKI_2026-12-14.md`; `r_multi_k28.py` |
| ~~**TVOJ KORAK — migracija + push (provedba zimske revizije 14.12.2026)**~~ **NAPRAVLJENO 14.12.2026: push 10:52 (069f079 → 66de8bc, master); migraciju si pokrenuo, a provjera čitanjem baze (14.12.2026, između 14:34 i 14:40) potvrdila je točke 1–3** (oba stupca postoje; 805 nogu ima izvor: 799 "model" i 6 "nos-autsajder", isto koliko ima bilježaka; `tickets_povijest` postoji). Točka 4 se čitanjem ne da vidjeti, ali cijeli blok ide kao jedna transakcija pa je gotovo sigurno prošla, a kod radi i bez nje | **ODMAH / prije ~28.12.** | (1) Supabase SQL Editor: CIJELI blok "MIGRACIJA 13.12.2026" s kraja `database/schema.sql` — **od 14.12. 10:32 ima 4 točke** (stupci, stare noge, `tickets_povijest`, status "zamijenjen"); (2) napiši "push" -> grana `zima-2026-12` ide u master (dok se ne pushne, dnevni run radi po starom; P3 mora biti živ prije United Cupa). Neovisni QA našao 2 propusta, oba popravljena 14.12. 10:27–10:35 (dio F završne revizije) | `revizije/2026-12-13/ZAVRSNA_REVIZIJA_2026-12-14.md` dio E |
| **Trava: uskladiti pravilo 4 ("rest paradox") s pravilom 5 (umor samo kontekst)** (QA 14.12.2026) | **svibanj 2027., prije prvog meča na travi** | pravilo 4 nagrađuje 1–3 dana odmora, a pravilo 5 (zimska era) kaže da odmor ne nosi informaciju (LAB, 12.324 meča). Prijedlog: pravilo 4 maknuti ili svesti na "samo kontekst" — nova grass era + jedan živi poziv na travnatom meču (CLAUDE.md pravilo 6). Do tada nema nijednog meča na travi, pa proturječje ništa ne kvari | `agent/predictor.py` (grass pravila 4 i 5); MODEL_CHANGELOG 14.12.2026 10:38 |
| ~~**TVOJ "PROVEDI" — zimska revizija 13.12.2026**~~ **PROVEDENO 14.12.2026 na grani zima-2026-12** (P1, P2, P3, P4, P5, ATP Finals, P7; P6 NE — simulacija) | **tvoje odluke 13.12. (druga poruka):** P1 najveći prioritet; P2 = (a) + evidentirani override; United Cup van kao i Davis Cup (povijest se čuva odvojeno); K20/Intuicija se dalje trenira u sjeni uz iskrenu procjenu (vidi revizija, dodatak 2). Implementacija tek nakon zajedničke odluke o redoslijedu | **P1** zapis "što smo igrali" (nos-autsajder u bazi + prikaz + K27b brojanje) · **P2** nos-autsajder ne smije protiv picka koji je nos POTVRDIO (izbor a/b/c) · **P3** Davis Cup van (+ tvoj odgovor: i United Cup?) · **P4** zimska era prompta (samo brisanje) · **P5** AO snimanje kvota (do ~15.01.) · **P6** value bonus van · **P7** registar (K20 zamrznuti, K18 i K14 zatvoriti, K13 oznaka) · **P8** LL/Q bilježiti · **P9** `/security-review` | `revizije/2026-12-13/DESIGN_DOC_2026-12-13.md`, `CHECKLIST`, `GOAL`, `QA` |
| ~~**TVOJ "PROVEDI" — revizija 08.11.2026**~~ | **PROVEDENO 08.11.2026 16:44** (tvoj "napravi predloženo" + "nos mora dobiti moć odluke") | P1 vijesti (svi označeni naslovi, detektor v3, K13b zagađen → K13c) · P2 popis "samo analiza" po pouzdanosti + ispis jučerašnjih nogu · P3 H2H se sprema (izvor TML tek u prosincu) · P5 tablica rundi i nos-odluke na listiću · P6 upozorenje na kvote bez marže. NIJE: P2b (ponovna analiza ostaje); P4 "jutro" nije zaseban kandidat nego naučeni znak nosa | MODEL_CHANGELOG 08.11.2026 16:38 |
| ~~**PRVA SESIJA NAKON STOCKHOLMA**~~ (dogovoreno 08.11.2026 17:30) — **NAPRAVLJENO 13.12.2026 u zimskoj reviziji** (kasnilo 4 tjedna); nalazi GPT-astre nisu stigli | čim završi Stockholm (~15.11.) | popis u `revizije/2026-11-08/SVE_PROMJENE_2026-11-08.md`, točka 5: prvi run s nosom (redak "Nos-odluka" u GitHub ispisu: težine učitane, preko/ispod praga, nos-autsajder), "nos dodao / maknuo" po danima, `measure_candidates.py --only K27` i `--only K13c`, **K20 mail 15.11. (javiti stanje Intuicije)**, nalazi GPT-astre | isti dokument, točka 6: kako vratiti nos |
| ~~**PROSINAC — kazna za autsajdera i value bonus → znak nosa**~~ **ZATVORENO 14.12.2026: kazna ostaje; value bonus ostaje (simulacija: bez njega edge nogu −2pp); bez novog znaka** (tvoj "napravi to što predlažeš", 08.11.2026 17:30) — **13.12.: revizija predlaže kaznu ostaviti, value bonus maknuti (P6), bez novog znaka; čeka tvoj "provedi"** | zimska pauza (prosinac 2026.), zajedno s čišćenjem prompta | (1) fiksna kazna −5 za tržišnog autsajdera (`predictor`) → naučeni znak nosa `pick_autsajder`; (2) value bonus u `_score_combo` → maknuti ili znak nosa po pojasu kvote (veza s K10b); (3) točan H2H iz TML-a kao kandidat za znak. Svaka izmjena samo uz simulaciju hodom naprijed na svim tjednima do tada i tvoje odobrenje. Danas: autsajder −5 ≈ 0 (+5,4pp n=19 / −1,6pp n=44); value potiče kvote ~1,85–1,90, gdje od 17.08. gubimo (−6,0 / −8,1pp) | DI "ODLUKA 08.11.2026 17:30"; komentari u `agent/predictor.py`, `agent/ticket_builder.py`, `agent/nos_odluka.py` |
| **K27 — NOS-ODLUKA u odluci (od 09.11.2026, tvoja odluka BEZ kapije)** | od prvog runa s nosom (Stockholm, 09.11.); noge koje je nos DODAO naspram onih koje je MAKNUO, svaka skupina ≥ 40; nos-autsajder prvih 30 nogu (realno proljeće 2027.). **13.12.: dodao 12 (+7,2pp) / maknuo 1; nos-autsajder 5 mečeva (2 dobivena), ali skripta broji 4 — oznaka `na_tiketu` se prebriše ponovnom analizom (Kecmanović), popravak P1; u 4/5 nos je pick POTVRDIO pa igrao protivnika (P2)** | dodao − maknuo ≥ +5pp → nos pomaže; ≤ −5pp → prijedlog `NOS_ODLUKA_ON = False`; autsajder ≤ −5pp → prijedlog `NOS_AUTSAJDER_ON = False`. Prije uvođenja: simulacija 27.09.–07.11. 26 tiketa / 7 dobitnih / ROI +62% (bez nosa 17 / 5 / +24%), ALI svih 25 kandidata za autsajdera 7 pogođeno (ROI −28%) | DI K27; `measure_candidates.py --only K27`; težine `config/nos_tezine.json` (GitHub uči svako jutro) |
| **K13c — ozljeda protivnika, detektor v3** (zamjena za zagađeni K13b) | prvih 30 riješenih pickova od 09.11.2026 s protivnikom `injury_n3 ≥ 1` (13.12.: 2/30) | isti prag kao K13b (≥ ostali + 5pp → prijedlog; ≤ 0 → samo bilježenje) | DI K13c; `measure_candidates.py --only K13c` |
| **GPT-astra pregled (tvoj drugi AI)** | pregled koda, toka i logike nos-odluke | sve na jednom mjestu: `revizije/2026-11-08/IZMJENE_ZA_PREGLED_2026-11-08.md` | — |
| **K26 — nos-ploča v1 (znakovi prije meča, u sjeni)** (01.11.2026 17:52, tvoj "provedi P1, P2 i P2b") | broji se od prvog runa s pločom (Pariz, **02.11.2026**), samo analize sa spremljenom pločom. **Probir po cijeni (CLV)** kad znak ima 40 pickova sa snimljenim zatvaranjem — za česte znakove (novčić, tanki ELO, domaći/susjed) realno **4–6 tjedana** od Pariza (zima: siječanj); **odluka po ishodu** na 150 pickova po znaku — **proljeće 2027.**; rijetki znakovi (profil točke 1, ozljeda picka) mogu i godinu dana | CLV ≤ −1pp uz interval ispod 0 → "mina po cijeni" (samo prati se); ishod: razlika u istom pojasu cijene ≤ −5pp, interval ispod 0, obje polovice < 0 → **prijedlog tebi** (npr. najviše 1 takva noga po tiketu); suprotna strana nule → PAO. Ništa ne ulazi u model bez tvog odobrenja | DI K26; `python scripts/measure_candidates.py --only K26`; tablica na Dnevnom listiću |
| **Revizija 01.11.2026 — ostatak** (P1, P2, P2b **PROVEDENO 01.11.2026 17:52**) | **P4** plan za pojas 1,35–1,45: "najviše 1 noga po tiketu" tek ako K5 na n = 100 da ≤ −5pp uz interval ispod 0 (~veljača) · **P3** (tvoj ručni korak, neobavezno): tennis-data 2010–2021 samo za jednu čistu provjeru H3 (domaći/susjedni autsajder); prije skidanja kod zamrznuti i "na suho" pokrenuti na 2022–26 | — | `revizije/2026-11-01/REVIZIJA_2026-11-01.md` točka 8 i dodatak "Provedba"; pragovi H u `PRAGOVI_REVIZIJA_2026-11-01.md` (NAKNADNO 13:40, 14:11) |
| **K25 — servis/povrat iz TML-a SAMO GLAVNOG ŽDRIJEBA** (18.10.2026, nastavak tvog prelaska na TML) | **test A ODGOĐEN** (tvoja odluka 18.10.2026 19:56: "za drugi put"; besplatno, godine 2010–2019 koje nitko nije gledao); **test B** sam se skuplja od 19.10.2026, provjera kad bude ≥ 700 ATP mečeva (~prosinac) — **13.12.: 240 od ~700 → realno kraj veljače 2027.** | prag zapisan 17:34 prije gledanja: A bolji za ≥ 0,005 log-gubitka u obje polovice i u ≥ 8 od 10 godina; B bolji za ≥ 0,005 uz interval iznad nule naspram sadašnjeg stanja. Tek kad prođu oba → prijedlog nove ere (jedan plaćeni poziv). Na viđenim podacima +0,013 do +0,019 svake godine, ali to je naknadni rez | DI K25; `revizije/2026-10-18/PRAGOVI_C_TML_PROMPT_2026-10-18.md`; osnova koda na grani `tml-era-881d89f8` |
| ~~**TVOJ "PROVEDI" — revizija 25.10.2026**~~ | **PROVEDENO 25.10.2026 11:49** (tvoj "provedi sve što smatraš korisnim") | P1 panel vijesti zamijenjen (Google News: samo priče i stvarne ozljede, 3 dana) · P2 detektor ozljeda v2 + K13b · P3 analiza gubitka popravljena · P4 K18 i K10 NE uvedeni, K18b nova serija · P5 pravilo poretka "prvih N" · P7 sigurnosna provjera ključeva prije pusha (čisto). **P6 NIJE proveden** — čeka zimsku pauzu (stavka "Sljedeća era prompta" niže) | MODEL_CHANGELOG 25.10.2026 11:49 |
| **K13b — vijest o OZLJEDI protivnika, strogi detektor v2** (25.10.2026) | 30 riješenih pickova od 26.10.2026 s protivnikom `injury_n2 ≥ 1`, prvih 30 po (datum, vrijeme analize) — realno proljeće 2027. (~3% igrača ima stvarnu vijest). **01.11.: 7 od 30 (−9,8pp)**; **08.11.: 11/30 (−10,3pp) — ZAGAĐENO:** sprema se samo 8 naslova (28 oznaka, vidljiva 4), a 3 od 4 vidljive su krivi igrač (Fritz nosio Filsovu ozljedu) → ne mjeriti dok se ne provede P1 revizije 08.11. | edge te skupine ≥ ostali + 5pp → prijedlog (kod u odabiru, ne prompt); ≤ 0 → samo bilježenje. Snaga ±17pp (probir) | DI K13b; `measure_candidates.py --only K13b` |
| **K18b — hard ATP 250, nova serija** (25.10.2026) — ~~13.12.: PAO → K18 zatvoriti~~ **ISPRAVAK 14.12.2026: ATP Finals je bio krivo označen kao 250; bez njih 23/30, −5,3pp → ČEKA** (odlučuju prvi siječanjski hard 250) | prvih 30 hard 250 pickova od 26.10.2026 (sljedeće 250-ice na hardu tek u siječnju 2027.) | ≤ −5pp → prijedlog "najviše jedna takva noga"; > 0 → K18 zatvoriti; između nejasno | DI K18b; `measure_candidates.py --only K18b` |
| **Omjer protiv ljevaka** | 300 mečeva s ljevakom (25.10.: 162; 01.11.: 178) | ponovno izmjeriti; do tada samo bilježenje | DI "IZMJERENO 26.09.2026" |
| ~~**K1 — prag VRAĆEN na 63 (04.10.2026 19:22, tvoja odluka)**~~ | **ZATVORENO 25.10.2026** | 21 dan od 05.10.: 7 s tiketom, 10 bez (prag je sam odlučio 3 dana), 4 bez runa; 0 od 7 dobitnih (oček. 1,34). Pouzdanost i dalje bez informacije (r −0,09 u eri bccf4742, −0,03 prije) → prag 63 ostaje i ne pomiče se po pouzdanosti | DI "IZMJERENO 25.10.2026" |
| **Noćna sesija (samo bilježenje)** | **PROVJERENO 08.11.2026 12:08 (revizija 08.11.): 69 noćnih od 05.10.** — noć +2,1pp, dan −5,5pp, razlika u istom pojasu +7,4pp [−5,2, +19,8]; STARO +7,7pp → **prag NIJE ispunjen** (noćni interval prelazi 0) | smjer isti u dvije ere, na obje razine turnira, unutar 14 turnira (+8,8pp) i u svakoj rundi; jutro (< 13 h) −8,3pp (n=123, obje ere ≈ −8/−9) → **skeptik 08.11.2026 12:22: SUMNJIVO** (razliku nose naši autsajder-pickovi i "prvi val dana"; za "uvijek favorit" noć − dan +2,2pp) → ostaje praćenje bez K broja; "jutro" NIJE kandidat (P4 samo ako ti želiš) | `context_snapshot.session`, `local_time`; revizija 08.11. ideja 1 |
| **K21 — favorit u QF/SF/F protiv boljeg servera** (tvoja ideja o četvrtfinalima, 04.10.2026) | kad bude ≥ 150 NOVIH ATP mečeva nakon 13.09.2026 (~godinu dana; ~130 godišnje) — nakon što osvježiš `.cache/tennis-data/2026.xlsx` | povijest: −4,1pp (n=617) — skeptik SUMNJIVO (23 testa u sesiji, nema neovisne potvrde). Prolazi: edge ≤ −4pp, interval ispod nule, obje polovice novog razdoblja < 0 → prijedlog kazne pri izboru tiketa (ne u promptu); pada: edge ≥ 0 | DI K21; `python revizije/2026-10-04/skripte/r_lab2.py --od=2026-09-14` · **18.10.2026 15:46: `2026.xlsx` osvježen (do 06.10.), LAB obnovljen — K21 n = 9 od 150, ČEKA** |
| ~~**K17 — pick s "High" scouting profilom**~~ | **PAO i zatvoren 18.10.2026** (n=43, +13,7pp; spojeno −0,3pp) — kazna nikad nije bila u kodu | — | DI K17 |
| ~~**TVOJ "PROVEDI" — revizija 18.10.2026**~~ | **PROVEDENO 18.10.2026 13:02** (tvoj "kreni, 1a 2a 3a") | B1 bazne stope analize gubitka popravljene + četiri nove oznake umjesto SIGNAL CONFIRMED; B2 bonus za konsenzus ugašen; B3 recenzent (L4), K22 i Nose (K24) u `measure_candidates.py`; B4 sažetak dana bez tiketa kaže pravi razlog | `revizije/2026-10-18/REVIZIJA_B_2026-10-18.md` |
| **K22 — ELO jaz i servis/povrat od 14.09.** | 150 hard pickova od 19.10.2026 (25.10.: 74; ELO r +0,18, servis+povrat −0,08; **01.11.: 137** — ELO r +0,15 [−0,02, +0,31], servis+povrat +0,02 → presuda tijekom Pariza; **08.11.: 190 — ELO r +0,10 [−0,04, +0,24], servis+povrat +0,00 → ne prolazi (interval prelazi 0), nije ni pao → ČEKA +150**) | r ≥ +0,10 (interval iznad nule, obje polovice) za ELO ili servis+povrat → prijedlog bonusa/težine; oba ≤ 0 → pada. Sada od 14.09.: +0,19 i +0,18 (n=169), prije 0 i obrnuto | DI K22 · od 18.10. mjeri `measure_candidates.py` (K22). **Povijest ga NE podupire** (kritičar 18.10.): LAB r(ELO jaz) +0,00, servis+povrat +0,02 (n=12.320); B4b uz kontrolu pojasa +0,4pp; rez "od 14.09." odabran naknadno |
| **K24 — Nose u sjeni (nose-v1)** (tvoja odluka 1a, 18.10.2026) | od prvog runa s Noseom (~19.10.): G1 mina i G2 vrijednost na protivniku — probir n=60 (G1 ~kraj prosinca, G2 ~5 tjedana), odluka n=150; G3 vlastita procjena n=300 (~2 mjeseca). **25.10.: G1 10 (−14,2pp), G2 22 (+1,4), G3 r −0,12 (74); 01.11.: G1 17 (+3,7pp — "mine" prolaze bolje), G2 38 (+0,8), G3 r +0,005 (137)** | presuda ZAMRZNUTA na prvih 60 (probir) / 150 (odluka) / 300 (G3) po datumu; G1: IZBJEGAVAJ ≤ −5pp, interval ispod 0, obje polovice < 0 I ≤ −3pp naspram ostalih pickova u istom pojasu cijene → prijedlog; G2 zrcalno; G3 r ≥ +0,10. Povijest: NO PICK na favoritu +1,3pp, razilaženje s cijenom −1,5pp → realno očekuj PAO (šansa prolaza ~1%, kritičar) | DI K24; `python scripts/measure_candidates.py --only K24` |
| **K23 — "zalet protiv boljih servera" precijenjen (S1 obrnuto)** + **K21** + dubina 4+ | kad osvježiš `.cache/tennis-data/2026.xlsx` (ručno, tennis-data.co.uk) | jednom pokrenuti na ATP mečevima nakon 13.09. s pragovima iz DI (K23: ≤ −3pp, interval ispod nule, obje polovice < 0) | DI K21, K23 · **18.10.2026 15:46: pokrenuto na novim mečevima — S1 n = 4, dubina 4+ n = 1 → ČEKA (2027.)** |
| **K10b — izričit bonus po pojasu kvote** | zasebno testiranje (nije hitno) | prvo simulacija tiketa po varijantama bodovanja, pa prag prije dva turnira; oprez: povijest 1,35–1,43 +3,7pp | DI K10, K10b |
| **Upozorenje AI recenzenta (samo praćenje)** | 30 novih označenih noga od 19.10.2026 (25.10.: 3 — pogođen 1; 01.11.: 7) | uparena razlika ≤ −5pp i interval ispod nule (spojeno) → tek tada kandidat; sada opis (svih 49: −6,0pp, novčić 25/49) | DI "IZMJERENO 18.10.2026" · od 18.10. mjeri `measure_candidates.py` (L4) |
| ~~**K18 — hard ATP 250 turniri**~~ | **OKINUT 25.10.2026 i NE UVODI SE** (odluka po preporuci, tvoj "provedi sve što smatraš korisnim") | prvih 30 po datumu i vremenu analize −5,3pp, ali 74 od 88 pickova su Lyon/Bruxelles/Almaty (bez njih +14,5pp, n=14); noge tiketa iz 250-ica +8,6pp (n=21); povijest +0,1pp; pravilo bi od 27.09. blokiralo 4 od 13 tiketa (i jedini dobitni). Nastavak: K18b gore | DI K18, "K18 i K10 — ODLUKA 25.10.2026" |
| **K19 — povratak nakon pauze od 21+ dan** | 40 mečeva od 27.09.2026 (25.10.: 22; 01.11.: 25) | isti smjer kao na tržištu → ±2pp; obrnuto → odbacuje se. Povijest 27.09.: −2,5pp, ali polovice različite (slab znak) | DI K19 |
| **K5, K10** (K9 PAO, K11 ZATVOREN 04.10.; K8 se od spajanja odjeljaka 26.09. ne može mjeriti) | K5: n ≥ 100 (25.10.: 35, −0,0pp; **01.11.: 48, −3,9pp**; tvoja točka 4 — pojas 1,35–1,45 STARO −5,0 / NOVO −7,4pp, plan P4 u reviziji 01.11.); K10: 25 po pojasu — **dosegnuto, okinut drugi put (18.10. i 25.10.)** | K5 svoj prag; **K10: oblik se nije ponovio (dulje kvote lošije: 1,65–1,85 −13,1pp), povijest: pojasevi tržišta ravni ±2pp → NE provodi se (odluka 25.10.2026)**; ostaje K10b | DI K5, K10; `measure_candidates.py` |
| ~~**Konsenzus kladionica**~~ | **BONUS UGAŠEN 18.10.2026 12:37** (tvoja odluka 3a) | nije potvrđen (n=40, −0,4pp ±13,9); stara vrijednost 4.0 čuva se u `_CONSENSUS_GAP_BONUS_DO_18_10`; signal se i dalje bilježi i prati (KONS). Ponovni test samo uz prag zapisan unaprijed. **Rok 31.10. prošao: n=57, −0,4pp → ostaje ugašen. Odds API pokriva i Basel i Beč (svih 60 pickova imalo je konsenzus)** | `agent/ticket_builder.py` |
| ~~**Odds API — ključ deaktiviran**~~ | **RIJEŠENO 18.10.2026 11:24** | novi ključ besplatnog plana upisan u GitHub Secrets i `.env`; besplatni `/sports` poziv: status 200, **500/500 kredita**. Večernje snimanje smanjeno na **1× dnevno (17:30 UTC)**. Pratiti potrošnju: `kredita preostalo` u ispisu daily runa; za Australian Open (siječanj) pomaknuti termin — **13.12.: prijedlog P5, dva termina ~23:30 i ~06:30 UTC za trajanje AO, pripremiti do ~15.01.** | `.github/workflows/market_close.yml` |
| **Snimanje zatvarajućih kvota — novi termin 08:30 UTC, prozor 4 h** (26.10.2026 20:01, tvoja odluka "B") | prvi zakazani run 27.10.2026 (~11:30–13:30 po našem), pa do kraja Basela i Beča (01.11.). **PROVJERENO 01.11.2026 (revizija): radi** — 27.–31.10. svaki dan 2–6 mečeva po turniru, uhvaćenih 0,1–3,8 h prije početka | GitHub → Actions → Market Close Capture → zadnji run → redak "Zapisano N redaka, M meceva": očekivano 3–6 mečeva dnevno. Ako dva dana zaredom (dok turnir traje) piše "Nijedan mec ne pocinje u tom prozoru" → GitHub kasni drukčije, termin pomaknuti. **Siječanj: za Australian Open termin pomaknuti** (08:30 UTC je ondje večer) | `.github/workflows/market_close.yml` |
| **K20 — Intuicija (naučeni signal u sjeni)** | **dvije provjere:** 150 riješenih procjena — **NAPRAVLJENA 25.10.2026: n=209, r −0,035 (trebalo ≥ 0,14) → NIJE PROŠLA, uči dalje** — pa 300 — **NAPRAVLJENA 08.11.2026 12:08: n=325, r −0,054 (treba ≥ 0,12), gornja trećina −3,4pp → NIJE PROŠLA**; tiha Intuicija = tržišna cijena (nikad ne bira autsajdera); sljedeća na 600, poslije svakih +300. **Mail sa stanjem stiže sam 15.11.2026 i 15.01.2027**. **13.12.: n=363, r −0,033 (javljeno); uz pravi r ≈ 0,034 šansa prolaza na 600 je ~2% → prijedlog zamrzavanja (P7)** | uz 150 treba r ≥ 0,16, uz 300 r ≥ 0,12 (interval iznad nule) i gornja trećina ≥ +3pp → prijedlog bonusa pri izboru tiketa (i za autsajdere); inače uči dalje u sjeni | DI K20; `python scripts/intuicija_report.py` |
| ~~**K14 — Davis Cup**~~ — **13.12.2026 tvoja odluka: Davis Cup potpuno van, K14 se ne provodi** (5 riješenih od 20); zatvaranje u DI i isključenje = P3/P7 | — | — | DI K14 |
| ~~**Clay težine**~~ **RIJEŠENO 14.12.2026: blok težina izbačen iz prompta (era clay b513dd20)** | prije prve zemlje 2027. (siječanj 2027.) — **13.12.: riješiti brisanjem bloka težina u eri prompta (P4)** | aktivna v17 nastala je iz auto-feedbacka na analizama gubitaka (ELO spušten na 11%) — vratiti na v13 ili izjednačiti s hardom | Supabase `model_weights`; MODEL_CHANGELOG 26.09.2026 20:46 |

## ČEKA — ideje i popravci bez roka

- ~~**Skeptik v2 (prijedlog 14.12.2026 15:07, čeka tvoj znak):**~~ **PROVEDENO 14.12.2026 (tvoj "istančaj skeptika sa svim preporukama") — vidi NAPRAVLJENO.**
  - **Bilježenje presuda:** tablica "presuda → što se kasnije dogodilo", da se vidi predviđa li SUMNJIVO
    stvarno pad.
  - **Prvo sam računa:** dobiva samo putove i prag zapisan unaprijed, a moj opis tek nakon svog izračuna.
  - **Gotovi alati:** permutacija po pojasu cijene, bootstrap po turnirima, snaga i polovice, da provjere
    pokreće sam.
  - **Nove pouke u popisu:** isti turnir u povijesti (curenje TML-a), krive razine (Finals kao 250),
    "PADA ≠ ODBAČENO", slaba snaga log-gubitka za rijetki signal, broj pogleda na iste podatke.
  - Kod: `.claude/agents/skeptik.md`. Model predviđanja se ne dira.
- ~~**Push na GitHub**~~ — **NAPRAVLJENO 18.10.2026** (tvoje odobrenje; commiti b57c0eb, 416a42f i
  TML commit). Push mijenja kod za idući ručni dnevni run i Streamlit. CI s testovima ne postoji
  (nijedan workflow se ne pokreće na push), pa se testovi vrte lokalno prije pusha. Povratak:
  `git revert <sha>` pa push; scouting `b_scouting_vrati.py --vrati`.
- **Servis/povrat: TML 12 mj. se PRATI uz RapidAPI od 18.10.2026 15:47 (tvoja odluka).** Bilježi se uz svaku analizu, a Nose ga koristi.
  - ~~Prelazak modela na TML~~ — **18.10.2026 19:44 izmjereno i NIJE uveden** (vidi dnevnik):
    TML sa svim razinama (Challengeri, kvalifikacije) procjenjuje igrače jednako ili lošije od
    karijere. Nastavak je K25 (samo glavni ždrijeb) gore u zakazanim provjerama.
  - Tablica: `config/tml_forma_12m.json`, osvježava se prije svakog dnevnog runa.
- ~~**Sljedeća era prompta — dvije stavke iz Šangaja (18.10.2026):**~~ **PROVEDENO 14.12.2026 09:29 (P4, era hard fc3fb0a5): težine van, rejting = jedna kategorija, forma×kvaliteta i umor više nisu potvrda; H2H iz TML-a NIJE (ne tuče kvotu, veći posao).**
  - (1) pravilo 2 ("dvije neovisne kategorije → 70%+") neka kaže da ELO, rang i omjer na podlozi
    NISU neovisne potvrde (Zverev–ADF);
  - (2) blok težina maknuti ili ELO vratiti na 22 (v18 je nastala iz automatske petlje nad 10
    poraza i 10 pobjeda, a model težine ne koristi).
  - (3) *dodano 25.10.2026 11:24:* redak "Average opponent ELO context" (forma × kvaliteta) više ne
    smije biti druga potvrda — kad je pick bolji po njoj, NOVO −9,0pp u istom pojasu (n=116), STARO
    hard −4,2pp; agent ga koristi u ~2/3 poraza Lyona/Bruxellesa/Almatyja. Uz to umor kao "strong
    filter" (stavka niže). Pravilo 15 ostaje (25.10.: nejasno, ne briše se).
  Ništa novo se ne dodaje. **Kada (25.10.2026 11:50):** u zimskoj pauzi (prosinac 2026., nakon
  Pariza i ATP Finala), sve stavke odjednom, uz jedan plaćeni probni poziv — tada nova era ne reže
  mjerenja usred sezone (K22, K24, K5/K10).

- **Drugi izvor tržišnog konsenzusa za ATP 250.** The Odds API pokriva samo GS, Masters i
  nekoliko 500-ica; na ostalim turnirima jedini potvrđeni tržišni signal ne postoji. Treba
  odabrati izvor (i možda platiti) — korisnikova odluka. *Dopuna 27.09.2026 11:09:* jedan
  javni projekt (`gmalbert/tennis-predictions`) vuče kvote više kladionica za sve teniske
  mečeve iz nedokumentiranih Flashscore adresa, bez ključa. Besplatno, ali može puknuti bilo
  kad i vjerojatno krši uvjete stranice — samo kao opcija za tvoju odluku.

- **Vijesti po igraču.** ESPN i BBC od 13.09. nisu dali nijednu vijest o igračima koje
  analiziramo (0 od 43 analize) — pišu o vrhu tablice. Treba izvor koji traži po imenu
  igrača. Bez toga se K13 (vijesti o ozljedama) ne može izmjeriti.
  *Rješenje nađeno 27.09.2026 11:09:* Google News RSS pretraga po imenu (besplatno, bez
  ključa) — probano na Machaču, vratio je 50+ članaka, među njima i vijest o njegovoj ozljedi
  stopala s Roland-Garrosa. **NAPRAVLJENO 27.09.2026 12:00:** bilježi se uz svaku analizu
  (model ne vidi); K13 se mjeri kad bude 40 pickova protiv igrača s vijesti o ozljedi (DI K13).
  *Izmjereno 25.10.2026 11:24:* Google News je svjež (medijan 1 dan, 154/154 igrača), ali 76% su
  najave, rezultati i kladionice, a od 15 oznaka ozljede stvarne su 3–5 (ostalo umirovljenje
  karijere, walkover, tuđa ozljeda) → K13 (21/40) je zagađen. Panel ESPN/BBC na listiću pada
  (4 od 12 pogodaka o pravom igraču i svježe; "Fils" pogađa "Monfils").
  **PROVEDENO 25.10.2026 11:49:** panel sada čita spremljeni Google News (samo priče i stvarne
  ozljede, zadnja 3 dana); uz stari detektor bilježi se i strogi v2 (K13b gore).

- ~~**Povijesni laboratorij**, **radni tijek u Claude Codeu** (CLAUDE.md, `/oblikuj`,
  `/mjerenje`, `/kraj-sesije`, skeptik) i **pregled prompta** (izvještaj)~~ — **NAPRAVLJENO
  27.09.2026 12:00**, vidi dnevnik. Pregled prompta primijenjen 27.09.2026 12:17 (era bccf4742).
- **Winston-Salem: traženje turnira odustaje nakon 5 pokušaja** pri razrješavanju rezultata,
  pa dio analiza ostane nerazriješen. Prijedlog od 31.08.2026, čeka odobrenje.
- **Nesigurnost brojki u promptu** (npr. hold% je procjena ±8pp, a prikazuje se kao
  činjenica). Otvoreno od 08.08.2026; ide uz sljedeću veću izmjenu prompta (DI točka 4).
  *27.09.2026 12:17:* namjerno NIJE ušlo u eru bccf4742 — to bi bio novi tekst u promptu, a ta era je
  samo micala izmjereno krivo. Hold% je u promptu već označen kao procjena i "nije drugi signal".
- **Model može samo spustiti pouzdanost, nikad promijeniti stranu picka.** Otvoreno od
  29.08.2026.
- **Kvaliteta zraka (AQI) uz vrijeme** (04.10.2026 19:38): tvoj komentar o Đokovićevom "teškom
  disanju" u Pekingu — zabilježena vlaga bila je 11% (suh zrak), pa vlaga nije uzrok; vjerojatnije
  smog. OpenWeather ima besplatan Air Pollution API (isti ključ, koordinate već dolaze uz prognozu).
  Prijedlog: samo BILJEŽITI PM2,5/AQI u `context_snapshot` (model ne vidi), pa izmjeriti kad bude
  dovoljno mečeva u Aziji. Čeka tvoj OK.
- **Umor/odmor iz prompta kao "strong filter"** (04.10.2026 18:33): na 12.324 meča ne nosi ništa
  povrh cijene (manje setova na turniru −0,3pp n=7.367; umorniji u QF+ −0,2pp n=1.056), a model ga
  koristi u 60% "Own read" odjeljaka. Ide uz sljedeću izmjenu prompta (nova era): maknuti kao potvrdu,
  ništa novo ne dodavati. Revizija 04.10., točka 13 C.
- ~~**"Intuicija" — naučeni signal**~~ — **NAPRAVLJENO 27.09.2026 12:34** (u sjeni), vidi dnevnik i K20 gore.
- **Drugi AI model kao neovisni analitičar** (mjeri se predviđa li slaganje dvaju modela
  bolje od jednoga). Niski prioritet.
- ~~**Čišćenje prompta: odjeljci analize**~~ — **NAPRAVLJENO 26.09.2026 21:27**, vidi dnevnik.
  Stari opis prijedloga:
  Iz prompta maknuti ono što je izmjereno kao krivo, a model to i dalje koristi: blok
  "povijest turnira je najjača varijabla" (pala dvaput izvan uzorka), hard pravila 4/13/16
  (tie-break i "izjednačen servis" — mjereno u krivom smjeru), blok o "kasnim rundama"
  (brojke s krivih oznaka rundi), blok koji potiče autsajdere (proturječi kazni za tržišnog
  autsajdera) i rečenice o "pragu 63%" (u kodu je 60 od 08.09.). Odjeljke 4 i 5 spojiti u
  jedan kratki "Kontekst", servis skratiti na opis. Ništa novo ne dodavati u prompt.
  **Najbolji trenutak: prije sljedećeg dnevnog runa** — era `bce5693b` još nema nijednu
  analizu, pa izmjena ne reže korpus. Posljedica: K1 (prag 60) i kazna za pojas 65-68
  moraju se ponovno izmjeriti nakon jednog turnira. Pravilo 11 (domaći teren) čeka K2.

## ČEKA — na tvoj znak (dogovoreno 27.09.2026 12:00, sada se NE radi)

- **Supabase MCP, samo za čitanje** (`read_only=true`, `project_ref` samo ovog projekta) —
  Claude bi u sesijama izravno čitao bazu umjesto da piše skripte. Treba tvoja jednokratna
  prijava u pregledniku.
- **Playwright MCP + `/run-skill-generator`** — Claude otvori Streamlit aplikaciju, klikne i
  napravi screenshot, da vidi rezultat izmjene na stranicama ("Claude je slijep"). Isplati se
  tek kad budemo mijenjali stranice.
- **rtk** (`winget install rtk-ai.rtk`) — skraćuje ispis naredbi (git, testovi) koji Claude
  čita. Mali dobitak; mjeri se s `rtk gain`, lako se makne.
- **Sonnet 5 umjesto Sonnet 4.6** — jeftiniji po tokenu ($2/$10 naspram $3/$15), ali broji ~30%
  više tokena i razmišljanje mu je uključeno po zadanom (treba veći `_ANALYSIS_MAX_TOKENS`).
  Sonnet 4.6 nije zastario; raditi samo na prijelomu ere, najbolje zajedno s odlukom 3.
- **Skeptik na Opus 5.5, effort high** (razgovarano 14.12.2026 16:01, tvoja odluka: **ne sada**):
  - **Pickovi:** ne mijenja ih, jer skeptik radi samo u našim sesijama, ne u dnevnom runu.
  - **Cijena:** po tokenu dvostruka u odnosu na Sonnet, a po pregledu najviše ~1 $.
  - **Korist:** vjerojatno temeljitije hvatanje grešaka.
  - **Ako se uvede:** u `revizije/SKEPTIK_ZAPISNIK.md` dodati stupac "model", pa nakon ~10 presuda
    usporediti.
- **Dnevna analiza na Opus 5.5, effort high, umjesto `claude-sonnet-4-6`** (razgovarano 14.12.2026 16:01,
  informativno: **ne sada**):
  - **Danas:** pickove bira Sonnet 4.6, effort high, bez uključenog razmišljanja
    (`config/model_config.py`, `agent/predictor.py`).
  - **Izmjereno na 349 analiza od 01.10.:**
    - po analizi ~2.100 izlaznih tokena (najviše 3.808 od stropa 4.000);
    - ~0,05 $ po analizi, ~10 $ mjesečno u sezoni.
  - **Opus:** ~15–30 $ mjesečno, ovisno o tome koliko razmišlja (kod Opusa 5.5 razmišljanje se ne može
    isključiti).
  - **Ako ikad, preduvjeti:**
    - strop `_ANALYSIS_MAX_TOKENS` povećati, jer bi 4.000 rezao odgovore;
    - u `model_stamp` upisati i ime modela, jer se danas bilježe samo `rules_hash` i težine;
    - nova era na početku sezone;
    - prvo paralelno u sjeni na ~300 mečeva.
  - **Očekivanje je skromno:** pickovi su ~tržište zbog INFORMACIJA, ne razmišljanja (višefaktorski
    LAB 14.12.: varijable 66,5%, kvota 68,5%).
  - **Cijena prelaska:** sva mjerenja koja teku uživo kreću iznova (K18b, K27c, K13c, K24, K26).

## Redovito održavanje

- **Supabase je na BESPLATNOM planu** i pauzira projekt nakon ~7 dana male aktivnosti. Od 14.12.2026
  dnevni cron kvota (08:30 UTC) jednom dnevno pročita bazu (`probudi_bazu` u
  `scripts/capture_market_close.py`), i izvan sezone. Ako ipak stigne mail "project will be paused"
  ili je projekt pauziran: otvori supabase.com → projekt → **Restore**. Za par minuta radi, a podaci
  ostaju.

- **Ruka novih igrača:** dnevni run nepoznate igrače dohvaća sam (najviše 150 po runu), ali
  ih ne sprema trajno. Povremeno pokrenuti
  `python scripts/backfill_player_context.py --collect --hands` i commitati `player_hands.json`.
- ~~**Provjera K15**~~ — K15 zatvoren 27.09.2026 (povijesno +0,0pp).
- **Intuicija:** stanje u sjeni `python scripts/intuicija_report.py`. Kad osvježiš
  `.cache/tennis-data/2026.xlsx`, ponovno nauči prior: `lab_data.py` → `lab_features.py` (u
  `revizije/2026-09-27/skripte/`) → `python scripts/intuicija_prior.py`, pa commit.

---

## NAPRAVLJENO — dnevnik

### 14.12.2026 15:30 — Skeptik v2: zapisnik presuda, slijepi izračun, gotovi alati, nove pouke (model netaknut)

Tvoj "istančaj skeptika sa svim preporukama". Skeptik ostaje čuvar na vratima: ne mijenja pickove, ali
ništa ne ulazi u model bez njega i tvog odobrenja. Što je novo:
- **Zapisnik presuda** `revizije/SKEPTIK_ZAPISNIK.md`:
  - 11 presuda od 04.10. do danas, sa svojim izvorima;
  - stanje kalibracije: od 3 presude s poznatim kasnijim ishodom sve 3 su u skladu, a nijedan SUMNJIVO
    nije kasnije potvrđen;
  - u sva 4 pregleda revizija našao je greške ili preglasne tvrdnje prije upisa.
- **Prvo sam računa:** poziv ima tvrdnju, prag, podatke i pitanja. Moje brojke stoje tek ispod crte
  "OPIS POZIVATELJA", a on ih čita nakon svog izračuna.
- **Napada u oba smjera:** traži i lažnu "nulu", ne samo lažni nalaz.
- **Gotovi alati** (`.claude/skills/mjerenje/scripts/`):
  - `provjere.py`: jednim pozivom daje edge s intervalom po turnirima, polovice, ROI, snagu, isti pojas
    cijene, permutaciju po pojasu, monotonost te Holm/BH. Ima samotest; na K28 daje iste brojke kao moje
    skripte.
  - `baza_citaj.py`: Supabase samo GET, a izlaz smije biti samo u `.cache/`.
- **Nove pouke u uputama:**
  - curenje istog turnira;
  - krive razine (Finals upisan kao 250);
  - tiho krivi ELO;
  - snimka koja se prepisuje;
  - "PADA nije ODBAČENO";
  - proxy nije test;
  - rijedak signal i log-gubitak;
  - broj pogleda na iste podatke.
- **Pravila rada:** novi oblik poziva i upis u zapisnik su u `/mjerenje` (koraci 3 i 4), `/kraj-sesije`
  (korak 4) i `CLAUDE.md`.
- **Proba na K28 testu A:**
  - skeptik je radio po novom postupku i njegov se slijepi izračun složio s mojim (643 / 89 / −0,21pp);
  - sam je našao novu slabost: 37 od 89 neslaganja su mečevi s gotovo izjednačenim ELO-om;
  - presuda: DRŽI kao "nije potvrđeno".
- **Gdje:**
  - `.claude/agents/skeptik.md`;
  - `.claude/skills/mjerenje/SKILL.md` i `scripts/provjere.py`, `scripts/baza_citaj.py`;
  - `.claude/skills/kraj-sesije/SKILL.md`;
  - `revizije/SKEPTIK_ZAPISNIK.md`.

### 14.12.2026 15:07 — K28 test A na našim mečevima: predznak nije ponovljen (samo mjerenje)

Tvoje odobrenje: "možeš pokrenuti našu prvu K28 provjeru na našim podacima".
- **Što:** ELO favorit (podloga) ≠ favorit SuperSport kvote. 643 naša meča od 08.08. do 22.11., od toga
  89 neslaganja. Definicije i prag su zapisani prije ishoda.
- **Ishod:** favorit kvote pobijedio je 56,2%, a kvota je govorila 56,4%. Edge je −0,2pp [−8,0, +7,0].
  **PADA po pragu**, ali uz n=89 to znači "nije potvrđeno", ne "odbačeno".
- I da je K28 stvaran, SuperSport marža ga ovdje pojede (ROI −6,1%). Ostaje samo test B na novim
  tennis-data mečevima.
- **Gdje:** `revizije/2026-12-14/skripte/r_k28_test_a.py`, DI K28 "TEST A — ISHOD", pragovi u
  `PRAGOVI_VISEFAKTORSKI_2026-12-14.md` (dodatak 15:06).

### 14.12.2026 14:51 — Višefaktorska analiza, provjera Supabasea i buđenje baze (model predviđanja netaknut)

Tvoja pitanja: "zašto Intuicija, umor, brzina terena, LL/Q i tie-break ne utječu na nos i pickove,
možemo li išta isčitati, možeš li višefaktorski i viševarijabilno", te "pogledaj Supabase".

**Višefaktorska analiza (samo mjerenje):**
- **Što:** 12.752 ATP meča 2022.–2026. Za svakog igrača ~40 varijabli u 10 skupina, svi modeli zajedno
  (linearni i stabla s kombinacijama), hod naprijed, prag zapisan prije podataka.
- **Ishod je PADA.**
  - Varijable same pogađaju 66,5% mečeva, a kvota 68,5%.
  - Kvota i sve varijable zajedno pogađaju 68,5%, kao sama kvota.
  - Dobitak naspram kvote je +0,00003 uz prag +0,002.
  - Nijedna od 10 skupina ne prolazi, uključujući umor, teren, Q/LL i tie-break.
  - Isto je u 4 provjere otpornosti.
- **Zašto ne utječu:** kladionice već gledaju iste podatke, pa varijable ponavljaju kvotu.
- **Jedna stvar se vidi, kandidat K28:** kad statistika i kvota ne slažu oko favorita, favorit kvote
  pobjeđuje češće nego što kvota kaže.
  - 2024.–2026.: +4,0pp;
  - 2023., s pragom unaprijed: +6,8pp;
  - unutar istog pojasa kvote je isto, a permutacija prolazi.
  - Skeptik kaže SUMNJIVO, pa K28 ne ulazi u model. Potvrda ide na novim mečevima (ČEKA).
- **Gdje:**
  - izvještaj `revizije/2026-12-14/VISEFAKTORSKI_2026-12-14.md`;
  - pragovi `PRAGOVI_VISEFAKTORSKI_2026-12-14.md`;
  - skripte `revizije/2026-12-14/skripte/r_multi_*.py`;
  - DI: K28 i "IZMJERENO 14.12.2026".

**Supabase (provjera samo čitanjem):**
- **Migracija:** stupci `pick_source` i `model_pick` postoje. Svih 805 nogu ima izvor (799 model,
  6 nos-autsajder). `tickets_povijest` postoji i prazna je, kako i treba do prvog ponovnog runa.
- **Podaci su čisti:**
  - 156 tiketa: 72 izgubljena, 9 dobitnih, 75 "samo analiza";
  - nijedan tiket ni noga nisu zapeli na "pending";
  - nema noga bez tiketa ni dvostrukih tiketa za isti dan;
  - 1.043 analizirana meča.
- **Sitnica:** od kolovoza 22 analizirana meča nemaju upisanog pobjednika (6 Davis Cup, 4
  Winston-Salem, ostalo pojedinačni). Tiketi nisu pogođeni; mjerenja imaju 22 meča manje.

**Buđenje baze:**
- **Problem:** Supabase na besplatnom planu pauzira projekt nakon ~7 dana male aktivnosti. Izvan
  sezone ništa automatsko ne dira bazu (zadnji upis 23.11.), pa bi prvi siječanjski run naišao na
  pauziranu bazu.
- **Rješenje:** dnevni cron kvota sada jednom dnevno pročita jedan redak. Samo čita, a greška ga ne
  ruši.
- **Kod:** `scripts/capture_market_close.py` (`probudi_bazu`).
- **Testovi:** 3 nove provjere u `test_cap_and_weather.py` (sekcija 59). Probano i na pravoj bazi.

### 14.12.2026 10:38 — Ispravci nakon neovisnog QA-a (na istoj grani, čeka migraciju i push)

Drugi agent provjerio je provedbu po QA dokumentu i rekao "ne smije u master". Našao je dva propusta;
oba sam unio ja i oba su popravljena:
- **Odmor i opterećenje:** kad sam Davis Cup izbacio iz forme, nestao je i iz računa odmora. Sada
  forma ostaje bez ekipnih mečeva, a odmor, mečevi i setovi u 7 dana te zadnji meč broje sve mečeve.
  Kod: `agent/data_fetcher.py` (`get_recent_form` vraća i `matches_all`), `agent/run_daily.py`
  (`_load_matches`).
- **Povijest tiketa (B1.7):** ponovni run istog dana stari tiket više ne briše. Stari dobiva status
  "zamijenjen" i ostaje s nogama, a listić, statistika i plaćena analiza gubitka ga preskaču. Arhiva
  ga pokazuje zasebno. Kod: `database/supabase_client.py` (`supersede_ticket`), migracija točka 4 u
  `database/schema.sql`.
- **Sitno:**
  - United Cup ne ulazi u sezonske pobjede (API ga vodi kao ATP 250, pa se prepoznaje po imenu);
  - oznaka nosa u popisu pickova na listiću i u arhivi;
  - 4 komentara dobila sat.

Nije dirano: pravilo 4 za travu (stavka u ČEKA, svibanj 2027). Testovi: oba prolaze, uz 14 novih
provjera.

### 14.12.2026 09:38 — Provedba zimske revizije (na grani `zima-2026-12`, čeka tvoju migraciju i push)

Tvoj "kreni s implementacijom, napravi sve što smatraš da je najbolje". Što je napravljeno:
- **Zapis onoga što smo stvarno igrali (P1):**
  - noga tiketa zna je li modelova ili nosova;
  - ponovna analiza više ne briše trag;
  - stari tiket se prije brisanja arhivira;
  - listić piše NOS-AUTSAJDER umjesto krivog "NO SELECTION";
  - K27b broji iz nogu tiketa.
- **Nos (P2):** ne igra protiv picka koji je sam potvrdio. I dalje sam stavlja autsajdera kad vidi
  priliku. Uz to postoji prekidač.
- **Ekipna natjecanja (P3):** Davis Cup i United Cup potpuno van.
- **Zimska era prompta (P4):** težine van, a forma × kvaliteta i umor više nisu potvrda. Era hard
  fc3fb0a5. Jedan probni poziv je prošao.
- **Australian Open (P5):** snimanje zatvarajućih kvota.
- **ATP Finals:** vlastita razina (bio je krivo "ATP 250").

Pazi:
- **Ispravak revizije 13.12.:** K18b nije pao. ATP Finals ga je zagadio; bez njega je 23/30, −5,3pp →
  čeka siječanj.
- **P6 nije proveden:** simulacija bez value bonusa lošija je za 2pp.
- **P2 u simulaciji:** jedan dobitni tiket manje (u granicama slučajnosti); prati se kao K27c.

Gdje:
- `revizije/2026-12-13/ZAVRSNA_REVIZIJA_2026-12-14.md` (sažetak i kako sustav radi);
- MODEL_CHANGELOG 14.12.2026 09:35; DI "STANJE 14.12.2026".


### 13.12.2026 19:39 — Zimska revizija: rezultati, tvojih 9 pitanja, Hard model, nos i alati (samo analiza)

Tvoj zahtjev: detaljna revizija bez ikakve izmjene sustava. **U kodu, bazi, težinama, pragovima,
nosu i konfiguraciji ništa nije mijenjano.** Novi Excel (Downloads, 13.12.) i svježi TML kopirani su
u nove mape, a stari podaci su netaknuti.

Najvažnije:
- **Kecmanović / Jodar:** to nije greška modela nego nos-autsajder.
  - Baza pamti modelov pick, a tiket nosov (6 nogu od 09.11.).
  - Listić krivo piše "model's lean, NO SELECTION".
  - Oznaka "na tiketu" se prebriše ponovnom analizom, pa K27b broji 4 umjesto 5.
  - Popravak je P1.
- **Proturječje:** u 4 od 5 slučajeva nos je modelov pick POTVRDIO, a onda igrao protivnika (P2).
- **Rezultati od 05.10.:** 306 analiza, −2,1pp naspram cijene, agent = "uvijek favorit". Tiketi:
  19 igranih, 4 dobitna, ROI −2,8%.
- **LL/Q:** Q je točno cijenjen (+0,5pp, n=2.152, odbačeno); LL na čistim godinama 2022.–24. −3,0pp
  (n=359), unutar slučajnosti.
- **Brzina terena:** stabilna osobina turnira (r 0,60), ali ne tuče kvotu. Prvi +4,4pp bio je
  curenje; nakon popravka +2,2pp, a unutar podloge +1,4pp.
- **Tie-break preokreti** (dovršeno 20:36; 3.309 tie-breakova poen po poen):
  - djelomično postojana osobina (r +0,28), nije kvaliteta;
  - ne tuče kvotu (+0,2pp [−1,8, +2,3], n=1.776), odbačeno;
  - simulacija nije rađena (pravilo unaprijed).
- **Statistika udaraca:** forhend/bekend ne postoji nigdje; winneri i neiznuđene samo na GS-u.
  Novo: API ima zapis poen po poen.
- **K20 = modul Intuicija:** danas bez vrijednosti (vlastiti sloj šuti, šansa prolaza na 600 ~2%).
  Po tvojoj odluci nastavlja u sjeni, a podaci ostaju.
- **Povijest tiketa:** ponovni run istog dana briše raniji tiket (`run_daily.py:1326`) → dodano u P1.
- **Alati s popisa:** ništa za uvesti osim jednokratnog `/security-review`.
- **Kritičar (skeptik):** 3 tvrdnje drže, 2 formulacije ublažene; nađeno da je 13 od 39 snimki nosa
  prebrisano.

**Tvoje odluke (druga poruka):** P1 najveći prioritet; P2 opcija (a) s evidentiranim overrideom; United
Cup van kao i Davis Cup; Intuicija se dalje trenira. **Ništa još nije implementirano.**

Pazi:
- Davis Cup i United Cup isključenje (P3) mora biti provedeno **prije prvog siječanjskog runa**
  (United Cup ~kraj prosinca).
- RapidAPI: ~3.650 GET poziva ukupno (berba tie-breakova), od 75.000 mjesečno.

Gdje:
- `revizije/2026-12-13/` (REVIZIJA, DESIGN_DOC, CHECKLIST, GOAL, QA, PRAGOVI, skripte/);
- ispisi `.cache/rev_2026-12-13/out_*.txt`;
- LAB `.cache/lab_2026-12-13/`.

### 08.11.2026 17:30 — Zatvaranje dana: odluke zapisane u kod i repozitorij (model nepromijenjen)

Tvoj zahtjev: "napravi to što predlažeš i zapiši u komentar i repozitorij koje smo sve promjene danas uveli".

- **Jedan pregled cijelog dana:** `revizije/2026-11-08/SVE_PROMJENE_2026-11-08.md`. Ondje je što je
  uvedeno, što je zadržano, plan za prosinac, što gledati nakon Stockholma i kako vratiti nos.
- **Komentari u kodu (s brojkama i datumom), bez ijedne promijenjene brojke:**
  - Med-Low −4, pojas 65–68 −5 i kazna za autsajdera −5 (ova do prosinca);
  - prag 63;
  - bodovanje tiketa;
  - stare varijable koje kvare nos.
- **Prosinac:**
  - kazna za autsajdera i value bonus postaju naučeni znakovi nosa;
  - kandidat za novi znak je točan H2H iz TML-a;
  - sve uz simulaciju i tvoje odobrenje (nova stavka u "ČEKA").
- **Testovi:** svi prolaze, a era prompta je ista.
- **Gdje u kodu:**
  - `agent/predictor.py` (iznad `_SCOUTING_MEDLOW_PENALTY`);
  - `agent/ticket_builder.py` (prag 63, `_score_combo`);
  - `agent/nos_odluka.py` (iznad `PROZOR_DANA`).

### 08.11.2026 17:20 — Provjera postojećih kazni, praga 63, bodovanja i "maknutih" varijabli (samo mjerenje)

Tvoj zahtjev: provjeriti mjere koje su i danas na snazi i bi li išta od maknutog pomoglo nosu. Ništa nije
mijenjano u modelu.

- **Kazne:**
  - Med-Low −4 ostaje (pickovi koje je spustila ispod 63 pogodili su 3 od 11, a kvota je očekivala 63%);
  - pojas 65–68 −5 ostaje (−3,7 / −4,4pp, dosljedno u svim polovicama);
  - kazna za autsajdera je danas otprilike nula (nejasno), pa ostaje dok se ne skupi više.
- **Prag 63:** ostaje (60–62,9 je −9,0pp na zadnjih 5 tjedana).
- **Bodovanje tiketa:** u simulaciji s nosom sitni dijelovi gotovo ne mijenjaju izbor, pa nema promjene.
  Zajednička vjerojatnost iz tržišta bila bi lošija (+50% naspram +62%).
- **Maknute varijable:** nijedna nije kandidat i nijedna ne poboljšava nos. Konsenzus, tie-break i
  pobjede u sezoni ga kvare.
- **Gdje:**
  - izvještaj `revizije/2026-11-08/REVIZIJA_2026-11-08.md`, Dodatak 2;
  - registar DI "IZMJERENO 08.11.2026 17:19";
  - skripte `r_provjera_modela.py` i `r_bodovanje_sim.py`.

### 08.11.2026 16:44 — Nos dobiva pravo odluke (nos-odluka v1) + provedba revizije 08.11. (P1, P2, P3, P5, P6)

Tvoja odluka: "moramo dati nosu moć da donosi odluke ... ne zanima me ako je rezultat slučajan na malom
uzorku ... nešto danas moramo mijenjati", pa "isto napravi s prijašnja 3-4 turnira i takav nos postavi".

- **Što nos sada radi (od sutrašnjeg runa, Stockholm):**
  - svaki pick dobiva "ocjenu nosa" iz znakova (jak ELO, kratka kvota 1,20–1,35, noć, scouting, protivnik
    s profilom tvoje točke 1, domaći protivnik / jutro, Noseovo upozorenje, mlađi pick, pauza...);
  - ocjena pomiče pouzdanost ZA TIKET najviše ±6 boda — pick od 58 može na tiket, a pick od 66 može ispasti;
  - smije igrati NAJVIŠE JEDNU nogu na autsajdera kad Nose vidi vrijednost na protivniku, a model nije uvjeren;
    na dane kad favoriti sami ne slože kvotu 4+, nos zato može složiti tiket;
  - recenzent tiketa tu nogu ne smije maknuti;
  - nos UČI svako jutro (GitHub, prije runa) iz svih riješenih pickova zadnjih 120 dana.
- **Kako je odabran:** simulacija na 5 turnirskih tjedana (27.09.–07.11.), uvijek s težinama naučenim
  samo prije tog dana. 11 inačica, a odabrana ima najbolji edge nogu:

  | inačica | tiketa | dobitnih | ROI | edge nogu |
  |---|---|---|---|---|
  | odabrana (prozor 120) | 26 | 7 | +62% | +14,3pp |
  | bez nosa | 17 | 5 | +24% | +5,9pp |

- **Ograda (iskreno):** svih 25 kandidata za autsajdera pogodilo je samo 7 (ROI −28%). U simulaciji su
  dobro prošli jer su na tikete ušli najjači u danu. Razlike drži nekoliko tiketa — prava presuda je K27.
- **Ostalo provedeno:**
  - vijesti: detektor ozljeda v3 (više ne pripisuje ozljedu krivom igraču) i svi označeni naslovi se spremaju;
    nos-ploča uz znak pokazuje i naslov; K13b zagađen → nova serija K13c;
  - popis "samo analiza" složen po pouzdanosti (Fritz @1,21 uz 70 više ne nestaje);
  - ispis jučerašnjih nogu: zašto se par s jučerašnjeg tiketa danas (ne) pojavljuje;
  - H2H i marža kvota spremaju se uz analizu; glasno upozorenje na kvote bez marže;
  - Dnevni listić: redak nos-odluke po paru, tablica težina, tablica autsajdera po rundi.
- **Što NIJE dirano:** prompt analize i era (`rules_hash`), prag 63, 3–6 nogu, kvota 4–50. TML statistika
  u promptu nije uvedena (izmjerena kao šum); čišćenje prompta ostaje za prosinac.
- **Prekidači za povratak** (`config/model_config.py`): `NOS_ODLUKA_ON = False` (stari izbor),
  `NOS_AUTSAJDER_ON = False` (bez autsajdera).
- **Gdje u kodu:**
  - `agent/nos_odluka.py` (novo), `scripts/nos_tezine.py` (novo), `config/nos_tezine.json` (novo);
  - `agent/run_daily.py`, `agent/ticket_builder.py`, `agent/player_news.py`, `agent/nos_ploca.py`;
  - `agent/predictor.py` (samo verzija snimke 24), `database/supabase_client.py`, `config/model_config.py`;
  - `pages/1_Dnevni_Listic.py`, `scripts/measure_candidates.py` (K13c, K27), `.github/workflows/daily_ticket.yml`.
- **Pregled za GPT-astru:** `revizije/2026-11-08/IZMJENE_ZA_PREGLED_2026-11-08.md`.
- **Commit `bf185c9`, pushano 08.11.2026 16:49** — sutrašnji run i Streamlit već koriste novi kod. Povratak: prekidači gore ili `git revert bf185c9` pa `git push origin master`.
- **Pazi:** testovi 2 × SVE PROŠLO (nova sekcija 56); sutrašnji run je prvi s nosom — u ispisu traži
  "Nos-odluka (" i "NOS-AUTSAJDER".

### 08.11.2026 12:09 — Revizija Pariza i tvojih 11 ideja (samo mjerenje) + scouting rangovi

Tvoja uputa: sve prvo analizirati i javiti mišljenje, ništa ne implementirati. Iznimka je scouting
("slobodno diraj i Excel i Supabase").

- **Što je napravljeno:**
  - izvještaj `revizije/2026-11-08/REVIZIJA_2026-11-08.md` (Pariz + svih 11 ideja);
  - pragovi zapisani prije računanja u `PRAGOVI_REVIZIJA_2026-11-08.md`;
  - 31 novi test na 12.436 povijesnih mečeva (umor, H2H, runde, 7 kombinacija iz analiza gubitaka);
    **nijedan ne pobjeđuje kvotu**;
  - 13 starih ideja ponovno izmjereno na zadnjih 5 tjedana: **0 kandidata**;
  - pročitane sve analize gubitaka (239).
- **Najvažnije:**
  - **doba dana:** jutro (< 13 h) −8,3pp, večer +4,9pp; prag "noćne sesije" nije ispunjen, a skeptik
    kaže SUMNJIVO (razliku nose naši autsajder-pickovi i prvi val dana) → samo praćenje;
  - **H2H nepotpun:** Zverev–Musetti model je vidio 1 susret, a bilo ih je 5;
  - **detektor ozljeda:** pripisuje ozljedu krivom igraču (naslov o Filsovoj predaji označio je Fritza);
  - **isti par sutradan:** zabrane nema; nestaje zbog nove analize, pravila tiketa i popisa koji
    prikazuje samo najveće kvote;
  - **Intuicija:** pala i 2. provjeru (n=325, r −0,054), i dok je tiha jednaka je cijeni.
- **Scouting (napravljeno):**
  - 79 rangova osvježeno u Supabaseu i Excelu (56 iz dnevnog runa, 23 iz TML-a; 55 igrača bez meča od 18.10. zadržava stari rang, npr. Sinner);
  - tekst profila nije mijenjan (nijedna tvrdnja nema dovoljno dokaza da padne);
  - Excel ima nove listove "Dokazi/Promjene 08.11.2026", a listovi od 18.10. su sačuvani.
- **Čeka tebe:** P1–P6 u tablici "ČEKA" (vijesti, popis "samo analiza", H2H, "jutro" samo po želji,
  tablica rundi, čitač kvota sa screenshota).
- **Gdje u kodu:**
  - ništa nije mijenjano u `agent/`;
  - skripte u `revizije/2026-11-08/skripte/`;
  - povratak scoutinga: `python revizije/2026-11-08/skripte/r_scouting_vrati.py --vrati`.
- **Pazi:**
  - testovi 2 × SVE PROŠLO;
  - commit `1b3c3d4` (revizija i scouting), pushano 08.11.2026.

### 01.11.2026 17:52 — Nos-ploča, analiza gubitka "provjera mine", prikaz na listiću (P1, P2, P2b; predviđanje netaknuto)

Tvoj "napravi P1, P2 i P2b … zapiši sve … idemo se pripremiti za Pariz". Predviđanje, prompt, tiket,
težine i prag nisu dirani (era hard bccf4742).

- **Nos-ploča (P2):** uz svaki analizirani meč dnevni run sada zapiše koji su od 17 znakova bili
  upaljeni za naš pick PRIJE meča. Npr. novčić 1,65+, pojas 1,35–1,45, pick autsajder, tanki ELO,
  tvoja točka 1 (elitni povrat + slab servis u dvorani), domaći/susjed, mlađi pick u prvom kolu
  Mastersa ili od QF, prava ozljeda, pauza 21+, Nose i noćna sesija. Svaki znak nosi razinu dokaza.
  Isto se bilježi za pobjede i poraze, pa kroz sljedeće tjedne vidimo koji znak stvarno miriše na
  minu — bez naknadne pameti. Model to ne vidi, tiket ne koristi.
- **Analiza gubitka "provjera mine" (P1):** nema više tablice razloga (36/30/12%) ni priče o pojasu
  kvote. Tržište se spominje u jednoj rečenici ("tržište je davalo X%, ~N od 10 takvih izgubi").
  Zatim slijede:
  - koji su znakovi ploče bili upaljeni i kako su dosad prošli na pobjedama i porazima;
  - je li tržište prije meča pobjeglo od našeg picka (CLV);
  - kratka priča meča;
  - jedna rečenica "pouka za nos".
- **Dnevni listić (P2b):** ispod Nosea uz svaki par redak 🐽 sa znakovima i razinom dokaza. Na dnu je
  tablica svih znakova: koliko pickova, edge i razlika naspram pickova iste cijene.
- **CLV kao sudac:** novi modul računa pomak kvote do početka meča (isto kao `clv_report.py`). Prvi
  broj: od 27.10. tržište se u prosjeku pomaknulo 0,8pp OD naših pickova (n=26).
- **K26 u registru** (pragovi zapisani prije prvog podatka): probir po cijeni na prvih 40, odluka
  po ishodu na prvih 150 po znaku.
- **Gdje u kodu:**
  - `agent/nos_ploca.py` (novo), `agent/clv.py` (novo);
  - `agent/run_daily.py` (iza Nosea), `agent/feedback_analyzer.py` (v3);
  - `pages/1_Dnevni_Listic.py`, `database/supabase_client.py` (dva upita, samo čitanje);
  - `scripts/measure_candidates.py` (K26), `test_cap_and_weather.py` (sekcija 55).
- **Pazi:**
  - prvi run s pločom je sutra (Pariz); u ispisu runa traži redak "Nos-ploča (sjena…)";
  - prva večernja analiza gubitka u novom obliku stiže nakon prvog izgubljenog para s liste;
  - testovi 958 + 279 OK;
  - commit `b49f85b`, pushano 01.11.2026 17:57 — sutrašnji run i Streamlit već koriste novi kod.
    Povratak ako zatreba: `git revert b49f85b`, pa `git push origin master`.

### 01.11.2026 14:12 — Revizija Basel i Beč i tvojih 9 točaka (samo mjerenje, model netaknut)

Tvoja uputa: prije Pariza analiza svih dobitaka i gubitaka od zadnje revizije, što smo zapisali da
pratimo, i tvojih 9 pitanja/sugestija — **ništa ne implementirati prije zaključka**.

- **Što je napravljeno:**
  - izvještaj `revizije/2026-11-01/REVIZIJA_2026-11-01.md` (sve tvoje točke);
  - kartice 17 poraza i 43 pobjede (`KARTICE_2026-11-01.md`);
  - pragovi zapisani prije računanja (13:05; dodaci 13:40 i 14:11);
  - 8 skripti u `revizije/2026-11-01/skripte/`;
  - provjera skeptika (SUMNJIVO: brojke drže, formulacije i plan ispravljeni);
  - zapis u DI "IZMJERENO 01.11.2026".
- **Glavni nalazi:**
  - tjedan 43 od 60 (+3,5pp), ali pick je bio tržišni favorit u 56 od 60, a "uvijek favorit"
    dao bi istih 43 pobjede; tiketi 1 od 4;
  - 21 novi povijesni test tvojih ideja (kombinacije 3+ varijabli, susjedi i nacionalnost,
    "ubojica diva", tie-break) — nijedan ne tuče tržište. Uz dovoljno snage odbačeni su susjedi,
    "turnir sunarodnjaka" i tie-break; ostalo je "nije potvrđeno";
  - tvoja točka 1 (Cerúndolo) ne može se pošteno izmjeriti na povijesti, pa ostaje otvorena;
  - tie-break vještina je sitna (r = 0,12 iz godine u godinu);
  - tablica nacionalnosti: Talijani u Umagu i Beču te Nijemci u Kitzbühelu dolaze dalje, domaći
    igrači lošije (pozivnice); kvota to već zna;
  - pojas 1,35–1,45 je naš najslabiji (obje ere negativne), ali prag nije ispunjen → odlučuje K5;
  - analize gubitka: 12 od 12 su tržišni šablon (to traži predložak) → prijedlog "provjera mine".
- **Gdje u kodu (samo komentari s datumom):**
  - `agent/ticket_builder.py`: pojas 1,35–1,45 i zona; Odds API pokriva Basel/Beč; rok za KONS;
  - `agent/feedback_analyzer.py`: analize gubitka;
  - `agent/predictor.py`: tie-break.
- **Pazi:** testovi 926 + 279 OK; era hard bccf4742 ista. (Commitano i pushano tek uz provedbu,
  01.11.2026 17:57, commit `b49f85b`.)
- **Čeka tebe:** stavka "TVOJ PROVEDI — revizija 01.11.2026" na vrhu ČEKA.

### 26.10.2026 20:01 — Snimanje zatvarajućih kvota: novi termin i širi prozor (model netaknut)

Tvoja odluka "B": "Market Close Capture" ostaje automatski, ali kreće ranije.

- **Što je bilo:** GitHub ga je pokretao 2–4 sata kasnije od zadanog (17:30 UTC → stvarno
  19:37–21:38), kad su europski večernji mečevi već počeli. Od 18.10. nije spremio nijedan redak.
- **Što je sada:** zadano 08:30 UTC, pa uz kašnjenje krene ~11:30–13:30 po našem, tik pred
  dnevnu sesiju. Prozor je 4 h umjesto 2,5 h (rezerva za kašnjenje); krediti su isti. Na
  rasporedu 26.10. stari termin hvata 0 od 11 mečeva, novi 5–6.
- **Čemu služi:** da se CLV podaci (cijena tik pred meč) stvarno skupljaju. Tiket, model, prompt
  i dnevni run se ne mijenjaju.
- **Ručno uz jutarnji tiket nema smisla:** dnevni run sam povuče i spremi iste kvote (25. i 26.10.
  tako pokrenuto: 0 redaka). Neobavezno: ručni klik oko 18:30 uhvati večernje mečeve.
- **Pazi:** prvi zakazani run je 27.10.; za Australian Open termin opet treba pomaknuti.
  Testovi 926 + 279 OK (8 novih provjera, među njima filtar na izmišljenim mečevima).
- **Gdje u kodu:** `.github/workflows/market_close.yml` (termin, prozor, obrazloženje),
  `scripts/capture_market_close.py` (`DEFAULT_MAX_HOURS`), `scripts/clv_report.py` (napomena),
  `test_provisional_schedule.py` (odjeljak 13).

### 25.10.2026 11:50 — Provedba revizije: vijesti, analiza gubitka, K13b/K18b (model predviđanja netaknut)

Tvoj "provedi sve što smatraš korisnim … commitaj i pushaj". Provedeno je ono što ne dira
predviđanje i tiket, a koristi nama, budućim mjerenjima i "nosu":

- **Panel vijesti na Dnevnom listiću:** ESPN/BBC dohvat je maknut. Panel sada čita Google News
  naslove koje run već sprema i pokazuje samo "priče" (npr. Rubljov o mentalnoj krizi, Hačanov s
  novim trenerom) i stvarne ozljede (🩹) iz zadnja 3 dana, s datumom i izvorom. Najave, rezultati i
  kladionice su izostavljeni.
- **Detektor ozljeda v2:** traži riječ o ozljedi uz prezime igrača, a ne bilo gdje u naslovu, pa
  više ne broji Wawrinkin oproštaj ni tuđe ozljede. Bilježi se uz stari od sutra; novi kandidat
  K13b mjeri vrijede li prave vijesti o ozljedama nešto povrh kvote.
- **Analiza gubitka:** nema više zastarjelih brojki pojaseva; dobila je popis "već izmjereno —
  ne predlagati"; kad nema statistike meča, ne smije nagađati.
- **K18 i K10 nisu uvedeni** (sav signal iz jednog tjedna); K18 se mjeri ispočetka kao K18b.
- **Pravilo za buduća mjerenja:** "prvih N" uvijek po datumu i vremenu analize (u `/mjerenje`).
- **Sigurnost:** prije pusha provjereno da nijedan ključ nije u gitu (čisto).
- **Nije provedeno:** P6 (izmjena prompta) — zimska pauza.

Pazi: prvi run s novim panelom i detektorom je sutra (Basel/Beč). Era hard bccf4742 ista;
testovi 926 + 271 OK. Gdje u kodu: `agent/player_news.py` (`strict_injury`, `display_items`),
`pages/1_Dnevni_Listic.py` (panel), `agent/feedback_analyzer.py` (`_LOSS_BASE_RATES`, prompt),
`scripts/measure_candidates.py` (K13b, K18b, `_first_n`), `test_cap_and_weather.py` (sekcija 54).

### 25.10.2026 11:24 — Revizija Lyon/Bruxelles/Almaty i priprema za Basel i Beč (samo mjerenje)

Tvoja uputa: velika analiza svih dobitnih i gubitnih parova od 18.10., detaljno svaki poraz, tvoje
dvije ideje (forma iz zadnja 3 turnira, vijesti), sve što smo zapisali da pratimo, Nos, GitHub
popis — i **ništa ne implementirati prije zaključka**. U modelu, tiketu i Noseu ništa nije
mijenjano; dodani su samo komentari s datumom u kodu. Ere su iste (hard bccf4742, clay 84792fca,
grass b22b1375). Testovi 907 + 271 OK. Ništa nije commitano ni pushano.

- **Što je napravljeno:** izvještaj `revizije/2026-10-25/REVIZIJA_2026-10-25.md` (14 točaka),
  kartica za svaki od 33 poraza (`KARTICE_GUBITAKA_2026-10-25.md`), pragovi unaprijed (10:20 i
  10:32), 8 skripti u `revizije/2026-10-25/skripte/`, provjera skeptika (SUMNJIVO; dvije greške u
  mojim skriptama i tri preglasne tvrdnje ispravljene prije upisa), zapis u DI "IZMJERENO
  25.10.2026".
- **Glavni nalazi:**
  - tjedan 74 picka −10,8pp; gotovo sav manjak su "novčići" (kvota 1,65+: 2 od 15, oček. 7,4),
    ostalih 59 −4,4pp; nema kvara podataka;
  - 3 tiketa, svaki pao na jednoj nozi; od 27.05. 5 od 69 uz oček. 7,5 (unutar slučajnosti);
  - tvoja ideja 1 izmjerena na 12.436 povijesnih mečeva: +0,0pp — tržište to zna; "ritam
    protiv odmora" isto;
  - vijesti: panel ESPN/BBC pada (33%), Google News svjež ali većinom najave/kladionice,
    detektor ozljeda većinom griješi;
  - težine: 0 od 8 kategorija za promjenu; pravilo 15 nejasno (ostaje);
  - K18 i K10 okinuti po slovu, preporuka ne uvoditi (isti tjedan) — tvoja odluka;
  - Intuicija prva provjera (n=209) nije prošla; Nose bez vještine (opis).
- **Gdje u kodu (samo komentari):** `agent/ticket_builder.py` (K18/K10), `agent/predictor.py`
  (pravilo 15, izvan prompta), `agent/feedback_analyzer.py` (tablica pojaseva), `agent/player_news.py`
  (detektor ozljeda), `pages/1_Dnevni_Listic.py` (panel vijesti).
- **Čeka tebe:** stavka "TVOJ PROVEDI — revizija 25.10.2026" na vrhu ČEKA (P1–P7).

### 18.10.2026 19:44 — Prelazak modela na TML servis/povrat: napravljen, provjeren i NIJE uveden

Tvoje odobrenje: nova era, TML za zadnjih 12 mjeseci i jedan plaćeni probni poziv, **ako rezultati
to opravdaju**. Pravila za odluku zapisana su prije računanja (PRAGOVI_C, 16:25).

- **Napravljeno je sve:**
  - prompt dobiva TML brojke (12 mj. "povučeno" prema karijeri) i izmjereni hold;
  - pragovi u pravilima preslikani su na novu skalu, s pričuvom za igrača bez TML-a;
  - iz scoutinga su maknute stare brojke;
  - testovi su dopisani;
  - **jedan plaćeni probni poziv je prošao**: ispravan odgovor, 57% stropa, navodi nove brojke.
- **Mjerenje ga ne opravdava**, pa model ostaje kakav je bio (era bccf4742):
  - čistih 12 mjeseci procjenjuje igrače lošije od karijere; po pravilu zapisanom unaprijed to
    znači "ne prelazi se";
  - mješavina 12 mj. + karijera bolja je za samo +0,003 na 2024–26, što je u šumu, a 2026. je lošija;
  - na istim našim mečevima 58,3% → 59,3%, također šum;
  - skeptik: PADA.
- **Zašto:** u gotovo pola mečeva bar jedan igrač ima više od pola poena iz Challengera i
  kvalifikacija. Ti su postotci postignuti protiv slabijih protivnika, pa ga brojke prikazuju
  boljim nego što jest. U tim mečevima nova verzija je lošija od stare.
- **Ništa nije izgubljeno:** cijela implementacija je na lokalnoj grani `tml-era-881d89f8`
  (commit 54590fb).
- **Novi kandidat K25:** TML samo s glavnog ždrijeba izgleda bolje svake godine (+0,013 do
  +0,019), ali je nađen naknadno. Prag za potvrdu zapisan je unaprijed, a test A se može
  napraviti odmah i besplatno.
- **Nose:** ostaje kako je bio (TML 12 mj.). Dodatak da prijeđe na mješavinu povučen je prije
  prvog podatka.

Testovi na `master`: 907 + 271 OK. U modelu, tiketu i Noseu ništa nije promijenjeno.

**Zatvaranje dana (19:56, tvoje odluke):** TML promjena zasad NE ulazi u glavni model; test A za drugi
put; grana `tml-era-881d89f8` ostaje odvojena (samo lokalno, nije na GitHubu). Provjereno prije
zatvaranja:
- `master` = GitHub (7b89250), bez nespremljenih izmjena;
- era hard bccf4742, clay 84792fca, grass b22b1375 (iste kao 04.10.);
- prompt ne koristi TML;
- Nose se računa tek nakon tiketa, a `ticket_builder` ga ne uvozi;
- Daily Ticket se pokreće samo ručno, s `master`a;
- testovi 907 + 271 OK.

**Sutra (19.10.) prvi put u produkciji rade Nose i bilježenje TML-a.** U ispisu runa treba vidjeti
"Nose (sjena, nose-v1): izracunat za N predikcija" i "TML forma 12 mj. (podaci do ...)". Redak s
"!!!" znači da je taj dio pao; tiket time nije pogođen.

Gdje:
- `revizije/2026-10-18/PRAGOVI_C_TML_PROMPT_2026-10-18.md` (pravila, rezultati, K25);
- skripte: `revizije/2026-10-18/skripte/c_tml_*.py` i `skripte/skeptik_tml/`;
- probni poziv: `revizije/2026-10-18/zivi_poziv_TML/`.

### 18.10.2026 15:47 — Novi 2026.xlsx, TML forma 12 mj. uz RapidAPI, Nose na TML-u, push

- **Tvoj novi `2026.xlsx`** (do 06.10.):
  - povijesni laboratorij obnovljen (12.472 meča);
  - TML preuzet svjež;
  - Intuicija prior ponovno naučen, s neznatnim pomakom.
  - K21 i K23 pokrenuti na mečevima nakon 13.09.: premalo slučajeva (9 od 150, odnosno 4). Čekaju
    se do 2027.; to je zapisano unaprijed.
- **TML forma za zadnjih 12 mjeseci** se od danas bilježi uz RapidAPI ("pratit ćemo i jedno i
  drugo").
  - Prije toga provjereno: pokrivenost 99–100%, svježina oko tjedan dana, pričuva definirana.
  - Skala povrata je 4,5pp niža od RapidAPI-ja.
  - Tablica se osvježava prije svakog dnevnog runa (besplatno).
- **Nose** sada uživo koristi TML (iste brojke kao na povijesti), a karijernu varijantu bilježi
  usporedno.
- **Model (prompt) ostaje na RapidAPI-ju.** Pravila u njemu imaju pragove na toj skali, pa
  prelazak ide uz sljedeću eru i jedan plaćeni poziv, na tvoj znak.
- Jodarov scouting maknut s popisa (tvoja odluka).
- Testovi: 907 i 271 OK. Tri commita, pushano.

**Pazi:** Nose i bilježenje TML-a vide se tek od idućeg dnevnog runa.

Gdje:
- `scripts/update_tml_form.py`, `agent/tml_forma.py`, `config/tml_forma_12m.json`;
- `agent/nose.py`, `agent/run_daily.py`, `.github/workflows/daily_ticket.yml`;
- `revizije/2026-10-18/skripte/b_tml_provjera.py`.

### 18.10.2026 15:13 — Revizija Šangaja, drugi dio: Nose u sjeni, bonus za konsenzus van, analiza gubitka popravljena

Tvoj "kreni, 1a 2a 3a". Sve brojke i obrazloženja su u izvještaju; ovdje je kratko što je
napravljeno i gdje.

- **Tiketi 8 naspram 10:** od 10 pravih tiketa od 27.09., 8 ima noge samo s Tokija, Pekinga i
  Šangaja (30.09.–12.10., svi izgubljeni). U analizi su svih 10.
- **Šangaj:** pickovi na razini tržišta (−1,4pp). Greške su bile u obrazloženju, ne u broju:
  - isti podatak brojan dvaput (ELO + omjer na podlozi, asovi povrh servisa);
  - Challengeri u omjeru na podlozi (Jodar);
  - zastarjeli scouting (ADF);
  - Medvedev 60% i Zverev 72% bili su ispod tržišta — dobre odluke, loš ishod.
- **Nose (novo, u sjeni):** četiri procjene po meču, s NO PICK-om.
  - Prvo radi vlastitu procjenu bez kvote, zamrzne je, tek onda uspoređuje s cijenom.
  - Vidi se na Dnevnom listiću uz razinu dokaza.
  - Ne mijenja pick ni tiket.
  - Povijest kaže da zasad ne tuče cijenu, pa se mjeri na budućim mečevima (K24, presuda
    zamrznuta, s kontrolom pojasa kvote).
- **Bonus za konsenzus ugašen** (4 → 0). Povratak je jedna konstanta, a signal se i dalje prati.
- **Analiza gubitka:** popravljena tri zastarjela retka ("ATP wins" više nije "jedina koja
  preživi"). SIGNAL CONFIRMED zamijenjen je s četiri odvojena pojma; izmjenu smije predložiti
  samo "GATE PASSED", a njega danas nema nijedan faktor.
- **Sažetak dana bez tiketa** kaže pravi razlog (prag ili premalo mečeva).
- **Mjerenja:** K22, K24 i L4 u `measure_candidates.py`.
- **Scouting (Supabase + Excel):**
  - promijenjen 1 tekst (Atmane "strong return": povrat 3. percentil);
  - osvježeno 66 rangova;
  - novi listovi "Dokazi" i "Promjene";
  - Đoković povučen (premala razlika, izvori proturječni);
  - sigurnosna kopija i skripta za povratak postoje.
- **Testirano i odbačeno:**
  - 4 preostale kombinacije s tvog popisa;
  - pristupi 2 i 3 za statistiku s turnira;
  - Nose na povijesti;
  - težine (v18 je nastala iz automatske petlje, model je ne koristi);
  - prag, broj nogu i kvota (nijedna varijanta ne prolazi zapisani kriterij).
- **Kritičar:** SUMNJIVO. Tri "traga" ne drže (B4b, M2, smjer IZBJEGAVAJ). Ispravljeno prije
  upisa.

**Pazi:**
- Ništa nije pushano. Dnevni run i aplikacija ne vide izmjene dok ne pushaš.
- Scouting u Supabaseu djeluje odmah.
- Servis/povrat koji model vidi je karijerni, ne sezonski. Prijedlog (TML) čeka tvoju odluku.

Gdje:
- `agent/nose.py` (novo);
- `agent/ticket_builder.py`, `agent/run_daily.py`, `agent/feedback_analyzer.py`;
- `scripts/measure_candidates.py`, `pages/1_Dnevni_Listic.py`;
- testovi: odjeljak 52 i prepravljeni testovi konsenzusa i oznaka;
- `revizije/2026-10-18/REVIZIJA_B_2026-10-18.md`, `PRAGOVI_B_2026-10-18.md`, `skripte/b_*.py`,
  `scouting/`;
- DI K24, K22 i "IZMJERENO 18.10. drugi dio".

### 18.10.2026 11:24 — Odds API: novi besplatni ključ radi, večernje snimanje 1× dnevno

- Novi ključ (besplatni plan) upisao si u GitHub i `.env`. Provjereno besplatnim pozivom: radi,
  **500 od 500 kredita**.
- Večernje snimanje kvota smanjeno je s 3 na **1 termin dnevno (17:30 UTC)**. Jedno snimanje
  troši 3 kredita po aktivnom turniru; uz jutarnji dohvat to je ~180–360 kredita mjesečno.
  Termin 17:30 hvata kasne dnevne i večernje mečeve u Parizu i Torinu (Europa je od 25.10.
  UTC+1). Za Australian Open termin treba pomaknuti.
- Test koji je čuvao stari raspored prepravljen je da čuva novi. Oba paketa prolaze.

**Pazi:** novi raspored djeluje tek nakon commita i pusha na GitHub. Ključ djeluje odmah.

Gdje: `.github/workflows/market_close.yml`, `test_provisional_schedule.py` (odjeljak 13).

### 18.10.2026 10:11 — Revizija Peking/Tokio/Šangaj: zašto gubimo tikete (u modelu ništa nije mijenjano)

Pregledano: 140 novih pickova (27.09.–17.10.), svih 10 tiketa, 30 analiza gubitaka (22 iz
Šangaja), 36 tvojih ideja na 12.324 povijesna meča, kvote 50 kladionica, vrijeme, scouting,
težine, runde i ~2.700 linija starih komentara u kodu. Kritičar (skeptik) je sve pregledao, a
njegovi ispravci su ugrađeni.

- **Pickovi su na razini tržišta:** 66,4% pogođeno, kvote su očekivale 65,7% (+0,7pp; s Munarovim
  krivim ELO-om −0,4pp; Šangaj −1,4pp). Nema dokaza kvara, a ni dokaza da smo bolji od tržišta.
- **Tiketi:** 1 od 10 dobitan, očekivano ~1,9. Svih 66 tiketa od svibnja: 5 dobitnih, očekivano
  ~6,9.
  - Tiket s kvotom ~4 prolazi ~1 od 5 puta i kad noge pogađamo točno kako kvota kaže.
  - 10 od 13 izgubljenih noga bilo je na 1,50–1,90; 6 tiketa palo je na jednoj nozi.
- **Statistika s turnira po rundama** (tvoja ideja): tko na turniru igra bolje, pobjeđuje 56–64%,
  ali favorit po kvoti 68%. 18 testova, 0 prolazi. Kombinacije, sekvence te dob i visina: 0 od 18.
- **"ATP wins this season gap"** agent piše zbog zastarjelog retka u analizi gubitka (K15 je
  zatvoren 27.09.). Od 6 oznaka SIGNAL CONFIRMED nijedna nije potvrđena.
- **Upozorenje AI recenzenta** ("najrizičnija noga") samo je opis: na svih 49 noga −6pp, unutar
  tiketa kao novčić. Prati se.
- **K17 zatvoren** (kazna nikad nije bila u kodu).
- **Konsenzus nije potvrđen.** Kriterij za uklanjanje bonusa nije nedvosmislen, pa odlučuješ ti.
- **K10** je formalno zadovoljen, ali se oblik nije ponovio → K10b.
- **Nove hipoteze:** K22 (ELO i servis od 14.09. nose nešto povrh kvote?) i K23 (precijenjen
  "zalet protiv boljih servera").
- **Odds API ključ je deaktiviran od ~15.10.** Treba novi ključ besplatnog plana.
- Vrijeme, runde, težine, scouting i kretanje kvota nemaju podlogu ni za kakvu promjenu.

**Pazi:**
- U kodu su dodani samo komentari, era `bccf4742` je nepromijenjena. Ništa novo ne djeluje dok ne
  kažeš "provedi".
- Oba testna paketa prolaze. Ništa nije commitano.

Gdje:
- `revizije/2026-10-18/REVIZIJA_2026-10-18.md` (izvještaj) i `PRAGOVI_REVIZIJA_2026-10-18.md`;
- skripte `revizije/2026-10-18/skripte/r_*.py` (samo čitaju);
- DECISION_INPUTS: "IZMJERENO 18.10.2026", K17, K10, K22, K23, K10b;
- komentari u `agent/ticket_builder.py`, `agent/feedback_analyzer.py`, `agent/predictor.py`,
  `agent/run_daily.py` i `config/model_config.py`.

### 04.10.2026 19:32 — Provedeno: ELO popravak, rang iz singl liste, prag natrag na 63, analiza gubitka; tvoja pitanja

Po tvojoj odluci iz revizije (točke 1, 2, 4, 5; točku 3 prepustio si meni):

- **ELO.** Igrač se sada traži po cijelim riječima imena. Munar dobiva svoj ELO (1748), a ne
  Clarkeov. Čita se cijela ELO tablica, ne samo prvih 1.000 redaka. Obrisano je 546 starih
  duplikata (sigurnosna kopija je spremljena). Današnje osvježavanje ELO-a sada stvarno djeluje
  (268 igrača dobilo je svjež ELO). Nova zaštita: ako igrač iz top 100 ima ELO ispod 1.550, meč
  se preskače, jer je takav ELO gotovo sigurno tuđi. 10 analiza s krivim Munarovim ELO-om
  označeno je i ne ulazi u mjerenja.
- **Rang.** Sada dolazi s ATP singl liste (500 igrača). Profil igrača je ostao samo rezerva, jer
  je 24.–28.09. davao tuđe rangove (Royer 548 umjesto 75, Basilashvili 22 umjesto 145).
  Potrošena su 2 RapidAPI poziva za provjeru.
- **Prag tiketa 63** (bio 60). Pravilo zapisano 08.09. je okinulo. Očekuj puno više dana bez
  tiketa (procjena ~4 tiketa u 17 dana).
- **K11 (R16/QF) zatvoren:** nije se potvrdio, a R16/QF su ovaj put bili čak bolji od ostalih
  rundi.
- **Analiza gubitka** više ne zove R16/QF "potvrđenim". Dobiva i razinu turnira i prag koji je
  vrijedio na dan meča.
- **Tvoja pitanja:**
  - "1/16 finala" = R32 je ispravno (broji igrače, ne mečeve);
  - duplikata u Analyzed Matches nema;
  - tablica "top 200 × turniri" ne tuče tržište (+1,4pp, interval preko nule), pa je ne gradimo;
  - vlaga ne nosi ništa (Đoković je u Pekingu igrao uz 11% vlage, dakle suh zrak);
  - **tvoja ideja o četvrtfinalima prošla je predprovjeru** na 12.324 povijesna meča (vidi K21).

**Pazi:** izmjene djeluju u dnevnom runu tek kad se commitaju i pushaju na GitHub.

Gdje u kodu:
- `agent/data_fetcher.py` (`find_player_elo`, `elo_implausible`)
- `database/supabase_client.py` (`get_elo_cache`)
- `agent/run_daily.py` (`_rank_of`, zaštita ELO-a)
- `config/model_config.py` (`TICKET_CONFIG`)
- `agent/feedback_analyzer.py` (`_LOSS_BASE_RATES`, `_loss_match_facts`)
- `scripts/measure_candidates.py`
- testovi: odjeljak 51

### 04.10.2026 18:34 — Revizija azijske turneje: zašto smo pogađali i promašivali (ništa nije mijenjano)

Pregledano 57 novih pickova (28.09.–04.10.: završnice Chengdua i Hangzhoua, Peking, Tokio),
8 analiza gubitaka sa stranice, tvoje varijable na 12.324 povijesna meča i scouting.

- **Rezultat:** 35 od 57, −4,5pp naspram cijene (interval ±12pp, dakle slučajnost). Sav minus je
  Tokio (12 od 26); Peking 18 od 25. Bez 3 meča s krivim ELO-om manjak je −1,9pp.
- **Kvar u podacima:** Munar je u svakoj analizi dobivao ELO Jaya Clarkea (1397 umjesto 1748).
  Model je tri puta u Tokiju išao protiv njega zbog "ogromnog ELO jaza", i tri puta izgubio.
  Uz to današnje osvježavanje ELO-a ne djeluje (stari zapisi s NBSP dolaze prvi) i čita se samo
  1.000 od 1.138 redaka. Popravak čeka tvoj OK.
- **Tvoje varijable** (forma, podloga, hold, break, asovi, DF, H2H, rang, umor) i 9 kombinacija:
  na 12.324 meča **0 od 18** tuče tržište. Ne istraživati ponovno bez novog izvora.
- **"Intuicija" agenta:** pick je tržišni favorit u 96,5% slučajeva, a odmak pouzdanosti od
  cijene ne nosi informaciju. Najčešći argument modela je umor (60% "Own read"), a tržište ga
  plaća.
- **Kandidati:**
  - K1 na pragu povratka na 63 (tvoja odluka, vidi ČEKA);
  - K9 pao;
  - K11 nije potvrđen (prijedlog zatvaranja);
  - K17 se okreće.
- **Analize gubitaka:** činjenice su sada točne (8 od 8). Ali 3 od 8 zovu R16/QF "potvrđenim",
  jer ga njihov prompt prikazuje bez oznake "nepotvrđeno".
- **Scouting Excel:** ne širiti radi predviđanja (pokrivenost 95%, profil ne nosi ništa povrh
  cijene).

Kritičar (skeptik) je oborio jedan moj naslov ("nadigrani, ne nesretni" kršio je vlastito
pravilo zapisano unaprijed); ispravljeno u izvještaju.

**Pazi:** ELO koji model vidi star je od 29.08. dok se ne popravi keš. Tih 10 analiza s
Munarovim krivim ELO-om ulazi u sva buduća mjerenja dok se ne označe.

Gdje: `revizije/2026-10-04/REVIZIJA_2026-10-04.md` (izvještaj), `PRAGOVI_REVIZIJA_2026-10-04.md`,
`Revizija_2026-10-04_prilog.xlsx`, skripte `revizije/2026-10-04/skripte/r_*.py` (samo čitaju),
DECISION_INPUTS "IZMJERENO 04.10.2026 18:32".

### 27.09.2026 19:29 — Pretplate: Odds API ide na besplatni plan, RapidAPI ostaje Pro

Izmjerili smo koliko stvarno trošimo na dva plaćena izvora podataka (tvoje pitanje može li
se pretplata spustiti):

- **RapidAPI (Pro, 29 $):** od 07.09. potrošeno 12.752 od 75.000 poziva, oko 625 dnevno
  (~19.000 mjesečno, 25%). Besplatni plan daje 50 poziva dnevno, a samo jutarnji run troši
  stotine — zato ostaje Pro. Na slici plana piše 150.000, ali API nama javlja 75.000.
- **The Odds API (20K, 30 $):** u rujnu 187 od 20.000 kredita (1%), u tome 13 dana US Opena.
  Tenis pokriva samo 22 ATP turnira (Grand Slamovi, Mastersi, dio 500-ica), od 13.09.
  nijedan. Besplatni plan (500 kredita) ima oštre kladionice (Pinnacle, Betfair, Matchbook,
  Smarkets); otpadaju povijesne kvote (ne koristimo ih) i 2 američke kuće od ~44 po meču.

**Odluka:** u listopadu prelaziš na besplatni Odds API; RapidAPI ostaje kako jest. Ušteda
~360 $ godišnje. U kodu ništa nije mijenjano.

**Pazi:** dan pokrivenog turnira troši ~14 kredita, od toga 9 tri večernja snimanja kvota
(samo mjerni alat). Najgori mjesec (npr. travanj) procijenjen je na ~430 od 500 — tijesno.
Ako krediti nestanu, ništa ne puca: jutarnji run samo preskoči konsenzus do kraja mjeseca.
Što napraviti nakon prelaska piše u "ČEKA".

Gdje u kodu: `agent/market.py` (konsenzus), `scripts/capture_market_close.py` i
`.github/workflows/market_close.yml` (tri snimanja dnevno), `agent/data_fetcher.py` (RapidAPI).

### 27.09.2026 12:49 — Intuicija: dvije provjere (150 pa 300) i mail u dva zakazana dana

Po tvojoj odluci Intuicija se provjerava **dva puta**: prvi put kad skupi **150** riješenih
procjena (otprilike sredinom studenog), drugi put na **300** (siječanj). Nakon svake provjere
nastavlja učiti. Uz manji uzorak provjera traži jači dokaz, pa rizik da prođe bezvrijedna
intuicija ostaje mali (oko 3–4% preko obje provjere).

**Javljanje:** bez dnevnog maila. GitHub će se sam upaliti **15.11.2026 i 15.01.2027** i poslati
ti jedan mail sa stanjem; ja ću ti to reći i u prvoj sesiji nakon tih datuma (zapisano u memoriju).
Mail se može poslati i ručno: GitHub → Actions → "Intuicija - provjera kapije K20" → Run, uz
kvačicu "force".

*Gdje:* `agent/intuicija.py` (`gate_status`, jedno mjesto za pravilo), `scripts/intuicija_status_email.py`,
`.github/workflows/intuicija_status.yml`, K20 u `scripts/measure_candidates.py` i DI.

### 27.09.2026 12:34 — "Intuicija": naučeni signal koji prati svaki meč (u sjeni)

Napravljen je poseban statistički model — tvoja "intuicijska varijabla". Za **obje strane
svakog meča** procjenjuje koliko igrač prolazi bolje ili lošije od svoje kvote, i diže
zastavicu kad bi uzeo **autsajdera kojeg Claude nije odabrao**.

- **Kako uči:** polazi od kvote i uči samo odstupanja. Temelj su obrasci s 12.322 povijesna
  meča (npr. Grand Slam favoriti 1,30–1,50 +3,2pp, igrač nakon pauze 21+ dana −2,3pp). Na to
  dodaje ono što vidi na našim analizama, i **uči iznova svako jutro** na svemu dotad riješenom,
  dakle raste s podacima.
- **Kad šuti:** ako na mečevima koje nije vidio ne bi bio bolji od kvote, kaže 0 umjesto da
  izmišlja.
- **Iskreno stanje danas:** naučio je ono što znamo (npr. "High" scouting profil −2,9pp), ali
  provjera "kako bi prošao da je postojao" još ne pokazuje vještinu (r = +0,01). Zato je **u
  sjeni**: zapisuje procjenu, a tiket je ne vidi. Kad skupi 300 riješenih procjena, provjera
  (K20) kaže smije li dobiti riječ pri slaganju tiketa, uključujući autsajdere.

*Gdje:* `agent/intuicija.py`, `config/intuicija_prior.json`, `scripts/intuicija_prior.py`,
`scripts/intuicija_report.py`, blok "INTUICIJA U SJENI" u `agent/run_daily.py`, K20 u
`scripts/measure_candidates.py` i DI. Testovi: odjeljak 50 (14 provjera), oba paketa prolaze.

### 27.09.2026 12:17 — tvoje odluke provedene: nova era prompta, K15/K16/K3 zatvoreni, K5 strože

**Tvoja odluka:** tiket ostaje **3–6 parova i ukupna kvota 4–50** (provjereno u kodu da je tako;
nije dirano). Prijedlog o manje nogu je time odbačen i neće se ponovno predlagati.

1. **Pravilo o domaćem terenu je van.** Model više ne oduzima 3 boda kad je protivnik domaći —
   na 2.775 mečeva domaći igrači nisu bili bolji od cijene. Ista provjera maknuta je i iz
   AI-recenzenta tiketa, da ne živi dalje na drugom mjestu.
2. **Statistika s ovog turnira** i dalje se prikazuje, ali model je smije koristiti samo za opis,
   ne za pomicanje pouzdanosti (na 970 mečeva nije dodala ništa cijeni).
3. **Tekst prompta je očišćen** od datuma i vikanja ("THE SINGLE MOST IMPORTANT", "CRITICAL");
   sadržaj ostalih pravila nije diran. Prompt je kraći za četvrtinu stranice.
4. **Zatvoreno:** K15 (pobjede u sezoni), K16 (GS iskustvo), K3 (Bo5 1,30–1,50). **K5** (oprezna
   zona od 1,35) sada traži 100 mečeva umjesto 20 prije ikakve odluke.

**Čemu služi:** model manje griješi na stvarima koje su izmjerene kao krive, a tiket ne kažnjava
dobre pickove. **Ne očekuj** skok ROI-ja samo od ovoga. **Pazi:** nova era (hard `bccf4742`), pa se
K1 (prag 60) premjerava nakon prvog dovršenog turnira. Provjereno: oba testna paketa prolaze,
jedan živi poziv modela vratio je ispravan odgovor s pet odjeljaka (1.026 tokena, strop 4.000).

*Gdje:* `agent/predictor.py` (komentar "IZMJENA PROMPTA (27.09.2026 12:13"), `agent/ticket_builder.py`
(`_review_ticket`), `scripts/measure_candidates.py` (K5), DI (K1, K2, K3, K5, K12, K15, K16).

### 27.09.2026 12:00 — povijesni laboratorij, vijesti po igraču, radni tijek, Handy (tvoje odobrenje)

1. **Povijesni laboratorij.** Tvoje tablice (tennis-data 2022–2026) spojene su s TML-om
   (runde, statistika, povijest igrača) — 12.324 meča, spojeno 99,7%. Pragovi su zapisani prije
   računanja. **Glavno:** nijedan naš kandidat ne pobjeđuje tržište; naša "rupa" na 1,35–1,60
   nije tržišna (favoriti na 1,35–1,43 su čak bolji od cijene); naši pickovi su točni koliko i
   tržište, a po SuperSport kvoti prosječno gube maržu (EV −5,3% po picku, −3,1% po nozi tiketa).
   SuperSport nije lošiji od prosjeka kladionica (marža 5,2% naspram 6,25%).
   *Služi:* znamo što NE uvoditi (K3, K5, K15, K16) i što izbaciti iz prompta (domaći teren,
   statistika s turnira). Odluke su na vrhu, pod "TVOJE ODLUKE". **Ništa u modelu nije mijenjano.**
2. **Vijesti po igraču** s Google Newsa bilježe se uz svaku analizu od sljedećeg runa (naslovi
   iz zadnjih 14 dana, oznaka ozljede). Model ih ne vidi, era se ne mijenja; ako Google ne
   odgovori, run ide dalje. Za oko 20 mečeva run je dulji otprilike 50 sekundi.
3. **Pregled prompta** prema Claudeovim uputama — samo izvještaj s gotovim prijedlogom izmjene.
4. **Radni tijek u Claude Codeu:** `CLAUDE.md` (cilj projekta i pravila), naredbe `/oblikuj`,
   `/mjerenje`, `/kraj-sesije` i pomoćnik `skeptik`. **Pazi:** skeptik postaje dostupan tek u
   novoj sesiji (nova mapa se učitava pri pokretanju); ako se naredbe ne pojave, upiši
   `/reload-skills`.
5. **Handy** (diktiranje, v0.9.7) instaliran iz službenog izdanja, otisak datoteke provjeren.
6. **Usput nađeno:** u TML podacima za 2026. "datum turnira" je zapravo datum meča — popravljeno
   u učitavanju prije ijednog testa.

*Gdje:* izvještaji `revizije/2026-09-27/` (POVIJESNI_LAB, PRAGOVI, PROMPT_AUDIT, skripte
`lab_*.py`); vijesti `agent/player_news.py`, `agent/run_daily.py` (blok "VIJESTI PO IGRACU"),
`agent/predictor.py` (`context_version` 23); radni tijek `CLAUDE.md`, `.claude/skills/`,
`.claude/agents/skeptik.md`. Testovi: oba paketa prolaze, `test_cap_and_weather.py` odjeljak 49.

### 27.09.2026 11:09 — pregled besplatnih alata s tvog popisa (samo istraživanje)

Prošao sam sve linkove, skillove i repozitorije iz tvojih bilježaka (~70 stavki). U kodu i
modelu **ništa nije mijenjano** i ništa nije instalirano. Prijedlozi su gore u "ČEKA — ideje"
(povijesni laboratorij, vijesti po igraču, radni tijek u Claude Codeu, pregled prompta,
Sonnet 5).

Usput izmjereno u bazi (samo čitanje): od 28.08. **nijedna analiza nije pala** na JSON-u
(21 od 171 spašena drugim pokušajem), a keširanje prompta radi (41 od 51 analize od 08.09.).
Zato alati za "sigurni JSON" (Instructor, Outlines) ne trebaju. Analiza je malo (51 u 19
dana), pa API trošak pipelinea iznosi nekoliko dolara mjesečno — alati za štednju tokena
mogu uštedjeti samo na sesijama u Claude Codeu.

Važno iz bilježaka koje ne stoji: Sackmannovi `tennis_atp`/`tennis_wta` su obrisani s GitHuba;
`/voice` ne podržava hrvatski (za diktiranje: besplatni Handy); `/goal` služi za jednu sesiju,
nije cilj projekta; hook ne može prepisati tvoj prompt, samo dodati kontekst.

### 26.09.2026 21:27 — očišćen prompt analize (tvoje odobrenje)

Iz uputa modelu maknuto sve što je izmjereno kao krivo, a model je to i dalje koristio za
svoj broj: "povijest turnira je najjača varijabla", tri pravila o tie-breaku i servisu
(4, 13, 16), blok o kasnim rundama, blok koji je poticao autsajdere i sve rečenice o
"pragu 63%" (u kodu je 60). Analiza sada ima **pet odjeljaka** umjesto šest: Rating,
Serve/return, Forma, **Kontekst** (spojeni matchup i povijest turnira) i Own read.
Ništa novo nije dodano. Težine i pravilo o domaćem terenu nisu dirani.

**Čemu služi:** tekst koji čitaš uz pick više ne tvrdi netočnosti i dosljedan je broju;
manje razloga za odmak iznad tržišta; prompt kraći za četvrtinu. **Ne očekuj** da nas
ovo samo po sebi učini boljima od tržišta. **Pazi:** brojevi pouzdanosti će se malo
pomaknuti, pa prag 60 i kaznu 65-68 treba premjeriti nakon prvog turnira (stavka K1 gore).
Provjereno: oba testna paketa prolaze, jedan živi poziv modela vratio je pet odjeljaka.

Gdje: `agent/predictor.py` (komentar "CISCENJE PROMPTA" iznad predloška); nova era
`9696c4ee`.

### 26.09.2026 21:18 — tri pitanja (samo mjerenje, ništa u modelu nije mijenjano)

1. **Azijski mečevi na screenshotu: "danas" ili "sutra"?** Stavljaj točno kako grupira
   SuperSport. Kod sam pomakne datum po kratici dana uz sat ("ned 07:00" u subotnjoj listi =
   nedjelja 07:00). Provjereno na današnjoj rubrici: 10 od 10 kratica pročitano, a 4 nedjeljna
   meča spremljena pod subotu dobila su ispravan datum 27.09. i prognozu za taj dan.
   Uvjet: kratica dana mora se vidjeti na slici. Ako pokrećeš tiket u 17h, samo jednom na
   dan — drugi run istog dana stvara drugi tiket s istim datumom, a Dnevni listić prikaže
   samo jedan.
2. **Odjeljci analize (rating, servis, forma, matchup, povijest turnira, own read).**
   Pročitano svih 55 analiza od 06.09. do danas. Odjeljci nisu šest neovisnih varijabli:
   model u njima provodi pravila i zbraja kazne. 80% teksta ide na stvari koje ništa ne
   nose povrh cijene. Pravilo 16 poziva se u 65% analiza, povijest turnira kao argument u
   58%, a u 5 analiza s izrekom "najjača varijabla". U 18 analiza model je napisao da pick ne
   ide na tiket (misli da je prag 63%), a 12 ih je prošlo stvarni prag 60 — od 9 nogu na tri
   prava tiketa, 5 je model sam nazvao "coin-flip" ili "ispod praga". Prijedlog čišćenja je
   gore u "ČEKA — ideje".
   Međustanja kandidata: K8 drži smjer i izvan uzorka (odjeljak "povijest turnira" s
   podatkom −8,0pp, bez podatka −1,9pp, n=27); K9 je okrenuo predznak (vjerojatno pada);
   K2: protivnik-domaćin n=9, +0,7pp (prag je n=20).
3. **Težine hard modela (servis 23%, ELO 19%...).** Ostaju. To je samo popis na dnu prompta;
   model ih ni u jednoj od 55 analiza ne koristi u računu, a nijedna statistika igrača ne nosi
   ništa povrh cijene. Pravi pomaci su u kodu i čekaju kapiju (K11, K5/K10, K18, K15).

Gdje: skripte i izvoz baze samo lokalno u `.cache/pitanja2609/` (izvan gita).

### 26.09.2026 navečer — velika revizija + popravci (commit uz ovaj zapis)

1. **Revizija svega** (izvještaj `revizije/2026-09-26/REVIZIJA_2026-09-26.md`, prilog s
   klasifikacijom svakog gubitka i dobitka). Glavno: naši pickovi su jednaki tržištu; tiketi
   gube na marži. Dvije trećine gubitaka su tijesni mečevi ili mečevi u kojima je i tržište
   vjerovalo našem igraču — to nije greška modela.
2. **Kazna za tržišnog autsajdera sada radi i na ATP 250.** Do danas je tiho bila isključena
   na svim turnirima koje The Odds API ne pokriva (od 13.09. na svima). Sada koristi cijenu
   sa screenshota. *Služi:* tiket više ne može slučajno uzeti igrača kojeg kladionica drži
   slabijim (Shimabukuro @2,00 i Sonego @2,10 bili su baš to).
3. **Analize gubitaka više ne izmišljaju činjenice.** Dobivaju stvarnu kvotu, pojas kvote,
   rundu, je li meč bio na pravom tiketu i je li netko predao. 15 od 20 rujanskih analiza bilo
   je netočno upravo u tome. Sve analize gubitaka od 29.08. napisane su ponovno (stare su
   sačuvane u `revizije/2026-09-26/stare_analize_gubitaka.json`).
4. **Hitni popravak: noge tiketa su se gubile.** API je jutros počeo slati puni datum-sat u
   polje za vrijeme, koje prima najviše 20 znakova, pa jutrošnji tiket (Hurkacz, Vacherot,
   Marozsan) nije imao nijednu nogu i ne bi se nikad razriješio. Popravljeno i vraćeno.
   Ako se upis ikad opet pokvari, log to sada viče.
5. **Scouting:** iz modela je maknut tekst "voli igrati protiv / muči se protiv" (izmjereno da
   ne predviđa ništa), ispravljena 4 profila koja su proturječila brojkama (Nakashima, Norrie,
   Giron, Wong). U Excelu je sve ostalo.
6. **Ispravci podataka:** jedan krivo upisan ishod (Båstad 17.07.), asovi i visina u zapisu.
7. **Na Dnevnom listiću, samo za tebe:** uz svaki pick "naš edge na ovoj kvoti" i "naš dosje
   s ovim igračem". Model to ne vidi.
8. **Nova skripta `scripts/measure_candidates.py`** — sve zakazane provjere jednom naredbom.
9. **Izmjereno i odbačeno:** tablica promašaja po igraču, "s kim je gubio na turniru",
   slični povijesni slučajevi (četvrti put), sekvenca protivnika, vrijeme, kretanje kvota,
   276 kombinacija varijabli. Obrnuti Fery veto (4e) zatvoren.

*Gdje u kodu:* autsajder — `agent/predictor.py` (`_apply_measured_penalties`); analiza gubitka —
`agent/feedback_analyzer.py` (`_loss_match_facts`, `_LOSS_BASE_RATES`); noge tiketa —
`agent/ticket_builder.py` (`_leg_time`), `database/supabase_client.py` (`save_ticket_matches`);
pojas i dosje — `utils/helpers.py`; prikaz — `pages/1_Dnevni_Listic.py`; glasni ispis —
`agent/run_daily.py`. Testovi: `test_cap_and_weather.py`, odjeljak 48.

### 26.09.2026 (commit `eb366ce`)

1. **Rundu upisuje korisnik.** Program je rundu pogađao iz podataka i često griješio
   (Chengdu i Hangzhou su prvi dan dobili 12 "polufinala"). Sada se na stranici Kvote sa
   Screenshota runda bira pri uploadu: jednim izbornikom za sve parove, a pojedini par se
   može ispraviti (i naknadno, za već spremljene parove). Bez runde se kvote ne spremaju. Sav
   stari kod za pogađanje runde je obrisan, a 31 stari redak s krivom rundom je očišćen.
   *Služi:* model zna pravu fazu turnira; statistike po rundama su točne.
2. **Grand Slam finala više ne ispadaju.** Model je od 26.07. vidio finala bez Grand Slama,
   ATP Finalsa i Olimpijskih igara (Zverev: 36 umjesto 45). Sada vidi sva, a GS posebno.
3. **Tri nove informacije o svakom igraču se zapisuju:** omjer protiv ljevaka i dešnjaka
   (zadnje 2 godine), ATP pobjede u sezoni, broj GS polufinala i finala. Upisane su i unatrag,
   za svih 664 dotadašnjih analiza, kakve su bile na dan meča.
   *Služi:* možemo mjeriti pomažu li, umjesto nagađati.
4. **Odmah izmjereno** (451 meč, naspram kvote):
   - ljevaci: priča o Zverevu je točna (21-1), ali kladionice to već imaju u kvoti, pa ne
     daje prednost;
   - GS iskustvo: općenito već u kvoti; u završnicama obećava, ali premalo mečeva (K16);
   - ATP pobjede u sezoni: jedini mali plus iznad kvote (K15). **Odluka: čeka potvrdu**, ne
     ulazi u odluku prije toga.
5. **Vijesti:** utvrđeno da zadnja dva tjedna nije stigla nijedna vijest o našim igračima
   (vidi "ideje" gore).
6. **Točno lokalno vrijeme mečeva.** Sat se računa po pravoj vremenskoj zoni za svaki grad i
   datum (ljetno/zimsko vrijeme, Kazahstan, Adelaide). Bruxelles, Lyon, Stockholm, Torino,
   Monte-Carlo i Rio prije nisu imali lokalni sat uopće.
   *Služi:* ispravna oznaka dan/noć i prognoza za pravi sat meča, od listopada nadalje.
7. **Program je brži.** Podaci o igračima skupljaju se istovremeno, ne jedan po jedan:
   skupljanje podataka u probnom runu palo je s ~5 na ~2 minute.
8. **Neuspjeh više nije "prazno".** Kad API poziv ne uspije, to se bilježi kao greška, a ne
   kao "igrač nema mečeva" ili "nikad nije igrao Slam".

*Gdje u kodu:* runda — `utils/helpers.py` (`ROUND_CHOICES`), `pages/5_Kvote_Screenshot.py`,
`agent/run_daily.py` (`_apply_manual_rounds`), `agent/predictor.py` (`_round_context`);
finala — `agent/data_fetcher.py` (`get_player_titles`), `agent/predictor.py`
(`_format_titles`); tri varijable — `agent/player_context.py`,
`scripts/backfill_player_context.py`, `scripts/measure_player_context.py`, `player_hands.json`;
vremenske zone — `agent/data_fetcher.py` (`_CITY_TZ`, `local_match_time`); brzina —
`agent/run_daily.py` (`_prefetch_players`), `agent/data_fetcher.py` (`_wait_turn`, keševi).
Testovi: `test_cap_and_weather.py`, odjeljci 44-47.

### Ranije (samo glavne prekretnice; sve je u `MODEL_CHANGELOG.md`)

- **19.09.2026** — Davis Cup postao zasebna razina (analizira se, ne ide na tiket); popravljen
  pad koji je rušio jutarnji run.
- **13.09.2026** — popravljeni pokvareni ulazi (runde, visina/građa igrača, vijesti);
  prosjek statistike s turnira i vijesti ulaze u odluku; kretanje kvota izmjereno i odbačeno.
- **08.09.2026** — revizija na kraju US Opena: tiket 3-6 parova i ukupna kvota 4-50, prag
  pouzdanosti 60, konsenzus kladionica kao bonus, jeftiniji pozivi modelu (prompt caching).
- **06.09.2026** — uvedena kapija: nalaz ulazi u kod tek nakon potvrde na novim mečevima.
- **30.08.2026** — ukinut Fery veto (mjerenje je pokazalo da reže naše najbolje pickove).
