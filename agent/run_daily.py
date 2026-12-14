"""
Glavni orchestrator — pokreće se svaki dan u 9:30h CET putem GitHub Actions.

Tok:
1. Dohvati mečeve za danas i sutra
2. Dohvati podatke o igračima (statistike, ELO, forma, H2H)
3. Dohvati kvote i vijesti
4. Analiziraj svaki meč (Claude Haiku)
5. Generiraj optimalni tiket (Claude Sonnet)
6. Spremi u Supabase
7. Pošalji email
"""
import sys
import os
import datetime
import json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.stderr.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from agent import data_fetcher as df
from agent import player_context as pc
from agent import player_news as pn   # 27.09.2026 11:53 — vijesti po igracu, SAMO biljezenje (K13)
from agent.predictor import analyze_matches_batch
from agent.ticket_builder import build_ticket, build_analysis_only_ticket
from agent.feedback_analyzer import run_evening_update
from database import supabase_client as db
from utils.email_sender import send_daily_ticket_email, send_analysis_only_email
from utils.helpers import (today_zagreb, tomorrow_zagreb, format_date, format_date_hr,
                           normalize_round_code)

DRY_RUN = "--dry-run" in sys.argv
EVENING_MODE = "--evening" in sys.argv


def main():
    if EVENING_MODE:
        print("=== Pokretanje večernjeg updatea ===")
        run_evening_update()
        return

    print(f"=== Tennis Agent — {format_date_hr(today_zagreb())} ===")
    if DRY_RUN:
        print("DRY RUN MODE: tiket se neće spremiti u DB niti poslati emailom")

    # 1. Učitaj surface-specific težine iz Supabase
    from config.model_config import DEFAULT_WEIGHTS
    try:
        weights = {
            "clay":  db.get_active_weights("clay"),
            "grass": db.get_active_weights("grass"),
            "hard":  db.get_active_weights("hard"),
        }
        for surf, w in weights.items():
            print(f"  Težine ({surf}): {w}")
    except Exception as e:
        print(f"Greška učitavanja težina, koristim default za sve površine: {e}")
        weights = {"clay": DEFAULT_WEIGHTS, "grass": DEFAULT_WEIGHTS, "hard": DEFAULT_WEIGHTS}

    # 1b. Hard revalidacijski okidač (preporuka D, 18.07.2026): hard pravila v1 su pisana
    # BLIND (0 stvarnih pickova u korpusu kad su pisana — vidi MODEL_CHANGELOG.md). Javi
    # svaki dan dok prag ne bude ručno riješen, umjesto da čekamo da netko ručno primijeti.
    #
    # ODRAĐENO 08.08.2026 (puna hard revizija na 90 riješenih analiza — vidi MODEL_CHANGELOG).
    # Okidač je od 18.07. vikao svaki dan; sad se javlja tek na SLJEDEĆI prag, da opet
    # postane koristan kad se korpus udvostruči umjesto da postane šum koji svi preskaču.
    _HARD_REVALIDATED_AT = 90        # stanje korpusa na dan zadnje pune revizije
    _HARD_NEXT_TRIGGER = 180         # sljedeća revizija kad se udvostruči
    try:
        _hard_resolved_n = sum(
            1 for m in db.get_resolved_analyzed_matches(limit=2000)
            if "hard" in (m.get("surface") or "").lower()
        )
        if _hard_resolved_n >= _HARD_NEXT_TRIGGER:
            print(f"  ⚠️ HARD REVALIDACIJA: {_hard_resolved_n} riješenih hard analiza "
                  f"(prag {_HARD_NEXT_TRIGGER} dosegnut, zadnja revizija bila na "
                  f"{_HARD_REVALIDATED_AT}) — vrijeme za novu punu reviziju.")
        else:
            print(f"  Hard korpus: {_hard_resolved_n} riješenih analiza "
                  f"(zadnja revizija 08.08.2026 na {_HARD_REVALIDATED_AT}, "
                  f"sljedeća na {_HARD_NEXT_TRIGGER}).")
    except Exception as e:
        print(f"  Hard revalidacijski okidač preskočen (greška: {e})")

    # 2. Dohvati mečeve za danas i sutra (+ prekosutra, uvjetno — vidi ispod)
    today = today_zagreb()
    tomorrow = tomorrow_zagreb()
    day_after = tomorrow + datetime.timedelta(days=1)
    today_str = format_date(today)
    tomorrow_str = format_date(tomorrow)
    day_after_str = format_date(day_after)

    # Screenshot kvote se učitavaju OVDJE (prije dohvata mečeva) jer o njima ovisi
    # hoće li se uopće dohvatiti prekosutra. Danas/sutra ostaju odvojeni — gate mora
    # znati JE LI konkretan dan screenshotan.
    screenshot_today = df.get_screenshot_odds(today_str)
    screenshot_tomorrow = df.get_screenshot_odds(tomorrow_str)
    screenshot_odds = {**screenshot_today, **screenshot_tomorrow}

    # PROŠIRENI PROZOR (01.08.2026, korisnikov zahtjev): pod "Sutra" korisnik zna
    # uploadati i prekosutrašnje parove — SuperSport ima kvote za ponedjeljak već u
    # subotu, dok naš API tada još nema taj raspored. Dokumentirano 01.08.: od 16
    # uploadanih parova, 13 se zapravo igralo prekosutra (Montreal glavni ždrijeb
    # počinje 03.08. po API-jevim vlastitim podacima) pa nikad nisu ni dohvaćeni.
    # Prekosutra se dohvaća SAMO ako postoji "sutra" screenshot, i za taj je dan gate
    # UVIJEK aktivan (always_gated) — inače bi prošao nefiltriran jer nema vlastiti
    # screenshot slot, i povukao bi cijeli turnir u analizu.
    fetch_day_after = bool(screenshot_tomorrow)
    days_label = f"{today_str} i {tomorrow_str}"
    if fetch_day_after:
        days_label += f" (+ {day_after_str}, jer postoji screenshot za sutra)"
    print(f"\nDohvaćam mečeve za {days_label}...")

    matches_today = df.get_matches_for_date(today)
    matches_tomorrow = df.get_matches_for_date(tomorrow)
    all_matches = matches_today + matches_tomorrow
    matches_day_after = []
    if fetch_day_after:
        matches_day_after = df.get_matches_for_date(day_after)
        all_matches += matches_day_after

    # 1. Filter live/finished — only upcoming scheduled matches
    live_removed = [m for m in all_matches if m.get("status") in ("live", "finished")]
    all_matches = [m for m in all_matches if m.get("status") == "scheduled"]
    if live_removed:
        print(f"Filtered out {len(live_removed)} live/finished matches.")

    # 2. Prva kapija: koje se razine uopce dohvacaju i analiziraju.
    # Challenger, Qualifying i ITF ispadaju PRIJE dohvata podataka (stedi API pozive).
    #
    # POPRAVLJENO 19.09.2026 14:07. Ovdje je stajao rucno prepisan skup
    #     {"Grand Slam", "ATP Masters 1000", "ATP 500", "ATP 250"}
    # koji nitko nije dopunio kad je Davis Cup istoga jutra postao vlastita razina. U
    # 11:57 je zato run zavrsio u 20 sekundi bez ijedne predikcije: svih 14 Davis Cup
    # meceva ispalo je TU, pa se screenshot gate, runde, stanje susreta i Davis Cup
    # blok u promptu nisu ni izvrsili. Popis sada dolazi iz konfiguracije i izvodi se
    # ODUZIMANJEM, pa nova razina ulazi u analizu sama od sebe. Vidi obrazlozenje uz
    # `NEVER_ANALYZED_LEVELS` u `config/model_config.py`.
    from config.model_config import ANALYSIS_LEVELS
    main_tour = [m for m in all_matches if m.get("level") in ANALYSIS_LEVELS]
    excluded = len(all_matches) - len(main_tour)
    if excluded:
        _drop = sorted({m.get("level") or "?" for m in all_matches
                        if m.get("level") not in ANALYSIS_LEVELS})
        print(f"Filtered out {excluded} non-main-tour matches ({', '.join(_drop)}).")
    all_matches = main_tour

    # NAPOMENA: duplikat pravilo (isti meč na 2 uzastopna tiketa) je UKINUTO na
    # korisnikov zahtjev 2026-07-18 — tiket pokriva danas+sutra, i legitimno je isti
    # dobar meč ponoviti sutra; ne želimo izbacivati kvalitetne mečeve zbog ponavljanja.
    _extra = f" + {len(matches_day_after)} day-after" if fetch_day_after else ""
    from collections import Counter
    _by_level = Counter(m.get("level") or "?" for m in all_matches)
    _lv = ", ".join(f"{k} {v}" for k, v in sorted(_by_level.items(), key=lambda x: -x[1]))
    print(f"Found {len(matches_today)} today + {len(matches_tomorrow)} tomorrow{_extra} "
          f"→ {len(all_matches)} za analizu" + (f" ({_lv})" if _lv else ""))

    # Screenshot kvote (učitane gore, prije dohvata mečeva) drže se ODVOJENO od Odds API
    # podataka kako bi find_match_odds uvijek provjerio screenshot PRVI (prioritet), a tek
    # tada pao na The Odds API kao fallback. Od 26.09.2026 screenshot nosi i RUNDU svakog
    # para — vidi `_apply_manual_rounds`.
    if screenshot_odds:
        print(f"  Učitano {len(screenshot_odds)} screenshot kvota (imaju prioritet nad Odds API).")

    # Screenshot-isključivost (korisnikov zahtjev 27.07.2026, PREPISANA 11.08.2026 18:44):
    # meč prolazi ako i samo ako je njegov PAR na screenshotu (danas ∪ sutra) — datum nije
    # kriterij. Sve ostalo se izbacuje PRIJE analize, dakle iz cijele obrade, ne samo s
    # tiketa. Puno obrazloženje i incident koji je to iznudio: vidi `_gate_by_screenshot`.
    all_matches = _gate_by_screenshot(all_matches, screenshot_today, screenshot_tomorrow)

    # Rani izlaz (11.08.2026 18:44): bez ijednog screenshot para nema što analizirati, a
    # nastavak bi potrošio ELO, kvote, vrijeme i Claude pozive na mečeve koji ionako ne
    # smiju proći. Povod: run u 15:08 istog dana analizirao je 21 kvalifikacijski meč
    # (21 Claude poziv) jer je screenshot tablica tada bila prazna.
    if not all_matches:
        print("\nNema nijednog meča sa screenshota — zaustavljam prije analize.")
        print("Uploadaj kvote screenshot za 'danas' i/ili 'sutra' pa pokreni ponovno.")
        return

    # RUNDA JE RUCNI UNOS SA SCREENSHOTA (26.09.2026 17:04, korisnikova odluka). Nista se
    # ne pogadja iz API-ja; obrazlozenje i povijest pokusaja uz `ROUND_CHOICES` u
    # `utils/helpers.py`.
    all_matches = _apply_manual_rounds(
        all_matches, {today_str: screenshot_today, tomorrow_str: screenshot_tomorrow})

    # Sortiraj po razini turnira: GS > Masters > 500 > 250 > Challenger
    from config.model_config import TOURNAMENT_LEVELS
    all_matches.sort(key=lambda m: (
        -TOURNAMENT_LEVELS.get(m.get("level", "ATP 250"), 45),
        m.get("date", ""),
    ))

    # Cap na 40 mečeva s pametnom alokacijom za R128/R64 Grand Slam dane.
    # Kada GS ima >20 mečeva (R128 ili R64), Wimbledon/AO/RG bi pojeo svih 40 mjesta
    # i ostali turniri (ATP 250/500) ne bi ušli u analizu niti na tiket.
    # Rješenje: rezerviraj 10 mjesta za ne-GS turnire, a GS uzima random 30.
    MAX_MATCHES = 40
    GS_LARGE_ROUND_THRESHOLD = 20   # >20 GS mečeva = R128 ili R64 u tijeku
    GS_LARGE_ROUND_CAP = 30         # max GS mečeva u tom slučaju
    OTHER_TOUR_RESERVE = 10         # uvijek rezervirano za ATP 250/500/Masters

    gs_matches = [m for m in all_matches if m.get("level") == "Grand Slam"]
    other_matches = [m for m in all_matches if m.get("level") != "Grand Slam"]

    if len(gs_matches) > GS_LARGE_ROUND_THRESHOLD:
        import random as _random
        selected_gs = _random.sample(gs_matches, min(GS_LARGE_ROUND_CAP, len(gs_matches)))
        selected_other = other_matches[:OTHER_TOUR_RESERVE]
        print(
            f"Grand Slam R128/R64 detektiran ({len(gs_matches)} GS mečeva): "
            f"uzimam {len(selected_gs)} random GS + {len(selected_other)} ostalih "
            f"({', '.join(sorted({m.get('tournament','').split(' - ')[0] for m in selected_other}))})."
        )
        all_matches = selected_gs + selected_other
    else:
        if len(all_matches) > MAX_MATCHES:
            print(f"Reduciram na {MAX_MATCHES} mečeva (izbačeno {len(all_matches) - MAX_MATCHES} nižih turnira).")
            all_matches = all_matches[:MAX_MATCHES]

    if not all_matches:
        print("Nema mečeva za analizu. Završavam.")
        return

    # Odredi mode: analysis-only (< 4 mečeva) ili puni tiket
    total_matches = len(all_matches)
    analysis_only_mode = total_matches < 4
    if analysis_only_mode:
        print(f"Samo {total_matches} meča — analysis-only mode (QF/SF/F faza). Tiket neće biti kreiran.")
    # Jedinstvena, stabilna tvrda granica kombinirane kvote: 6.0-40 (iz TICKET_CONFIG).
    # Nema više posebnog spuštanja za 4 meča — granica je uvijek ista.
    min_odds_override = None

    # 3. Dohvati ELO ratings jednom za sve (batch)
    print("\nDohvaćam ELO ratingse s Tennis Abstract...")
    elo_data = df.get_tennis_abstract_elo()
    print(f"Dohvaćeno {len(elo_data)} ELO ratinga")
    # Starost cachea (07.08.2026): korisnik `scripts/update_elo_cache.py` pokreće ručno
    # prije turnira, pa mu treba vidljiv podsjetnik. Tennis Abstract osvježava tjedno.
    _elo_age = db.elo_cache_age_days()
    if _elo_age is not None:
        _mark = "  <-- pokreni scripts/update_elo_cache.py" if _elo_age > 7 else ""
        print(f"  ELO cache osvježen prije {_elo_age} dana{_mark}")

    # 4. Dohvati ATP rankings
    # RANG IZ SINGL LISTE (04.10.2026 19:25, revizija 04.10.2026, korisnik odobrio). Do danas je
    # prvi izvor bio profil igrača (`get_player_info`), a lista tek rezerva. Profil zna vratiti
    # tuđi rang — 24.-28.09. upisano je Royer 548 (stvarno 75), Bellucci 649 (95), Atmane 836
    # (92), Basilashvili 22 (145), Vacherot 568 (21); 04.10. profil za Vacherota daje rang 18 uz
    # 54 boda (singl lista: 2.250 bodova). `/atp/ranking/singles` je provjeren živim pozivom 04.10. i
    # točan je (Vacherot 18, Etcheverry 30, Munar 64, Jacquet 86). Lista je sada PRVI izvor,
    # proširena s 200 na 500 igrača (+3 poziva po runu); profil ostaje rezerva za ostale.
    print("Dohvaćam ATP rankings...")
    atp_rankings = df.get_atp_rankings(limit=500)
    _rank_norm = {" ".join(str(k).replace("\xa0", " ").lower().replace("-", " ").split()): v
                  for k, v in atp_rankings.items() if v}

    def _rank_of(name: str, info: dict):
        """Singl rang: ATP lista (po imenu), inače profil, inače 999 (nepoznato)."""
        key = " ".join(str(name or "").replace("\xa0", " ").lower().replace("-", " ").split())
        return _rank_norm.get(key) or (info or {}).get("ranking") or 999

    # 5. Dohvati odds za sve mečeve
    print("Dohvaćam bookmaker kvote...")
    all_odds = df.get_tennis_odds([m["player1"] for m in all_matches])

    # Očisti zastarjele screenshot kvote — zapisi za dane koji su već prošli više
    # nikad neće biti korišteni (mečevi su odigrani), pa se ne nakupljaju zauvijek.
    # (screenshot_odds su već učitane gore, prije dohvata mečeva.)
    n_cleaned = db.cleanup_old_screenshot_odds(format_date(today))
    if n_cleaned:
        print(f"  Očišćeno {n_cleaned} zastarjelih zapisa screenshot kvota.")

    # 6. Dohvati novosti o ozljedama
    print("Dohvaćam vijesti o ozljedama...")
    injury_news = df.get_atp_injury_news()

    # 6b. Lokalno vrijeme početka + sesija + brzina terena (31.07.2026, korisnikov zahtjev).
    # Vrijeme se veže na LOKALNI sat mjesta gdje se meč igra, ne na naš zagrebački —
    # meč koji nama počinje u 4 ujutro u Washingtonu je popodnevna sesija po suncu.
    # Brzina terena se računa iz score stringova rezultata sezone (0 dodatnih API poziva).
    # REDOSLIJED (04.08.2026): ovo se sada računa PRIJE vremenske prognoze jer prognoza od
    # danas ovisi o satu meča — vidi `weather_at_match_time` u data_fetcheru.
    # SCREENSHOT JE IZVOR ISTINE ZA VRIJEME POCETKA (04.08.2026, korisnikov zahtjev).
    # Povod: API-jev `date` za Montreal kasni ~3h. Sluzbeni raspored turnira kaze da dnevna
    # sesija pocinje 11:00 ET (= 17:00 po Zagrebu, tocno kako pise na SuperSport screenshotu),
    # a API nije imao NIJEDAN mec prije 14:00 ET. Razlika nije konstantna (3h00 do 4h05), pa
    # nije rijec o pogresnoj vremenskoj zoni koju bi se dalo korigirati konstantom.
    # Posljedice krive satnice: (1) `session` dan/noc — Lehecka je po API-ju bio "night"
    # (18:35 ET) a stvarno je dnevni mec (14:30 ET), sto krivo hrani pravilo 14; (2) izbor
    # vremenske prognoze po satu meca (uveden ranije istog dana) precizno bi pogadjao krivi sat.
    # Isti princip koji vec vrijedi za kvote i za zdrijeb: sto korisnik vidi na screenshotu
    # ima prioritet nad API-jem.
    screenshot_by_date = {today_str: screenshot_today, tomorrow_str: screenshot_tomorrow}
    _n_ss_time = 0
    for match in all_matches:
        ss_date, ss_entry = df.find_screenshot_entry(
            match["player1"], match["player2"], screenshot_by_date)
        ss_utc = df.screenshot_start_utc(
            ss_date, ss_entry.get("start_time", ""), ss_entry.get("start_day", "")
        ) if ss_date else ""
        if ss_utc:
            match["start_utc"] = ss_utc
            match["time_source"] = "screenshot"
            # Iz KOJE rubrike ("danas"/"sutra") dolazi sat — vidi _detect_provisional_schedule.
            match["time_screenshot_date"] = ss_date
            _n_ss_time += 1
        else:
            match["time_source"] = "api"
    if _n_ss_time:
        print(f"  Vrijeme početka sa screenshota za {_n_ss_time}/{len(all_matches)} mečeva "
              f"(ostali padaju na API-jev sat).")

    # ── TRŽIŠNI KONSENZUS (15.08.2026 10:12, korisnikov zahtjev) ──────────────────────
    #
    # SAMO SE MJERI I BILJEŽI — ne bira pickove, ne ulazi u prompt, ne mijenja tiket.
    #
    # Povod: dvije revizije pokazale su da nemamo prednost pred tržištem (61,1% naspram
    # 62,4% poštene cijene), pa gubitak dolazi od marže, ne od lošeg tenisa. Jedino
    # preostalo mjesto gdje prednost može biti je razlika u cijeni među kladionicama.
    #
    # ZAŠTO SE SELEKCIJA NIJE ODMAH PREBACILA NA EV (izmjereno istog dana, prije uvođenja):
    # SuperSportova marža je 5,42%, tržišna 5,29% — praktički ista. Od 32 uparena para kroz
    # dva dana samo su 3 imala pozitivan EV (9%), najbolji +3,28%. Uz 1-2 prilike dnevno
    # NEMA od čega složiti tiket od 4-6 parova, pa bi prebacivanje selekcije značilo nula
    # listića. Zato se prvo skuplja uzorak; odluka o strukturi je korisnikova.
    #
    # Isti obrazac kao break lopte i dob: podatak se PRVO mjeri, tek onda eventualno ulazi
    # u odluku.
    _mkt_index = []
    try:
        import agent.market as mkt
        # Sirovi dogadjaji se cuvaju da se iz njih mogu zapisati SVE kladionice pojedinacno
        # (korisnikova ideja 15.08.2026) — medijan skriva TKO odstupa, a to je vjerojatno
        # informativnije od toga koliko. Dohvat je isti, pa je zapis besplatan.
        _mkt_events = []
        for _sk in mkt.active_tennis_keys("atp"):
            for _ev in mkt.fetch_odds(_sk):
                _ev["sport_key"] = _sk
                _mkt_events.append(_ev)
        _mkt_index = [dict(mkt.consensus(_e), sport_key=_e.get("sport_key"))
                      for _e in _mkt_events if mkt.consensus(_e)]
        if _mkt_index:
            print(f"Tržišni konsenzus: {len(_mkt_index)} mečeva "
                  f"(kredita preostalo: {mkt.LAST_USAGE.get('remaining')})")
            _lines = mkt.flatten_lines(_mkt_events)
            _saved = db.save_market_lines(_lines)
            if _saved:
                print(f"  Zapisano {_saved} redaka cijena "
                      f"({len(set(l['bookmaker'] for l in _lines))} kladionica).")
    except Exception as e:
        print(f"  Tržišni konsenzus preskočen ({str(e)[:80]}) — ostatak radi normalno.")

    _n_mkt = 0
    for match in all_matches:
        try:
            c = mkt.find_for_pair(_mkt_index, match["player1"], match["player2"]) if _mkt_index else {}
        except Exception:
            c = {}
        if not c:
            continue
        match["market_p"] = c.get("p_best")
        match["market_p_median"] = c.get("p_median")
        match["market_p_sharp"] = c.get("p_sharp")
        match["market_n_books"] = c.get("n_books")
        match["market_n_sharp"] = c.get("n_sharp")
        match["market_overround"] = c.get("overround")
        match["market_spread"] = c.get("spread")
        _n_mkt += 1
    if _n_mkt:
        print(f"  Upareno s tržištem: {_n_mkt}/{len(all_matches)} mečeva.")
    # GLASNO, NE TIHO (26.09.2026 20:28, revizija). The Odds API nema kljuceve za ATP 250
    # (Chengdu, Hangzhou, Tokyo, Almaty, Stockholm, Antwerpen, Basel, Bec, Metz...), pa od
    # 13.09. nijedan mec nije imao konsenzus — a da to nitko nije znao, jer je izostanak bio
    # tih. O konsenzusu ovise jedini potvrdjeni trzisni signal (bonus u `_score_combo`) i,
    # do danas, kazna za trzisnog autsajdera. Kazna od danas ima fallback na screenshot
    # cijenu (`predictor._apply_measured_penalties`); bonus nema zamjenu. Zato ispis po turniru.
    # >>> 18.10.2026 14:43: bonus za konsenzus je UGASEN (korisnik, 3a — nije se potvrdio na
    # novim podacima, n=40, -0,4pp), pa "jedini potvrdjeni trzisni signal" vise ne vrijedi.
    # Konsenzus se i dalje dohvaca i biljezi (mjerenje KONS) i sluzi kazni za autsajdera.
    _by_t = {}
    for _m in all_matches:
        _t = _m.get("tournament") or "?"
        _by_t.setdefault(_t, [0, 0])
        _by_t[_t][0] += 1
        if _m.get("market_p") is not None:
            _by_t[_t][1] += 1
    for _t, (_n_all, _n_ok) in sorted(_by_t.items()):
        if _n_all and not _n_ok:
            print(f"  KONSENZUS NEDOSTUPAN: {_t} (0/{_n_all} parova) — The Odds API ne pokriva "
                  f"turnir. Provjera autsajdera koristi screenshot cijenu (bonus za konsenzus "
                  f"ugasen 18.10.2026).")

    # NEOBJAVLJEN RASPORED ZA SUTRA (14.08.2026 11:02, korisnikov zahtjev).
    #
    # Kad kladionica jos nema raspored za sutra, ne ostavi termin praznim nego cijeli dan
    # nabije na jedan placeholder sat. Izmjereno na korisnikova dva screenshota istog jutra:
    #   14.08 "danas": 22 para, 6 razlicitih termina (17:00 x5, 18:10 x5, 19:20 x6, 20:30 x4)
    #   15.08 "sutra": 10 parova, SVIH 10 na 17:00
    # Prvi je stvaran objavljen raspored, drugi je placeholder. Posljedica placeholdera:
    # prognoza se cita za krivi sat, a `session` svrsta vecernje meceve u "day" — i jedno i
    # drugo zatim zavrsi u `analyzed_matches` kao da je izmjereno, pa truje bas one podatke
    # na kojima ucimo model.
    #
    # ZASTO SAMO "SUTRA", A NE GDJE GOD SE OBLIK PREPOZNA: rubrika "danas" se uvijek lijepi
    # svjeza, s objavljenim rasporedom, pa joj se vjeruje bez iznimke (korisnikova odluka).
    # Podatak to i potvrdjuje: gornji stvarni raspored za 14.08 ima 5 meceva u prvom terminu,
    # dakle detekcija vezana na podatak umjesto na rubriku ubila bi weather za svih 22 meca
    # kojima je sat bio tocan. Isti par sutra ionako dolazi pod "danas" i tada dobiva pravi
    # sat i pravu prognozu, pa se za ucenje modela nista trajno ne gubi.
    #
    # PRAG 4+ (korisnikova odluka; prvo je predlozio 3+): visi prag stiti od dana kad je
    # sutrasnji raspored ipak objavljen i vise terena stvarno krece istovremeno.
    #
    # Usporedjuje se STVARNI TRENUTAK, ne sat na ekranu — inace bi "sub 01:00" bio "najraniji"
    # a zapravo je zadnji (ista zamka koja je vec dokumentirana kod kasnjenja valova).
    # Detekcija je PO TURNIRU: placeholder na jednom turniru ne smije povuci drugi kojemu je
    # raspored objavljen. Kad turnir padne, pada MU CIJELA sutrasnja lista (korisnikova
    # odluka) — ako raspored nije objavljen, nije objavljen ni za usamljeni kasniji termin,
    # koji je najvjerojatnije samo drugi placeholder (vecernja sesija).
    _provisional_tours = _detect_provisional_schedule(all_matches, tomorrow_str)
    _n_prov = 0
    for match in all_matches:
        prov = (match.get("time_screenshot_date") == tomorrow_str
                and match.get("tournament", "") in _provisional_tours)
        match["schedule_provisional"] = prov
        _n_prov += bool(prov)
    if _n_prov:
        print(f"  Raspored za sutra nije objavljen ({', '.join(sorted(_provisional_tours))}): "
              f"{_n_prov} mečeva bez vremenskih uvjeta i bez oznake dan/noć.")

    # KASNJENJE KASNIJIH VALOVA (05.08.2026, korisnikov zahtjev).
    #
    # Samo PRVI mecevi dana krecu po rasporedu; sve iza njih ceka da se prethodni na tom
    # terenu zavrsi, pa realno pocinje kasnije nego sto pise. Korisnikovo pravilo: najraniji
    # val dana ide tocno kako pise, SVI ostali dobivaju +1h — bez obzira koliko meceva ima
    # u kojem terminu. Pomak vrijedi i za odabir prognoze i za oznaku dan/noc (inace bismo
    # tvrdili da mec igra po danu, a citali prognozu za noc).
    #
    # "NAJRANIJI" SE ODREDJUJE PO (TURNIR, LOKALNI DAN TURNIRA), i to iz STVARNOG trenutka,
    # ne iz sata na ekranu. Dva razloga, oba dokumentirana na stvarnim podacima:
    #  - Po turniru, jer se kasnjenje gomila unutar jednog turnira. Ako Montreal krece u
    #    17:00 a Cincinnati u 19:00 (po Zagrebu), Cincinnatijev prvi val ne smije dobiti +1h.
    #  - Po LOKALNOM danu turnira, ne po zagrebackom datumu. Korisnik meceve iza ponoci
    #    namjerno sprema pod "danas" (kladionica ih tako lista). Za Montreal je "cet 02:10"
    #    zapravo srijeda 20:10 po lokalnom — zadnji mec istog turnirskog dana, a ne prvi mec
    #    novog. Provjereno 05.08.: svih 23 para pada u isti montrealski dan.
    #  - Sortiranje po stvarnom trenutku usput rjesava i zamku "sat na ekranu": "cet 00:00"
    #    bi kao string bio najraniji, a zapravo je pretposljednji.
    #
    # ZASTO NE "najranije vrijeme prije ponoci": za turnire na istoku to bi puklo. Melbourne
    # je u sijecnju Zagreb +10, pa Australian Open krece u 11:00 po Melbourneu = 01:00 po
    # Zagrebu — SVI mecevi su ondje "poslije ponoci", a prvi je bas taj u 01:00. Grupiranje
    # po lokalnom danu turnira radi jednako za Montreal, Dubai i Melbourne, bez iznimki.
    _sched = {}
    for match in all_matches:
        city = _city_for_weather(match.get("tournament", ""))
        lt = df.local_match_time(match.get("start_utc", ""), city)
        if lt:
            match["scheduled_local_time"] = lt["local_time"]
            _sched[id(match)] = (match.get("tournament", ""), lt["local_date"])

    # Najraniji stvarni trenutak po (turnir, lokalni dan turnira). Mečevi s neobjavljenim
    # rasporedom se NE broje — njihov placeholder sat bi krivo definirao početak vala za
    # ostale mečeve istog turnirskog dana kojima je sat poznat.
    _wave_start = {}
    for match in all_matches:
        key = _sched.get(id(match))
        su = match.get("start_utc", "")
        if not key or not su or match.get("schedule_provisional"):
            continue
        if key not in _wave_start or su < _wave_start[key]:
            _wave_start[key] = su

    _n_bumped = 0
    for match in all_matches:
        key = _sched.get(id(match))
        su = match.get("start_utc", "")
        # Neobjavljen raspored: ne znamo ni sat ni redoslijed, pa nema ni pomaka ni oznake
        # vala. `wave_first` ostaje prazan (None), a ne lažni True — sve mečeve takvog dana
        # kladionica ionako lista na isti sat, pa bi svi ispali "prvi val".
        if match.get("schedule_provisional"):
            match["wave_first"] = None
            match["effective_utc"] = su
            continue
        # Pomak SAMO kad vrijeme dolazi sa screenshota — kod API-jevog sata ne znamo u kojem
        # je meč valu, pa se ne nagađa (bolje neutralno nego krivo).
        first = (not key) or (match.get("time_source") != "screenshot") or (su == _wave_start.get(key))
        match["wave_first"] = bool(first)
        if first or not su:
            match["effective_utc"] = su
        else:
            try:
                base = datetime.datetime.fromisoformat(str(su).replace("Z", "+00:00"))
                match["effective_utc"] = (base + datetime.timedelta(hours=1)).strftime(
                    "%Y-%m-%dT%H:%M:%S.000Z")
                _n_bumped += 1
            except ValueError:
                match["effective_utc"] = su
    if _n_bumped:
        print(f"  Kašnjenje kasnijih valova: +1h za {_n_bumped}/{len(all_matches)} mečeva "
              f"(prvi val svakog turnira ostaje po rasporedu).")

    for match in all_matches:
        city = _city_for_weather(match.get("tournament", ""))
        # Sve nizvodno (sesija, prognoza) koristi EFEKTIVNO vrijeme — ono kad mec realno krece.
        # Kod neobjavljenog rasporeda se `local_time`/`session` NAMJERNO ne postavljaju: sat
        # je placeholder, pa bi oznaka dan/noc bila izmisljena. Brzina terena se racuna dalje
        # jer ne ovisi o satu (dolazi iz rezultata sezone).
        lt = (df.local_match_time(match.get("effective_utc") or match.get("start_utc", ""), city)
              if not match.get("schedule_provisional") else None)
        if lt:
            match["local_time"] = lt["local_time"]
            match["session"] = lt["session"]
            match["utc_offset"] = lt["utc_offset"]
            match["local_date"] = lt["local_date"]
        cp = df.get_court_pace(match.get("tournament_id", ""), match.get("tournament", ""))
        if cp:
            match["court_pace_str"] = (f"{cp['tb_pct']}% of sets ({cp['label']} court, "
                                       f"n={cp['sets']} sets this event)")
            match["court_pace_label"] = cp["label"]
    _n_lt = sum(1 for m in all_matches if m.get("local_time"))
    _n_cp = sum(1 for m in all_matches if m.get("court_pace_str"))
    print(f"  Lokalno vrijeme izračunato za {_n_lt}/{len(all_matches)} mečeva; "
          f"brzina terena za {_n_cp}/{len(all_matches)}.")

    # 6c. Vremenski uvjeti — PO SATU MEČA, ne po podnevu.
    # Bug ispravljen 04.08.2026 (korisnik uočio na Berrettiniju: model je tvrdio 99% vlage,
    # a stvarnost je bila 85-90%): stara logika je uzimala unos u 12:00 UTC, što je za
    # Montreal 08:00 ujutro. Izmjereno na stvarnoj prognozi za 05.08.: jutro 68% vlage /
    # 19.2°C, sesija meča u 14h 48% / 28.3°C — 20pp i 9°C greške, uvijek u istom smjeru.
    # Prognoza se dohvaća JEDNOM po gradu (cijela serija), pa biranje po satu ne košta
    # dodatne pozive — zapravo ih ima manje nego prije.
    print("Dohvaćam vremenske uvjete (po satu meča)...")
    weather_cache = {}
    weather_raw_cache = {}
    for match in all_matches:
        # Neobjavljen raspored za sutra: preskacu se OBA dohvata — i onaj po satu meca i
        # grubi fallback po danu. Da se preskocio samo prvi, kod bi tiho pao na drugi i
        # spremio dnevni prosjek kao da je izmjeren za taj mec.
        if match.get("schedule_provisional"):
            continue
        city = _city_for_weather(match.get("tournament", ""))
        match_date = match.get("date", today_str)
        lt_str = match.get("local_time") or ""
        off = match.get("utc_offset")
        # LOKALNI datum turnira, ne datum meča — večernja sesija pada u sljedeći UTC dan.
        wx_date = match.get("local_date") or match_date
        hour = int(lt_str[:2]) if lt_str[:2].isdigit() else None
        minute = int(lt_str[3:5]) if lt_str[3:5].isdigit() else 0
        # Ključ nosi i puni sat:minutu — termini 18:10 i 18:30 mogu pasti na različite
        # zapise prognoze, pa ih ne smiju dijeliti.
        cache_key = (city, wx_date, hour, minute)
        if not city or cache_key in weather_cache:
            continue
        w = {}
        if hour is not None and off is not None:
            w = df.weather_at_match_time(city, wx_date, hour, off, minute)
        if not w:
            # Sat ili offset nepoznat — ne pogađamo, vraćamo se na staru grubu procjenu.
            w = df.get_weather_for_tournament(city, forecast_date=match_date)
        if w:
            if w.get("forecast_local_time"):
                label = f"local {w['forecast_local_time'][11:]} forecast"
                if (w.get("hours_off") or 0) > 2.0:
                    label += f", nearest available ±{w['hours_off']}h"
            else:
                label = "forecast" if match_date != today_str else "current"
            weather_str = (
                f"{w['temp_c']}°C, {w['condition']}, "
                f"Wind: {w['wind_kmh']} km/h, Humidity: {w['humidity']}% ({label})"
            )
            weather_cache[cache_key] = weather_str
            weather_raw_cache[cache_key] = w
            print(f"  {city} ({match_date} {lt_str or '??'}): {weather_str}")
        else:
            weather_cache[cache_key] = "N/A"

    for match in all_matches:
        # Neobjavljen raspored: umjesto praznog "N/A" ide recenica koja modelu kaze ZASTO
        # podatka nema i da izostanak ne smije citati kao prednost bilo kojeg igraca.
        if match.get("schedule_provisional"):
            match["weather"] = _PROVISIONAL_WEATHER_NOTE
            match["weather_data"] = {}
            match["weather_shielded"] = False
            continue
        city = _city_for_weather(match.get("tournament", ""))
        match_date = match.get("date", today_str)
        lt_str = match.get("local_time") or ""
        hour = int(lt_str[:2]) if lt_str[:2].isdigit() else None
        minute = int(lt_str[3:5]) if lt_str[3:5].isdigit() else 0
        wkey = (city, match.get("local_date") or match_date, hour, minute)
        base_weather = weather_cache.get(wkey, "N/A")
        # Strukturirani zapis za context_snapshot v5 — ide u bazu, NE u prompt.
        match["weather_data"] = weather_raw_cache.get(wkey) or {}
        # venue_shielded: dvorana ili zatvoreni krov — prognoza tada ne opisuje uvjete
        # igre, pa se ti mečevi pri kasnijem mjerenju moraju izdvojiti, inače bi razblažili
        # svaki nalaz o vremenu.
        match["weather_shielded"] = False
        if base_weather == "N/A":
            match["weather"] = base_weather
        elif "indoor" in match.get("surface", "").lower():
            match["weather"] = base_weather + " — indoor venue (weather not a factor for play)"
            match["weather_shielded"] = True
        elif _has_retractable_roof(match.get("tournament", ""), city):
            rain_conds = {"rain", "drizzle", "thunderstorm", "shower"}
            if any(rc in base_weather.lower() for rc in rain_conds):
                match["weather"] = base_weather + " — retractable roof venue (roof closed if rain: conditions indoor, rain/wind irrelevant for play)"
                match["weather_shielded"] = True
            else:
                match["weather"] = base_weather
        else:
            match["weather"] = base_weather

    # 6c. Dohvati/cachaj draw povijest za sve unikatne turnire (lazy — samo jednom po turniru).
    # Sprema F/SF/QF/R16 rezultate zadnje 3 sezone u Supabase; subsequent pozivi čitaju cache.
    print("Dohvaćam tournament draw povijest (za anti-halucinacijski kontekst)...")
    tournament_draw_cache: dict = {}
    _fetched_this_run: set = set()
    for _m in all_matches:
        _tid = _m.get("tournament_id", "")
        _tname = _m.get("tournament", "")
        _base = _tname.split(" - ")[0].strip()
        if _base and _base not in tournament_draw_cache:
            if _base not in _fetched_this_run:
                _fetched_this_run.add(_base)
                if not db.has_tournament_history(_tname):
                    _records = df.get_tournament_draw_history(_tid, _tname, years=3)
                    if _records:
                        _n = db.save_tournament_history(_records)
                        print(f"  Spremljeno {_n} draw zapisa za {_base}.")
            _min_yr = datetime.date.today().year - 3
            tournament_draw_cache[_base] = db.get_tournament_draw(_tname, _min_yr)
    _total_draw = sum(len(v) for v in tournament_draw_cache.values())
    print(f"  Draw cache: {_total_draw} zapisa za {len(tournament_draw_cache)} turnira.")

    # 6d. Fery zastavice: igrači koji su srušili naš pick 2+ PUTA u istom turniru
    # zadnjih 14 dana.
    #
    # VETO UKINUT 30.08.2026 12:37 — zastavice se i dalje računaju i ispisuju, ali
    # `ticket_builder._selection_ok` ih VIŠE NE ČITA. Mjerenje na 310 riješenih analiza
    # pokazalo je da je pravilo bilo okrenuto naopako: pickovi protiv igrača koji nas je
    # 2+ puta srušio prošli su 93,3% (n=15, +23,1pp naspram devigirane cijene), dok su
    # pickovi protiv onih koji su nas srušili točno jednom — a njih veto nikad nije dirao —
    # prošli 56,8% (n=44, -10,1pp). Puni zapis s kontrolama: `_opponent_beat_us` docstring
    # i MODEL_CHANGELOG 30.08.2026 12:37.
    #
    # Zastavice OSTAJU jer su jeftine i potrebne za ponovnu provjeru nakon US Opena.
    # >>> 18.10.2026 09:37: provjera je obavljena — obrnuti veto ZATVOREN 26.09.2026 20:46
    # (DI 4e). Zastavice se i dalje samo racunaju i ispisuju; nitko ih ne cita za izbor.
    from collections import Counter as _Counter
    _beat_counts = _Counter()   # {(winner_name_lower, tournament_base_lower): broj poraza}
    beaten_us = set()           # samo oni s 2+ poraza — ovo čita _beat_us ispod
    try:
        _seen_lost = set()
        for lost in db.get_recent_lost_matches(14):
            # 14.12.2026 10:35 (B1.7): isti meč na dva tiketa (zamijenjeni tiket ponovnog runa, ili isti par
            # dva dana zaredom) je JEDAN poraz. Zastavice su samo ispis (veto zatvoren 26.09.2026).
            _lk = (frozenset([str(lost.get("player1") or "").lower(), str(lost.get("player2") or "").lower()]),
                   str(lost.get("match_date") or "")[:10])
            if _lk in _seen_lost:
                continue
            _seen_lost.add(_lk)
            w = (lost.get("actual_winner") or "").strip()
            t = (lost.get("tournament") or "").split(" - ")[0].strip().lower()
            if w and t:
                _beat_counts[(w.lower(), t)] += 1
        beaten_us = {key for key, n in _beat_counts.items() if n >= 2}
        if beaten_us:
            print(f"  Fery veto: {len(beaten_us)} igrač(a) koji su nas 2+ puta srušili "
                  f"({', '.join(sorted(w for w, _ in beaten_us))}).")
    except Exception as e:
        print(f"  Fery veto: greška dohvata izgubljenih pickova ({e}) — nastavljam bez veta.")

    def _beat_us(player_name: str, tournament: str) -> bool:
        t_base = (tournament or "").split(" - ")[0].strip().lower()
        pl = (player_name or "").lower()
        return any(w == pl and t == t_base for w, t in beaten_us)

    # 6e. Scouting profili (korisnikov Excel → player_scouting tablica, 25.07.2026):
    # SEKUNDARNI kvalitativni kontekst za prompt (stil, matchupovi) — max ±3pp utjecaja,
    # nikad ne nadjačava mjerene brojke. Jedan query za sve, nula dodatnih API poziva.
    scouting_map = db.get_all_scouting()
    if scouting_map:
        print(f"  Scouting profili: učitano {len(scouting_map)} igrača.")

    def _find_scouting(player_name: str) -> dict:
        """Lookup po normaliziranom imenu; fallback fuzzy match (isti _name_match kao kvote)."""
        key = " ".join(df._strip_diacritics(player_name or "").lower().strip().split())
        if key in scouting_map:
            return scouting_map[key]
        for k, v in scouting_map.items():
            if df._name_match(player_name, v.get("display_name") or k):
                return v
        return {}

    # 6f. POVIJEST NA TURNIRU, ZADNJE 3 GODINE (22.08.2026 09:24) — PRIJEDLOG 2.
    #
    # NALAZ KOJI JE OVO POKRENUO (n=275 razrijesenih analiza, analiza pred Winston-Salem):
    # razlika u najdaljoj rundi koju su nas pick i njegov protivnik dosegli na TOM turniru
    # u zadnje 3 godine je najjaci pojedinacni prediktor koji smo dosad nasli.
    #     protivnik ima bolju povijest  45,7% (n=35)   ROI -30,2%
    #     izjednaceni                   62,3% (n=138)  ROI  -4,2%
    #     nas pick ima bolju            71,6% (n=102)  ROI  +1,9%
    #     Pearson r = +0,167  P=0,0036
    # Prezivio je stratifikaciju po kvoti (+17,5pp UNUTAR pojasa cijene), po ELO razlici
    # (+30,8pp), split-half kroz tri ere, i usporedbu s trzisnim ocekivanjem (+11,3pp kad
    # je pick bolji, -40,9pp kad je protivnik). Kljucno: NIJE prerusena kvaliteta igraca —
    # r s ELO razlikom je samo +0,075 (P=0,47), r s trzisnom vjerojatnoscu +0,145 (P=0,29).
    #
    # STO NIJE PROSLO: korisnikova hipoteza o "osobnom stropu" (igra li igrac rundu dalje
    # nego je ikad stigao) -> -2,5pp, P=0,709. Mehanizam je USPOREDBA S PROTIVNIKOM, ne
    # vlastiti strop. Zato se racuna razlika, a ne apsolutna vrijednost.
    #
    # OGRADA KOJU TREBA ZNATI: `tournament_history` sadrzi SAMO runde R16 i dalje, i samo
    # 16 turnira. Vrijednost 0 zato znaci "nema traga", sto mijesa "nikad nije stigao do
    # R16" s "nije u nasim podacima". Za turnire bez povijesti oba igraca dobiju 0 i
    # razlika je 0, pa pravilo samo utihne — ne laze.
    _ROUND_RANK = {"R16": 1, "QF": 2, "SF": 3, "F": 4}
    _hist_cache = {}

    def _tourn_best_3y(player_name: str, tournament: str):
        """Najdalja runda tog igraca na tom turniru u zadnje 3 sezone.
        0 = nema traga, 1=R16, 2=QF, 3=SF, 4=finale, 5=naslov."""
        base = (tournament or "").split(" - ")[0].strip()
        if not base or not player_name:
            return 0
        if base not in _hist_cache:
            try:
                _hist_cache[base] = db.get_tournament_draw(base, datetime.date.today().year - 3)
            except Exception:
                _hist_cache[base] = []
        best = 0
        for row in _hist_cache[base] or []:
            for role in ("winner_name", "loser_name"):
                if df._name_match(player_name, row.get(role) or ""):
                    rk = _ROUND_RANK.get((row.get("round_name") or "").upper(), 0)
                    # pobjednik te runde je PROSAO dalje, pa vrijedi jedan stupanj vise
                    best = max(best, rk + (1 if role == "winner_name" else 0))
        return best

    _hist_hits = 0
    for match in all_matches:
        b1 = _tourn_best_3y(match.get("player1"), match.get("tournament"))
        b2 = _tourn_best_3y(match.get("player2"), match.get("tournament"))
        match["p1_tourn_best_3y"] = b1
        match["p2_tourn_best_3y"] = b2
        if b1 or b2:
            _hist_hits += 1
    print(f"  Povijest na turniru (3g): podatak za {_hist_hits}/{len(all_matches)} mečeva.")

    # 7. Za svaki meč dohvati podatke o igračima. Podaci PO IGRACU dohvacaju se najprije
    # paralelno (26.09.2026 17:04) — vidi `_prefetch_players`; petlja ih zatim cita iz keša.
    print(f"\nDohvaćam podatke za {len(all_matches)} mečeva...")
    _prefetch_players(all_matches)
    matches_with_data = []

    for match in all_matches:
        try:
            print(f"  Obrađujem: {match['player1']} vs {match['player2']} ({match.get('tournament', '')})")
            p1_id = match.get("player1_id", "")
            p2_id = match.get("player2_id", "")

            # Player 1 data
            p1_info = df.get_player_info(p1_id) if p1_id else {}
            p1_stats = df.get_player_stats(p1_id) if p1_id else {}
            p1_form = df.get_recent_form(p1_id, 10) if p1_id else {}
            p1_elo = df.find_player_elo(match["player1"], elo_data)
            p1_surface_summary = df.get_player_surface_summary(p1_id) if p1_id else {}

            # Player 2 data
            p2_info = df.get_player_info(p2_id) if p2_id else {}
            p2_stats = df.get_player_stats(p2_id) if p2_id else {}
            p2_form = df.get_recent_form(p2_id, 10) if p2_id else {}
            p2_elo = df.find_player_elo(match["player2"], elo_data)
            p2_surface_summary = df.get_player_surface_summary(p2_id) if p2_id else {}

            # Isključi meč ako bilo koji igrač nema pravi ELO — 1500 je fallback default
            # za igrače koji nisu u elo_cache (~521 igrača), pa bi analiza bila zasnovana
            # na izmišljenom broju umjesto stvarnoj procjeni snage
            if p1_elo.get("elo_overall") == 1500 or p2_elo.get("elo_overall") == 1500:
                missing = match["player1"] if p1_elo.get("elo_overall") == 1500 else match["player2"]
                print(f"  Preskačem (nema ELO u cacheu): {match['player1']} vs {match['player2']} — "
                      f"'{missing}' nema stvarnu ELO ocjenu (fallback 1500)")
                continue

            # NEMOGUĆ ELO (04.10.2026 19:13, revizija 04.10.2026): igrač iz top 100 s ukupnim
            # ELO-om ispod 1.550 gotovo sigurno ima TUĐI ELO (Munar je dobivao Clarkeov 1421, model
            # je to zvao "ogromnim jazom" i 3x u Tokiju izgubio). Isti postupak kao bez ELO-a:
            # meč se preskače. Rang je ista funkcija (`_rank_of`) kao u `context_snapshot` ispod.
            _rank1 = _rank_of(match["player1"], p1_info)
            _rank2 = _rank_of(match["player2"], p2_info)
            _sus = [(n, e.get("elo_overall"), r) for n, e, r in
                    ((match["player1"], p1_elo, _rank1), (match["player2"], p2_elo, _rank2))
                    if df.elo_implausible(e, r)]
            if _sus:
                print(f"  Preskačem (ELO nemoguć za rang): {match['player1']} vs {match['player2']} — "
                      + "; ".join(f"'{n}' rang {r}, ELO {e}" for n, e, r in _sus)
                      + " — vjerojatno tuđi ELO, provjeri ime u elo_cache")
                continue

            # Tournament record (cached — isti igrač ne zove API više puta)
            tournament_id = match.get("tournament_id", "")
            p1_tournament_rec = df.get_player_tournament_record(p1_id, tournament_id) if p1_id and tournament_id else {}
            p2_tournament_rec = df.get_player_tournament_record(p2_id, tournament_id) if p2_id and tournament_id else {}

            # Karijerna finala (C1, 26.07.2026) — iskustvo u završnicama, cached po igraču
            p1_titles = df.get_player_titles(p1_id) if p1_id else {}
            p2_titles = df.get_player_titles(p2_id) if p2_id else {}

            # TRI IGRACEVE VARIJABLE (26.09.2026 17:04, korisnikov zahtjev): omjer protiv
            # ljevaka/desnjaka, ATP pobjede u sezoni, Grand Slam polufinala/finala. Racuna
            # ih `agent/player_context.py` istim kodom kojim su backfillane sve dosadasnje
            # analize, i biljezi se u `context_snapshot` (`p1_ctx`/`p2_ctx`). Trosak: 1-2
            # stranice povijesti + 4 GS zapisa po igracu; prva stranica je vec u kesu.
            p1_ctx = pc.build(p1_id, p2_id, p1_info.get("plays") or p1_info.get("hand"),
                              p2_info.get("plays") or p2_info.get("hand"),
                              match.get("date"), df) if p1_id else {}
            p2_ctx = pc.build(p2_id, p1_id, p2_info.get("plays") or p2_info.get("hand"),
                              p1_info.get("plays") or p1_info.get("hand"),
                              match.get("date"), df) if p2_id else {}

            # Avg opponent ELO last 10 — quality-adjusted form signal
            p1_avg_opp_elo = _avg_opponent_elo(p1_form.get("matches", []), elo_data)
            p2_avg_opp_elo = _avg_opponent_elo(p2_form.get("matches", []), elo_data)
            # Koliko je protivnika stvarno uslo u taj prosjek (08.08.2026 11:35) — samo
            # biljezenje, ne ulazi u prompt. Vidi `_avg_opponent_elo_n`.
            match["avg_opp_elo_n"] = {
                "p1": _avg_opponent_elo_n(p1_form.get("matches", []), elo_data),
                "p2": _avg_opponent_elo_n(p2_form.get("matches", []), elo_data),
            }

            # --- v16 (26.08.2026 15:20): SAMO BILJEZENJE, nijedan pick se ne mijenja ---
            # Tri kandidata iz dubinske hard analize. Bez ovoga se ne mogu pratiti kroz
            # US Open, jer su za analizu bili racunati rucno iz tri odvojena izvora.
            # Obrazlozenje i brojke: `_avg_opponent_elo_lastn`, `_form_quality`,
            # `_count_matches_in_window` i MODEL_CHANGELOG 26.08.2026 15:20.
            _elo_key_snap = ("elo_clay" if "clay" in (match.get("surface") or "").lower()
                             else "elo_grass" if "grass" in (match.get("surface") or "").lower()
                             else "elo_hard")
            _md = str(match.get("date") or "")
            match["v16_logging"] = {
                "elo_key": _elo_key_snap,
                "p1_avg_opp_elo_5": _avg_opponent_elo_lastn(p1_form.get("matches", []), elo_data,
                                                            5, _elo_key_snap),
                "p2_avg_opp_elo_5": _avg_opponent_elo_lastn(p2_form.get("matches", []), elo_data,
                                                            5, _elo_key_snap),
                "p1_form_quality": _form_quality(p1_form.get("matches", []), elo_data,
                                                 5, _elo_key_snap),
                "p2_form_quality": _form_quality(p2_form.get("matches", []), elo_data,
                                                 5, _elo_key_snap),
                # 14.12.2026 10:27: opterećenje se broji sa SVIM mečevima (i ekipnim) — _load_matches
                "p1_matches_3_9d": _count_matches_in_window(_load_matches(p1_form), 3, 9, _md),
                "p2_matches_3_9d": _count_matches_in_window(_load_matches(p2_form), 3, 9, _md),
            }

            # Common opponents — samo za context_snapshot, NE ulazi u prompt (vidi helper).
            match["common_opponents"] = _common_opponents(
                p1_form.get("matches", []), p2_form.get("matches", []))

            # Current tournament path — sets/scores dropped this week
            p1_tourn_path = _tournament_path(p1_form.get("matches", []), tournament_id)
            p2_tourn_path = _tournament_path(p2_form.get("matches", []), tournament_id)

            # Form trend — last 3 vs previous 7
            p1_trend = _form_trend(p1_form.get("matches", []))
            p2_trend = _form_trend(p2_form.get("matches", []))

            # decider_record je od 18.07. bio SAMO sirova varijabla u snapshotu; od 31.07.
            # ulazi i u prompt (hard pravilo 16 — konvergiran servis se odlučuje u
            # tiebreakovima i odlučujućem setu, pa ondje ovi zapisi nose odluku).
            p1_decider = _decider_record(p1_form.get("matches", []))
            p2_decider = _decider_record(p2_form.get("matches", []))
            p1_tb = _tiebreak_record(p1_form.get("matches", []))
            p2_tb = _tiebreak_record(p2_form.get("matches", []))
            p1_prev_tourn_level = _previous_tournament_level(p1_form.get("matches", []))
            p2_prev_tourn_level = _previous_tournament_level(p2_form.get("matches", []))

            # Altitude context
            altitude = _altitude_context(match.get("tournament", ""))
            if altitude:
                match["altitude"] = altitude

            # H2H
            h2h = df.get_h2h(p1_id, p2_id) if p1_id and p2_id else {}
            h2h_stats = df.get_h2h_stats(p1_id, p2_id) if p1_id and p2_id else {}
            if h2h_stats:
                h2h["stats"] = h2h_stats

            # Kvote
            odds = df.find_match_odds(match["player1"], match["player2"], all_odds,
                                      screenshot_odds=screenshot_odds)
            match["odds_p1"] = odds.get("p1_odds", 0)
            match["odds_p2"] = odds.get("p2_odds", 0)
            match["odds_available"] = bool(odds)  # False = kvote nisu nađene u Odds API

            # EV naspram tržišnog konsenzusa (15.08.2026 10:12) — SAMO ZA MJERENJE.
            # Pozitivan EV znači da SuperSport plaća više nego što konsenzus 20-46 kuća
            # kaže da meč vrijedi. Ne utječe ni na jedan pick; skuplja se uzorak da se za
            # 2-3 tjedna vidi pobjeđuju li označeni pickovi stvarno češće.
            _mp = match.get("market_p")
            if _mp and match["odds_p1"] and match["odds_p2"]:
                import agent.market as _mk
                match["market_ev_p1"] = _mk.expected_value(_mp, match["odds_p1"])
                match["market_ev_p2"] = _mk.expected_value(1.0 - _mp, match["odds_p2"])
                # Razlika naše i tržišne procjene u postotnim bodovima — pozitivno znači
                # da SuperSport našeg p1 drži SLABIJIM nego ostatak tržišta.
                _ss_p1, _ = _mk.devig(match["odds_p1"], match["odds_p2"])
                match["market_gap_pp"] = (round(100 * (_mp - _ss_p1), 2)
                                          if _ss_p1 is not None else None)
            # `has_screenshot_odds` OBRISAN 26.09.2026: jedini citatelj bila je zastita u
            # `ticket_builder._is_main_tour` koja je iz runde pogadjala kvalifikacije, a ona
            # je obrisana zajedno s ostalim automatskim odredjivanjem runde.

            # Fery zastavice — samo evidencija, od 30.08.2026 ne utječu na selekciju
            match["p1_beat_us"] = _beat_us(match["player1"], match.get("tournament", ""))
            match["p2_beat_us"] = _beat_us(match["player2"], match.get("tournament", ""))
            if match["p1_beat_us"] or match["p2_beat_us"]:
                who = match["player1"] if match["p1_beat_us"] else match["player2"]
                print(f"    ℹ Fery oznaka: {who} nas je već 2+ puta srušio u ovom turniru "
                      f"(evidencija; veto ukinut 30.08.2026 — izmjereno da je rezao naše "
                      f"najbolje pickove).")

            # Both-players-declining zastavice (18.07., otvrdnuto iz prompta) — univerzalno,
            # sve podloge. ticket_builder._both_declining_ok ih čita.
            match["p1_declining"] = _is_declining(p1_form.get("matches", []))
            match["p2_declining"] = _is_declining(p2_form.get("matches", []))

            # Clay REST & FATIGUE DIFFERENTIAL zastavice (18.07., otvrdnuto iz prompta) —
            # CLAY-ONLY (rezoniranje vezano uz najduže razmjene u tenisu, nema dokaza za
            # grass/hard). ticket_builder._clay_fatigue_ok ih čita.
            # 14.12.2026 10:27: odmor i opterećenje iz SVIH mečeva (i Davis/United Cup) — _load_matches
            _p1_rest = _rest_days(_last_match_date(_load_matches(p1_form)), match.get("date", ""))
            _p2_rest = _rest_days(_last_match_date(_load_matches(p2_form)), match.get("date", ""))
            _p1_m7d = _count_matches_last_n_days(_load_matches(p1_form), 7)
            _p2_m7d = _count_matches_last_n_days(_load_matches(p2_form), 7)
            match["p1_fatigue_disadvantage"] = bool(
                _p1_m7d >= 2 and _p1_rest >= 0 and _p2_rest >= 0 and _p1_rest <= _p2_rest - 2
            )
            match["p2_fatigue_disadvantage"] = bool(
                _p2_m7d >= 2 and _p1_rest >= 0 and _p2_rest >= 0 and _p2_rest <= _p1_rest - 2
            )

            # STANJE DAVIS CUP SUSRETA (19.09.2026 11:45) — mrtvi rubberi.
            # Racuna se, ne pretpostavlja: 19.09. su dva od sedam susreta bila 2-0, pa
            # bi opce upozorenje bilo jednako primijenjeno i na susrete koji su 1-1.
            # Puno obrazlozenje uz `data_fetcher.davis_cup_tie_state`.
            if (match.get("level") or "") == "Davis Cup":
                try:
                    _tie = df.davis_cup_tie_state(match.get("tournament_id"),
                                                  match.get("tournament"))
                except Exception as e:
                    print(f"  Stanje Davis Cup susreta nedostupno ({str(e)[:50]}).")
                    _tie = {}
                match["davis_cup_tie"] = _tie
                if _tie.get("text"):
                    _tag = "MRTAV RUBBER" if _tie.get("decided") else (
                        "RIZIK od mrtvog rubbera" if _tie.get("at_risk") else "susret ziv")
                    print(f"    Davis Cup [{_tag}]: {_tie['text'][:90]}")

            # PROSJEK STATISTIKE NA OVOM TURNIRU (13.09.2026 12:20, korisnikov zahtjev).
            # Ide u prompt, u odjeljak forme. Puno obrazlozenje — ukljucujuci to da je
            # signal IZMJEREN KAO NULA na plitkom uzorku i zasto svejedno ulazi — stoji uz
            # `data_fetcher.tournament_form_stats`. Kesirano po (turnir, igrac); igrac u
            # polufinalu kosta 3-4 poziva jednom po runu.
            _tid = match.get("tournament_id")
            try:
                p1_tourn_form = df.tournament_form_stats(_tid, p1_id) if (_tid and p1_id) else {}
                p2_tourn_form = df.tournament_form_stats(_tid, p2_id) if (_tid and p2_id) else {}
            except Exception as e:
                print(f"  Prosjek s turnira nedostupan ({str(e)[:60]}) — ide N/A.")
                p1_tourn_form, p2_tourn_form = {}, {}
            if p1_tourn_form or p2_tourn_form:
                print(f"    Prosjek s turnira: {match.get('player1','')} "
                      f"{p1_tourn_form.get('matches', 0)} meceva, "
                      f"{match.get('player2','')} {p2_tourn_form.get('matches', 0)} meceva.")

            # VIJESTI PO IGRACU (27.09.2026 11:53): Google News po imenu, zadnjih 14 dana.
            # Idu SAMO u context_snapshot (`p*_gnews`, v23) za mjerenje K13 — kljuc je
            # namjerno `gnews`, a prompt cita samo `news`, pa ih model NE vidi. Neuspjeh
            # dohvata je {"error": ...} i ne rusi run. Puno obrazlozenje u agent/player_news.py.
            p1_gnews = pn.player_news(match.get("player1"), match.get("date"))
            p2_gnews = pn.player_news(match.get("player2"), match.get("date"))
            _gn_inj = [n for n, g in ((match.get("player1"), p1_gnews), (match.get("player2"), p2_gnews))
                       if (g or {}).get("injury_n")]
            if _gn_inj:
                print(f"    Vijesti o ozljedi (samo biljezenje): {', '.join(_gn_inj)}")

            # Kompajliraj p1_data i p2_data
            p1_data = {**p1_info, **p1_stats,
                       "tournament_form": p1_tourn_form,
                       "form_recent": p1_form,
                       "elo_overall": p1_elo.get("elo_overall", 1500),
                       "elo_clay": p1_elo.get("elo_clay", 1500),
                       "elo_hard": p1_elo.get("elo_hard", 1500),
                       "elo_grass": p1_elo.get("elo_grass", 1500),
                       # 14.12.2026 10:27: odmor/opterećenje iz SVIH mečeva (i ekipnih)
                       "matches_7d": _count_matches_last_n_days(_load_matches(p1_form), 7),
                       "sets_7d": _count_sets_last_n_days(_load_matches(p1_form), 7),
                       "last_match_date": _last_match_date(_load_matches(p1_form)),
                       "ranking": _rank_of(match["player1"], p1_info),  # 04.10.2026: lista prva
                       "news": _extract_player_news(match["player1"], injury_news),
                       "surface_summary": p1_surface_summary,
                       "tournament_record": p1_tournament_rec,
                       "avg_opp_elo": p1_avg_opp_elo,
                       "tournament_path": p1_tourn_path,
                       "form_trend": p1_trend,
                       "decider_record": p1_decider,
                       "tiebreak_record": p1_tb,
                       "previous_tournament_level": p1_prev_tourn_level,
                       "scouting": _find_scouting(match["player1"]),
                       "titles": p1_titles,
                       "ctx": p1_ctx,
                       "gnews": p1_gnews,
                       }

            p2_data = {**p2_info, **p2_stats,
                       "tournament_form": p2_tourn_form,
                       "form_recent": p2_form,
                       "elo_overall": p2_elo.get("elo_overall", 1500),
                       "elo_clay": p2_elo.get("elo_clay", 1500),
                       "elo_hard": p2_elo.get("elo_hard", 1500),
                       "elo_grass": p2_elo.get("elo_grass", 1500),
                       # 14.12.2026 10:27: odmor/opterećenje iz SVIH mečeva (i ekipnih)
                       "matches_7d": _count_matches_last_n_days(_load_matches(p2_form), 7),
                       "sets_7d": _count_sets_last_n_days(_load_matches(p2_form), 7),
                       "last_match_date": _last_match_date(_load_matches(p2_form)),
                       "ranking": _rank_of(match["player2"], p2_info),  # 04.10.2026: lista prva
                       "news": _extract_player_news(match["player2"], injury_news),
                       "surface_summary": p2_surface_summary,
                       "tournament_record": p2_tournament_rec,
                       "avg_opp_elo": p2_avg_opp_elo,
                       "tournament_path": p2_tourn_path,
                       "form_trend": p2_trend,
                       "decider_record": p2_decider,
                       "tiebreak_record": p2_tb,
                       "previous_tournament_level": p2_prev_tourn_level,
                       "scouting": _find_scouting(match["player2"]),
                       "titles": p2_titles,
                       "ctx": p2_ctx,
                       "gnews": p2_gnews,
                       }

            _base_tname = match.get("tournament", "").split(" - ")[0].strip()
            match["draw_history"] = tournament_draw_cache.get(_base_tname, [])

            matches_with_data.append({
                "match": match,
                "p1_data": p1_data,
                "p2_data": p2_data,
                "h2h": h2h,
            })

        except Exception as e:
            print(f"  Greška za {match['player1']} vs {match['player2']}: {e}")
            continue

    print(f"\nAnaliziram {len(matches_with_data)} mečeva s Claude...")
    predictions = analyze_matches_batch(matches_with_data, weights, injury_news)

    # H2H I MARŽA U SNIMKU (08.11.2026 12:39, revizija 08.11.2026, P3 i P6; korisnikov "napravi predloženo"):
    # (a) H2H koji model vidi u promptu (RapidAPI) do danas se NIJE spremao, pa se nije moglo vidjeti da
    #     je nepotpun (Zverev–Musetti: 1 susret umjesto 5). Sada ide u `context_snapshot["h2h"]`.
    # (b) 43 para od 27.07. (6%) imala su screenshot kvote BEZ marže (1,50/3,00; 1,25/5,00) — kladionica
    #     to ne daje, dakle sumnja na čitanje screenshota. Svaki takav par se glasno ispiše; marža ide u
    #     `odds_margin_pct`. Ništa od ovoga ne mijenja pick ni tiket.
    _h2h_by_match = {id(it.get("match")): it.get("h2h") for it in matches_with_data}
    _bez_marze = []
    for _pr in predictions:
        _cs, _m = _pr.get("context_snapshot"), _pr.get("match") or {}
        if not isinstance(_cs, dict):
            continue
        _h = _h2h_by_match.get(id(_m))
        if isinstance(_h, dict):
            _cs["h2h"] = {"izvor": "rapidapi", "total": _h.get("total"), "p1_wins": _h.get("p1_wins"),
                          "p2_wins": _h.get("p2_wins"), "hard": _h.get("hard"), "clay": _h.get("clay"),
                          "grass": _h.get("grass")}
        try:
            _o1, _o2 = float(_m.get("odds_p1") or 0), float(_m.get("odds_p2") or 0)
        except (TypeError, ValueError):
            _o1 = _o2 = 0.0
        if _o1 > 1.0 and _o2 > 1.0:
            _mg = 100.0 * (1.0 / _o1 + 1.0 / _o2 - 1.0)
            _cs["odds_margin_pct"] = round(_mg, 2)
            if _mg <= 1.0:
                _bez_marze.append(f"{_m.get('player1')} {_o1} / {_m.get('player2')} {_o2} (marža {_mg:+.1f}%)")
    if _bez_marze:
        print(f"!!! Kvote bez marže ({len(_bez_marze)}) — provjeri čitanje screenshota (kladionica uvijek ima maržu):")
        for _x in _bez_marze:
            print(f"    {_x}")

    valid_predictions = [p for p in predictions if not p.get("skip_reason")]
    print(f"Valjane predikcije: {len(valid_predictions)}/{len(predictions)}")

    # RASPRSENOST POUZDANOSTI — dijagnostika, ne odluka (17.08.2026 11:46).
    # Revizija je pokazala da je pouzdanost postala konstanta (61% analiza na tocno 64,
    # SD 1,18pp, Brier losiji od konstante 0,64) i da je time cijela selekcija oslijepila.
    # Strop je podignut 64 -> 70 uz zahtjev za rasponom; ovo je najbrza provjera je li to
    # uopce proradilo. Referentne vrijednosti iz ere stropa 64: SD 1,18 / 4 vrijednosti /
    # modalna 61%. Ako i dalje bude SD < 2 i modalna > 40%, izmjena NIJE uspjela i nema
    # smisla ceka ti mjesec dana da se to vidi iz baze.
    _confs = [p.get("confidence") or 0 for p in valid_predictions if (p.get("confidence") or 0) > 0]
    if len(_confs) >= 3:
        import statistics as _st
        _mode_n = max(_confs.count(c) for c in set(_confs))
        print(f"Raspršenost pouzdanosti: SD {_st.pstdev(_confs):.2f}pp | "
              f"{len(set(_confs))} razlicitih vrijednosti | raspon {min(_confs):.0f}-{max(_confs):.0f} | "
              f"modalna vrijednost {100 * _mode_n / len(_confs):.0f}% analiza")
    _pen = [p for p in valid_predictions if p.get("measured_penalties")]
    if _pen:
        print(f"Mjerene kazne primijenjene na {len(_pen)} pickova:")
        for _p in _pen:
            _m = _p["measured_penalties"]
            _rules = ", ".join(a["rule"] for a in _m["applied"])
            print(f"  {str(_p.get('pick'))[:26]:26s} {_m['from']:.0f} -> {_m['to']:.0f}  ({_rules})")

    # PREMJEŠTENO 08.11.2026 12:38 ISPRED TIKETA (nos-odluka, korisnikova odluka 08.11.2026): TML forma, Nose i
    # nos-ploča računaju se sada PRIJE slaganja tiketa jer ih čita `agent/nos_odluka.py`. Sami i dalje
    # samo bilježe (tekst ispod opisuje stanje do 08.11.); odluku donosi nos-odluka niže.
    # NOSE U SJENI (18.10.2026 12:41, korisnikova odluka 1a; agent/nose.py): cetiri odvojene
    # procjene (Pick Quality, Mine Risk, Upset Value, Ticket Suitability / NO PICK). Faza A je
    # vlastita procjena iz teniskih polja snapshota — kvotu NE vidi; zamrzne se (SHA-256) pa se
    # tek onda usporedi s cijenom. Racuna se TEK OVDJE, kad je tiket vec slozen, pa ne moze
    # utjecati na izbor; upisuje se samo u context_snapshot["nose"] (oznaka verzije nose-v1).
    # U odluku ulazi tek nakon kapije K24 (DECISION_INPUTS) i korisnikova odobrenja.
    # Greska po meču je {"error": ...} — nikad ne rusi run (vidi `nose.shadow`).
    # TML FORMA 12 MJ. (18.10.2026 15:43, korisnik: "pratit cemo i jedno i drugo"): uz RapidAPI
    # servis/povrat (prakticki zamrznuta KARIJERA) biljezi se i TML za zadnjih 12 mjeseci
    # (`agent/tml_forma.py`; tablicu prije runa osvjezi `scripts/update_tml_form.py`). Upisuje se
    # TEK OVDJE, nakon tiketa, u `p1_tml12` / `p2_tml12` — prompt je NE vidi (pravila u promptu
    # imaju pragove na RapidAPI skali). Neuspjeh ne rusi run.
    _tml_by_pred = {}
    try:
        from agent import tml_forma as _tf
        _tml_tab = _tf.load()
        _n_ok = 0
        for pred in predictions:
            _cs = pred.get("context_snapshot")
            _m = pred.get("match") or {}
            if not isinstance(_cs, dict):
                continue
            _r1, _r2 = _tf.lookup(_m.get("player1"), _tml_tab), _tf.lookup(_m.get("player2"), _tml_tab)
            _cs["p1_tml12"] = _tf.snapshot_entry(_m.get("player1"), _tml_tab)
            _cs["p2_tml12"] = _tf.snapshot_entry(_m.get("player2"), _tml_tab)
            _tml_by_pred[id(pred)] = {"p1": _r1, "p2": _r2}
            _n_ok += _tf.usable(_r1) and _tf.usable(_r2)
        print(f"\nTML forma 12 mj. (podaci do {_tml_tab.get('podaci_do')}): oba igraca upotrebljiva u "
              f"{_n_ok}/{len(predictions)} predikcija (biljezi se uz RapidAPI karijeru).")
    except Exception as e:
        print(f"!!! TML forma nije zabiljezena: {str(e)[:120]} — tiket nije pogodjen.")
    try:
        from agent import nose as _nose
        _avoid = []
        for pred in predictions:
            if isinstance(pred.get("context_snapshot"), dict):
                _n = _nose.shadow(pred, tml=_tml_by_pred.get(id(pred)))
                pred["context_snapshot"]["nose"] = _n
                # usporedna varijanta na karijernim (RapidAPI) ulazima — ne ulazi u K24
                pred["context_snapshot"]["nose_karijera"] = _nose.shadow_karijera(pred)
                if _n.get("no_pick"):
                    _avoid.append(f"{pred.get('pick')} ({'; '.join(_n.get('reasons') or [])[:60]})")
        print(f"\nNose (sjena, {_nose.VERSION}): izracunat za {len(predictions)} predikcija; "
              f"NO PICK bi rekao za {len(_avoid)}" + (f": {', '.join(_avoid)}" if _avoid else ""))
    except Exception as e:
        print(f"!!! Nose (sjena) nije izracunat: {str(e)[:120]} — tiket nije pogodjen.")

    # NOS-PLOČA U SJENI (01.11.2026 17:39, korisnikov "provedi P1, P2 i P2b" nakon revizije 01.11.2026;
    # agent/nos_ploca.py): popis znakova vidljivih PRIJE meča (novčić, pojas 1,35-1,45, pick autsajder,
    # tanki ELO, profil iz točke 1, domaći/susjed, mlađi pick, ozljeda v2, pauza 21+, Nose, noćna).
    # Računa se TEK OVDJE — kad je tiket već složen i iza Nosea, jer čita njegovu ocjenu — pa ne može
    # utjecati na izbor; upisuje se samo u context_snapshot["nos_ploca"]. Model je ne vidi. Sudac je
    # K26 (DECISION_INPUTS): CLV i edge u istom pojasu cijene na analizama od 02.11.2026.
    try:
        from agent import nos_ploca as _np
        _cnt = {}
        for pred in predictions:
            if isinstance(pred.get("context_snapshot"), dict):
                _b = _np.compute(_np.rec_from_pred(pred))
                pred["context_snapshot"]["nos_ploca"] = _b
                for _z in _b.get("znakovi") or []:
                    _cnt[_z] = _cnt.get(_z, 0) + 1
        print(f"\nNos-ploča (sjena, {_np.VERSION}): " + (", ".join(
            f"{_np.INFO[k]['oznaka']} {v}" for k, v in sorted(_cnt.items(), key=lambda kv: -kv[1]))
            or "nijedan znak nije upaljen"))
    except Exception as e:
        print(f"!!! Nos-ploča (sjena) nije izračunata: {str(e)[:120]} — tiket nije pogođen.")

    # NOS-ODLUKA (08.11.2026 12:38, korisnikova odluka nakon revizije Pariza: "moramo dati nosu tj. intuiciji moć
    # da donosi odluke pri kreiranju picka ... ne zanima me ako je rezultat slučajan na malom uzorku").
    # Uvedeno BEZ kapije, na izričit zahtjev (CLAUDE.md pravilo 1: ulazak u model odobrava korisnik).
    # Nos (Nose + nos-ploča + scouting; težine iz `config/nos_tezine.json`, GitHub ih uči svako jutro)
    # pomiče POUZDANOST ZA TIKET najviše ±6 boda i smije predložiti JEDNU nogu na autsajdera. Modelova
    # pouzdanost se vraća prije upisa u bazu (`vrati_model`). Usporedba: što bi tiket bio BEZ nosa
    # (`predlozi_bez_pregleda`, bez plaćenih poziva) -> `nos_odluka.bez_nosa_na_tiketu` u snapshotu.
    from config.model_config import NOS_ODLUKA_ON, NOS_AUTSAJDER_ON
    _nos_autsajderi, _legacy_keys, _nos_on = [], None, False
    if NOS_ODLUKA_ON:
        try:
            from agent import nos_odluka as _no
            from agent.ticket_builder import predlozi_bez_pregleda as _bez_nosa
            _nos_t = _no.ucitaj_tezine()
            try:
                _lc = _bez_nosa(predictions) or []
                _legacy_keys = {frozenset([str((p.get("match") or {}).get("player1") or "").lower(),
                                           str((p.get("match") or {}).get("player2") or "").lower()]) for p in _lc}
            except Exception as e:  # usporedba nikad ne smije srušiti run
                print(f"  Nos-odluka: usporedba 'bez nosa' nije izračunata ({str(e)[:80]})")
            _nos_autsajderi = _no.primijeni(predictions, _nos_t)
            _nos_on = True
            _rec = [p["context_snapshot"]["nos_odluka"] for p in predictions
                    if isinstance(p.get("context_snapshot"), dict)
                    and isinstance(p["context_snapshot"].get("nos_odluka"), dict)
                    and "ocjena" in p["context_snapshot"]["nos_odluka"]]
            _floor = 63.0
            _gore = [r for r in _rec if r["conf_model"] < _floor <= r["conf_tiket"]]
            _dolje = [r for r in _rec if r["conf_tiket"] < _floor <= r["conf_model"]]
            print(f"\nNos-odluka ({_no.VERSION}; težine {_nos_t.get('napravljeno') or 'NEMA — nos šuti'}"
                  f"{', ' + str(_nos_t.get('n_pickova')) + ' pickova' if _nos_t else ''}): "
                  f"POTVRDI {sum(r['odluka'] == 'POTVRDI' for r in _rec)}, OSLABI {sum(r['odluka'] == 'OSLABI' for r in _rec)}, "
                  f"neutralno {sum(r['odluka'] == 'NEUTRALNO' for r in _rec)}; "
                  f"preko praga {len(_gore)}, ispod praga {len(_dolje)}; kandidata za autsajdera {len(_nos_autsajderi)}")
            for _p in predictions:
                _r = (_p.get("context_snapshot") or {}).get("nos_odluka") or {}
                if _r.get("ocjena"):
                    print(f"  {str(_p.get('pick'))[:26]:26s} {_r['conf_model']:.0f} -> {_r['conf_tiket']:.0f}  "
                          + ", ".join(f"{s} {w:+.1f}" for s, w in _r.get("doprinosi") or []))
            for _d in _nos_autsajderi:
                print(f"  NOS-AUTSAJDER kandidat: {_d['pick']} (+{_d['nos_prednost_pp']:.1f}pp; model je birao {_d['nos_model_pick']})")
            if not NOS_AUTSAJDER_ON:
                _nos_autsajderi = []
        except Exception as e:
            print(f"!!! Nos-odluka nije izvršena: {str(e)[:120]} — tiket po starom (bez nosa).")
            try:
                _no.vrati_model(predictions)
            except Exception:
                pass
            _nos_autsajderi, _nos_on = [], False

    # 8. Generiraj tiket ili analysis-only zapis
    print("\nGeneriram tiket...")
    # Razlog bez tiketa ide u sazetak (18.10.2026 12:40, revizija B4): "too_few" = premalo
    # meceva; "no_combo" = meceva je bilo, ali nijedna kombinacija nije prosla pravila tiketa
    # (najcesce prag 63). Do danas je sazetak u oba slucaja pisao "only N matches".
    if analysis_only_mode or len(valid_predictions) < 4:
        ticket = build_analysis_only_ticket(valid_predictions, reason="too_few")
        print(f"Analysis-only: {ticket['matches_count']} mečeva analizirano, tiket nije kreiran.")
    else:
        ticket = build_ticket(predictions, weights, min_odds_override=min_odds_override,
                              nos_autsajderi=_nos_autsajderi)
        if not ticket:
            print("Kaskadni fallback nije uspio — prelazim u analysis-only mode.")
            ticket = build_analysis_only_ticket(valid_predictions, reason="no_combo")

    print(f"\n=== TIKET GENERIRAN ===")
    print(f"Mečevi: {ticket['matches_count']}")
    print(f"Ukupna kvota: {ticket['total_odds']:.2f}")
    print(f"Potencijalni dobitak: €{ticket['potential_win']:.2f}")
    for m in ticket["matches"]:
        print(f"  {m['pick']} ({m['tournament']}, {m['surface']}) — kvota: {m['odds']:.2f}, conf: {m['confidence']:.0f}%")

    # NOS-ODLUKA nakon tiketa (08.11.2026 12:38): u snapshot upiši je li pick na tiketu i bi li bio BEZ nosa, pa
    # VRATI modelovu pouzdanost — u `analyzed_matches` ide model, noga tiketa nosi pouzdanost nakon nosa.
    if _nos_on:
        try:
            _no.oznaci_tiket(predictions, ticket, _legacy_keys)
            if _legacy_keys is not None and ticket.get("status") != "analysis_only":
                _now = {frozenset([str(l.get("player1") or "").lower(), str(l.get("player2") or "").lower()])
                        for l in ticket.get("matches") or []}
                print(f"Nos-odluka: tiket bez nosa imao bi {len(_legacy_keys)} nogu; zajedničkih {len(_now & _legacy_keys)}, "
                      f"nos dodao {len(_now - _legacy_keys)}, nos maknuo {len(_legacy_keys - _now)}")
        except Exception as e:
            print(f"!!! Nos-odluka: oznaka tiketa nije upisana ({str(e)[:80]})")
        _no.vrati_model(predictions)

    # JUČERAŠNJE NOGE (08.11.2026 12:38, revizija 08.11.2026, ideja 3 / P2): par s jučerašnjeg tiketa koji se igra
    # danas ili sutra smije opet na tiket — zabrane nema od 18.07.2026. Ovdje se samo ISPISUJE što se s
    # njim danas dogodilo, da se ne čini kao da je "izbačen": nova analiza (drugi broj), prag 63,
    # kombinacija ili izbacivanje prije analize (screenshot / API).
    try:
        _yday = db.get_ticket_by_date(format_date(today - datetime.timedelta(days=1)))
        _ylegs = (db._select("ticket_matches", filters={"ticket_id": f"eq.{_yday.get('id')}"})
                  if _yday and _yday.get("status") in ("pending", "won", "lost") else [])
        _ylegs = [l for l in _ylegs or [] if str(l.get("match_date") or "")[:10] >= today_str]
        if _ylegs:
            print(f"\nJučerašnji tiket: {len(_ylegs)} nogu igra danas/sutra —")
            _now = {frozenset([str(l.get("player1") or "").lower(), str(l.get("player2") or "").lower()])
                    for l in ticket.get("matches") or []}
            for _l in _ylegs:
                _k = frozenset([str(_l.get("player1") or "").lower(), str(_l.get("player2") or "").lower()])
                _pp = [p for p in predictions if frozenset([str((p.get("match") or {}).get("player1") or "").lower(),
                                                           str((p.get("match") or {}).get("player2") or "").lower()]) == _k]
                if not _pp:
                    _why = "NIJE analiziran danas (izbačen prije analize: vidi 'Screenshot-isključivost' gore ili ga API nema)"
                elif _k in _now and ticket.get("status") != "analysis_only":
                    _why = "opet na tiketu"
                else:
                    _r = (_pp[0].get("context_snapshot") or {}).get("nos_odluka") or {}
                    _c = _r.get("conf_tiket", _pp[0].get("confidence"))
                    _why = (f"danas {_pp[0].get('pick')} uz {_c}"
                            + (" — ispod praga 63" if (_c or 0) < 63 else " — nije ušao u najbolju kombinaciju"))
                print(f"  {_l.get('pick')} (jučer {_l.get('confidence')}): {_why}")
    except Exception as e:
        print(f"  (jučerašnje noge nisu provjerene: {str(e)[:80]})")

    # INTUICIJA U SJENI (27.09.2026 12:30, korisnikova zelja): nauceni signal za obje strane
    # svakog meca (agent/intuicija.py). Racuna se TEK OVDJE — kad je tiket vec slozen — pa
    # fizicki ne moze utjecati na izbor; upisuje se samo u context_snapshot["intuicija"]
    # (zapis ide uz v23, prvi put u istom runu kao vijesti). U odluku ulazi tek nakon kapije
    # K20 (DECISION_INPUTS) i korisnikova odobrenja. Svaka greska ovdje je glasna, ali ne rusi run.
    try:
        from agent import intuicija as _int
        _int_models = _int.build_models(db)
        _own = _int_models.get("own") or {}
        print(f"\nIntuicija (sjena): uci na {_int_models.get('n_matches')} rijesenih analiza; "
              f"nas sloj {'SUTI — ' + str(_own.get('silent')) if _own.get('silent') else 'aktivan (λ=' + str(_own.get('lambda')) + ')'}")
        _dogs = []
        for pred in predictions:
            if isinstance(pred.get("context_snapshot"), dict):
                _s = _int.shadow_scores(pred, _int_models)
                pred["context_snapshot"]["intuicija"] = _s
                if _s.get("underdog_flag"):
                    _o = _s.get("other") or {}
                    _dogs.append(f"{_o.get('player')} (+{_o.get('edge_pp'):.1f}pp)")
        if _dogs:
            print(f"  Intuicija bi uzela autsajdera (samo biljezenje): {', '.join(_dogs)}")
    except Exception as e:
        print(f"!!! Intuicija (sjena) nije izracunata: {str(e)[:120]} — tiket nije pogodjen.")
        for pred in predictions:
            if isinstance(pred.get("context_snapshot"), dict):
                pred["context_snapshot"]["intuicija"] = {"error": str(e)[:120]}

    # 9. Spremi u Supabase
    is_analysis_only = ticket.get("status") == "analysis_only"
    if not DRY_RUN:
        try:
            # Ako tiket za danas već postoji, novi ga ZAMJENJUJE (sprječava dva važeća tiketa za isti dan).
            existing = db.get_ticket_by_date(format_date(today))
            if existing:
                print(f"Tiket za {format_date(today)} već postoji (ID: {existing.get('id')}) — novi ga zamjenjuje.")
                # P1 (13.12.2026 20:48): stari tiket se sprema u `tickets_povijest` (možda je već uplaćen).
                # B1.7 (14.12.2026 10:30, neovisni QA): stari tiket se više NE BRIŠE — dobiva status
                # `zamijenjen` i ostaje u bazi s nogama; listić i statistika ga preskaču. Dok migracija ne
                # doda taj status, `supersede_ticket` radi kao prije (arhiva pa brisanje) uz upozorenje.
                db.supersede_ticket(existing, "ponovni dnevni run istog dana")

            saved_ticket = db.save_ticket({
                "ticket_date": format_date(today),
                "status": ticket.get("status", "pending"),
                "stake": ticket["stake"],
                "total_odds": ticket["total_odds"],
                "potential_win": ticket["potential_win"],
                "matches_count": ticket["matches_count"],
                "ticket_summary": ticket.get("ticket_summary", ""),
                "reviewer_decision": ticket.get("reviewer_decision", ""),
                "reviewer_changes": ticket.get("reviewer_changes", ""),
                "reviewer_warning": ticket.get("reviewer_warning", ""),
            })
            ticket_id = saved_ticket.get("id")
            if ticket_id:
                for m in ticket["matches"]:
                    m["ticket_id"] = ticket_id
                # 26.09.2026 20:50: neuspjeh je od danas GLASAN (vidi `save_ticket_matches`)
                if db.save_ticket_matches(ticket["matches"]) is False:
                    print("!!! Tiket je spremljen BEZ NOGU — vecernji update ga nece moci "
                          "razrijesiti. Provjeri log iznad.")
            label = "Analiza" if is_analysis_only else "Tiket"
            print(f"{label} spremljen u Supabase (ID: {ticket_id})")

            # Spremi i analizirane mečeve
            for pred in predictions:
                m = pred.get("match", {})
                if m.get("external_id"):
                    db.save_analyzed_match({
                        "external_match_id": m["external_id"],
                        "match_date": m.get("date"),
                        "player1": m.get("player1"),
                        "player2": m.get("player2"),
                        # API player ID-evi (05.08.2026, korisnikov zahtjev). Već ih imamo u
                        # ruci dok generiramo analizu, pa spremanje ne košta NIJEDAN dodatni
                        # API poziv. Svrha: bez njih se post-match statistika (asovi, break
                        # lopte, postotak servisa) ne može dohvatiti za mečeve koji NISU bili
                        # na tiketu — a to je veći dio korpusa. `ticket_matches` ih ima od
                        # 26.07., `analyzed_matches` do sada nije.
                        # Traži ALTER TABLE u Supabaseu — vidi schema.sql; `save_analyzed_match`
                        # ima defenzivni fallback ako stupci još ne postoje.
                        "player1_id": m.get("player1_id"),
                        "player2_id": m.get("player2_id"),
                        "tournament": m.get("tournament"),
                        "tournament_level": m.get("level"),
                        "surface": m.get("surface"),
                        "round": m.get("round"),
                        "predicted_winner": pred.get("pick"),
                        "predicted_confidence": pred.get("confidence"),
                        "predicted_fair_odds": pred.get("fair_odds"),
                        "bookmaker_odds_p1": m.get("odds_p1"),
                        "bookmaker_odds_p2": m.get("odds_p2"),
                        "value_detected": pred.get("value", False),
                        "full_analysis": {
                            "risk_notes": pred.get("risk_notes"),
                            "key_factors": pred.get("key_factors"),
                            "analysis": pred.get("analysis"),
                            "handicap_option": pred.get("handicap_option"),
                        },
                        # Sirovi kontekst za buduću analizu (korisnikov prijedlog 2026-07-18,
                        # točke 1/2/4/7) — dob, nacionalnost, vrijeme meča, Bo3 decider record,
                        # razina prethodnog turnira. Univerzalno za sve podloge. Ne utječe na
                        # pick/confidence — čeka se uzorak prije bilo kakve analize/pravila.
                        "context_snapshot": pred.get("context_snapshot", {}),
                    })
        except Exception as e:
            print(f"Greška spremanja u Supabase: {e}")

        # 10. Pošalji email
        try:
            if is_analysis_only:
                send_analysis_only_email(
                    {"ticket_date": format_date(today), **ticket},
                    ticket["matches"]
                )
            else:
                send_daily_ticket_email(ticket, ticket["matches"])
        except Exception as e:
            print(f"Greška slanja emaila: {e}")
    else:
        print("\n[DRY RUN] Tiket nije spremljen niti email poslan.")
        print("\nTiket summary:")
        print(ticket.get("ticket_summary", ""))

    print("\n=== Završeno ===")


