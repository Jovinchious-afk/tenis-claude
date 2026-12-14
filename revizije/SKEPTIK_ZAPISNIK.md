# Zapisnik presuda skeptika

Otvoreno 14.12.2026 15:26 ("Skeptik v2", korisnik 14.12.2026: "istančaj skeptika sa svim preporukama").

**Čemu služi:** da izmjerimo koliko skeptiku vjerovati.
- Predviđa li njegov SUMNJIVO stvarno pad?
- Kaže li ikad DRŽI za nešto što se kasnije potvrdi?
- Hvata li greške u našim skriptama?

**Tko ga vodi:** POZIVATELJ, jer skeptik ne piše datoteke.
- Odmah nakon presude: novi redak ("REDAK ZA ZAPISNIK" iz skeptikova odgovora; `/mjerenje` korak 4).
- Kad kandidat dobije ishod na novim podacima: stupci "kasniji ishod" i "u skladu" (`/kraj-sesije`
  korak 4).

**Oznake:**
- presuda: DRŽI, SUMNJIVO, PADA;
- kasniji ishod: POTVRĐEN, PAO, NIJE POTVRĐEN, ČEKA, ODLUKA (kad ishod nije mjerenje nego odluka
  donesena na temelju presude, pa se ne broji u kalibraciju);
- slijepi izračun (od v2): je li se skeptikov vlastiti izračun slagao s pozivateljevim brojkama.

## Stanje kalibracije (14.12.2026 15:30)

- **Presude o nalazima:** 11 (od toga 1 po postupku v2).
- **Slijepi izračun (v2):** 1 od 1 složio se s pozivateljem. U toj probi skeptik je sam našao novu
  slabost testa: izjednačeni ELO. Pozivatelj to nije napisao, a to je upravo svrha postupka.
- **Kasniji ishod poznat:** 3 (K1, K10, K28 test A). Sva 3 su u skladu s presudom SUMNJIVO.
- **Odluke:** 1 (TML prelazak, nije uveden). Ostalih 6 ČEKA.
- **Nijedan nalaz s presudom SUMNJIVO dosad nije kasnije potvrđen.**
- **Oprez:** skeptik koji uvijek kaže SUMNJIVO ovdje bi izgledao jednako dobro. Pravi test je dvostruk:
  kaže li ikad DRŽI za nešto što se potvrdi, i hvata li greške.
- **Hvatanje grešaka:** u sva 4 pregleda revizija (18.10. A i B, 25.10., 01.11.) našao je nešto za
  ispravak prije upisa:
  - dvije greške u skriptama;
  - preglasne tvrdnje;
  - tri "traga" koja ne drže;
  - plan P3.

## Presude o nalazima

