# Development Checklist — provedba prijedloga iz revizije 13.12.2026

Pisano 13.12.2026 19:40. Za agenta koji provodi, i to **tek nakon korisnikova odobrenja**: provodi se
samo ono što je korisnik izričito odobrio, po P-broju iz `DESIGN_DOC_2026-12-13.md`. Redoslijed ispod
je preporučeni (najveći učinak i najmanji rizik prvo).

## 0. Prije početka (svaka sesija)

- [ ] Pročitaj `CLAUDE.md`, "ČEKA" u `BACKLOG.md`, `DESIGN_DOC_2026-12-13.md` i ovaj popis.
- [ ] Zapiši koje je P-brojeve korisnik odobrio (citat poruke i vrijeme).
- [ ] Radi u **git worktree / zasebnoj grani** (npr. `zima-2026-12`). `master` pokreće dnevni run
      i ne dira se do prolaza QA-a.
- [ ] Polazno stanje: `python test_cap_and_weather.py` i `python test_provisional_schedule.py`
      (s `PYTHONIOENCODING=utf-8`) moraju proći i prije izmjena.
- [ ] Svaki komentar u kodu i unos u dokumente dobiva vrijeme iz `date "+%d.%m.%Y %H:%M"`, dohvaćeno
      neposredno prije upisa (rezervirano mjesto + `sed`).
- [ ] Nikakvi plaćeni pozivi (Claude, RapidAPI dry-run) bez korisnikova dopuštenja. Iznimka je P4:
      jedan probni poziv, uz dopuštenje.

## P1 — zapis "što smo igrali"

- [ ] `database/schema.sql`: dodati SQL za `analyzed_matches.bet_pick`, `bet_source`, `bet_ticket_id`
      i `bet_odds` te `ticket_matches.pick_source` i `model_pick`. **Migraciju pokreće korisnik**
      u Supabase SQL editoru. Kod mora raditi i prije migracije: upis ne smije pasti; ako stupca
      nema, ispisati upozorenje kao `save_analyzed_match_stats`.
- [ ] `agent/ticket_builder.py` (`build_ticket`, sastavljanje `ticket_matches`): za nogu s
      `nos_autsajder` upisati `pick_source='nos-autsajder'` i `model_pick=nos_model_pick`, inače
      `pick_source='model'`.
- [ ] `database/supabase_client.py`: nova funkcija koja nakon spremanja tiketa upisuje
      `bet_*` u pripadajuću analizu (par igrača ±3 dana) **samo ako je `bet_pick` prazan**, nikad
      ne prepisuje.
- [ ] `run_daily`: ponovna analiza istog meča ne smije brisati `bet_*` (stupci izvan
      `context_snapshot`; provjeriti `save_analyzed_match` / spajanje ±3 dana).
- [ ] `pages/1_Dnevni_Listic.py` i `pages/2_Arhiva.py`: noga s `pick_source == 'nos-autsajder'` (ili
      "NOS-AUTSAJDER" u `risk_notes` za stare retke) prikazuje se kao "NOS-AUTSAJDER — protiv modela
      (model: X, Y%)". `is_no_selection` vrijedi samo za modelove pickove. Isto u `utils/email_sender.py`.
- [ ] `scripts/measure_candidates.py` K27b: brojati iz `ticket_matches` (`pick_source` ili
      `risk_notes`), ne iz `nos_odluka.na_tiketu`.
- [ ] `pages/4_Model_Statistike.py`: dva odvojena bloka, "Model" i "Oklade (noge tiketa, po izvoru)".
- [ ] Jednokratni popravak starih redaka **samo uz korisnikov OK**: skripta koja iz `ticket_matches`
      popuni `bet_*` za 6 nogu od 09.11. Prije toga kopija (`.cache/`), uz skriptu za povratak.
- [ ] `agent/run_daily.py` (oko reda 1326): umjesto `db.delete_ticket` za postojeći današnji tiket
      postaviti status `zamijenjen` (nova funkcija u `supabase_client`, bez brisanja nogu). Provjeriti
      sva mjesta koja čitaju tikete (`get_ticket_by_date`, listić, arhiva, Model statistike,
      `evening_results`) da preskaču `zamijenjen`. Ne zabranjivati ponovni run.
- [ ] Test (`test_provisional_schedule.py` ili novi `test_uskladenost.py`): noga nos-autsajdera dobiva
      `pick_source`; `is_no_selection` je False za nos-autsajdera ispod 50%; drugi run istog dana
      ostavlja prvi tiket kao `zamijenjen`.
- [ ] MODEL_CHANGELOG: zapis (što / zašto / ishod). DI ne treba, jer se model ne mijenja.

## P2 — nos-autsajder ne smije igrati protiv potvrđenog picka (ODLUČENO 13.12.: opcija (a) + override)

- [ ] `agent/nos_odluka.py` `primijeni`: kandidat za autsajdera samo ako je `odluka != "POTVRDI"`.
      Razlog odbijanja upisati u `nos_odluka.autsajder.razlog` ("nos je potvrdio pick").
- [ ] Override: kandidat protiv POTVRDI smije nastati samo preko imenovanog pravila s razlogom.
      Danas takvo pravilo ne postoji, pa ga ne izmišljati. Ako se ikad uvede, noga nosi
      `pick_source='nos-autsajder-override'` i razlog vidljiv na listiću.