def _prefetch_players(matches: list, workers: int = 4) -> None:
    """Paralelni dohvat podataka PO IGRACU prije glavne petlje (26.09.2026 17:04).

    ZASTO: sve se dosad dohvacalo jedno za drugim, a jedan poziv traje ~1,1 s. Po igracu ide
    desetak poziva (profil, statistika, povijest, podloge, finala, rekord i prosjek na turniru,
    i od danas dodatne stranice povijesti i 4 GS zapisa), dakle ~11 s po igracu. Glavna petlja
    ostaje ISTA — ovdje se samo napune kesevi koje ona cita. Ako ovdje nesto pukne, petlja to
    dohvati sama, kao i prije, i tek tada se greska biljezi.

    4 niti: `tournament-record` je pod 6 niti pocinjao prekidati veze (26.09.2026), s 3 niti
    je radio bez ijedne greske. Minutni limit API-ja je 3.000; ovdje se ide oko 200 u minuti.
    """
    import time as _time
    import concurrent.futures as _cf
    jobs = {}
    for m in matches:
        for side in ("player1_id", "player2_id"):
            if m.get(side):
                jobs[str(m[side])] = str(m.get("tournament_id") or "")
    if not jobs:
        return
    try:
        pc.gs_meta(df)          # kalendar jednom, prije niti
    except Exception:
        pass

    def _one(item):
        pid, tid = item
        try:
            df.get_player_info(pid)
            df.get_player_stats(pid)
            df.get_recent_form(pid, 10)
            df.get_player_surface_summary(pid)
            df.get_player_titles(pid)
            if tid:
                df.get_player_tournament_record(pid, tid)
                df.tournament_form_stats(tid, pid)
            pc.past_matches(pid, df)
            pc.gs_records(pid, df)
        except Exception:
            pass                # glavna petlja pokusava ponovno i biljezi gresku

    t0 = _time.time()
    with _cf.ThreadPoolExecutor(workers) as ex:
        list(ex.map(_one, jobs.items()))
    print(f"  Paralelni dohvat po igracu: {len(jobs)} igraca za {_time.time() - t0:.0f} s "
          f"({workers} niti).")


