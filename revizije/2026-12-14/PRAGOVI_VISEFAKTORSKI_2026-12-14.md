# Pragovi — višefaktorski model naspram cijene (zapisano PRIJE podataka)

Zapisano 14.12.2026 10:55, prije pokretanja ijednog modela i prije gledanja ijednog ishoda.
Povod: korisnik 14.12.2026: "zar stvarno iz tih podataka ne možemo ništa isčitati? možeš li napraviti
detaljnije analize, višefaktorske i viševarijabilne?"

## Hipoteza (jedna rečenica, smjer +)

Model koji uz devigiranu cijenu vidi SVE naše predmečne varijable zajedno (i njihove interakcije)
predviđa ishod **bolje od same cijene** na mečevima na kojima nije učio.

## Podaci

- Povijesni laboratorij: tennis-data 2022.–2026. (12.792 meča, Pinnacle devig, gdje ga nema prosjek
  kladionica), spojen s TML-om (99,7%). TML glavni ždrijeb od 2000., Challengeri i kvalifikacije od 2020.
- **Hod naprijed, 3 testa:** uči ≤ 2023. → test 2024.; uči ≤ 2024. → test 2025.; uči ≤ 2025. → test 2026.
- Postavke modela (jačina kazne, broj stabala) biraju se SAMO na unutarnjem vremenskom rezu učenja
  (zadnjih 25% razdoblja učenja). Test se ne dira dok model nije zamrznut.

## Modeli

| oznaka | što |
|---|---|
| B0 | čista devigirana cijena (ništa se ne uči) |
| B1 | kalibrirana cijena: samo nagib na logit(cijena) — **pošteno mjerilo** |
| M1 | linearni: logit(cijena) kao pomak + sve varijable (L2 logistička regresija) |
| M2 | višefaktorski: stabla dubine 3 (gradient boosting) na svim varijablama + cijeni, polazi od cijene |
| M3 | bez cijene, samo varijable — **samo opis** (koliko varijable znaju o pobjedniku), nije test |

## Varijable (popis zatvoren prije podataka)

Za svakog igrača, samo iz mečeva PRIJE ovog meča. Razlika A − B gdje ima smisla.

- **Rejting:** ELO ukupno i ELO na podlozi (vlastiti izračun iz TML-a), log ranga, bodovi.
- **Servis/povrat (52 tjedna):** osvojeni poeni na servisu i na povratu, asovi, dvostruke, spašene
  break-lopte, prvi servis u igri.
- **Forma:** postotak pobjeda u zadnjih 10, forma naspram očekivanja po ELO-u (zadnjih 10 i 20),
  prosječni ELO protivnika.
- **Umor i odmor:** dani odmora, mečevi u 7 i 14 dana, minute u 7 dana, trajanje zadnjeg meča,
  zadnji meč u odlučujućem setu, pauza 21+ dan.
- **Brzina terena:** indeks turnira iz prethodna 3 izdanja; brzina × prednost u servisu.
- **Ulaz u ždrijeb:** Q, LL, WC.
- **Tie-break i odlučujući set:** postotak dobivenih tie-breakova (52 tjedna) i odlučujućih setova,
  stegnuto prema 50%.
- **Turnir i sezona:** najdalja runda na ovom turniru (3 prethodna izdanja), ATP pobjede u sezoni,
  GS polufinala, zajednički protivnici.
- **H2H:** broj susreta i udio pobjeda (stegnuto), bez istog turnira.
- **Ostalo:** dob, visina, ljevak/dešnjak, domaći igrač.
- **Kontekst (za interakcije):** podloga, razina, runda, best-of-5, dvorana.

Zaštita od curenja: rejting prije meča po kronološkom redu; prozori bez istog turnira (osim umora,
koji smije vidjeti prethodne runde istog turnira); H2H bez istog turnira i bez susreta ±3 dana; povijest
turnira samo prethodne godine.

## Glavna mjera i prag

**Log-gubitak izvan uzorka (3 testne godine zajedno), dobitak naspram B1.** Interval: bootstrap po
turnirima, 2.000 ponavljanja. Dva modela (M1, M2) → Bonferroni: interval 97,5%.

**PROLAZI** (postoji nešto što cijena nema) — svi uvjeti:
1. dobitak ≥ 0,002 i interval 97,5% iznad 0;
2. dobitak > 0 u svakoj od 3 testne godine;
3. oklade gdje model vidi ≥ 3pp više od cijene (najviše jedna strana po meču): ostvareni edge
   ≥ +2pp uz interval 95% iznad 0, pozitivan u obje polovice (2024.–25. i 2026.);
4. ravni ROI po prosječnoj kvoti kladionica (zamjena za SuperSport) > 0.

Tek tada: prijedlog da se signal prati u sjeni na našim mečevima. U model ništa ne ulazi bez tvog
odobrenja.

**PADA** (varijable zajedno nemaju ništa što cijena nema): dobitak < 0,0005 ILI interval uključuje 0,
za oba modela. Pitanje se zatvara dok ne dođe nov izvor podataka.

**Između:** "slab" — ništa se ne mijenja, samo zapis.

## Snaga

- Test ≈ 7.600 mečeva. Procjena: standardna pogreška dobitka ≈ 0,0006–0,0009, pa se dobitak od
  ~0,002 vidi uz ~80% snage. Manji dobitci ostaju neodlučeni.