- [ ] `VERSION` → `nos-odluka-v2`. Stare težine nose `version` v1, pa provjeriti `ucitaj_tezine`.
      Ili zadržati v1 težine i mijenjati samo pravilo autsajdera, uz komentar.
- [ ] DI: K27b zamrznuti na datum izmjene, nova serija K27c (prvih 30 od izmjene, isti prag).
- [ ] Simulacija na danima od 09.11. (ponovno iz snimki, bez Claudea): koje bi noge nastale.
- [ ] Test: snimka s POTVRDI ne daje kandidata.

## P3 — Davis Cup van

- [ ] `config/model_config.py`: "Davis Cup" u `NEVER_ANALYZED_LEVELS` + komentar s vremenom i
      razlogom ("korisnikova odluka 13.12.2026").
- [ ] **United Cup VAN (odlučeno 13.12.)** — ista razina po imenu u `data_fetcher`, pa ga korak
      iznad već isključuje. Provjeriti na stvarnom imenu turnira iz API-ja ("United Cup"). Provesti
      **prije prvog siječanjskog runa** (United Cup počinje krajem prosinca). Povijest se ne briše.
- [ ] `agent/data_fetcher.get_recent_form`: preskočiti `tournament.rankId == 5`.
- [ ] `agent/player_context.TOUR_RANK_IDS`: maknuti 5 (komentar: odstupa od službenog ATP W-L).
- [ ] `scripts/update_tml_form.py`: preskočiti `tourney_level == "D"`.
- [ ] Učenje i mjerenje: `nos_odluka.primjeri_iz_redaka`, `measure_candidates`, Model statistike
      preskaču Davis Cup retke.
- [ ] `context_version` +1 (ulazi forme se mijenjaju). MODEL_CHANGELOG: zapis.
- [ ] DI: K14 zatvoren ("neaktivan, Davis Cup isključen odlukom korisnika 13.12.2026").
- [ ] Testovi: postojeći testovi koji očekuju da se Davis Cup analizira moraju se namjerno ažurirati
      (s komentarom), ne obrisati.

## P4 — zimska era prompta

- [ ] `agent/predictor.py`: obrisati (1) pravilo 2 u dijelu "neovisne kategorije", (2) blok težina,
      (3) "Average opponent ELO" kao drugu potvrdu, (4) umor kao "strong filter". Bez novog teksta.
- [ ] H2H iz TML-a (zamjena izvora; prompt tekst isti).
- [ ] Provjera da prompt ne spominje kvote ni favorite (CLAUDE.md pravilo 6).
- [ ] Premjeriti duljinu odgovora naspram `_ANALYSIS_MAX_TOKENS`. Jedan živi poziv (uz dopuštenje).
- [ ] Novi `rules_hash` zapisati u MODEL_CHANGELOG i memoriju. K1 i kazna 65–68 dobivaju zadatak
      "premjeriti nakon prvog turnira nove ere" u BACKLOG.

## P5 — snimanje kvota za AO

- [ ] `.github/workflows/market_close.yml`: termini ~23:30 i ~06:30 UTC od ~16.01. do ~02.02.2027,
      s komentarom i datumom povratka na 08:30. Prozor 4 h ostaje.
- [ ] Nakon prvog AO dana provjeriti ispis ("Zapisano N redaka, M mečeva").

## P6 — value bonus van

- [ ] `agent/ticket_builder.py` (`_score_combo`): bonus na 0, stara vrijednost u konstanti
      `_VALUE_BONUS_DO_<datum>`, komentar s vremenom i razlogom.
- [ ] Simulacija (kopija `revizije/2026-11-08/skripte/r_bodovanje_sim.py`) na svim tjednima do
      22.11.: edge nogu i ROI jednaki ili bolji. Ispis spremiti u `.cache/`.
- [ ] MODEL_CHANGELOG: zapis.

## P7 — registar

- [ ] DI: K20 "zamrznut" (razlog: snaga testa, točka 6.1 izvještaja), K25 rok. (K18 se NE zatvara — ispravak 14.12.: K18b čeka 23/30.)
- [ ] `scripts/measure_candidates.py`: oznaka K13 "ZAGAĐEN — vidi K13c".
- [ ] BACKLOG "ČEKA" osvježiti.

## P8 — LL/Q/WC bilježenje

- [ ] `agent/player_context.py` ili `data_fetcher`: iz već dohvaćene stranice `past-matches` izvesti
      status (kvalifikacije istog `tournamentId`: izgubio zadnje kolo → LL, prošao → Q).
      Upis u `context_snapshot` (`p1_entry`, `p2_entry`). **Bez prompta.**
- [ ] Listić: oznaka uz ime. Test na Mannarinu (Stockholm 2026 = LL) i Ševčenku (Q).

## P9 — sigurnosni pregled

- [ ] `/security-review` (ugrađeni). Nalazi idu u BACKLOG. Ništa se ne mijenja bez korisnika.

## Završetak

- [ ] Oba testa prolaze. `python -c "import ast; ..."` za sve izmijenjene `.py` datoteke.
- [ ] MODEL_CHANGELOG, BACKLOG ("NAPRAVLJENO" + "ČEKA") i memorija ažurirani (`/kraj-sesije`).
- [ ] **QA u novoj, neovisnoj sesiji** po `QA_2026-12-13.md`. Tek nakon "PROŠLO" spajanje u `master`
      i `git push origin master` (čista naredba, memorija `git-push-blokiran`).