def _load_matches(form: dict) -> list:
    """Mečevi za ODMOR i OPTEREĆENJE (14.12.2026 10:27, ispravak nakon neovisnog QA-a).

    Od 13.12.2026 forma (`form["matches"]`) ne sadrži ekipna natjecanja (Davis Cup, United
    Cup...). Umor ih ipak sadrži: igrač koji je prekjučer igrao Davis Cup nije odmoran. Zato
    dani odmora, mečevi/setovi u 7 dana i zadnji meč idu iz `matches_all` (svi mečevi, kao
    prije 13.12.). Stari oblik bez `matches_all` (testovi, keš) pada natrag na `matches`."""
    form = form or {}
    return form.get("matches_all", form.get("matches", [])) or []


def _count_matches_last_n_days(matches: list, n: int) -> int:
    from utils.helpers import today_zagreb
    cutoff = today_zagreb() - datetime.timedelta(days=n)
    count = 0
    for m in matches:
        try:
            d = datetime.date.fromisoformat(m.get("date", "")[:10])
            if d >= cutoff:
                count += 1
        except Exception:
            pass
    return count


def _count_sets_last_n_days(matches: list, n: int) -> int:
    """Total sets played in last n days — better fatigue indicator than match count."""
    from utils.helpers import today_zagreb
    cutoff = today_zagreb() - datetime.timedelta(days=n)
    total_sets = 0
    for m in matches:
        try:
            d = datetime.date.fromisoformat(m.get("date", "")[:10])
            if d >= cutoff:
                sets = m.get("sets_played", 0) or 0
                # If no set data, estimate: assume avg 2.5 sets per match (between straight sets and full distance)
                total_sets += sets if sets > 0 else 0
        except Exception:
            pass
    return total_sets


