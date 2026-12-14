# Višefaktorska analiza: mogu li sve naše varijable zajedno pobijediti kvotu?

Zapisano 14.12.2026 14:50. Povod je korisnikovo pitanje od 14.12.2026: "zašto ovo ne utječe na nos i na pickove
(Intuicija, težine, umor, brzina terena, LL/Q, tie-break preokreti)… zar stvarno iz tih podataka ne
možemo ništa isčitati? Možeš li napraviti detaljnije analize, višefaktorske i viševarijabilne?"

Pragovi su zapisani PRIJE pokretanja ijednog modela: `PRAGOVI_VISEFAKTORSKI_2026-12-14.md` (10:55),
dodatak za K28 u 14:45.

## Odgovor u dvije rečenice

1. **Ne.** Ni sve varijable zajedno, ni njihove kombinacije, ne znaju ništa što kvota već ne zna. Ishod
   je **PADA**, po pragu zapisanom unaprijed. Skeptik kaže "drži" u smislu da signal nije pronađen, ali
   to nije dokaz da ga uopće nema.
2. **Jedna stvar se ipak dade iščitati (K28, kandidat):** kad statistika i kvota ne slažu oko toga tko
   je favorit, favorit KVOTE pobjeđuje češće nego što kvota kaže. Nađeno je nakon gledanja podataka, a
   predznak se ponovio na godini koju nitko nije gledao. U model ne ulazi dok se ne potvrdi na novim
   mečevima.

## Zašto te varijable ne utječu na pickove i nos (jednostavno)

| tko predviđa | pogađa pobjednika |
|---|---|
| novčić | 50,0% |
| **samo naše varijable** (ELO, servis, forma, umor, teren, Q/LL, tie-break, H2H…) | **66,5%** |
| **samo kvota** (devigirana) | **68,5%** |
| kvota + sve varijable zajedno | 68,5% |

- **Varijable nisu beskorisne:** same pogađaju 2 od 3 meča. Znaju puno o tome tko je bolji.
- **Kvota zna više:** kladionice gledaju iste te podatke (ELO, rang, formu, umor) i još puno toga
  (ozljede, novac, informacije iznutra). Sve što varijable znaju već je u kvoti.
- **Zajedno ne vrijede više od same kvote.** Model koji vidi kvotu i sve varijable sam se "vratio" na
  kvotu. Od nje odstupa prosječno 0,8pp, a nigdje više od 4pp. Model sa stablima odstupa prosječno
  0,9pp, a nigdje više od 2,9pp.
- **Za tiket to znači:** varijabla koja samo ponavlja kvotu ne može donijeti zaradu, samo šum. Zato
  Intuicija, umor, brzina terena, Q/LL i tie-break ostaju "samo bilježenje". Pojedinačna ranija mjerenja
  govore isto:

  | varijabla | izmjereno |
  |---|---|
  | umor | 0 |
  | brzina terena | +0,9pp |
  | Q/LL | +0,5pp |
  | tie-break preokreti | +0,2pp |
  | Intuicija | r −0,03 |
  | težine kategorija | model ih nije koristio (0 od 55 analiza) |

## Što je napravljeno

- **Podaci:** 12.752 ATP meča 2022.–2026. (kvote tennis-data, statistika TML). Za svakog igrača ~40
  varijabli, izračunatih samo iz mečeva PRIJE tog meča, u 10 skupina:
  - rejting;
  - servis/povrat;
  - forma;
  - umor i odmor;
  - brzina terena;
  - Q/LL/WC;
  - tie-break i odlučujući set;
  - turnir i sezona;
  - H2H;
  - ostalo.
- **Modeli:**
  - kvota;
  - kalibrirana kvota (pošteno mjerilo);
  - kvota + sve varijable, linearno;
  - kvota + sve varijable i njihove kombinacije (stabla odlučivanja);
  - samo varijable bez kvote (samo opis).
- **Hod naprijed:** model uči samo na prošlim godinama, a testira se na sljedećoj. Tri glavne testne
  godine su 2024., 2025. i 2026. (7.598 mečeva), uz 2023. kao dodatnu provjeru.

## Glavni test (prag zapisan unaprijed)

"Dobitak" mjeri koliko model procjenjuje vjerojatnosti bolje od kalibrirane kvote. 0 znači jednako.
Prag za PROLAZI bio je **+0,002**, uz interval iznad nule i dobitak u svakoj godini.

