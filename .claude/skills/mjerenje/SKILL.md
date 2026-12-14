---
name: mjerenje
description: Postupak za svako mjerenje u projektu (je li varijabla, pravilo ili nalaz stvaran) — prag unaprijed, snaga uzorka, prazna polja, curenje, kontrola cijene, višestruko testiranje, polovice, povijesna predprovjera, skeptik i upis u registar. Koristi prije svake analize kandidata, revizije ili tvrdnje "X predviđa ishod".
argument-hint: "[što mjerimo]"
---

# /mjerenje — postupak kapije

Mjerimo: $ARGUMENTS

Nijedan korak se ne preskače. Na kraju ide izvještaj u formatu ispod.

## 0. Prije gledanja podataka

- Hipoteza jednom rečenicom i SMJER (+ ili −).
- Prag za "prolazi / pada" zapiši UNAPRIJED (u `DECISION_INPUTS.md` sekcija 0a ili u
  `revizije/<datum>/PRAGOVI_*.md`) s vremenom iz `date "+%d.%m.%Y %H:%M"`.
- Ako prag kaže "prvih N", zapiši i POREDAK: stabilno po (datum meča, vrijeme upisa analize),
  presuda zamrznuta na tih N (od 25.10.2026 — K18 je inače "treperio" između POTVRĐEN i ČEKA).
- Vrijeme u docstringu svake nove skripte: rezervirano mjesto pa odmah `date` + `sed` — nikad
  procjena (dogodilo se 27.09. i 25.10.).
- Izračunaj snagu i napiši je uz prag:
  `python ${CLAUDE_SKILL_DIR}/scripts/snaga.py --n <n>` (koliki edge taj n uopće vidi) ili
  `python ${CLAUDE_SKILL_DIR}/scripts/snaga.py --edge 5` (koliki n treba).
  Uz n=30 interval je ±17pp — takav prag je probir, ne dokaz.

## 1. Podaci prije brojki (tihi null)

- Popunjenost svakog polja (% praznih). Polje prazno u ~100% redaka → PRVO ispiši ključeve
  sirovog odgovora; provjeri i pisca i čitača polja.
- Zadane vrijednosti koje glume podatak: ELO 1500, 0 umjesto None, oznaka "Winner".
- Duplikati (isti meč pod ±3 dana), poravnanje strana (u nekim izvorima je pobjednik uvijek
  prvi; match-stats zna obrnuti igrače).
- Curenje iz budućnosti: varijabla smije koristiti samo mečeve PRIJE ovog meča (H2H je jednom
  brojao isti meč pod drugim datumom i pokazao lažnih +76pp).

## 2. Mjera

- edge = stvarni postotak pobjeda − prosjek devigirane cijene (u pp). Nikad sirovi postotak.
- Skupine se uspoređuju unutar istog pojasa cijene (Simpsonov paradoks: `value` je izgledao
  −21pp, pod kontrolom cijene −1pp).
- Berbe povijesti: simetrično uzorkovanje (oba igrača u uzorku), inače favoriti izgledaju
  bolje nego jesu.
- Uz svaku brojku interval (bootstrap ili sd/√n).

## 3. Je li stvarno

- Gotove provjere (14.12.2026 15:28) računa jedna naredba:
  `python c:/Users/jovin/Desktop/Tenis Claude/.claude/skills/mjerenje/scripts/provjere.py --datoteka X.pkl --ishod won --cijena p --skupina flag --klaster turnir --datum datum`
  - Daje edge s intervalom po turnirima, polovice, ROI, snagu, isti pojas cijene, permutaciju po
    pojasu i monotonost (`--x`).
  - Holm i BH: `--p-vrijednosti 0.01,0.04`.
  - Naša baza samo za čitanje: `scripts/baza_citaj.py` (izlaz samo u `.cache/`).
- Koliko je testova napravljeno? Holm ili BH korekcija; napiši koliko lažnih nalaza se očekuje
  slučajno.
- Polovice (vremenski) i ere: isti predznak? To je bolje predviđalo ishod kapije od P-vrijednosti.
- Monotonost po razredima (nemonotono i ponovljeno = nema mehanizma).
- Mehanizam: zašto tržište to ne bi već imalo u kvoti? Na 12.324 meča (povijesni laboratorij,
  27.09.2026) nijedna od 10 predmečnih varijabli o igraču nije pobijedila cijenu.
- Ako se varijabla da izračunati iz povijesti: predprovjera u povijesnom laboratoriju
  (`revizije/2026-09-27/skripte/lab_*.py`, naspram Pinnacle ili prosjeka kladionica).
  Povijest ne može testirati NAŠ izbor pickova — samo je li cijena na tržištu kriva.

## 4. Prije upisa

- Pokreni subagent `skeptik` (v2 od 14.12.2026 15:28) u obliku iz `.claude/agents/skeptik.md`:
  1. TVRDNJA bez brojki;
  2. PRAG (put i vrijeme upisa);
  3. PODACI I SKRIPTE;
  4. PITANJA;
  5. tek ispod crte "=== OPIS POZIVATELJA (čitaj tek nakon svog izračuna) ===" brojke i tumačenje.
  Skeptik prvo sam računa. Napada u oba smjera, pa ga treba pozvati i kad je ishod "nula".
- Njegov "REDAK ZA ZAPISNIK" odmah upiši u `revizije/SKEPTIK_ZAPISNIK.md`, i kad je presuda
  nepovoljna.
- Upis u `DECISION_INPUTS.md` (novi K broj ili ishod postojećeg) s pragom zapisanim prije
  podataka; ako se mjeri uživo, dodaj ga u `scripts/measure_candidates.py`.
- U model ne ulazi ništa bez korisnikova odobrenja.

## Izvještaj korisniku

- Jedna rečenica: drži / slab / pada.
- Tablica: skupina | n | edge | interval | polovice.
- Najviše tri ograde.
- Što predlažeš i što to znači za tiket — jednostavnim jezikom.