def _tournament_path(form_matches: list, tournament_id: str) -> str:
    """Summarize player's current tournament run — sets/score context for fatigue."""
    current = [m for m in form_matches if str(m.get("tournament_id", "")) == str(tournament_id)]
    if not current:
        return "N/A (not yet tracked this tournament)"
    wins = sum(1 for m in current if m.get("won"))
    losses = sum(1 for m in current if not m.get("won"))
    total_sets = sum(m.get("sets_played", 0) or 0 for m in current)
    scores = [m.get("score", "") for m in current if m.get("score")]
    score_str = " | ".join(scores) if scores else "scores N/A"
    # Knockout format: wins > 0 AND losses > 0 is physically impossible —
    # player would have been eliminated. Flag as API data error (retirement/walkover misrecord).
    if wins > 0 and losses > 0:
        return f"{wins}W/0L*, {total_sets} sets played | Scores: {score_str} (⚠️ API recorded {losses} loss — likely retirement/walkover error, treated as win)"
    return f"{wins}W/{losses}L, {total_sets} sets played | Scores: {score_str}"


def _form_trend(matches: list) -> str:
    """Compare last 3 vs matches 4-10 to detect improving/declining form."""
    if len(matches) < 4:
        return "N/A"
    recent3 = matches[:3]
    older = matches[3:10]
    r_wins = sum(1 for m in recent3 if m.get("won"))
    o_wins = sum(1 for m in older if m.get("won"))
    o_total = len(older)
    r_rate = r_wins / 3
    o_rate = o_wins / o_total if o_total else 0
    if r_rate > o_rate + 0.2:
        trend = "IMPROVING"
    elif r_rate < o_rate - 0.2:
        trend = "DECLINING"
    else:
        trend = "STABLE"
    return f"Last 3: {r_wins}/3 | Prev {o_total}: {o_wins}/{o_total} → {trend}"