| # | datum | nalaz | presuda | glavni rizik (skeptik) | slijepi izračun | kasniji ishod | u skladu | izvor |
|---|---|---|---|---|---|---|---|---|
| 1 | 04.10.2026 | **K1** prag 60: pickovi 60–63 tuku tržište | SUMNJIVO | ista skupina +3,1pp (30.08.), +9,3pp (US Open), pa −17,9pp; okretanje je obrazac šuma, a pouzdanost ne nosi informaciju | — (v1) | **PAO**: prag vraćen na 63 (04.10. 19:22); 25.10. zatvoreno (0 od 7 dobitnih, r −0,09) | da | DI "IZMJERENO 04.10.2026 18:32"; BACKLOG K1 |
| 2 | 04.10.2026 | **K21** favorit u QF/SF/F protiv boljeg servera (−4,1pp, n=617) | SUMNJIVO | 23 testa u sesiji, nema neovisne potvrde | — (v1) | ČEKA (9 od 150 novih, 18.10.) | — | DI K21 |
| 3 | 18.10.2026 | **K10** oblik pojasa kvote (formalno zadovoljen) | SUMNJIVO ("formalno, ne potvrđeno") | uvjet prošao samo granom "ILI"; oblik se nije ponovio | — (v1) | **NIJE POTVRĐEN**: 25.10. okinut drugi put, ne provodi se; povijest: pojasevi ravni ±2pp | da | DI K10 "ISHOD 18.10.2026"; BACKLOG K5/K10 |
| 4 | 18.10.2026 | **K22** ELO jaz i servis/povrat povrh cijene od 14.09. | "povijest ga ne podupire" | LAB r(ELO jaz) +0,00 (n=12.320); rez "od 14.09." odabran naknadno | — (v1) | ČEKA (08.11.: n=190, ELO r +0,10 [−0,04, +0,24]) | — | BACKLOG K22 |
| 5 | 18.10.2026 | **K23** zalet protiv boljih servera (S1) | "ni nula ni nalaz" | smjer suprotan hipotezi (−5,1pp, n=550, Holm 0,21) | — (v1) | ČEKA (n=4 novih) | — | DI K23 |
| 6 | 18.10.2026 | **K24** Nose: vlastita procjena i mine | "šansa prolaza ~1%" | povijest: NO PICK na favoritu +1,3pp, razilaženje s cijenom −1,5pp | — (v1) | ČEKA (01.11.: G1 +3,7pp, G3 r ≈ 0) | — | BACKLOG K24 |
| 7 | 18.10.2026 | prelazak prompta na TML servis/povrat 12 mj. | PADA (kao opravdanje prelaska) | mješavina +0,003 na 2024–26 u šumu, 2026. lošija; brojke ponovljene njegovim skriptama | — (v1, ali vlastite skripte) | ODLUKA: ne uvodi se; pravi test je K25 (ČEKA) | — | DI "IZMJERENO 18.10.2026 19:43" |
| 8 | 08.11.2026 | noćna sesija / doba dana (noć − dan +7,4pp u istom pojasu) | SUMNJIVO | razliku nose naši autsajder-pickovi; za "uvijek favorit" +2,2 [−5,4, +10,3] | — (v1) | ČEKA (praćenje bez K broja) | — | DI "IZMJERENO 08.11.2026 12:09" |
| 9 | 14.12.2026 | višefaktorski LAB: sve varijable zajedno ne tuku cijenu (PADA) | DRŽI (kao "nije pronađeno", ne "dokazano da nema") | rijedak edge (+5pp na 10% mečeva) je ispod snage; λ na rubu mreže | — (v1, provjerio popunjenost i poravnanje) | — (zatvoreno bez novog izvora) | — | DI "IZMJERENO 14.12.2026" |
| 10 | 14.12.2026 | **K28** favorit cijene podcijenjen kad ga statistika ne voli (+4,0pp, n=779; 2023. +6,8pp) | SUMNJIVO | nakon gledanja, 8–10 usporedbi; 673 od 779 su bliski mečevi; ROI +1,8% | — (v1) | **NIJE POTVRĐEN** (test A 14.12.: −0,2pp, n=89); test B ČEKA | da (zasad) | DI K28 |
| 11 | 14.12.2026 | **K28 test A** na našim mečevima (ELO podloga ≠ favorit SuperSport kvote, n=89): predznak nije ponovljen | DRŽI ("nije potvrđeno", ne "odbačeno") | 37 od 89 neslaganja imaju razliku ELO-a < 30 (medijan 41 naspram 133 kod slaganja), pa je test uglavnom mjerio šum oko izjednačenog ELO-a; n=89 vidi tek ~13pp | **SLOŽIO SE** (643/89, −0,21pp, ROI −6,1%; prva proba v2) | ČEKA (test B) | — | DI K28 "TEST A — ISHOD"; PRAGOVI dodatak 15:06 |

## Pregledi revizija (hvatanje grešaka)

| datum | revizija | presuda | što je ispravljeno prije upisa | izvor |
|---|---|---|---|---|
| 18.10.2026 | Peking/Tokio/Šangaj (KONS, K10, K17, K15; LAB) | SUMNJIVO | "nule" drže; tri prejako predstavljene stvari | DI "IZMJERENO 18.10.2026 10:09" (točka 18) |
| 18.10.2026 | Šangaj, drugi dio (Nose, težine, prag) | SUMNJIVO | tri "traga" ne drže (B4b, M2, smjer IZBJEGAVAJ) | BACKLOG 18.10.2026 15:13 |
| 25.10.2026 | Lyon/Bruxelles/Almaty | SUMNJIVO | dvije greške u skriptama (npr. "8,55 dobitnih tiketa" → 7,5) i tri preglasne tvrdnje | `revizije/2026-10-25/REVIZIJA_2026-10-25.md` |
| 01.11.2026 | Basel/Beč i 9 korisnikovih točaka | SUMNJIVO | preglasne formulacije i plan P3; brojke ponovljene neovisnim kodom | DI "IZMJERENO 01.11.2026 14:12" |