- Oklade: uz ~1.500 oklada interval edgea je ±2,4pp, a najmanji vidljivi edge je 3,1pp
  (`snaga.py --n 1500`). Za edge od 2pp treba ~3.500 oklada.

## Unaprijed rečeno što NIJE dokaz

- Koje su varijable "najvažnije" u modelu (važnost, permutacije) je opis, ne test.
- Dodatni rezovi nakon gledanja (podloga, razina, pojas kvote) su istraživanje i ne mogu dati
  "PROLAZI".
- M3 (bez cijene) samo pokazuje koliko varijable znaju o pobjedniku. Ne govori ništa o zaradi.

---

## Dodatak 14.12.2026 14:45 — K28, nađeno NAKON gledanja; provjera na 2023. zapisana PRIJE pokretanja

**Što je viđeno (istraživanje, ne dokaz):** na testnim godinama 2024.–2026. model samo-varijable (M3) i cijena
ne slažu se oko favorita u 779 od 7.598 mečeva (10,3%). U tim mečevima favorit CIJENE pobjeđuje 59,7%, a
cijena mu daje 55,6%: edge +4,04pp [+0,39, +7,73], po godinama +7,2 / +2,3 / +2,3pp.

**Hipoteza K28 (smjer +):** kad se statistika i cijena ne slažu oko favorita, favorit cijene pobjeđuje
češće nego cijena kaže.

**Provjera na 2023. (nijednom gledano za ovaj rez):** M3 se uči samo na 2022. (isti postupak, kazna na
unutarnjem rezu), predviđa 2023. Mjeri se edge favorita cijene u neslaganju naspram devigirane cijene,
interval bootstrapom po turnirima.

- Snaga: očekivano n ≈ 250 → interval ±5,9pp, najmanji vidljivi edge 7,5pp (`snaga.py --n 250`).
  Ova provjera vidi SAMO PREDZNAK, nije potvrda.
- **PREDZNAK PONOVLJEN:** edge > 0. **PADA:** edge ≤ 0.
- Bez obzira na ishod K28 NE ulazi u model. Prava potvrda su novi mečevi (tennis-data 2027. ili
  2010.–2021. ako ih korisnik ručno skine): edge ≥ +2pp uz interval 95% iznad 0, obje polovice +,
  ROI po prosječnoj kvoti > 0. Za +4pp treba ~880 mečeva neslaganja (`snaga.py --edge 4`), dakle
  oko 3 sezone novih podataka, ili jedan pregled povijesti 2010.–2021.

### Dodatak 14.12.2026 14:49 — permutacijska provjera K28 (prijedlog skeptika, zapisano PRIJE pokretanja)

Iz SVIH mečeva istog pojasa cijene favorita (širina 0,025) nasumično se izvuče isti broj mečeva koliko
ima neslaganja, 2.000 puta. **Artefakt bliskih mečeva** ako je edge nasumičnog izbora ≥ opaženog u više
od 5% izvlačenja (na 2024.–2026. i na 2023. zasebno). Inače K28 ostaje kandidat; ništa ne ulazi u model.

### Dodatak 14.12.2026 15:06 — K28 test A na NAŠIM mečevima (korisnik odobrio 14.12.2026; zapisano PRIJE ishoda)

Skripta `revizije/2026-12-14/skripte/r_k28_test_a.py` (bazu samo čita). Ishod NIJE gledan; pokrenut je samo
način `--broj` (veličina uzorka).

- **Uzorak:** `analyzed_matches`, riješeni mečevi s ispravnom našom kvotom za oba igrača i s ELO-om na podlozi.
  Bez ekipnih natjecanja, bez jednakih kvota, bez ELO-a 1500. ELO na podlozi bilježi se tek od 08.08.2026 (prije
  toga 100% prazno, poslije 0%), pa uzorak ide 08.08.–22.11.2026: **643 meča**, sve SuperSport kvote sa
  screenshota.
- **Definicije:**
  - favorit kvote = manja kvota (proporcionalni devig);
  - ELO favorit = veći ELO **na podlozi** (`p1/p2_elo_surface` u snimci);
  - neslaganje = to nisu isti igrač: **n = 89**.
- **Mjera:** postotak pobjeda favorita kvote u neslaganju − prosjek njegove devigirane kvote, u pp. Interval je
  bootstrap po turnirima, 2.000 izvlačenja.
- **Odluka (prvi redak ispisa):** **PREDZNAK PONOVLJEN** ako je edge > 0, **PADA** ako je edge ≤ 0.
- **Snaga:** n = 89 → interval ±9,9pp, najmanji vidljivi edge 12,6pp. Test vidi SAMO PREDZNAK. Nije potvrda i
  ne može dati ulazak u model.
- **Sporedno (ne odlučuje):** ukupni ELO umjesto ELO-a na podlozi; slaganje kao usporedba; razlika unutar
  pojasa kvote; polovice po datumu; ROI po SuperSport kvoti.
- **Ograda unaprijed:** do 04.10.2026 dio ELO-a je bio krivo spojen (Munar = Jay Clarke), pa je dio
  "neslaganja" iz rujna možda kvar imena, a ne stvarno neslaganje.