def _has_retractable_roof(tournament_name: str, city: str) -> bool:
    """Returns True if the tournament's main court has a retractable roof (rain → roof closed → weather irrelevant)."""
    t = tournament_name.lower()
    c = city.lower()
    # Grand Slams — check by tournament name to avoid same-city conflicts (e.g. Wimbledon vs Queen's in London)
    if any(k in t for k in ["australian open", "roland", "french open", "roland-garros",
                             "wimbledon", "the championships", "us open"]):
        return True
    # Masters 1000 with confirmed retractable roofs
    if "madrid" in c:    return True   # Caja Mágica — all 3 courts have hydraulic retractable roofs
    if "shanghai" in c:  return True   # Qizhong Forest — 8-petal sliding roof
    # ATP 500 with confirmed retractable roofs
    if "hamburg" in c:   return True   # Am Rothenbaum — retractable membrane roof since 1997
    if "halle" in c:     return True   # OWL Arena — closes in 88 seconds
    if "tokyo" in c:     return True   # Ariake Coliseum — horizontal sliding roof
    if "beijing" in c:   return True   # National Tennis Center Diamond Court
    if "dubai" in c:     return True   # Aviation Club centre court
    # ATP 250
    if "hangzhou" in c:  return True   # Olympic Sports Expo Center centre court
    return False