| model | pogađa | dobitak | interval (97,5%) | po godinama 2024 / 2025 / 2026 |
|---|---|---|---|---|
| kvota + sve varijable (linearno) | 68,5% | **+0,00003** | −0,00052 … +0,00055 | −0,00035 / +0,00038 / +0,00008 |
| kvota + varijable + kombinacije (stabla) | 68,4% | **−0,00028** | −0,00083 … +0,00025 | −0,00056 / −0,00003 / −0,00025 |

- Dobitak je ~70 puta manji od praga, a interval uključuje nulu. Ishod je **PADA**.
- Oklade gdje model vidi ≥ 3pp više od kvote:
  - linearni model: 9 oklada, −5,5pp;
  - model sa stablima: 0 oklada;
  - kalibrirana kvota: 0 oklada.
- Na unutarnjoj provjeri učenja linearni model je u sva tri testa izabrao najjaču kaznu. Drugim
  riječima, sam je zaključio da varijable ne treba koristiti.

### Svaka skupina posebno, uz kvotu (istraživanje, ne odlučuje)

| skupina | dobitak | interval |
|---|---|---|
| ostalo (dob, visina, ljevak, domaći) | +0,00015 | −0,00039 … +0,00070 |
| servis/povrat | +0,00013 | −0,00031 … +0,00054 |
| forma | +0,00012 | −0,00059 … +0,00080 |
| brzina terena | +0,00006 | −0,00043 … +0,00057 |
| umor i odmor | +0,00004 | −0,00041 … +0,00049 |
| H2H | +0,00003 | −0,00041 … +0,00047 |
| turnir i sezona | −0,00003 | −0,00083 … +0,00072 |
| rejting (ELO, rang, bodovi) | −0,00012 | −0,00084 … +0,00057 |
| Q/LL/WC | −0,00019 | −0,00059 … +0,00020 |
| tie-break i odlučujući set | −0,00044 | −0,00106 … +0,00017 |

Svih 10 intervala uključuje nulu. Nijedna skupina ni blizu ne dolazi do praga.

### Provjere otpornosti: rezultat se ne mijenja

| inačica | linearno | stabla |
|---|---|---|
| šira mreža kazne (do 1.000.000) | −0,00011 | −0,00028 |
| mjerilo = prosjek kladionica (mekše, bliže SuperSportu) | −0,00041 | −0,00064 |
| samo mečevi s Pinnacle kvotom (10.209) | +0,00002 | −0,00029 |
| 2023. kao dodatna testna godina | −0,00000 | +0,00006 |

- **Šira mreža i prag 2pp:** linearni model nađe 133 oklade, sve u 2026., uz +4,5pp, ali interval je
  −2,3 … +10,8. To je šum nakon gledanja.
- **Prosjek kladionica:** sama kalibrirana kvota "vidi" +2,6pp na 2.515 oklada. To je poznata
  pristranost favorit/autsajder u mekšoj cijeni, i nakon marže ROI ostaje negativan (−2,0% po
  prosječnoj kvoti).

## Jedna stvar koja se ipak vidi: K28 (kandidat)

**K28:** kad se "samo statistika" i kvota ne slažu oko toga tko je favorit, favorit **kvote** pobjeđuje
češće nego što kvota kaže.

| uzorak | n | favorit kvote pobijedi | kvota kaže | edge | interval 95% | ROI po prosječnoj kvoti |
|---|---|---|---|---|---|---|
| 2024.–2026. (tu je nađeno) | 779 | 59,7% | 55,6% | **+4,0pp** | +0,3 … +7,7 | +1,8% |
| 2023. (prag zapisan PRIJE) | 340 | 63,5% | 56,7% | **+6,8pp** | +1,0 … +12,8 | +6,9% |

- **Po godinama:** 2023. +6,8 / 2024. +7,2 / 2025. +2,3 / 2026. +2,3pp. Predznak je isti u sve 4 godine.
- **Kontrola cijene:** unutar istog pojasa kvote neslaganje je bolje od slaganja. Tako je u svih 6
  usporedbi: ponderirano +4,1pp na 2024.–2026. i +10,7pp na 2023. Nije riječ samo o tijesnim
  favoritima.
- **Mogući mehanizam:** dio tržišta (rekreativci) se kladi po rangu i statistici, pa kvotu gura prema
  "statističkom favoritu". Kad kvota UNATOČ tome drži drugog igrača kao favorita, vjerojatno zna nešto
  što statistika ne zna (ozljedu, formu, povratak nakon pauze), i to podcijeni.