# High-altitude tournaments — affects ball speed, serve dominance, endurance.
# Gstaad/Kitzbühel dodani u clay reviziji 2026-07-11: model je najviši europski clay
# turnir (Gstaad, ~1050m — brži servis, niži odskok spina) analizirao kao razinu mora.
_ALTITUDE_M = {
    "bogota": 2638, "quito": 2850, "mexico city": 2240,
    "mexico": 2240, "monterrey": 538, "lima": 154,
    "johannesburg": 1753, "santiago": 520,
    "gstaad": 1050, "kitzbuhel": 762, "kitzbühel": 762,
}


def _altitude_context(tournament_name: str) -> str:
    """Returns altitude context if tournament city is at significant altitude (>600m).
    Pragovi spušteni 1500/800 → 1000/600 (2026-07-11) da Gstaad (1050m) uđe u HIGH:
    na 1000m+ zrak je dovoljno rjeđi da servis mjerljivo dominira više, a clay-spin
    manje grize — teniski konsenzus za Gstaad. Santiago/Monterrey (<600) i dalje bez efekta."""
    city = _city_for_weather(tournament_name).lower()
    for key, alt in _ALTITUDE_M.items():
        if key in city:
            if alt >= 1000:
                return f"HIGH ALTITUDE ({alt}m) — ball flies faster, serve dominates more, endurance harder"
            elif alt >= 600:
                return f"MODERATE ALTITUDE ({alt}m) — slight effect on ball speed and stamina"
    return ""


def _common_opponents(p1_matches: list, p2_matches: list) -> dict:
    """Common-opponent metrika: ako A i B nisu igrali medjusobno, ali su oba igrala protiv
    istih protivnika, iz toga se izvodi relativna snaga.

    Uvedeno 04.08.2026 na korisnikov prijedlog. SAMO SE BILJEZI u context_snapshot — NE ide
    u prompt i NE utjece na nijedan pick. Razlog je isti standard koji je projekt vec dvaput
    naplatio: 31.07. je auto-analiza predlozila pravilo "dugi odmor = penal" koje bi nas
    kostalo cetiri dobitnika, a 04.08. je prividan signal o vlazi ispao konfundiran jednim
    kisnim tjednom. Prvo mjerimo je li signal stvaran, tek onda mu dajemo glas.

    Racuna se iz vec dohvacenih zadnjih 10 meceva po igracu — NULA dodatnih API poziva.
    Posljedica te odluke je nisko poklapanje (dva igraca rijetko dijele protivnika unutar
    po 10 meceva), pa je prva stvar koju cemo iz loga vidjeti KOLIKO CESTO metrika uopce
    okine. Ako je preretka da bi bila korisna, prosirenje dubine trazi vlastite API pozive
    i tada je to zasebna odluka s vlastitom cijenom.

    Vraca {} kad nema zajednickog protivnika, inace {n_common, p1_wins, p2_wins, edge, names}.
    """
    def by_opp(ms):
        out = {}
        for m in ms or []:
            o = (m.get("opponent") or "").strip().lower()
            if not o or not m.get("finished"):
                continue
            w, l = out.get(o, (0, 0))
            out[o] = (w + 1, l) if m.get("won") else (w, l + 1)
        return out

    a, b = by_opp(p1_matches), by_opp(p2_matches)
    shared = sorted(set(a) & set(b))
    if not shared:
        return {}
    p1_w = sum(a[o][0] for o in shared)
    p1_l = sum(a[o][1] for o in shared)
    p2_w = sum(b[o][0] for o in shared)
    p2_l = sum(b[o][1] for o in shared)
    p1_rate = p1_w / (p1_w + p1_l) if (p1_w + p1_l) else None
    p2_rate = p2_w / (p2_w + p2_l) if (p2_w + p2_l) else None
    return {
        "n_common": len(shared),
        "p1_record": f"{p1_w}-{p1_l}",
        "p2_record": f"{p2_w}-{p2_l}",
        # edge > 0 znaci da je P1 bio uspjesniji protiv istih protivnika
        "edge_pp": (round((p1_rate - p2_rate) * 100, 1)
                    if p1_rate is not None and p2_rate is not None else None),
        "opponents": shared[:6],
    }


def _last_match_date(matches: list) -> str:
    if not matches:
        return "N/A"
    return matches[0].get("date", "N/A")[:10]


def _is_declining(matches: list) -> bool:
    """Igrač je izgubio SVA 3 zadnja meča (0/3) — prag KOREKCIJA 20.07.2026 (korisnik uočio
    na stvarnim ponedjeljkovim mečevima da širi prag "1/3 ili lošije" isključuje 43% ATP
    250/500 prvokolaških parova, gotovo sve 1/3-vs-1/3, umjesto samo pravi rijedak slučaj).
    Originalni dokumentirani dokaz (Butvilas-Huesler, clay rules v1) bio je baš 0/3-vs-0/3
    — "1/3 ili lošije" bio je NEPROVJERENA generalizacija u deterministički filter (kod), ne
    dokazan prag. Prompt-tekst (Claudeova vlastita procjena, grass rule 7 / clay rule 3)
    NAMJERNO ostaje širi ("1/3 ili lošije") — Claude i dalje smije biti oprezan kod 1/3-vs-1/3
    kroz vlastiti confidence, samo to više nije automatski tvrdi izbačaj iz tiketa. Traži
    barem 3 odigrana meča da bi tvrdnja bila pouzdana (isti prag kao _form_trend)."""
    last3 = matches[:3]
    if len(last3) < 3:
        return False
    return sum(1 for m in last3 if m.get("won")) == 0


def _rest_days(last_match_date: str, reference_date: str) -> int:
    """Dani odmora = reference_date - last_match_date. Vraća -1 ako nepoznato (tretira se kao
    'nema fatigue signala', ne kao 0 dana odmora)."""
    if not last_match_date or not reference_date:
        return -1
    try:
        import datetime as _dt
        last = _dt.date.fromisoformat(str(last_match_date)[:10])
        ref = _dt.date.fromisoformat(str(reference_date)[:10])
        return (ref - last).days
    except (ValueError, TypeError):
        return -1


def _decider_record(matches: list) -> dict:
    """Bo3 decider-set (2-1) win/loss tally iz zadnjih odigranih mečeva — sirova varijabla,
    NE ulazi u prompt niti u odluku, samo se bilježi za buduću analizu kad se skupi uzorak
    (korisnikov prijedlog 2026-07-18, točka 2: 'koliko puta je igrač dobio/izgubio 2-1').
    Napomena: obuhvaća samo Bo3 (sets_played==3); Bo5 decideri (5 setova, Grand Slam) su
    namjerno izostavljeni jer bez podatka o formatu prošle utakmice ne možemo razlikovati
    čisti 3-0 sweep od pravog decidera u Bo5."""
    won = sum(1 for m in matches if m.get("sets_played") == 3 and m.get("won"))
    lost = sum(1 for m in matches if m.get("sets_played") == 3 and not m.get("won"))
    return {"won": won, "lost": lost}


def _tiebreak_record(matches: list) -> dict:
    """Igračev VLASTITI tiebreak učinak iz rezultata zadnjih mečeva (31.07.2026).

    Zašto: dosad smo imali samo MEĐUSOBNI tiebreak record iz H2H-a, koji je na malom
    uzorku čisti šum — dokumentirano: "Mensik 100% vs Nakashima" temeljilo se na JEDNOM
    ranijem meču i navedeno je kao potvrdni argument; pick je izgubio 7-6 3-6 6-4.
    Hard pravilo 16 (konvergiran servis) treba pravi, vlastiti uzorak igrača.

    Konvencija rezultata (provjerena na našim zapisima): score je zapisan iz perspektive
    POBJEDNIKA meča — npr. Majchrzak d. Paul "7-5 7-6(4)". Zato se strana čita preko
    zastavice `won`: ako je igrač dobio meč, prvi broj u setu je njegov; ako je izgubio,
    prvi broj je protivnikov. Bez API poziva — koristi podatke koje već imamo."""
    won = lost = 0
    for m in matches:
        score = str(m.get("score") or "")
        if "(" not in score:
            continue
        player_is_perspective_owner = bool(m.get("won"))
        for token in score.split():
            if "(" not in token:
                continue
            games = token.split("(")[0]
            if "-" not in games:
                continue
            a, _, b = games.partition("-")
            try:
                a, b = int(a), int(b)
            except ValueError:
                continue
            perspective_won_set = a > b
            player_won_tb = (perspective_won_set == player_is_perspective_owner)
            if player_won_tb:
                won += 1
            else:
                lost += 1
    return {"won": won, "lost": lost}


def _previous_tournament_level(matches: list) -> str:
    """Razina (tier) igračevog POSLJEDNJEG odigranog turnira prije trenutnog — sirova varijabla
    za buduću analizu (korisnikov prijedlog 2026-07-18, točka 7: umor/motivacija nakon velikog
    turnira, npr. Wimbledon → mali ATP 250). NE ulazi u prompt niti u odluku.
    matches su već sortirani najnoviji-prvi (ista pretpostavka kao _form_trend/_tournament_path)."""
    if not matches:
        return "N/A"
    prev_tid = matches[0].get("tournament_id", "")
    if not prev_tid:
        return "N/A"
    return df.get_tournament_tier(prev_tid) or "N/A"


def _avg_opponent_elo(matches: list, elo_data: dict) -> str:
    """Compute average ELO of last 10 opponents — quality-of-opposition signal.

    ZA REVIZIJU (uoceno 07.08.2026 iz GitHub Actions logova): protivnici bez ELO-a se TIHO
    ISPUSTAJU, a oni koji nedostaju sustavno su SLABIJI igraci — kvalifikanti, challengeri,
    wildcardi kojih nema u `elo_cache` (559 igraca). U logu od 27.07. ima nekoliko desetaka
    `ELO MISS` redaka po jednom runu. Posljedica ide u jednom smjeru: prosjek ispada
    PREVISOK, pa igrac koji je punio omjer protiv slabe konkurencije izgleda kao da je
    pobjedjivao jake. A ovo je bas nas "kvalitetom prilagodjen" signal forme.
    Koliko je to veliko NE ZNAMO jer ne biljezimo koliko je protivnika uslo u prosjek.
    Prijedlog za reviziju: vratiti i broj koristenih protivnika i spremiti ga u
    context_snapshot, pa da se pristranost moze izmjeriti umjesto naslucivati.
    STANJE 08.08.2026 11:35: broj koristenih protivnika se od danas BILJEZI
    (`_avg_opponent_elo_n`, ide u context_snapshot v9). Sama vrijednost je NEPROMIJENJENA —
    prompt dobiva isti string kao i dosad, pa se nijedan pick ne mijenja. Kad se skupi
    uzorak, usporediti WR mecheva gdje je prosjek racunat iz 9-10 protivnika naspram onih
    iz 4-5; ako se razlikuju, pristranost je stvarna i tek onda je treba ispravljati.

    ZA REVIZIJU (08.08.2026 12:30): neovisno o pristranosti, promptu bi uz vrijednost trebao
    ici i BROJ protivnika iz kojeg je izracunata — model danas cita "Avg opponent ELO: 1712"
    jednako uvjerljivo bez obzira dolazi li iz deset protivnika ili iz cetiri. Vidi
    DECISION_INPUTS.md tocku 4; ide u paket s ostalim mjerama pouzdanosti."""
    from agent import data_fetcher as _df
    elos = []
    for m in matches[:10]:
        opp = m.get("opponent", "")
        if not opp:
            continue
        opp_elo = _df.find_player_elo(opp, elo_data).get("elo_overall", 0)
        if opp_elo and opp_elo > 1000:
            elos.append(opp_elo)
    if not elos:
        return "N/A"
    return str(round(sum(elos) / len(elos)))


def _avg_opponent_elo_n(matches: list, elo_data: dict) -> dict:
    """Koliko je protivnika stvarno uslo u `_avg_opponent_elo`, i koliko ih je bilo ukupno.

    Uvedeno 08.08.2026 11:35 — SAMO ZA BILJEZENJE, ne ulazi u prompt. Vidi obrazlozenje
    u `_avg_opponent_elo`: protivnici bez ELO-a se ispustaju, a nedostaju sustavno slabiji,
    pa prosjek ispada previsok. Bez ovog broja se velicina te pristranosti ne moze izmjeriti."""
    from agent import data_fetcher as _df
    total = used = 0
    for m in matches[:10]:
        opp = m.get("opponent", "")
        if not opp:
            continue
        total += 1
        e = _df.find_player_elo(opp, elo_data).get("elo_overall", 0)
        if e and e > 1000:
            used += 1
    return {"used": used, "total": total}


def _is_default_elo(rec: dict) -> bool:
    """Je li ovo PRAVI ELO ili podrazumijevana vrijednost za neprepoznatog igraca?

    ISPRAVAK BILJESKE IZ 07.08.2026 (utvrdjeno 26.08.2026 15:20 kroz test).
    U `_avg_opponent_elo` stoji da se protivnici bez ELO-a "TIHO ISPUSTAJU" i da zbog toga
    prosjek ispada PREVISOK. Provjereno u kodu: `find_player_elo` na promasaj vraca
    `{"elo_overall": 1500, "elo_hard": 1500, "elo_clay": 1500, "elo_grass": 1500}`, dakle
    NE ispusta nego UPISUJE 1500. Kako je tipican ATP protivnik u nasem korpusu oko 1700,
    ucinak ide u SUPROTNOM smjeru od zapisanog — prosjek se vuce PREMA DOLJE, ne prema gore.
    Peti slucaj tihe zadane vrijednosti u ovom projektu (usporedi break lopte, dob, visinu,
    turnir/rundu u harvestu) — samo ovaj put nije None nego uvjerljiv broj.

    `_avg_opponent_elo` se NAMJERNO NE MIJENJA: ta vrijednost ide u prompt i svaka bi
    izmjena promijenila pickove bez ijednog dokaza da je nova bolja. Novi zapis (v16) racuna
    prosjek BEZ podrazumijevanih vrijednosti — tako je i izmjeren nalaz od 26.08.2026 — i uz
    svaki prosjek biljezi koliko ih je bilo, pa se razlika izmedju dva nacina moze izmjeriti
    umjesto naslucivati.
    """
    if not rec:
        return True
    vals = [rec.get(k) for k in ("elo_overall", "elo_hard", "elo_clay", "elo_grass")]
    return all(v == 1500 for v in vals)


def _avg_opponent_elo_lastn(matches: list, elo_data: dict, last_n: int = 5,
                            elo_key: str = "elo_hard") -> dict:
    """Prosjecni ELO zadnjih `last_n` protivnika — SAMO ZA BILJEZENJE (v16, 26.08.2026 15:20).

    ZASTO POSTOJI IAKO VEC IMAMO `_avg_opponent_elo`: postojeca funkcija uzima zadnjih 10
    protivnika i UVIJEK `elo_overall`. Dubinska analiza 26.08.2026 (hard, tezine v18, n=139)
    nasla je da je kvaliteta nedavnih protivnika najjaci nezabiljezeni pre-match signal, i
    da je stabilan po SVIM varijantama koje smo probali (25 od 25 definicija isti smjer,
    medijan razlike -17,1pp): duljine 3/5/10 i pragovi 1600-1800, i na hard i na overall ELO-u.
    Kontinuirana korelacija s pogotkom: +0,236 (n=3) / +0,252 (n=5) / +0,201 (n=10), sve P<0,02.
    Biljezimo zato zadnjih 5 na SURFACE ELO-u (najjaca varijanta) uz broj protivnika koji je
    stvarno usao u prosjek — bez tog broja se pristranost iz `_avg_opponent_elo` (protivnici
    bez ELO-a se tiho ispustaju, a nedostaju sustavno slabiji) ne moze izmjeriti.

    NE ULAZI U PROMPT I NE MIJENJA NIJEDAN PICK. Vidi MODEL_CHANGELOG 26.08.2026 15:20.
    """
    from agent import data_fetcher as _df
    elos, total, defaulted = [], 0, 0
    for m in (matches or [])[:last_n]:
        opp = m.get("opponent", "")
        if not opp:
            continue
        total += 1
        rec = _df.find_player_elo(opp, elo_data) or {}
        if _is_default_elo(rec):
            defaulted += 1
            continue
        e = rec.get(elo_key) or rec.get("elo_overall") or 0
        if e and e > 1000:
            elos.append(e)
    if not elos:
        return {"value": None, "used": 0, "total": total, "defaulted": defaulted}
    return {"value": round(sum(elos) / len(elos), 1), "used": len(elos),
            "total": total, "defaulted": defaulted}