- **Isti smjer kao ono što već znamo:**
  - postojeća kazna −5pp kad je naš pick tržišni autsajder (naši autsajderi su dobivali 25%, favoriti 70%);
  - stari nalaz za Nose: kad se razilazi s cijenom, cijena je u pravu.
- **Permutacija** (prijedlog skeptika, prag zapisan PRIJE): iz svih mečeva istog pojasa kvote izvučen je
  isti broj mečeva, 2.000 puta.

  | uzorak | nasumičan izbor | opaženo | izvlačenja ≥ opaženog |
  |---|---|---|---|
  | 2024.–2026. | +1,0pp | +4,0pp | 1,9% |
  | 2023. | −1,0pp | +6,8pp | 0,1% |

  Prag je bio 5%, dakle K28 nije artefakt bliskih mečeva.
- **Skeptik: SUMNJIVO.** Smije u registar kao kandidat, ne u model. Tri rizika:
  1. nađeno nakon gledanja, ukupno 8–10 usporedbi na istim podacima;
  2. 673 od 779 su skoro izjednačeni mečevi (favorit 50–60%);
  3. ROI po prosječnoj kvoti je samo +1,8% (±4%), a SuperSport ima veću maržu.

  Njegov zaključak: K28 je bliži potvrdi postojeće kazne za tržišnog autsajdera nego novom signalu.

**Što K28 NIJE:**
- Nije dokaz. Nađen je nakon gledanja, a 2023. je provjera samo predznaka (uz n=340 interval je
  ±6pp).
- Ne ulazi u model. Za čvrstu potvrdu trebaju novi mečevi. Uz +4pp treba ~880 mečeva neslaganja, što
  je oko 3 sezone ili jedan pregled tennis-data 2010.–2021., ako ih ručno skineš.

## Ograde

1. **Rijetki edge se ne vidi:** ovaj test pouzdano vidi samo široki signal. Edge od +5pp na samo 10%
   mečeva bio bi ispod njegove snage. Zato je presuda "nije pronađeno", a ne "ne postoji".
   K28 je upravo takav rijetki signal.
2. **Lab mjeri javnu statistiku naspram tržišne cijene.** Ne mjeri Claudeovo čitanje (vijesti,
   kontekst) ni SuperSportove jutarnje kvote.
3. **2026. je mjeren naspram prosjeka kladionica:** Pinnacle kvota postoji za samo 69 mečeva 2026.
   Provjera samo na mečevima s Pinnacleom daje isti zaključak.

## Što to znači za tiket i nos

- **U modelu se ništa ne mijenja.** Varijable se i dalje bilježe, jer služe analizi gubitaka i budućim
  mjerenjima.
- **Ne predlagati ponovno** višefaktorski model na javnoj statistici (ni "više varijabli zajedno"),
  osim uz novi izvor podataka koji tržište nema.
- **K28 ide u registar kao kandidat.** Sljedeći korak, uz tvoje odobrenje:
  - jednostavna verzija (ELO favorit ≠ favorit kvote) na NAŠIM mečevima sa SuperSport kvotama, s pragom
    unaprijed;
  - zatim tennis-data 2027.

## Kako ponoviti

```
python revizije/2026-12-14/skripte/r_multi_znacajke.py          # varijable (~1 min) -> .cache/lab_2026-12-14/
python revizije/2026-12-14/skripte/r_multi_modeli.py            # glavni test (~1 min)
python revizije/2026-12-14/skripte/r_multi_modeli.py --siri-lam --prag 0.02
python revizije/2026-12-14/skripte/r_multi_modeli.py --cijena avg --siri-lam --prag 0.02
python revizije/2026-12-14/skripte/r_multi_modeli.py --samo-ps
python revizije/2026-12-14/skripte/r_multi_modeli.py --godine 2023
python revizije/2026-12-14/skripte/r_multi_k28.py .cache/lab_2026-12-14/multi_predikcije.pkl
python revizije/2026-12-14/skripte/r_multi_k28.py .cache/lab_2026-12-14/multi_predikcije_istr_g2023.pkl
```

Ispisi su u `.cache/lab_2026-12-14/out_multi_*.txt`. Na Windowsu treba `PYTHONIOENCODING=utf-8`.
Potrebni su samo numpy i pandas.