def _form_quality(matches: list, elo_data: dict, last_n: int = 5,
                  elo_key: str = "elo_hard", pivot: float = 1700.0):
    """Forma PONDERIRANA kvalitetom protivnika — SAMO ZA BILJEZENJE (v16, 26.08.2026 15:20).

    `udio pobjeda u zadnjih N` x `(prosjecni ELO tih protivnika - 1700) / 100`

    ZASTO OVAKO, A NE KAO PRAG: prvo mjerenje (26.08.2026 14:01) dalo je prag
    "avg_opp_elo < 1700 -> 41,0%, -19,0pp". Prag je bio nadjen NAKON gledanja rezultata, pa je
    provjeren na 30 definicija (3 duljine x 5 pragova x 2 vrste ELO-a). Prezivio je sve, ali
    provjera je usput pokazala nesto bolje — da prag uopce nije potreban:

        protivnici JACI od medijana  ->  r(forma zadnjih 5, pogodak) = +0,284  (P=0,017, n=70)
                                         forma <60% -> 41,2%  |  forma >=60% -> 75,5%
        protivnici SLABIJI od medijana -> r(forma zadnjih 5, pogodak) = -0,017 (P=0,887, n=69)
                                         forma <60% -> 48,3%  |  forma >=60% -> 52,5%

    Dakle forma nosi informaciju SAMO ako je zaradjena protiv pravih protivnika; protiv slabih
    ne znaci nista. Umnozak to hvata u jednom broju, bez ijedne proizvoljne granice:
        r(kompozit, pogodak) = +0,290, P=0,0005, n=139  — najjaca pojedinacna brojka u analizi
        kvartili: 20,0% (n=10) | 48,3% (n=29) | 60,0% (n=55) | 73,3% (n=45), monotono
    `pivot` 1700 je samo centriranje skale (mijenja predznak, ne poredak), ne prag odluke.

    NE ULAZI U PROMPT I NE MIJENJA NIJEDAN PICK. Ovo je kandidat #1 za v19, ali tek nakon
    prospektivne provjere na US Openu — vidi ocjenjivacku tablicu u MODEL_CHANGELOG.
    """
    hist = (matches or [])[:last_n]
    if len(hist) < 3:
        return None
    wins = sum(1 for m in hist if m.get("won") or m.get("result") == "W")
    q = _avg_opponent_elo_lastn(matches, elo_data, last_n, elo_key)
    if q["value"] is None:
        return None
    return round((wins / len(hist)) * (q["value"] - pivot) / 100.0, 3)


def _count_matches_in_window(matches: list, lo_days: int, hi_days: int,
                             reference_date: str = "") -> int:
    """Broj meceva u prozoru [lo_days, hi_days] PRIJE referentnog datuma.

    Razlikuje se od `_count_matches_last_n_days` u dvome: prozor ima i donju granicu, i
    racuna se od datuma MECA a ne od danas.

    ZASTO DONJA GRANICA OD 3 DANA: nas `match_date` i datum koji vraca API razilaze se u 23%
    slucajeva (izmjereno 22.08.2026 na 256 uparenih meceva, +-2 dana). Prozor koji pocinje
    danas bi zato u dio redaka uvukao SAM MEC koji predvidjamo. Ista brava kao u
    zastiti od curenja u analitickom modulu za povijest (donja granica od 3 dana); naziv
    tog modula se ovdje NAMJERNO ne pise jer test cuva da ne udje u pipeline.

    STATUS NALAZA (26.08.2026 15:20): opterecenje PROTIVNIKA u R16/QF izgledalo je kao jak
    signal (2+ meca u 3-9 dana -> 35,0%, n=20, -24,7pp naspram cijene), ali je PALO na
    provjeri robusnosti: od 12 definicija (3 praga x 4 prozora) samo 6 ide u ocekivanom
    smjeru, raspon -18,3 do +10,2pp, a kontinuirana korelacija unutar R16/QF je
    -0,007 / -0,084 / -0,176 / -0,069 za prozore 3-5 / 3-7 / 3-9 / 3-12 dana (sve P>0,15).
    Kombinacija "2+ u 3-9 dana" bila je najbolja od dvanaest, tj. nadjena gledanjem.
    ZATO SE SAMO BILJEZI, ne koristi. Ono sto JEST dosljedno (11 od 11 definicija) je da u
    RANIM rundama protivnik koji je igrao NIJE problem (+6 do +10pp) — dakle interakcija s
    rundom postoji, ali velicina unutar R16/QF nije stabilna. Premjeriti na US Openu.

    PREMJERENO 06.09.2026 11:20, n=107 (polje `op_matches_3_9d` postoji tek od kraja
    kolovoza, pa je gotovo cijeli uzorak US Open):
        RANE runde (R128-R32)  protivnik 2+ meca: n=43 +2,4pp | 0-1 mec: n=50 +1,4pp
        R16 + QF               n=10  <- I DALJE PREMALO
        SF + F                 n= 4  <- premalo
    Dio nalaza o RANIM rundama POTVRDIO se u smjeru 'nije problem', ali je razlika sada
    +1,0pp umjesto +6 do +10pp — efekt je manji nego sto se cinilo i blizu nule.
    R16/QF ostaje nemjerljiv; stavka OSTAJE OTVORENA do iduceg Grand Slama.
    """
    from utils.helpers import today_zagreb
    try:
        ref = (datetime.date.fromisoformat(str(reference_date)[:10])
               if reference_date else today_zagreb())
    except ValueError:
        ref = today_zagreb()
    n = 0
    for m in matches or []:
        try:
            d = datetime.date.fromisoformat(m.get("date", "")[:10])
        except Exception:
            continue
        delta = (ref - d).days
        if lo_days <= delta <= hi_days:
            n += 1
    return n


def _city_for_weather(tournament_name: str) -> str:
    """Izvlači grad iz naziva turnira za weather API lookup."""
    if not tournament_name:
        return ""
    # Format "French Open - Paris" → "Paris"
    if " - " in tournament_name:
        return tournament_name.split(" - ")[-1].strip()
    # Format "Vicenza Challenger" → "Vicenza", "Little Rock Challenger" → "Little Rock"
    for suffix in [" Challenger", " Open", " Masters", " Cup", " Trophy", " International"]:
        if tournament_name.endswith(suffix):
            return tournament_name[:-len(suffix)].strip()
    return tournament_name.strip()


def _gate_by_screenshot(matches: list, screenshot_today: dict, screenshot_tomorrow: dict) -> list:
    """Screenshot-isključivost. JEDNO pravilo, bez iznimaka:

        meč prolazi ako i samo ako je njegov PAR na screenshotu (danas ∪ sutra);
        ako screenshota nema, ne prolazi ništa.

    PREPISANO 11.08.2026 18:44 nakon incidenta koji je stara verzija propustila.
    Stara je gate aktivirala PO DANU — samo za datum koji ima vlastiti screenshot:

        gate_active = (d == today_str and gate_today) or (d == tomorrow_str and gate_tomorrow) ...

    Dvije rupe koje je to ostavljalo:
      (1) korisnik uploada SAMO "danas" -> `gate_tomorrow` je False -> svaki sutrašnji meč
          prolazi NEPROVJEREN. Dogodilo se 11.08.2026: uploadana su 4 montrealska
          četvrtfinala pod "danas", a listić je izašao s 3 Cincinnati kvalifikacijska meča
          i 1 Montrealom — sve četiri noge s datumom 12.08., dana bez ijednog screenshota.
      (2) nema screenshota uopće -> `return matches` -> prolazi SVE. Tako je run u 15:08
          istog dana analizirao 21 kvalifikacijski meč (21 Claude poziv) na praznoj tablici.

    ZAŠTO PO PARU, A NE PO DANU — korisnikovo objašnjenje 11.08.2026: SuperSport stavlja
    mečeve koji počinju poslije ponoći (01:00, 02:00) pod "DANAS", jer se sutra više ne može
    kladiti na nešto što je odigrano. API takav meč datira SUTRAŠNJIM danom. Provjera po
    datumu bi ga zato promašila; provjera po imenima ga hvata bez obzira na datum.
    Provjereno na stvarnim podacima 11.08.: od 4 uploadana para njih 2 (Menšik/Shelton,
    Merida/Tien) API datira 12.08. — oba ispravno prolaze, dok svih 21 Cincinnati pada.

    Nestali su `gate_today`, `gate_tomorrow`, `always_gated_dates`, usporedba datuma i
    `return matches` fallback — svi su bili zakrpe na simptom, a ne na uzrok.

    NAPOMENA: par sa screenshota koji se ne nađe među dohvaćenim mečevima NIJE nužno greška
    i namjerno se ne prijavljuje kao upozorenje (korisnikova odluka 11.08.2026). Obrnuti smjer
    je češći i benigan: kad je meč jednostran, SuperSport ne ponudi kvotu na obje strane pa
    par uopće ne uđe na screenshot — a takav pick ionako pada na pragu 1,06
    (`ticket_builder`, kombinacija i analysis-only). Ne "popravljati" to.

    Vrijeme početka meča se ovdje NE dira: `find_screenshot_time` traži par po imenima kroz
    sve screenshot dane i izvršava se poslije, pa nijedan sat sa screenshota ne može nestati.
    """
    pool = {**screenshot_today, **screenshot_tomorrow}
    if not pool:
        print("  Screenshot-isključivost: nema nijedne screenshot kvote — "
              "nijedan meč ne ulazi u obradu.")
        return []

    def _in_pool(m: dict) -> bool:
        return bool(df.find_match_odds(m.get("player1", ""), m.get("player2", ""),
                                       {}, screenshot_odds=pool))

    kept, dropped = [], []
    for m in matches:
        (kept if _in_pool(m) else dropped).append(m)

    if dropped:
        tours = sorted({m.get("tournament", "").split(" - ")[0] for m in dropped})
        print(f"  Screenshot-isključivost: izbačeno {len(dropped)} meč(eva) izvan "
              f"screenshota ({', '.join(tours)}):")
        for m in dropped:
            print(f"    - {m.get('date')} {m.get('tournament', '')} "
                  f"{m.get('player1')} vs {m.get('player2')}")
    print(f"  Screenshot-isključivost: zadržano {len(kept)} od {len(pool)} screenshot parova.")
    return kept


# Koliko mečeva mora dijeliti NAJRANIJI termin sutrašnje liste da ju proglasimo
# neobjavljenom. 4+ je korisnikova odluka (14.08.2026 11:02) — prvo je predložio 3+, pa
# podigao za sigurnosnu ogradu prema danima kad raspored za sutra ipak jest objavljen i
# više terena stvarno kreće istovremeno. Puno obrazloženje: vidi poziv u glavnom toku.
_PROVISIONAL_MIN_SAME_START = 4

# Ide u prompt umjesto uvjeta kad raspored za sutra nije objavljen. Namjerno je recenica, a
# ne golo "N/A": model inace prazan podatak zna procitati kao blagi signal.
_PROVISIONAL_WEATHER_NOTE = (
    "Unknown — tomorrow's schedule is not final (the bookmaker lists the whole day at one "
    "placeholder start time, so the real start hour is not known). Weather was deliberately "
    "NOT fetched for this match. Do NOT reason about temperature, humidity, wind, rain or "
    "day/night conditions here, and do not treat this absence as favouring either player."
)


def _detect_provisional_schedule(matches: list, tomorrow_str: str) -> set:
    """Turniri kojima sutrašnja lista nosi placeholder satnicu umjesto objavljenog rasporeda.

    Gleda SAMO mečeve čije vrijeme dolazi iz rubrike "sutra" (`time_screenshot_date`);
    rubrici "danas" se vjeruje uvijek. Vraća skup naziva turnira.
    """
    by_tour: dict = {}
    for m in matches:
        if m.get("time_screenshot_date") != tomorrow_str:
            continue
        su = m.get("start_utc") or ""
        if su:
            by_tour.setdefault(m.get("tournament", ""), []).append(su)
    flagged = set()
    for tour, starts in by_tour.items():
        # Najraniji STVARNI trenutak, ne najmanji sat na ekranu (mečevi iza ponoći).
        if starts.count(min(starts)) >= _PROVISIONAL_MIN_SAME_START:
            flagged.add(tour)
    return flagged


def _apply_manual_rounds(matches: list, screenshot_by_date: dict) -> list:
    """Runda svakog meca = ono sto je korisnik upisao uz par na screenshotu.

    UVEDENO 26.09.2026 17:04, korisnikova odluka. Zamjenjuje SVE dosadasnje nacine
    odredjivanja runde, koji su obrisani iz koda: fiksnu mapu `roundId` -> runda,
    `_infer_rounds` (broj meceva po danu), `_verify_late_rounds` (broj oznaka kroz
    turnir), `_apply_draw_rounds` / `get_tournament_round_map` (ljestvica iz zdrijeba)
    i zastitu u `ticket_builder._is_main_tour` koja je iz runde pogadjala kvalifikacije.
    Povijest pokusaja i zadnji kvar koji je presudio: blok uz `ROUND_CHOICES` u
    `utils/helpers.py`.

    NIKAD NE POGADJA. Par bez upisane runde dobiva prazan string i `round_source`
    "missing"; model tada cita da runda nije upisana (vidi `predictor._round_context`),
    a mec se i dalje analizira. Popis takvih parova ispisuje se glasno, jer je tihi
    izostanak podatka upravo ono sto je ovaj projekt vec deset puta platio.

    Par se trazi po IMENIMA kroz obje rubrike (danas i sutra), bez obzira na datum koji
    mu je dodijelio API — isto pravilo kao `_gate_by_screenshot`.
    """
    missing = []
    for m in matches:
        _, entry = df.find_screenshot_entry(m.get("player1", ""), m.get("player2", ""),
                                            screenshot_by_date, require_time=False)
        code = normalize_round_code((entry or {}).get("round"))
        m["round"] = code
        m["round_source"] = "manual" if code else "missing"
        if not code:
            missing.append(m)
    n_ok = len(matches) - len(missing)
    print(f"  Runda (rucni unos sa screenshota): {n_ok}/{len(matches)} meceva.")
    if missing:
        print(f"  UPOZORENJE runda: {len(missing)} meceva NEMA upisanu rundu — "
              f"upisi je na stranici 'Kvote sa Screenshota' (Vec spremljene kvote):")
        for m in missing:
            print(f"    - {m.get('tournament', '')}: {m.get('player1')} vs {m.get('player2')}")
    return matches


def _extract_player_news(player_name: str, all_news: str) -> str:
    parts = player_name.split()
    surname = parts[-1].lower() if parts else ""
    if not surname or not all_news:
        return ""
    sentences = all_news.split(";")
    relevant = [s.strip() for s in sentences if surname in s.lower()]
    return "; ".join(relevant[:2]) if relevant else ""


def _send_no_ticket_email(date, predictions: list) -> None:
    from utils.email_sender import _send_email
    valid_count = len([p for p in predictions if not p.get("skip_reason")])
    high_conf = len([p for p in predictions if (p.get("confidence") or 0) >= 63])
    body = f"""<html><body>
    <h2>🎾 Tenis Agent — {format_date_hr(date)}</h2>
    <p>Danas nije moguće generirati tiket unutar zadanih parametara.</p>
    <p>Analizirani mečevi: {len(predictions)}<br>
    Valjane analize: {valid_count}<br>
    Visoki confidence (&ge;63%): {high_conf}<br>
    Problem: nije moguće složiti valjanu kombinaciju unutar zadanih granica</p>
    </body></html>"""
    _send_email(f"⚠️ Tenis Agent — Nema tiketa za {format_date_hr(date)}", body)


if __name__ == "__main__":
    main()
