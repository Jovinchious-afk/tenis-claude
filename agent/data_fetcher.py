"""
Dohvat podataka iz:
 - Tennis API - ATP WTA ITF by Matchstat (RapidAPI)
   Host: tennis-api-atp-wta-itf.p.rapidapi.com
   Base: /tennis/v2/
 - The Odds API (bookmaker kvote)
 - Web scraping (vijesti, ozljede, ELO sa Tennis Abstract)
"""
import os
import re
import json
import time
import datetime
import unicodedata
import requests
from bs4 import BeautifulSoup
from typing import Optional
from dotenv import load_dotenv
from utils.helpers import format_date, safe_float, safe_int, TEAM_EVENT_KEYWORDS

load_dotenv()

RAPID_API_KEY = os.environ.get("RAPID_API_KEY", "")
ODDS_API_KEY  = os.environ.get("ODDS_API_KEY", "")
WEATHER_KEY   = os.environ.get("OPENWEATHER_KEY", "")

API_BASE   = "https://tennis-api-atp-wta-itf.p.rapidapi.com/tennis/v2"
ODDS_BASE  = "https://api.the-odds-api.com/v4"

HEADERS = {
    "x-rapidapi-key":  RAPID_API_KEY,
    "x-rapidapi-host": "tennis-api-atp-wta-itf.p.rapidapi.com",
    "Content-Type":    "application/json",
}

# In-process cache: str(tournamentId) → {name, surface, category, city}
_tournament_info_cache: dict = {}

# Cache za tournament records: (player_id, tournament_id) → dict
_tournament_record_cache: dict = {}

# Rate limiter. 26.09.2026 17:04: stari komentar je tvrdio "limit is 100/min" i razmak je
# bio 0,67 s. Zaglavlja odgovora kazu drugo: `x-ratelimit-limit: 3000` (u minuti) i
# `X-RateLimit-Requests-Limit: 75000` (mjesecno). Sam razmak od 0,67 s run nije usporavao,
# jer jedan poziv traje ~1,1 s pa je razmak uvijek vec bio prosao — usporava ga to sto se
# SVE dohvaca jedno za drugim. Zato `run_daily` od danas podatke po igracu dohvaca u vise
# niti (vidi `_prefetch_players`), a razmak je spusten na 0,1 s i zasticen bravom, da niti
# ne pokvare jedna drugoj mjerenje razmaka.
_last_api_call_time: float = 0.0
_MIN_CALL_INTERVAL: float = 0.1
import threading as _threading
_throttle_lock = _threading.Lock()


def _wait_turn() -> None:
    """Razmak medju pozivima, siguran za vise niti."""
    global _last_api_call_time
    with _throttle_lock:
        elapsed = time.time() - _last_api_call_time
        if elapsed < _MIN_CALL_INTERVAL:
            time.sleep(_MIN_CALL_INTERVAL - elapsed)
        _last_api_call_time = time.time()

# Prolazne server-side greške na koje ima smisla ponoviti pokušaj (privremeni blip):
#  405 = "Method Not Allowed" — u praksi kratkotrajni RapidAPI routing blip; endpoint
#        je ispravan i proradi za par sekundi (17.07.2026 jedan takav 405 oborio je
#        cijeli daily run jer je pao na dohvatu mečeva — prvom i kritičnom pozivu).
#  5xx = server preopterećen/pukao/timeout — isto privremeno.
# Trajne greške (401 kriv ključ, 403 kvota, 404 ne postoji) NAMJERNO se ne ponavljaju.
_RETRYABLE_STATUS = {405, 500, 502, 503, 504}
_TRANSIENT_RETRY_WAIT = 3      # sekundi pauze između pokušaja na prolaznu grešku
_MAX_ATTEMPTS = 3


def _get(path: str, params: dict = None, timeout: int = 15) -> Optional[dict]:
    for attempt in range(_MAX_ATTEMPTS):
        _wait_turn()
        try:
            r = requests.get(f"{API_BASE}{path}", params=params, headers=HEADERS, timeout=timeout)
            if r.status_code == 429:
                wait = 62 if attempt == 0 else 120
                print(f"Rate limit [{path}], čekam {wait}s...")
                time.sleep(wait)
                continue
            # Prolazna server-side greška (405/5xx): pauza pa ponovni pokušaj.
            if r.status_code in _RETRYABLE_STATUS and attempt < _MAX_ATTEMPTS - 1:
                print(f"API prolazna greška {r.status_code} [{path}] — pokušaj "
                      f"{attempt + 1}/{_MAX_ATTEMPTS}, čekam {_TRANSIENT_RETRY_WAIT}s...")
                time.sleep(_TRANSIENT_RETRY_WAIT)
                continue
            r.raise_for_status()
            return r.json()
        except requests.exceptions.HTTPError as e:
            # Trajne greške (401/403/404 ili zadnji pokušaj na 405/5xx) — ne ponavljamo.
            print(f"API greška [{path}]: {e}")
            return None
        except requests.exceptions.RequestException as e:
            # Mrežni blip / timeout (ConnectionError, Timeout...) — prolazno, pokušaj ponovno.
            if attempt < _MAX_ATTEMPTS - 1:
                print(f"API mrežna greška [{path}]: {e} — pokušaj "
                      f"{attempt + 1}/{_MAX_ATTEMPTS}, čekam {_TRANSIENT_RETRY_WAIT}s...")
                time.sleep(_TRANSIENT_RETRY_WAIT)
                continue
            print(f"API greška [{path}]: {e}")
            return None
        except Exception as e:
            print(f"API greška [{path}]: {e}")
            return None
    print(f"API greška [{path}]: previše pokušaja, preskačem")
    return None


def _get_external(url: str, params: dict = None, headers: dict = None, timeout: int = 15) -> Optional[dict]:
    try:
        r = requests.get(url, params=params, headers=headers or {}, timeout=timeout)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"HTTP greška [{url}]: {e}")
        return None


# ── Tournament info cache ─────────────────────────────────────────────────────

def _get_tournament_info(tournament_id: str) -> dict:
    """
    Fetch tournament details by ID; cache in-process.
    Returns {name, surface, category, city}.
    Endpoint: GET /atp/tournament/info/{tournamentId}
    Response: {"data": {id, name, court: {name}, tier, country: {name}, ...}}
    """
    tid = str(tournament_id)
    if tid in _tournament_info_cache:
        return _tournament_info_cache[tid]
    data = _get(f"/atp/tournament/info/{tid}")
    info: dict = {"name": "", "surface": "", "category": "", "city": ""}
    if data:
        raw = data.get("data", data.get("result", data))
        t = raw[0] if isinstance(raw, list) and raw else (raw if isinstance(raw, dict) else {})
        court = t.get("court", {}) if isinstance(t.get("court"), dict) else {}
        country = t.get("country", {}) if isinstance(t.get("country"), dict) else {}
        info = {
            "name":     t.get("name", ""),
            "surface":  court.get("name", ""),   # "Clay", "Hard", "Grass", "I.hard"
            "category": t.get("tier", ""),        # "Grand Slam", "ATP Masters 1000", etc.
            "city":     country.get("name", ""),
        }
    _tournament_info_cache[tid] = info
    return info


_player_id_by_name_cache: dict = {}


def get_player_ids_by_name(limit: int = 500) -> dict:
    """Mapa normalizirano_ime → player_id iz ATP ranking liste (top {limit}).

    Zašto (A1, 26.07.2026): evening update gradi ID-eve iz fixtures feeda zadnjih 8 dana.
    Kad turnir NESTANE iz feeda (Generali Open Kitzbühel, 25.07.2026), igrači nemaju ID pa
    se rezultat nikad ne razriješi — Bublik-Halys je tako ostao neriješen dok su Estoril
    mečevi istog dana prošli. Ranking lista je neovisan izvor koji pokriva sve main-tour
    igrače na koje ikad tipujemo. Cache: jedan dohvat po procesu."""
    if _player_id_by_name_cache:
        return _player_id_by_name_cache
    pages = (limit + 99) // 100
    for page in range(1, pages + 1):
        data = _get("/atp/ranking/singles", params={"pageSize": 100, "pageNo": page})
        entries = (data or {}).get("data") or []
        if not entries:
            break
        for e in entries:
            p = e.get("player", {}) if isinstance(e.get("player"), dict) else {}
            name, pid = p.get("name", ""), p.get("id")
            if name and pid:
                _player_id_by_name_cache[_norm_key(name)] = str(pid)
    return _player_id_by_name_cache


def _norm_key(s: str) -> str:
    """Normalizirani ključ imena (bez dijakritika, lowercase, single-space)."""
    return " ".join(_strip_diacritics(s or "").lower().strip().split())


def find_player_id(name: str) -> str:
    """Player ID po imenu iz ranking mape — egzaktno pa fuzzy (_name_match). '' ako nema."""
    if not name:
        return ""
    ids = get_player_ids_by_name()
    key = _norm_key(name)
    if key in ids:
        return ids[key]
    for k, pid in ids.items():
        if _name_match(name, k):
            return pid
    return ""


def get_tournament_tier(tournament_id: str) -> str:
    """Public wrapper oko _get_tournament_info — vraća samo tier ("ATP 250", "Grand Slam"...),
    cache-irano. Koristi se za bilježenje razine igračevog PRETHODNOG turnira (context_snapshot,
    korisnikov prijedlog 2026-07-18 točka 7 — umor/motivacija nakon velikog turnira)."""
    if not tournament_id:
        return ""
    return _get_tournament_info(tournament_id).get("category", "")


# ── RUNDA SE VISE NE ODREDJUJE IZ API-JA (26.09.2026 17:04) ─────────────────────
# Ovdje su stajali `_ROUND_ID_MAP`, `_round_from_id`, `_fit_ladder`,
# `get_tournament_round_map` i `resolve_round`. Obrisani su na korisnikov zahtjev:
# runda se od danas upisuje rucno uz svaki par na screenshotu i cita u
# `run_daily._apply_manual_rounds`. Povijest pokusaja: blok uz `ROUND_CHOICES` u
# `utils/helpers.py`.
#
# STO JE OSTALO I ZASTO: `_label_draw_rounds` nize oznacava runde PROSLIH SEZONA
# (F/SF/QF/R16) po poziciji od kraja zdrijeba, za povijest na turniru. To nije
# odredjivanje runde meca koji analiziramo, nego citanje zavrsenog zdrijeba, i
# hrani nas najjaci izmjereni prediktor — zato nije diran.


# ── Fixtures / Mečevi ─────────────────────────────────────────────────────────

def get_matches_for_date(date: datetime.date) -> list:
    """
    Vraća sve mečeve za dati datum.
    Endpoint: GET /atp/fixtures/{YYYY-MM-DD}  (paginiran — hasNextPage)
    Response: {"data": [...], "hasNextPage": bool}
    Filtrira samo muške ATP singles.
    """
    date_str = format_date(date)

    # Collect all fixture entries (paginated, deduplicate by match id)
    all_entries = []
    seen_ids: set = set()
    page = 1
    while page <= 25:
        params = {"pageNo": page} if page > 1 else None
        data = _get(f"/atp/fixtures/{date_str}", params=params)
        if not data:
            break
        entries = data.get("data", [])
        if not isinstance(entries, list) or not entries:
            break
        new_count = 0
        for e in entries:
            eid = str(e.get("id", ""))
            if eid and eid not in seen_ids:
                seen_ids.add(eid)
                all_entries.append(e)
                new_count += 1
        if not data.get("hasNextPage", False) or new_count == 0:
            break
        page += 1

    # Batch-fetch tournament info for all unique tournament IDs
    unique_tids = {str(g.get("tournamentId", "")) for g in all_entries if g.get("tournamentId")}
    for tid in unique_tids:
        _get_tournament_info(tid)  # populates cache

    matches = []
    for g in all_entries:
        p1 = g.get("player1") or {}
        p2 = g.get("player2") or {}
        player1_name = p1.get("name", "")
        player2_name = p2.get("name", "")
        if not player1_name or not player2_name:
            continue

        # Isključi doubles (player name sadrži "/" npr. "Smith/Jones")
        if "/" in player1_name or "/" in player2_name:
            continue

        tournament_id = str(g.get("tournamentId", ""))
        tourn_info    = _tournament_info_cache.get(tournament_id, {})
        tourn_name    = tourn_info.get("name", "") or f"Tournament {tournament_id}"
        tier          = tourn_info.get("category", "")

        # Isključi WTA, doubles, Futures
        combined = f"{tourn_name} {tier}".upper()
        if any(kw in combined for kw in ["WTA", "DOUBLES", "WOMEN", "GIRLS", "ITF WOMEN", "FUTURE"]):
            continue

        surface = _normalize_surface(tourn_info.get("surface", ""), tourn_name)

        matches.append({
            "external_id":   str(g.get("id", "")),
            "player1":       player1_name,
            "player2":       player2_name,
            "player1_id":    str(g.get("player1Id", p1.get("id", ""))),
            "player2_id":    str(g.get("player2Id", p2.get("id", ""))),
            "tournament":    tourn_name,
            "tournament_id": tournament_id,
            "surface":       surface,
            # Runda NAMJERNO nije ovdje (26.09.2026) — postavlja je
            # `run_daily._apply_manual_rounds` iz korisnikova unosa na screenshotu.
            "round":         "",
            "date":          date_str,
            "time":          str(g.get("timeGame", "") or ""),
            # Puni UTC timestamp početka meča. `timeGame` je UVIJEK null (provjereno
            # 31.07.2026), pa je "time" gore prazan otkad postoji — pravi izvor sata je
            # ovo polje, koje local_match_time pretvara u lokalno vrijeme turnira.
            "start_utc":     str(g.get("date", "") or ""),
            "winner_id":     str(g.get("match_winner") or g.get("winnerId") or ""),
            "status":        ("finished" if (g.get("match_winner") or g.get("winnerId")) and not g.get("live")
                              else "live" if g.get("live") else "scheduled"),
            "score":         "",
            "level":         _get_tournament_level(tourn_name, tier),
            "seed1":         str(g.get("seed1", "") or ""),
            "seed2":         str(g.get("seed2", "") or ""),
        })

    return matches


_past_matches_page_cache: dict = {}


def get_past_matches_page(player_id: str, page: int = 1) -> tuple:
    """Jedna stranica `/atp/player/past-matches/{id}` (100 meceva): (lista, ima_li_jos).

    Kesirano po (igrac, stranica) u procesu (26.09.2026 17:04). Prvu stranicu vec vuce
    `get_recent_form`; `agent/player_context` iz iste stranice racuna sezonski omjer i
    omjer po ruci protivnika, pa bez keša isti poziv bi isao dvaput za svakog igraca."""
    key = (str(player_id), int(page))
    if key in _past_matches_page_cache:
        return _past_matches_page_cache[key]
    data = _get(f"/atp/player/past-matches/{player_id}",
                params=({"pageNo": page} if page > 1 else None))
    if data is None:
        # NEUSPJEH != PRAZNO (26.09.2026): vraca se None i NE kesira, da se ne procita kao
        # "igrac nema meceva" (sezona 0-0, nijedan mec protiv ljevaka). `get_recent_form`
        # ga i dalje tretira kao prazno, kao i prije; `player_context` ga tretira kao gresku.
        return None, False
    raw = data.get("data", data.get("result", data))
    games = raw if isinstance(raw, list) else []
    out = (games, bool(data.get("hasNextPage")))
    _past_matches_page_cache[key] = out
    return out


def get_recent_form(player_id: str, n: int = 10) -> dict:
    """
    Endpoint: GET /atp/player/past-matches/{player_id}
    Zadnjih N mečeva igrača.

    Vraća dvije liste (14.12.2026 10:27, ispravak nakon neovisnog QA-a):
      "matches"     — FORMA: prvih N mečeva BEZ ekipnih natjecanja (Davis Cup, United Cup...).
                      Iz nje se računaju omjer, trend, kvaliteta forme, put na turniru.
      "matches_all" — prvih N BILO KOJIH mečeva, ekipni uključeni (kao prije 13.12.2026).
                      Iz nje se računaju ODMOR i OPTEREĆENJE (dani odmora, mečevi i setovi u 7
                      dana, zadnji meč) — Davis Cup umara jednako kao turnir — i iz nje se
                      TRAŽI određeni meč (večernji rezultati, backfill statistike).
    """
    if not player_id:
        return {"wins": 0, "losses": 0, "matches": [], "matches_all": []}
    games, _ = get_past_matches_page(player_id, 1)
    if not games:
        return {"wins": 0, "losses": 0, "matches": [], "matches_all": []}

    pid_str = str(player_id)

    def _parse(g):
        p1     = g.get("player1") or {}
        p2     = g.get("player2") or {}
        p1_id  = str(g.get("player1Id", p1.get("id", "")))
        p2_id  = str(g.get("player2Id", p2.get("id", "")))
        winner_id = str(g.get("match_winner", g.get("winnerId", g.get("winner_id", ""))) or "")
        is_p1  = p1_id == pid_str
        won    = (is_p1 and winner_id == p1_id) or (not is_p1 and winner_id == p2_id)
        opp    = p2.get("name", "") if is_p1 else p1.get("name", "")
        tid = str(g.get("tournamentId", ""))

        # Extract sets played — use direct field or count from score string
        sets_played = safe_int(g.get("sets") or g.get("totalSets") or g.get("setsPlayed"))
        if not sets_played:
            score_str = str(g.get("score") or g.get("result") or g.get("matchScore") or "")
            if score_str:
                # Count sets from score like "6-4 7-5" or "6-4 4-6 7-5"
                sets_played = len([s for s in score_str.split() if "-" in s and len(s) <= 5])
        if not sets_played:
            sets_played = 0

        return {
            "date":       str(g.get("date", ""))[:10],
            "won":        won,
            "finished":   bool(winner_id),   # False = live/neodigran (nema pobjednika)
            "opponent":   opp,
            "tournament_id": tid,
            "surface":    "",
            "sets_played": sets_played,
            "score":      str(g.get("score") or g.get("result") or ""),
        }

    # 13.12.2026 20:43 (korisnikova odluka, revizija 13.12.): ekipna natjecanja (Davis Cup, United Cup...,
    # `tournament.rankId` 5 ili ime iz TEAM_EVENT_KEYWORDS) NE ulaze u formu. Uzima se prvih N mečeva
    # BEZ njih (prije: prvih N bilo kojih).
    def _team(g):
        t = g.get("tournament") or {}
        return (str(t.get("rankId")) == "5"
                or any(k in str(t.get("name") or "").lower() for k in TEAM_EVENT_KEYWORDS))

    result_matches = [_parse(g) for g in [g for g in games if not _team(g)][:n]]
    all_matches = [_parse(g) for g in games[:n]]
    wins = sum(1 for m in result_matches if m["won"])
    losses = len(result_matches) - wins
    return {"wins": wins, "losses": losses, "matches": result_matches, "matches_all": all_matches}


def get_h2h(player1_id: str, player2_id: str) -> dict:
    """
    Endpoint: GET /atp/fixtures/h2h/{player1_id}/{player2_id}
    """
    if not player1_id or not player2_id:
        return {"total": 0, "p1_wins": 0, "p2_wins": 0, "clay": {}, "hard": {}, "grass": {}}
    data = _get(f"/atp/fixtures/h2h/{player1_id}/{player2_id}")
    if not data:
        return {"total": 0, "p1_wins": 0, "p2_wins": 0, "clay": {}, "hard": {}, "grass": {}}

    raw = data.get("data", data.get("result", data))
    games = raw if isinstance(raw, list) else []
    total = len(games)
    p1_wins, p2_wins = 0, 0
    by_surface = {"clay": [0, 0], "hard": [0, 0], "grass": [0, 0]}
    for g in games:
        winner_id = str(g.get("match_winner", g.get("winnerId", g.get("winner_id", ""))) or "")
        tid = str(g.get("tournamentId", ""))
        tourn_info  = _get_tournament_info(tid) if tid else {}
        surface_raw = tourn_info.get("surface", "")
        surface = _normalize_surface(surface_raw, tourn_info.get("name", "")).lower()
        if winner_id == str(player1_id):
            p1_wins += 1
            if surface in by_surface:
                by_surface[surface][0] += 1
        elif winner_id == str(player2_id):
            p2_wins += 1
            if surface in by_surface:
                by_surface[surface][1] += 1

    return {
        "total":   total,
        "p1_wins": p1_wins,
        "p2_wins": p2_wins,
        "clay":  {"p1_wins": by_surface["clay"][0],  "p2_wins": by_surface["clay"][1]},
        "hard":  {"p1_wins": by_surface["hard"][0],  "p2_wins": by_surface["hard"][1]},
        "grass": {"p1_wins": by_surface["grass"][0], "p2_wins": by_surface["grass"][1]},
    }


def get_h2h_stats(player1_id: str, player2_id: str) -> dict:
    """
    Endpoint: GET /atp/h2h/stats/{player1_id}/{player2_id}
    Vraća bogate H2H statistike: tiebreak %, deciding set %, BO3/BO5 record.
    Format: {"p1": {tb_won, tb_total, tb_pct, ds_won, ds_total, ds_pct, bo3_won, ...}, "p2": {...}}
    """
    if not player1_id or not player2_id:
        return {}
    data = _get(f"/atp/h2h/stats/{player1_id}/{player2_id}")
    if not data:
        return {}
    raw = data.get("data", {})
    if not raw or raw.get("error"):
        return {}
    p1s = raw.get("player1Stats", {}) or {}
    p2s = raw.get("player2Stats", {}) or {}
    if not p1s and not p2s:
        return {}

    def _s(d, k):
        v = d.get(k)
        return v if v is not None else 0

    return {
        "p1": {
            "tb_won":    _s(p1s, "tiebreakWon"),
            "tb_total":  _s(p1s, "tiebreakCount"),
            "tb_pct":    _s(p1s, "totalTBWinPercentage"),
            "ds_won":    _s(p1s, "decidingSetWin"),
            "ds_total":  _s(p1s, "decidingSetCount"),
            "ds_pct":    _s(p1s, "decidingSetWinPercentage"),
            "bo3_won":   _s(p1s, "bestOfThreeWon"),
            "bo3_total": _s(p1s, "bestOfThreeCount"),
            "bo5_won":   _s(p1s, "bestOfFiveWon"),
            "bo5_total": _s(p1s, "bestOfFiveCount"),
        },
        "p2": {
            "tb_won":    _s(p2s, "tiebreakWon"),
            "tb_total":  _s(p2s, "tiebreakCount"),
            "tb_pct":    _s(p2s, "totalTBWinPercentage"),
            "ds_won":    _s(p2s, "decidingSetWin"),
            "ds_total":  _s(p2s, "decidingSetCount"),
            "ds_pct":    _s(p2s, "decidingSetWinPercentage"),
            "bo3_won":   _s(p2s, "bestOfThreeWon"),
            "bo3_total": _s(p2s, "bestOfThreeCount"),
            "bo5_won":   _s(p2s, "bestOfFiveWon"),
            "bo5_total": _s(p2s, "bestOfFiveCount"),
        },
    }


def _get_age(p: dict) -> int:
    """Extract age from API response. Tries direct age field first,
    then calculates from dateOfBirth if age is missing.

    POPRAVLJEN BUG (15.08.2026 09:19): dob je bila `None` u SVIH 320 redaka
    `analyzed_matches` otkad polje postoji, pa je u promptu doslovno pisalo "Age: N/A" za
    svaki meč koji smo ikad analizirali. Uzrok: ovaj endpoint (`/atp/player/profile/{id}`)
    vraca datum rodjenja pod kljucem **`birthday`**, a ovdje su se trazili samo
    `dateOfBirth`/`dob`/`birthDate`/`born` — nijedan ne postoji u odgovoru. Provjereno na
    stvarnom odgovoru za Nakashimu: `birthday='2001-08-03T00:00:00.000Z'`.
    Ista vrsta tihe greske kao kod break lopti (07.08.) — kriv naziv kljuca, `None` od
    prvog dana, bez ijedne poruke o gresci.

    NAPOMENA O `hand`: ista provjera pokazala je da profil NEMA polje o ruci kojom igrac
    igra (ni `hand`, ni `plays`, ni `playingHand`), pa je `p1_hand` prazan string u svih
    114 zapisa. To se ovdje NE moze popraviti — treba drugi izvor.
    """
    age = safe_int(p.get("age") or p.get("playerAge") or p.get("currentAge"))
    if age and 14 <= age <= 45:
        return age
    # Try calculating from date of birth
    dob_raw = (p.get("birthday") or p.get("dateOfBirth") or p.get("dob") or
               p.get("birthDate") or p.get("born") or "")
    if dob_raw:
        try:
            import datetime as _dt
            dob_str = str(dob_raw)[:10]  # take YYYY-MM-DD part
            dob = _dt.date.fromisoformat(dob_str)
            today = _dt.date.today()
            return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        except Exception:
            pass
    return None


_player_info_cache: dict = {}
_player_stats_cache: dict = {}
_surface_summary_cache: dict = {}


def get_player_info(player_id: str) -> dict:
    """
    Endpoint: GET /atp/player/profile/{player_id}

    Kesirano po igracu u procesu (26.09.2026): `run_daily` podatke po igracu dohvaca
    unaprijed u vise niti, pa ih glavna petlja cita iz keša. Kesiraju se samo uspjesni
    odgovori — neuspjeh se u istom runu smije pokusati ponovno.
    """
    if not player_id:
        return {}
    if str(player_id) in _player_info_cache:
        return _player_info_cache[str(player_id)]
    data = _get(f"/atp/player/profile/{player_id}")
    if not data:
        return {}
    # Response: {"data": {...}} or {"data": [...]}
    raw = data.get("data", data.get("result", data))
    p = raw[0] if isinstance(raw, list) and raw else (raw if isinstance(raw, dict) else {})

    ranking_data = p.get("rankings", {}) if isinstance(p.get("rankings"), dict) else {}

    # ── OSMI TIHI NULL KLJUC, ZATVOREN 13.09.2026 10:44 ─────────────────────────
    # `p.get("height")` i `p.get("heightCm")` su None za SVAKOG igraca — provjereno na
    # 10 od 10 (Alcaraz, Sinner, Djokovic, Rune, Bublik, Mpetshi Perricard, Diallo,
    # Korda, Shelton, Zverev). Ovo polje je vracalo prazan string OD PRVOG DANA, a
    # `weight` i `plays` ovdje uopce nisu ni postojali kao kljucevi.
    #
    # Podatak je cijelo vrijeme bio jedan nivo dublje, u `data.information`:
    #     information.height = '183'   information.weight = '74'
    #     information.plays  = 'Right-Handed, Two-Handed Backhand'
    #
    # Taj put je otkriven jos 22.08.2026 (vidi `scripts/import_scouting.py`), ali je
    # iskoristen SAMO da se rucno popuni Excel — nikad nije spojen u pipeline. Zato je
    # 18 od 150 igraca u `player_scouting` ostalo bez visine/tezine/ruke, medju njima
    # Alcaraz, Sinner, Djokovic, Rune, Bublik, Mpetshi Perricard i Diallo. Model je za
    # njih citao "Build: N/A" iako je podatak bio besplatno dostupan u pozivu koji smo
    # ionako vec radili.
    #
    # PRAVILO KOJE SE OVDJE PONOVNO POTVRDILO: kad je polje prazno u ~100% redaka, prvo
    # ispisi SIROVE kljuceve odgovora. Nikad ne zakljucuj da izvor nema podatak.
    info = p.get("information") if isinstance(p.get("information"), dict) else {}

    out = {
        "id":             player_id,
        "name":           p.get("name", "") or p.get("player_name", "") or p.get("fullName", ""),
        "nationality":    (p.get("country", {}).get("acronym", "") if isinstance(p.get("country"), dict)
                          else p.get("nationality", "") or p.get("countryAcr", "")),
        "ranking":        safe_int(ranking_data.get("singles_rank") or ranking_data.get("singlesRank")
                                   or p.get("ranking") or p.get("atp_rank") or p.get("currentRank")),
        "ranking_points": safe_int(ranking_data.get("singles_points") or ranking_data.get("singlesPoints")
                                   or p.get("ranking_points") or p.get("rankingPoints")),
        "age":            _get_age(p),
        "height":         str(info.get("height", "") or p.get("height", "") or p.get("heightCm", "")),
        # Nova tri polja (13.09.2026 10:44) — sluze `predictor._format_build` kao izvor
        # kad scouting redak nema visinu. Imena su namjerno ista kao stupci u
        # `player_scouting` da se dva izvora mogu spojiti bez prevodjenja.
        "height_cm":      safe_int(info.get("height")),
        "weight_kg":      safe_int(info.get("weight")),
        "plays":          str(info.get("plays", "") or ""),
        "hand":           (str(info.get("plays", "")).split(",")[0].strip()
                           or p.get("hand", "") or p.get("plays", "") or p.get("playingHand", "")),
    }
    _player_info_cache[str(player_id)] = out
    return out


def get_player_stats(player_id: str) -> dict:
    """
    Endpoint: GET /atp/player/match-stats/{player_id}
    """
    if not player_id:
        return {}
    if str(player_id) in _player_stats_cache:
        return _player_stats_cache[str(player_id)]
    data = _get(f"/atp/player/match-stats/{player_id}")
    if not data:
        return {}
    # Response: {"data": {"serviceStats":{...}, "rtnStats":{...}, "breakPointsServeStats":{...}, "breakPointsRtnStats":{...}}}
    raw = data.get("data", data.get("result", data))
    s = raw[0] if isinstance(raw, list) and raw else (raw if isinstance(raw, dict) else {})

    svc  = s.get("serviceStats", {}) or {}
    rtn  = s.get("rtnStats", {})     or {}
    bps  = s.get("breakPointsServeStats", {}) or {}
    bpr  = s.get("breakPointsRtnStats", {})   or {}

    def _pct(num, den):
        n, d = safe_float(num), safe_float(den)
        return round(n / d * 100, 1) if d and d > 0 else None

    fs_in   = safe_float(svc.get("firstServeGm"))
    fs_of   = safe_float(svc.get("firstServeOfGm"))
    w1s     = safe_float(svc.get("winningOnFirstServeGm"))
    ss_of   = safe_float(svc.get("winningOnSecondServeOfGm"))
    w2s     = safe_float(svc.get("winningOnSecondServeGm"))
    ace_tot = safe_float(svc.get("acesGm"))
    df_tot  = safe_float(svc.get("doubleFaultsGm"))

    # Return: rtnStats tracks opponent's serve; Sinner return_won = 1 - opp_1st_won%
    opp_fs_in = safe_float(rtn.get("firstServeGm"))
    opp_w1s   = safe_float(rtn.get("winningOnFirstServeGm"))
    opp_ss_of = safe_float(rtn.get("winningOnSecondServeOfGm"))
    opp_w2s   = safe_float(rtn.get("winningOnSecondServeGm"))

    ret_won_1st  = _pct(opp_fs_in - (opp_w1s or 0), opp_fs_in) if opp_fs_in else None
    ret_won_2nd  = _pct(opp_ss_of - (opp_w2s or 0), opp_ss_of) if opp_ss_of else None
    ret_pct = round((((ret_won_1st or 0) + (ret_won_2nd or 0)) / 2), 1) if ret_won_1st else None

    # POZNATA PRISTRANOST (utvrdjeno 07.08.2026, NIJE popravljeno — vidi zasto ispod).
    # `ret_pct` gore je NEPONDERIRANI prosjek povrata na 1. i 2. servis. Prvi servis nosi
    # ~60% svih return-poena, a povrat je ondje bitno tezi (~31% naspram ~51% na drugom),
    # pa prosjek bez pondera sustavno PRECJENJUJE povrat. Izmjereno na 14 igraca iz naseg
    # korpusa: +2,33pp u prosjeku, raspon +2,0 do +2,7, i UVIJEK u istom smjeru.
    # Zasto to nije sitnica: pravilo 13 (SERVE-DOMINANT OPPONENT CAP) ima pragove na 40%,
    # "unutar 1pp od 42%", 43-45% i 45%+ — dakle korake od 1pp na velicini koja je pomaknuta
    # za 2,3pp. Rulu je 02.08. dodan "sliding threshold" bas zato sto se "defused by a hair
    # in THREE straight losses"; dokumentirani primjer u pravilu je "De Minaur 42.5%", a
    # njegov stvarni ponderirani povrat je 40,3%.
    # ZASTO NIJE POPRAVLJENO ODMAH: pragovi pravila 13 empirijski su ugadjani PROTIV ove
    # pristrane vrijednosti. Ispravak broja bez ponovnog ugadjanja pragova pomaknuo bi
    # ponasanje u neizmjerenom smjeru, a model je zamrznut. Tocna vrijednost se od danas
    # BILJEZI (`return_points_won_weighted`) da se razlika moze izmjeriti prije odluke.
    ret_pct_weighted = None
    if opp_fs_in and opp_ss_of:
        _ret_won = (opp_fs_in - (opp_w1s or 0)) + (opp_ss_of - (opp_w2s or 0))
        ret_pct_weighted = round(_ret_won / (opp_fs_in + opp_ss_of) * 100, 1)

    # NAZIVI POLJA BILI SU KRIVI OD POCETKA (utvrdjeno 07.08.2026). Kod je trazio
    # `breakPointOf` / `breakPointSave` / `breakPoint`, a API vraca `breakPointFacedGm` /
    # `breakPointSavedGm` / `breakPointChanceGm` / `breakPointWonGm`. `.get()` na nepostojeci
    # kljuc vraca None bez ijedne greske, pa su `break_points_saved` i `break_points_converted`
    # UVIJEK bili None — a prompt ih ispisuje ("BP saved: {p1_bp_saved} | BP converted:
    # {p1_break_conv}"), dakle model je od prvog dana citao "BP saved: None | BP converted: None".
    # Zasto je to skupo: analiza Montreala (07.08.) pokazala je da break lopte odlucuju mec —
    # tko napravi vise breakova od protivnika ide 14W-1L, tko manje 1W-12L — a nas pick u
    # porazima prima 8,8 break lopti naspram 5,5 u pobjedama (p=0,028). Jedina varijabla koja
    # razdvaja pobjede od poraza bila je jedina koju model nije vidio.
    # Stari nazivi zadrzani u komentaru da se pri sljedecoj promjeni API-ja zna sto je bilo.
    bp_faced  = safe_float(bps.get("breakPointFacedGm"))
    bp_saved  = safe_float(bps.get("breakPointSavedGm"))
    bp_opp    = safe_float(bpr.get("breakPointChanceGm"))
    bp_conv   = safe_float(bpr.get("breakPointWonGm"))

    # Total serve points = first serve attempts (fs_of) = all service points played
    total_serve_pts = safe_float(fs_of) or 1
    total_serve_won = (safe_float(w1s) or 0) + (safe_float(w2s) or 0)
    serve_pts_won_pct = round(total_serve_won / total_serve_pts * 100, 1) if total_serve_pts > 1 else None

    # Hold% proxy: derived from service points won % (high correlation)
    # True hold% requires service games won data which API doesn't expose directly
    # Proxy formula: calibrated from ATP tour data (serve pts won 65%→~90% hold)
    #
    # POTVRDJENO 07.08.2026 pregledom sirovog odgovora: API doista NE daje broj gem-ova na
    # servisu. Dostupno je samo `firstServeOfGm` (poeni), pa se pravi hold% ne moze izracunati.
    # OGRADA NA OVAJ PROXY: mnozitelj 1,9 znaci da prompt vidi razliku gotovo DVOSTRUKO vecu
    # nego sto jest. Pragovi u pravilima izrazeni su na toj napuhanoj skali, pa stvarno znace:
    #   "hold gap >= 3pp" (pravilo 16) -> 1,58pp razlike u poenima na servisu
    #   "hold gap >= 5pp je odlucujuci" -> 2,63pp
    #   "protivnik drzi >= 82%" (pravilo 13) -> 64,2% poena na servisu
    # Izmjereno na 58 igracevih nastupa u Montrealu: prosjek 62,5%, SD 7,9pp. Pravila dakle
    # razlucuju na razlikama tri do pet puta manjima od sluma unutar jednog meca.
    #
    # ZA REVIZIJU (08.08.2026 12:30): uz vrijednost bi promptu trebalo dolaziti i koliko je
    # ona pouzdana. Model cita "Hold % (est.): 82,4%" kao cinjenicu, bez ikakve naznake da je
    # to procjena s rasponom od ~8pp. Hipoteza je da je to isti korijen kao obrnuta
    # kalibracija iznad 61% (deklarirano 65-67% -> stvarnih 52,2%, n=23): model je siguran
    # jer mu nista ne govori koliko bi trebao biti nesiguran. Vidi DECISION_INPUTS.md
    # tocku 4; ide u isti paket kao ispravak povrata i prag 63%, ne zasebno.
    hold_pct = None
    if serve_pts_won_pct:
        # Linear approximation: 60%=75hold, 65%=85hold, 70%=93hold, 75%=97hold
        hold_pct = round(min(99, max(50, (serve_pts_won_pct - 50) * 1.9 + 55)), 1)

    # Alternativna procjena hold% iz STVARNO IZGUBLJENIH BREAKOVA (07.08.2026, samo se
    # biljezi — ne ide u prompt i ne mijenja nijedan pick). Izgubljeni breakovi su
    # `breakPointFacedGm - breakPointSavedGm`, sto je tocno ono sto hold% mjeri; jedina
    # pretpostavka je broj gem-ova, procijenjen iz poena na servisu uz ~6,5 poena po gemu
    # (ATP prosjek). To je bitno manje osjetljivo od linearnog mnozitelja 1,9 iznad.
    # Na 14 provjerenih igraca linearni proxy stoji +1,63pp iznad ove procjene (raspon
    # +0,3 do +2,5). Skuplja se da se prije revizije zna koja procjena bolje predvidja.
    hold_pct_from_bp = None
    if total_serve_pts > 100 and bp_faced is not None and bp_saved is not None:
        _games = total_serve_pts / 6.5
        _breaks = max(0.0, bp_faced - bp_saved)
        if _games > 0:
            hold_pct_from_bp = round(min(99.0, max(30.0, (1 - _breaks / _games) * 100)), 1)

    # Break% proxy: return points won is best available signal
    # True break% = return games won / return games played (not in API)
    break_pct = ret_pct  # return points won % is the cleanest proxy

    games = total_serve_pts

    out = {
        "aces_per_game":           round(ace_tot / games * 100, 2) if ace_tot and games else None,
        "double_faults_per_game":  round(df_tot  / games * 100, 2) if df_tot  and games else None,
        "first_serve_pct":         _pct(fs_in, fs_of),
        "first_serve_points_won":  _pct(w1s, fs_in),
        "second_serve_points_won": _pct(w2s, ss_of),
        "serve_points_won":        serve_pts_won_pct,
        "hold_pct":                hold_pct,
        "break_points_saved":      _pct(bp_saved, bp_faced),
        "break_points_converted":  _pct(bp_conv, bp_opp),
        "break_points_faced":      bp_faced,
        "break_points_chances":    bp_opp,
        "return_points_won":       ret_pct,
        # Ispravno ponderirani povrat (07.08.2026) — SAMO ZA BILJEZENJE. `return_points_won`
        # iznad ostaje nepromijenjen jer ga cita prompt, a pragovi pravila 13 ugadjani su
        # protiv njega. Vidi obrazlozenje kod izracuna.
        "return_points_won_weighted": ret_pct_weighted,
        "hold_pct_from_bp":        hold_pct_from_bp,
        "break_pct":               break_pct,
    }
    _player_stats_cache[str(player_id)] = out
    return out


def get_atp_rankings(limit: int = 200) -> dict:
    """
    Endpoint: GET /atp/ranking/singles?pageSize={limit}
    """
    pages_needed = (limit + 99) // 100
    rankings = {}
    for page in range(1, pages_needed + 1):
        data = _get("/atp/ranking/singles", params={"pageSize": 100, "pageNo": page})
        if not data:
            break
        raw = data.get("data", data.get("result", data))
        entries = raw if isinstance(raw, list) else []
        if not entries:
            break
        for entry in entries:
            player = entry.get("player", {}) if isinstance(entry.get("player"), dict) else {}
            name = (player.get("name", "") or player.get("player_name", "")
                    or entry.get("player_name", "") or entry.get("name", ""))
            rank = safe_int(entry.get("ranking") or entry.get("rank")
                            or entry.get("position") or entry.get("rankNo"))
            if name:
                rankings[name] = rank
        if len(rankings) >= limit:
            break
    return dict(list(rankings.items())[:limit])


# ── The Odds API ──────────────────────────────────────────────────────────────

def get_tennis_odds(match_names: list) -> dict:
    """Dohvat ATP kvota s The Odds API."""
    if not ODDS_API_KEY:
        return {}
    sports_data = _get_external(f"{ODDS_BASE}/sports", params={"apiKey": ODDS_API_KEY, "all": "true"})
    if not sports_data or not isinstance(sports_data, list):
        return {}
    tennis_sports = [s["key"] for s in sports_data
                     if isinstance(s, dict) and "tennis" in s.get("key", "") and s.get("active", False)]
    all_odds = {}
    for sport_key in tennis_sports[:10]:
        data = _get_external(
            f"{ODDS_BASE}/sports/{sport_key}/odds",
            params={"apiKey": ODDS_API_KEY, "regions": "eu", "markets": "h2h", "oddsFormat": "decimal"}
        )
        if not data or not isinstance(data, list):
            continue
        for event in data:
            home, away = event.get("home_team", ""), event.get("away_team", "")
            best_h, best_a = 1.01, 1.01
            for bm in event.get("bookmakers", []):
                for market in bm.get("markets", []):
                    if market.get("key") != "h2h":
                        continue
                    for outcome in market.get("outcomes", []):
                        if outcome["name"] == home:
                            best_h = max(best_h, safe_float(outcome.get("price", 1.01)))
                        elif outcome["name"] == away:
                            best_a = max(best_a, safe_float(outcome.get("price", 1.01)))
            all_odds[f"{home}|{away}"] = {"p1_odds": best_h, "p2_odds": best_a, "p1": home, "p2": away}
    return all_odds


def find_match_odds(player1: str, player2: str, all_odds: dict, screenshot_odds: dict = None) -> dict:
    """Screenshot kvote imaju strogi prioritet — provjeravaju se prve.
    Tek ako tamo nema podudaranja, traži se u all_odds (The Odds API)."""
    def _search(odds: dict) -> dict:
        for val in odds.values():
            if _name_match(player1, val["p1"]) and _name_match(player2, val["p2"]):
                return {"p1_odds": val["p1_odds"], "p2_odds": val["p2_odds"]}
            if _name_match(player1, val["p2"]) and _name_match(player2, val["p1"]):
                return {"p1_odds": val["p2_odds"], "p2_odds": val["p1_odds"]}
        return {}

    if screenshot_odds:
        result = _search(screenshot_odds)
        if result:
            return result
    return _search(all_odds)


# Slova koja Unicode NFKD NE rastavlja na osnovu + znak, pa bi ispala krivo ili nestala.
# đ/Đ su presudni: NFKD ih ostavlja kao "đ", a naivno skidanje daje "d" — dok API i
# kladionice pišu "dj" (Medjedovic, Djere). Bez ovoga se par "Međedović vs ..." nikad ne
# poklopi sa screenshotom (dokumentirano 01.08.2026: Cerundolo vs Međedović ostao nespojen).
_SPECIAL_LETTERS = {
    "đ": "dj", "Đ": "Dj", "ð": "d", "Ð": "D",
    "ø": "o", "Ø": "O", "ß": "ss", "æ": "ae", "Æ": "Ae", "œ": "oe", "Œ": "Oe",
    "ł": "l", "Ł": "L", "þ": "th", "Þ": "Th",
}


def _strip_diacritics(s: str) -> str:
    """Skida dijakritiku; slova koja NFKD ne rastavlja preslikavaju se eksplicitno."""
    for src, dst in _SPECIAL_LETTERS.items():
        if src in s:
            s = s.replace(src, dst)
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def _tokens_covered(short_toks: list, long_toks: list) -> bool:
    """Svaki token kraće liste ima JEDINSTVEN kompatibilan par u duljoj listi.
    Kompatibilno = jednako ILI je jedan token inicijal (prefiks) drugog ("m" ~ "manuel").
    Hvata skraćena imena kladionice: podskup ("Merida Daniel" ⊂ "Daniel Merida Aguilar")
    i skraćene komponente ("Cerundolo Juan M." = "Juan Manuel Cerundolo")."""
    remaining = list(long_toks)
    for t in short_toks:
        hit = None
        for u in remaining:
            if t == u or (len(t) == 1 and u.startswith(t)) or (len(u) == 1 and t.startswith(u)):
                hit = u
                break
        if hit is None:
            return False
        remaining.remove(hit)
    return True


def _name_match(a: str, b: str) -> bool:
    """Usporedba imena otporna na dijakritike, različit redoslijed i spojnice.
    RapidAPI zna skratiti složena prezimena: "Diego Dedura" umjesto "Diego Dedura-Palomero" —
    normalizacija spojnica na razmake omogućava da word-set provjera to uhvati."""
    a = _strip_diacritics(a.lower().strip()).replace("-", " ")
    b = _strip_diacritics(b.lower().strip()).replace("-", " ")
    if a == b:
        return True
    # Ukloni točke s inicijala ("m." → "m") pa izbaci prazne tokene
    aw = [t for t in (w.rstrip(".") for w in a.split()) if t]
    bw = [t for t in (w.rstrip(".") for w in b.split()) if t]
    if not aw or not bw:
        return False
    # Isti redoslijed (oba "Ime Prezime" ili oba "Prezime Ime") — zadnja riječ se poklapa
    if aw[-1] == bw[-1]:
        return True
    # Obrnut redoslijed — jedan je "Ime Prezime", drugi "Prezime Ime"
    if aw[-1] == bw[0] and aw[0] == bw[-1]:
        return True
    # Višerječna prezimena u bilo kojem redoslijedu — sve riječi se podudaraju kao skup
    if set(aw) == set(bw):
        return True
    # Pokrivenost s inicijalima — svaki token kraćeg imena ima par u dužem (jednak ili
    # inicijal-prefiks). Hvata podskup (Merida, 17.07.) I skraćene komponente kladionice
    # (API "Juan Manuel Cerundolo" vs screenshot "Cerundolo Juan M.", 18.07.). Prag >=2
    # poravnate riječi sprječava lažno poklapanje na samo zajedničko ime/prezime.
    sa, sb = (aw, bw) if len(aw) <= len(bw) else (bw, aw)
    if len(sa) >= 2 and _tokens_covered(sa, sb):
        return True
    return False


# ── Screenshot Odds (Claude vision ekstrakcija) ───────────────────────────────

_ODDS_EXTRACTION_PROMPT = """Ovo je screenshot kvota kladionice za teniske mečeve (npr. SuperSport).
Izvuci SVAKI par igrača i njihove decimalne kvote (1X2 / pobjednik meča, ne setovi/gemovi).

Vrati ISKLJUČIVO JSON listu, bez ikakvog drugog teksta, u ovom formatu:
[{"player1": "Prezime Ime", "odds1": 1.85, "player2": "Prezime Ime", "odds2": 1.95, "start_time": "17:00"}, ...]

Pravila:
- Koristi imena igrača točno onako kako su napisana na slici (ne skraćuj, ne prevodi).
- "odds1"/"odds2" su decimalne kvote za pobjedu tog igrača u meču (ne setovi, ne handikep).
- Ako kvota nije čitljiva ili nedostaje, preskoči taj par.
- Ne uključuj kvalifikacijske mečeve ako su posebno označeni (npr. "Kvalifikacije", "Quali", "Q1", "Q2").
- "start_time" je vrijeme početka meča kako piše u retku, u formatu "HH:MM" (24-satni).
  Ako vrijeme za taj red nije vidljivo, izostavi polje "start_time" (nemoj pogađati i
  nemoj upisivati prazan string).
- "start_day" je kratica dana koja stoji uz vrijeme, preslikana DOSLOVNO ("uto", "sri",
  "čet", ...). Obavezno je kad god je kratica vidljiva. Razlog: kladionica pod istim
  danom prikazuje i mečeve koji počinju iza ponoći, pa "sri 00:00" u utorkovom pregledu
  znači SLJEDEĆI kalendarski dan. Ako kratice nema, izostavi polje."""


def extract_odds_from_screenshot(image_bytes: bytes, media_type: str = "image/png") -> dict:
    """
    Šalje screenshot kvota Claude vision API-ju i parsira odgovor u format
    identičan onome koji vraća get_tennis_odds(): {"player1|player2": {p1_odds, p2_odds, p1, p2}}.
    """
    import base64
    import anthropic
    from config.model_config import CLAUDE_MODELS

    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
    b64 = base64.b64encode(image_bytes).decode("ascii")

    response = client.messages.create(
        model=CLAUDE_MODELS["odds_extraction"],
        max_tokens=2000,
        messages=[{
            "role": "user",
            "content": [
                {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": b64}},
                {"type": "text", "text": _ODDS_EXTRACTION_PROMPT},
            ],
        }],
    )
    text = "".join(block.text for block in response.content if hasattr(block, "text")).strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
        text = text.strip()

    try:
        pairs = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        print(f"Greška pri parsiranju odgovora za ekstrakciju kvota: {text[:200]}")
        return {}

    result = {}
    for pair in pairs:
        try:
            p1, p2 = pair["player1"], pair["player2"]
            o1, o2 = safe_float(pair["odds1"]), safe_float(pair["odds2"])
        except (KeyError, TypeError):
            continue
        if not p1 or not p2 or o1 <= 1.0 or o2 <= 1.0:
            continue
        entry = {"p1_odds": o1, "p2_odds": o2, "p1": p1, "p2": p2}
        # start_time (04.08.2026): kladionicin sat je IZVOR ISTINE za vrijeme pocetka.
        # Povod: API-jev `date` za Montreal kasni ~3h — sluzbeno dnevna sesija pocinje
        # 11:00 ET (=17:00 Zagreb, tocno kako pise na screenshotu), a API nije imao nijedan
        # mec prije 14:00 ET. Kriva satnica kvari i `session` (dan/noc) i izbor prognoze.
        t = _parse_clock(pair.get("start_time"))
        if t:
            entry["start_time"] = t
            d = _parse_day_abbr(pair.get("start_day"))
            if d:
                entry["start_day"] = d
        result[f"{p1}|{p2}"] = entry
    return result


def _parse_clock(val) -> str:
    """'uto 17:00' / '17:00' / '9:05' -> '17:00'. Vraca '' kad nema valjanog sata.

    Namjerno strogo: radije bez podatka nego s krivim (isti princip kao `local_match_time`,
    koji ne pogadja offset za nepoznat grad).
    """
    if not val:
        return ""
    m = re.search(r"(\d{1,2})[:.h](\d{2})", str(val))
    if not m:
        return ""
    h, mi = int(m.group(1)), int(m.group(2))
    if not (0 <= h <= 23 and 0 <= mi <= 59):
        return ""
    return f"{h:02d}:{mi:02d}"


# Hrvatske kratice dana kako ih pise SuperSport (bez dijakritike, prva tri slova).
_DAY_ABBR = {"pon": 0, "uto": 1, "sri": 2, "cet": 3, "pet": 4, "sub": 5, "ned": 6}


def _parse_day_abbr(val) -> str:
    """'sri', 'ČET', 'cetvrtak' -> normalizirana troslovna kratica; '' ako nije prepoznata."""
    if not val:
        return ""
    s = _strip_diacritics(str(val)).lower().strip()[:3]
    return s if s in _DAY_ABBR else ""


def screenshot_start_utc(date_str: str, hhmm: str, day_abbr: str = "") -> str:
    """Kladionicin sat (zagrebacko vrijeme) -> ISO UTC, isti oblik kao API-jev `start_utc`.

    Zasto zagrebacko: screenshot je sa SuperSporta, hrvatske kladionice, pa su sva vremena
    u lokalnoj zoni korisnika. Ljetni/zimski pomak racuna pytz (vec ovisnost projekta), ne
    fiksna konstanta — inace bi se svaki listopad pojavila tiha jednosatna greska.

    PREKO PONOCI (04.08.2026, korisnikovo objasnjenje): korisnik parove koji pocinju iza
    ponoci NAMJERNO sprema pod "danas", jer ih tako grupira i SuperSport — kladiti se na
    njih moze samo tog dana, sutra su vec odigrani. Ta konvencija spremanja se NE dira.
    Ali datum spremanja tada nije datum pocetka: "sri 00:00" u utorkovom pregledu pocinje
    SLJEDECI kalendarski dan. Zato se, kad je kratica dana poznata, datum pomakne naprijed
    do tog dana u tjednu (dopusteno +1 ili +2 dana). Bez pomaka bi takav mec dobio vrijeme
    24 sata prerano, sto je gore nego nemati vrijeme uopce.
    Ako kratica ne odgovara nijednom danu unutar +2, NE pogadja se — vraca se "".
    """
    if not date_str or not hhmm:
        return ""
    try:
        from utils.helpers import ZAGREB_TZ
        naive = datetime.datetime.strptime(f"{date_str[:10]} {hhmm}", "%Y-%m-%d %H:%M")
        abbr = _parse_day_abbr(day_abbr)
        if abbr:
            delta = (_DAY_ABBR[abbr] - naive.weekday()) % 7
            if delta > 2:
                return ""      # kratica ne pripada ovom vikendu meceva — ne nagadjamo
            naive += datetime.timedelta(days=delta)
        local = ZAGREB_TZ.localize(naive)
        return local.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    except Exception:
        return ""


def find_screenshot_entry(player1: str, player2: str, screenshot_by_date: dict,
                          require_time: bool = True) -> tuple:
    """Trazi par kroz screenshotove svih dana; vraca (datum_rubrike, zapis) ili ("", {}).

    `screenshot_by_date` je {datum: odds_dict} — datum je NUZAN jer sat sam po sebi ne
    odredjuje dan, a isti par se u dva dana ne ponavlja (eliminacijski turnir).

    Izdvojeno iz `find_screenshot_time` 14.08.2026 11:02 (korisnikov zahtjev): od danas
    nije dovoljno znati SAT, nego i iz KOJE rubrike dolazi. Rubrika "sutra" nosi
    kladionicin placeholder sat dok raspored jos nije objavljen — vidi
    `_detect_provisional_schedule` u run_daily.

    `require_time=False` (26.09.2026 17:04): za RUNDU sat nije bitan — par koji je
    procitan bez sata i dalje nosi rundu koju je korisnik upisao.
    """
    for date_str, odds in (screenshot_by_date or {}).items():
        for val in (odds or {}).values():
            t = val.get("start_time")
            if require_time and not t:
                continue
            if ((_name_match(player1, val.get("p1", "")) and _name_match(player2, val.get("p2", "")))
                    or (_name_match(player1, val.get("p2", "")) and _name_match(player2, val.get("p1", "")))):
                return date_str, val
    return "", {}


def find_screenshot_time(player1: str, player2: str, screenshot_by_date: dict) -> str:
    """Trazi vrijeme pocetka za par kroz screenshotove svih dana; vraca ISO UTC ili ''."""
    date_str, val = find_screenshot_entry(player1, player2, screenshot_by_date)
    if not date_str:
        return ""
    return screenshot_start_utc(date_str, val.get("start_time", ""), val.get("start_day", ""))


def get_screenshot_odds(date_str: str) -> dict:
    """
    Dohvat ručno unesenih kvota (sa screenshotova, uploadanih kroz Streamlit) za dani dan.
    Format identičan get_tennis_odds(): {"player1|player2": {p1_odds, p2_odds, p1, p2}}.
    """
    from database import supabase_client as _db
    odds = _db.get_screenshot_odds(date_str)
    if odds:
        print(f"Screenshot kvote: učitano {len(odds)} parova za {date_str}.")
    return odds


# ── Tennis Abstract ELO ───────────────────────────────────────────────────────

def get_tennis_abstract_elo() -> dict:
    """
    Returns ELO data dict keyed by player name (lowercase).
    Primary: reads from Supabase elo_cache (populated by scripts/update_elo_cache.py).
    Fallback: scrapes Tennis Abstract directly (works from local IP, blocked on GitHub Actions).
    """
    from database import supabase_client as _db
    cached = _db.get_elo_cache()
    if cached:
        print(f"ELO: loaded {len(cached)} players from Supabase cache.")
        return cached
    print("ELO cache empty — attempting direct scrape (may fail on GitHub Actions)...")

    url = "https://www.tennisabstract.com/reports/atp_elo_ratings.html"
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://www.tennisabstract.com/",
            "Connection": "keep-alive",
        }
        r = requests.get(url, timeout=20, headers=headers)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "lxml")
        table = soup.find("table", {"id": "reportable"}) or soup.find("table")
        if not table:
            return {}

        # Pronađi indekse kolumni iz zaglavlja
        # Tennis Abstract headers: ELO Rank | Player | Age | Elo | hElo Rank | hElo | cElo Rank | cElo | gElo Rank | gElo
        header_row = table.find("tr")
        col_indices = {"name": 1, "elo": 3, "hard": 5, "clay": 7, "grass": 9}
        if header_row:
            headers = [th.get_text(strip=True).lower() for th in header_row.find_all(["th", "td"])]
            for i, h in enumerate(headers):
                if "player" in h or "name" in h:
                    col_indices["name"] = i
                elif h == "elo":
                    col_indices["elo"] = i
                elif h == "helo":          # hard ELO value (ne rank)
                    col_indices["hard"] = i
                elif h == "celo":          # clay ELO value
                    col_indices["clay"] = i
                elif h == "gelo":          # grass ELO value
                    col_indices["grass"] = i
                elif "hard" in h and "rank" not in h:
                    col_indices["hard"] = i
                elif "clay" in h and "rank" not in h:
                    col_indices["clay"] = i
                elif "grass" in h and "rank" not in h:
                    col_indices["grass"] = i

        elo_data = {}
        for row in table.find_all("tr")[1:500]:  # 500 umjesto 300 — sigurnosna margina
            cols = row.find_all("td")
            if len(cols) < 3:
                continue
            name = cols[col_indices["name"]].get_text(strip=True) if len(cols) > col_indices["name"] else ""
            if not name:
                continue

            def _elo_val(idx):
                if len(cols) <= idx:
                    return None
                v = safe_float(cols[idx].get_text(strip=True))
                return v if v and v > 500 else None  # ELO mora biti > 500

            elo_overall = _elo_val(col_indices["elo"]) or 1500
            elo_hard    = _elo_val(col_indices["hard"]) or elo_overall
            elo_clay    = _elo_val(col_indices["clay"]) or elo_overall
            elo_grass   = _elo_val(col_indices["grass"]) or elo_overall

            elo_data[name.lower()] = {
                "elo_overall": elo_overall, "elo_hard": elo_hard,
                "elo_clay": elo_clay, "elo_grass": elo_grass,
            }
        return elo_data
    except Exception as e:
        print(f"ELO scraping greška: {e}")
        return {}


def find_player_elo(player_name: str, elo_data: dict) -> dict:
    import unicodedata

    def _normalize(s: str) -> str:
        """Ukloni dijakritike i standardiziraj razmake.

        >>> POPRAVLJENO 08.09.2026 12:07 (nalaz od 29.08.2026 13:11, cekao kraj US Opena).

        KVAR: svih 578 imena u `elo_cache` sadrzi NEPREKIDNI razmak (U+00A0) umjesto
        obicnog. Tako ih daje izvor — provjereno 08.09.2026 na zivoj stranici Tennis
        Abstracta: 'Jannik\xa0Sinner', 'Alex\xa0De\xa0Minaur'. NFD ga NE pretvara u
        razmak, a `.strip()` cisti samo rubove, pa korak 1 nize (tocno podudaranje)
        NIJE POGADJAO NIKAD, ni za jednog igraca, od uvodjenja.

        POSLJEDICA: svaki je lookup spasavao tek korak 2 (prezime) ili 3. To je radilo
        dok je prezime jedinstveno, ali 19 prezimena u cacheu dijele 2+ igraca
        (martin x3, silva x3, wu, torres, blanch, singh, smith, berrettini, cerundolo...),
        a nasih 22 od 326 igraca pada u tu zonu. Ondje korak 2 ne moze odluciti pa se ide
        na korak 3, koji prihvaca i puko podudaranje POCETNOG SLOVA imena
        (`k.startswith(first[0])`) — tako je "Dali Blanch" dobivao ELO "Darwin Blancha".

        IZMJERENA STETA PRIJE POPRAVKA: tocno JEDAN igrac je imao krivi ELO (Dali Blanch,
        1403,4 umjesto 1253,7). Ostali su se rijesili tocno, ali SLUCAJNO — po redoslijedu
        kandidata. Novi igrac s dijeljenim prezimenom razbio bi to bez upozorenja.

        Popravak je `.replace(NBSP, " ")` ispod. Radi se i pri UPISU (scripts/
        update_elo_cache.py), ali ovdje ostaje kao obrana: keš moze doci i iz starijih
        upisa. Vidi MODEL_CHANGELOG 08.09.2026 12:07.
        """
        s = str(s or "").replace("\xa0", " ")
        s = unicodedata.normalize("NFD", s)
        s = "".join(c for c in s if unicodedata.category(c) != "Mn")
        return " ".join(s.lower().split())

    default = {"elo_overall": 1500, "elo_hard": 1500, "elo_clay": 1500, "elo_grass": 1500}
    if not player_name:
        return default

    # >>> POPRAVLJENO 04.10.2026 19:11 (revizija 04.10.2026, korisnik odobrio) — KRIVI IGRAC.
    # "Jaume Antoni Munar Clar" (API ime, rang 64) dobivao je u SVIH 10 analiza ELO igraca
    # "jay clarke" (ukupni 1421 / hard 1397 umjesto 1767 / 1748). Dva mehanizma:
    #   - stari korak 2 trazio je prezime kao DIO rijeci: "clar" je u "clarke", jedini
    #     pogodak -> vracen Clarke (tako do 04.10.);
    #   - stari korak 3 prihvacao je samo POCETNO SLOVO imena ("j" od Jaume = "j" od Jay) —
    #     isti mehanizam kao Dali/Darwin Blanch 08.09.
    # Model je vidio "ELO jaz 250-330 bodova" i u svih 7 rijesenih meceva isao protiv
    # Munara: 2-5 (Tokio: Fritz, Faria, Jacquet — sva tri poraza bas od Munara).
    # Sada se uspoređuju CIJELE RIJECI imena, bez obzira na redoslijed:
    #   1. tocno ime;
    #   2. sve rijeci kljuca sadrzane u imenu ili obratno, uz najmanje dvije rijeci
    #      ("jaume munar" u "jaume antoni munar clar", "yunchaokete bu" = "bu yunchaokete");
    #   3. prezime kao CIJELA rijec, jedinstveno, i isto pocetno slovo imena (slovo samo
    #      potvrduje, nikad ne odlucuje samo);
    #   4. ime i prezime kao cijele rijeci, jedinstveno.
    # Inace promasaj (1500), a run_daily takav mec preskace. Usporedba staro/novo na svih
    # 332 igraca iz analyzed_matches: revizije/2026-10-04/skripte/r_elo_compare.py.
    name_norm = _normalize(player_name).replace("-", " ")
    name_norm = " ".join(name_norm.split())
    toks = name_norm.split()
    if not toks:
        return default
    tset = set(toks)
    surname, first = toks[-1], toks[0]

    def _norm_key(k):
        return " ".join(_normalize(k).replace("-", " ").split())

    keys = [(key, _norm_key(key)) for key in elo_data]

    def _unique(cands):
        """Vrati zapis samo ako svi kandidati znace ISTO ime (normalizirano)."""
        names = {nk for _, nk in cands}
        return elo_data[cands[0][0]] if len(names) == 1 else None

    # 1. Tocno podudaranje (normalizirano, bez crtica)
    for key, nk in keys:
        if nk == name_norm:
            return elo_data[key]

    # 2. Sadrzanost cijelih rijeci (najmanje dvije rijeci na manjoj strani)
    if len(tset) >= 2:
        hit = _unique([(k, nk) for k, nk in keys
                       if len(set(nk.split())) >= 2
                       and (set(nk.split()) <= tset or tset <= set(nk.split()))])
        if hit:
            return hit

    # 3. Prezime kao cijela rijec, jedinstveno, uz isto pocetno slovo imena
    cands = [(k, nk) for k, nk in keys if surname in nk.split()]
    if cands:
        hit = _unique(cands)
        if hit and (len(toks) < 2 or cands[0][1].split()[0][:1] == first[:1]):
            return hit

    # 4. Ime i prezime kao cijele rijeci, jedinstveno
    if len(toks) >= 2:
        hit = _unique([(k, nk) for k, nk in keys if first in nk.split() and surname in nk.split()])
        if hit:
            return hit

    # Promasaj se ispisuje da se podudaranje moze dijagnosticirati
    surname_matches = [nk for _, nk in keys if surname in nk.split()]
    print(f"  ELO MISS: '{player_name}' (norm='{name_norm}') → "
          f"surname '{surname}' found {len(surname_matches)} candidates: "
          f"{surname_matches[:3] if surname_matches else 'none'}")
    return default


# ZASTITA OD NEMOGUCEG ELO-a (04.10.2026 19:13, revizija 04.10.2026, korisnik odobrio).
# Druga linija obrane uz popravak podudaranja imena gore: igrac iz top 100 ne moze imati
# ukupni ELO ispod 1.550 — to je razina igraca izvan top 300. Kad se to dogodi, ELO je
# gotovo sigurno tudji (Munar je dobivao Clarkeov 1421). Provjereno 04.10. na svih 103
# igraca ranga <= 100 iz analyzed_matches: pravilo hvata SAMO Munara, nula laznih uzbuna.
# run_daily takav mec preskace, isto kao mec bez ELO-a — prompt se ne mijenja.
ELO_SUSPECT_MAX_RANK = 100
ELO_SUSPECT_MIN_OVERALL = 1550.0


def elo_implausible(elo: dict, ranking) -> bool:
    """True kad ELO ocito ne pripada igracu: rang <= 100, a ukupni ELO < 1.550."""
    try:
        rank = int(float(ranking))
        overall = float((elo or {}).get("elo_overall") or 0)
    except (TypeError, ValueError):
        return False
    return 0 < rank <= ELO_SUSPECT_MAX_RANK and 0 < overall < ELO_SUSPECT_MIN_OVERALL


# ── ATP News ──────────────────────────────────────────────────────────────────

# ── VIJESTI O OZLJEDAMA — DEVETI TIHI NULL KLJUC, ZATVOREN 13.09.2026 10:44 ──────
#
# STO JE BILO: stara verzija je scrapeala `atpworldtour.com/en/news` i `tennisworld.net`
# i trazila kljucne rijeci u <h2>/<h3>/<h4>/<a> tagovima. Obje stranice se danas
# renderiraju JavaScriptom, pa BeautifulSoup vidi samo navigaciju ("DIGITAL INNOVATION
# PARTNER", izbornik s imenima igraca). Filtar po kljucnim rijecima to uredno odbaci i
# funkcija vrati "Nema dostupnih vijesti." — SVAKI PUT.
#
# Provjereno zivim pozivom 13.09.2026 10:44: `len(get_atp_injury_news()) == 23`, tj.
# doslovno samo ta poruka. Polje `news` u promptu bilo je prazno otkad je uvedeno.
#
# STO JE TO KOSTALO: korisnik je primijetio da se pred mec Shelton-Alcaraz (US Open,
# 09.09.2026) u medijima raspravljalo hoce li Alcarazov zglob izdrzati Sheltonov servis.
# Alcaraz je bio ozlijedjen, Shelton je bio na 4,10 i prosao. Ta informacija NIJE mogla
# doci do modela jer je kanal bio mrtav. Ovo je deveti put da isti obrazac (polje prazno
# u ~100% slucajeva, a izvor postoji) prodje neprimjeceno mjesecima.
#
# STO SE PROMIJENILO: dva RSS feeda provjerena uzivo istog trenutka —
#     ESPN tennis  HTTP 200, 11 stavki
#     BBC tennis   HTTP 200, 55 stavki
# RSS je otporan na JavaScript jer je feed, ne stranica. Stari HTML izvori su MAKNUTI,
# ne zadrzani "za svaki slucaj" — davali su nula upotrebljivih stavki i samo su skrivali
# kvar.
#
# ZASTO OVO NIJE ISTA ZAMKA KAO TRZISNE INFORMACIJE: izmjereno je da model koji vidi
# trzisni konsenzus prestaje biti neovisan i unisti taj signal (vidi `ticket_builder`,
# odjeljak "ZASTO KONSENZUS NE IDE U PROMPT"). Vijest o ozljedi nije cijena i ne moze
# postati odjek nase procjene. ALI: polje se od danas BILJEZI u `context_snapshot`
# (`news_items`, `news_p1`, `news_p2`) da se poslije moze izmjeriti prolaze li mecevi s
# vijescu drugacije od onih bez — do sada se to nije moglo ni provjeriti.
#
# ZDRAVLJE IZVORA: funkcija od danas VICE kad ne dobije nista. Tihi povratak prazne
# vrijednosti je tocno ono sto je ovaj kvar drzalo skrivenim devet mjeseci.

# "out of" je NAMJERNO izbacen (13.09.2026 10:44): hvatao je "Out of this world!" i
# "crash out of US Open" — naslove bez ikakve veze s ozljedom. Zamijenjen je uzim
# oblicima. Filtar je ionako drugi sloj obrane; `_extract_player_news` poslije trazi
# prezime, pa lazno pozitivan naslov steti samo ako slucajno sadrzi ime naseg igraca.
_NEWS_KEYWORDS = ("withdraw", "withdrew", "injur", "retire", "ruled out", "scratch",
                  "pull out", "pulled out", "fitness doubt", "major doubt", "medical",
                  "abdomen", "wrist", "shoulder", "knee", "ankle", "hamstring",
                  "illness", "cramp", "taped", "treatment")

# ── ZABRANJENI JEZIK: TRZISTE I PROGNOZE (13.09.2026 11:55) ─────────────────────
# RUPA KOJU OVO ZATVARA, I KOJA JE NASTALA ISTI DAN GORE:
# naslov "Against the odds: Rybakina's unexpected US Open title — from a questionable
# INJURY status to world No. 1" prolazi filtar ozljeda (sadrzi "injur") i nosi u prompt
# rijec "odds" i cijeli okvir "protiv ocekivanja trzista". Provjereno zivim pozivom —
# tocno bi to danas uslo.
#
# ZASTO JE TO OZBILJNO, A NE SITNICA: 08.09.2026 izmjereno je da signal konsenzusa
# kladionica radi SAMO dok je odvojen od nase procjene (bez naseg praga ROI +11,3%,
# uz conf>=63 pada na -2,2%, uz conf>=65 na -7,7%). Cim model vidi trzisno misljenje,
# njegov confidence postaje djelomicno odjek cijene. Vijest koja kaze "Zverev je
# favorit" je trzisno misljenje u recenici. Vidi `ticket_builder`, odjeljak
# "ZASTO KONSENZUS NE IDE U PROMPT".
#
# Razvrstavanje 66 stavki oba feeda (13.09.2026 11:55) pokazuje zasto je uzak filtar
# jedini ispravan:
#     rezultati            40 (61%)  <- vec imamo u podacima o formi, suvisno
#     ostalo               19 (29%)  <- kolumne, boja turnira
#     trziste/prognoze      3 (5%)   <- STETNO, ovo zabranjujemo
#     umor/raspored         3 (5%)   <- vec mjerimo (dani odmora, sat meca)
#     ozljede               1 (2%)   <- JEDINA kategorija s neovisnim mehanizmom
#
# Zabrana ima PREDNOST pred kljucnim rijecima: stavka koja spominje i ozljedu i kvote
# se odbacuje. Radije izgubiti pravu vijest nego pustiti cijenu u prompt.
_NEWS_EXCLUDE = ("odds", "favourite", "favorite", "experts' pick", "expert pick",
                 "who will win", "prediction", "predict", "betting", "bookmaker",
                 "tipped to", "title favourite", "title favorite")

_NEWS_FEEDS = [
    ("ESPN", "https://www.espn.com/espn/rss/tennis/news"),
    ("BBC",  "https://feeds.bbci.co.uk/sport/tennis/rss.xml"),
]


def get_atp_injury_news() -> str:
    """Naslovi tenisih vijesti koji spominju ozljedu/odustajanje. Vidi blok iznad.

    Vraca stavke spojene s "; ". Prazan rezultat se PRIJAVLJUJE na izlaz, jer je tiho
    vracanje prazne vrijednosti bio uzrok da kvar prodje neprimjeceno."""
    combined = []
    fetched = 0
    dropped = 0
    healthy = []
    for name, url in _NEWS_FEEDS:
        try:
            r = requests.get(url, timeout=12,
                             headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            soup = BeautifulSoup(r.text, "xml")
            items = soup.find_all("item")
            if items:
                healthy.append(f"{name}:{len(items)}")
            fetched += len(items)
            for it in items:
                title = it.find("title")
                desc = it.find("description")
                text = " ".join(x.get_text(strip=True) for x in (title, desc) if x)
                low = text.lower()
                # Zabrana IMA PREDNOST — vidi `_NEWS_EXCLUDE`.
                if any(bad in low for bad in _NEWS_EXCLUDE):
                    dropped += 1
                    continue
                if any(kw in low for kw in _NEWS_KEYWORDS):
                    combined.append(text[:220])
        except Exception as e:
            print(f"  Vijesti: izvor {name} nedostupan ({str(e)[:60]}).")

    if not fetched:
        print("  UPOZORENJE vijesti: nijedan izvor nije vratio nijednu stavku — "
              "kanal je vjerojatno pukao, polje `news` ide prazno u prompt.")
        return "Nema dostupnih vijesti."
    print(f"  Vijesti: {fetched} stavki ({', '.join(healthy)}), "
          f"{len(combined)} spominje ozljedu/odustajanje"
          + (f", {dropped} odbaceno zbog trzisnog jezika." if dropped else "."))
    return "; ".join(combined[:15]) if combined else "Nema dostupnih vijesti."


def get_match_stats(tournament_id: str, player1_id: str, player2_id: str) -> dict:
    """
    Endpoint: GET /atp/h2h/match-stats/{tournamentId}/{player1Id}/{player2Id}
    Vraća detaljnu statistiku završenog meča (servis, return, break, winners...).
    """
    if not tournament_id or not player1_id or not player2_id:
        return {}
    data = _get(f"/atp/h2h/match-stats/{tournament_id}/{player1_id}/{player2_id}")
    if not data:
        return {}
    return data.get("data", data) or {}


# ---------------------------------------------------------------------------
# PORAVNANJE POST-MATCH STATISTIKE S NASIM IGRACIMA (30.08.2026 11:05)
#
# ZASTO POSTOJI. Endpoint `/atp/h2h/match-stats` NE postuje redoslijed igraca koji mu
# posaljemo. Provjereno na Fery-Buse 29.08.2026: pozvan s (79065=Fery, 79113=Buse), a
# vratio `player1Stats.player1Id = 79113` — dakle BUSEA kao "player1". Ranije mjereno na
# 56 mecheva s oba podatka: kod 24 (43%) se `player1Stats.player1Id` NE poklapa s nasim
# `player1_id`. Pripisivanje po POZICIJI bi dakle u gotovo pola slucajeva dalo zamijenjene
# brojke — a to je gore nego nemati statistiku, jer se iz nje izvode buduce revizije.
#
# NACELO: nikad se ne pogadja. Poravnanje se DOKAZUJE preko ID-eva ili se statistika
# ODBIJA. Bolje prazno polje nego krivo pripisano.
#
# ZASTO OVDJE, A NE SAMO PRI CITANJU. Do 30.08. je poravnanje postojalo samo u
# `feedback_analyzer._format_match_stats`, dakle pri CITANJU, dok se u bazu spremao sirovi
# odgovor. Svaki buduci potrosac koji bi uzeo `match_stats["player1Stats"]` kao "nas prvi
# igrac" dobio bi krive brojke u 43% slucajeva. Sada se poravnava PRI UPISU, rezultat nosi
# `_align` blok s dokazom, a citac ga samo provjeri.
# ---------------------------------------------------------------------------

_STATS_BLOCK_IDS = (("player1Stats", "player1Id"), ("player2Stats", "player2Id"))


def _stats_blocks(stats: dict) -> tuple:
    """(blok1, blok2) iz odgovora, uz podrsku za stare/normalizirane nazive."""
    b1 = stats.get("player1Stats") or stats.get("player1") or stats.get("p1") or {}
    b2 = stats.get("player2Stats") or stats.get("player2") or stats.get("p2") or {}
    return (b1 if isinstance(b1, dict) else {}, b2 if isinstance(b2, dict) else {})


def _block_id(block: dict) -> str:
    """ID igraca zapisan U SAMOM bloku (naziv kljuca se razlikuje po bloku)."""
    for key in ("player1Id", "player2Id", "playerId", "player_id", "id"):
        v = block.get(key)
        if v not in (None, "", 0, "0"):
            return str(v).strip()
    return ""


def align_match_stats(stats: dict, our_p1_id, our_p2_id) -> tuple:
    """Vrati (poravnata_statistika, razlog).

    U poravnatom rezultatu je `player1Stats` GARANTIRANO nas `player1`, a `player2Stats`
    nas `player2`. Uz to se dodaje `_align` blok koji nosi dokaz poravnanja, pa svaki
    citac moze provjeriti umjesto vjerovati.

    Vraca (None, razlog) kad se poravnanje ne moze DOKAZATI:
      - nemamo oba svoja ID-a,
      - odgovor nema ID-eve u blokovima,
      - skup ID-eva iz odgovora se ne poklapa s nasim parom (tudji mec!).
    Sve tri situacije su tihe greske koje bi inace zavrsile krivim brojkama.
    """
    if not stats or not isinstance(stats, dict):
        return None, "prazna statistika"
    b1, b2 = _stats_blocks(stats)
    if not b1 and not b2:
        return None, "odgovor nema blokove statistike"
    p1, p2 = str(our_p1_id or "").strip(), str(our_p2_id or "").strip()
    if not p1 or not p2:
        return None, "nemamo vlastite player ID-eve"
    if p1 == p2:
        return None, "nasa dva ID-a su ista"

    a1, a2 = _block_id(b1), _block_id(b2)
    if not a1 or not a2:
        return None, "odgovor nema ID-eve u blokovima"
    if {a1, a2} != {p1, p2}:
        return None, f"ID-evi se ne poklapaju s nasim parom (odgovor {a1}/{a2}, nasi {p1}/{p2})"

    swapped = (a1 == p2)
    if swapped:
        b1, b2 = b2, b1
    # Unutarnji nazivi kljuceva ostaju kakvi jesu (ne prepisujemo tudji odgovor), ali se u
    # svaki blok dodaje NEDVOSMISLEN `our_player_id`. Bez toga bi zamijenjeni blok i dalje
    # nosio kljuc `player2Id` dok stoji na mjestu `player1Stats`, sto zbunjuje svakog
    # buduceg citaca. Ovako se orijentacija moze provjeriti iz samog bloka.
    b1 = dict(b1); b1["our_player_id"] = p1
    b2 = dict(b2); b2["our_player_id"] = p2
    out = {k: v for k, v in stats.items() if k not in
           ("player1Stats", "player2Stats", "player1", "player2", "p1", "p2")}
    out["player1Stats"] = b1
    out["player2Stats"] = b2
    out["_align"] = {
        "our_p1_id": p1, "our_p2_id": p2,
        "api_p1_id": a1, "api_p2_id": a2,
        "swapped": swapped,
        "verified": True,
        "aligned_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    return out, ("zamijenjen redoslijed" if swapped else "redoslijed vec tocan")


def get_match_stats_aligned(tournament_id: str, our_p1_id, our_p2_id) -> tuple:
    """Dohvati statistiku i poravnaj je s NASIM player1/player2 — jedini put kojim
    statistika smije uci u bazu. Vraca (stats_ili_None, razlog)."""
    if not tournament_id:
        return None, "nema tournament_id"
    raw = get_match_stats(tournament_id, our_p1_id, our_p2_id)
    if not raw:
        return None, "endpoint nije vratio statistiku"
    return align_match_stats(raw, our_p1_id, our_p2_id)


# ── PROSJEK STATISTIKE NA OVOM TURNIRU (13.09.2026 12:20, korisnikov zahtjev) ────
#
# STO RADI: za igraca koji je na ovom turniru vec odigrao 1+ mec, prosjecuje njegovu
# stvarnu post-match statistiku iz TIH meceva — servis, asovi, obranjeni break-pointi,
# iskoristeni break-pointi. Ide u prompt, u odjeljak forme.
#
# ZASTO POSTOJI IAKO JE IZMJERENO KAO NULA — ovo treba procitati prije nego se dira:
# 13.09.2026 izmjereno je na n=127 da razlika u tim prosjecima NE predvidja ishod
# sljedeceg meca (serve_won r=+0,008 P=0,924; ace_rate -0,097 P=0,283; bp_saved -0,004
# P=0,966), a naspram devigane cijene sve tri glavne mjere idu u KRIVU stranu.
# Uzorak je pritom bio plitak: 58 od 127 slucajeva imalo je samo JEDAN raniji mec.
#
# Korisnik je nakon tog nalaza svejedno zatrazio uvodjenje, uz obrazlozenje da razlika
# postaje vidljiva tek u cetvrtfinalu i polufinalu, kad iza igraca stoje 3-4 meca — a
# bas taj dio uzorka je kod nas bio najtanji. To je legitiman prigovor mjerenju, jer
# mjerenje NIJE imalo snagu na dubini 3+. Zato varijabla ulazi, ali:
#
#   1. `min_matches=2` — ispod dva odigrana meca prosjek je jedan mec, dakle sum.
#   2. Prompt je izricito upozorava da je ovo IZMJERENO KAO SLAB signal i da smije
#      pomaknuti procjenu najvise za par postotnih bodova (isti tretman kao scouting).
#   3. Sve se biljezi u `context_snapshot` (v19) da se za 2-3 turnira moze izmjeriti
#      je li korisnikova hipoteza o dubini tocna. Ovo je zapis unaprijed: ako se na
#      dubini 3+ pokaze ista nula, varijabla izlazi.
#
# IZVOR: `tournament/results` daje sve odigrane meceve turnira s ID-evima igraca, a
# `h2h/match-stats` statistiku svakog. Kesirano po (turnir, igrac) — jedan igrac u
# polufinalu kosta 3-4 poziva, i to jednom po runu.

_tournament_form_cache: dict = {}
_tournament_results_cache: dict = {}


def _tf_ratio(num, den):
    n, d = safe_float(num), safe_float(den)
    return (100.0 * n / d) if d and d > 0 else None


def tournament_form_stats(tournament_id, player_id, min_matches: int = 2) -> dict:
    """Prosjek post-match statistike igraca NA OVOM TURNIRU.

    Vraca {} ako igrac nije odigrao barem `min_matches` meceva sa statistikom.
    Inace {matches, serve_won, ace_rate, bp_saved, bp_conv, first_in, opponents}."""
    tid, pid = str(tournament_id or ""), str(player_id or "")
    if not tid or not pid:
        return {}
    key = (tid, pid)
    if key in _tournament_form_cache:
        return _tournament_form_cache[key]

    # Rezultati turnira dohvacaju se JEDNOM po turniru (26.09.2026): do danas je svaki
    # igrac isti turnir povlacio iznova — 20 igraca istog turnira, 20 istih poziva.
    if tid not in _tournament_results_cache:
        data = _get(f"/atp/tournament/results/{tid}")
        if data is None:
            return {}                        # neuspjeh: ne kesira se, pokusaj ponovno
        _tournament_results_cache[tid] = ((data.get("data") or {}).get("singles") or [])
    singles = _tournament_results_cache[tid]
    mine = []
    for m in singles:
        a, b = str(m.get("player1Id") or ""), str(m.get("player2Id") or "")
        if pid not in (a, b):
            continue
        if not m.get("match_winner"):        # neodigran/prekinut — nema statistike
            continue
        opp = b if pid == a else a
        opp_name = ((m.get("player2") if pid == a else m.get("player1")) or {}).get("name", "")
        mine.append((m.get("date") or "", opp, opp_name))
    mine.sort()

    acc = {"serve_won": [], "ace_rate": [], "bp_saved": [], "bp_conv": [], "first_in": []}
    opponents = []
    for _d, opp, opp_name in mine:
        stats, _why = get_match_stats_aligned(tid, pid, opp)
        if not stats:
            continue
        blk = stats.get("player1Stats") or {}   # poravnato: nas igrac je "player1"
        f1o = safe_float(blk.get("winningOnFirstServeOf"))
        f2o = safe_float(blk.get("winningOnSecondServeOf"))
        sp = (f1o or 0) + (f2o or 0)
        if sp > 0:
            won = (safe_float(blk.get("winningOnFirstServe")) or 0) + \
                  (safe_float(blk.get("winningOnSecondServe")) or 0)
            acc["serve_won"].append(100.0 * won / sp)
            acc["ace_rate"].append(100.0 * (safe_float(blk.get("aces")) or 0) / sp)
        v = _tf_ratio(blk.get("breakPointSavedGm"), blk.get("breakPointFacedGm"))
        if v is not None:
            acc["bp_saved"].append(v)
        v = _tf_ratio(blk.get("breakPointWonGm"), blk.get("breakPointChanceGm"))
        if v is not None:
            acc["bp_conv"].append(v)
        v = _tf_ratio(blk.get("firstServe"), blk.get("firstServeOf"))
        if v is not None:
            acc["first_in"].append(v)
        opponents.append(opp_name or opp)

    n = len(opponents)
    if n < max(1, min_matches):
        _tournament_form_cache[key] = {}
        return {}
    out = {"matches": n, "opponents": opponents}
    for k, vals in acc.items():
        out[k] = round(sum(vals) / len(vals), 1) if vals else None
    _tournament_form_cache[key] = out
    return out


def format_tournament_form(tf: dict) -> str:
    """Jedan citljiv redak za prompt. "N/A" dok igrac nema dovoljno meceva."""
    if not tf or not tf.get("matches"):
        return "N/A (fewer than 2 completed matches at this tournament)"
    bits = []
    if tf.get("serve_won") is not None:
        bits.append(f"serve pts won {tf['serve_won']}%")
    if tf.get("first_in") is not None:
        bits.append(f"1st serve in {tf['first_in']}%")
    if tf.get("ace_rate") is not None:
        bits.append(f"aces/100 serve pts {tf['ace_rate']}")
    if tf.get("bp_saved") is not None:
        bits.append(f"BP saved {tf['bp_saved']}%")
    if tf.get("bp_conv") is not None:
        bits.append(f"BP converted {tf['bp_conv']}%")
    if not bits:
        return "N/A (no post-match stats recorded at this tournament)"
    return f"over {tf['matches']} matches here: " + ", ".join(bits)


# ── STANJE DAVIS CUP SUSRETA I MRTVI RUBBERI (19.09.2026 11:40) ─────────────────
#
# ZASTO POSTOJI: Davis Cup susret ide na 5 meceva (2 singla, parovi, jos 2 singla) kroz
# dva dana, a odlucuje prva ekipa do 3 pobjede. Kad je rezultat vec 3:0, preostali
# mecevi NIKOME NISTA NE ZNACE — kapetani u njih redovito stavljaju zamjene, a igraci
# koji ipak izadju nemaju motiv. To je jedini poznati mehanizam u Davis Cupu koji moze
# posve obrnuti ocekivanje iz ELO-a i forme.
#
# ZASTO SE MORA RACUNATI, A NE SAMO SPOMENUTI U PROMPTU: 19.09.2026 izmjereno je stanje
# svih 7 susreta tog dana i DVA su bila 2-0 (CAN-FRA i KOR-IND). Da je bilo opce
# upozorenje "pazi na mrtve rubbere", model bi ga jednako primijenio na CZE-USA (1-1,
# posve ziv) kao i na CAN-FRA. Ovako dobiva broj.
#
# PRVI POKUSAJ PROCJENE BIO JE KRIV, ZA POUKU: pretpostavio sam da se petkom igraju
# rubberi 1-2 pa mrtvih nema. Podaci kazu suprotno — rubberi 1-2 odigrani su u CETVRTAK,
# a u petak idu parovi i rubberi 4-5. Dakle bas dani koje gledamo su najizlozeniji.
# Pravilo: stanje natjecanja se cita iz podataka, ne iz pretpostavke o rasporedu.
#
# OGRADA KOJA SE NE SMIJE ZABORAVITI: zapis meca parova u `results` nosi
# `countryAcr = "N/A"` (par je dvoje ljudi), pa se pobjeda u parovima NE MOZE pripisati
# zemlji. Zato se broje SAMO singlovi, a parovi se prijavljuju zasebno kao "neodredjeno".
# Susret na 2-0 u singlovima moze nakon parova biti 3-0 (mrtvo) ili 2-1 (zivo) — prompt
# to mora reci upravo tako, bez izmisljanja.

_dc_tie_cache: dict = {}


def davis_cup_tie_state(tournament_id, tournament_name: str = "") -> dict:
    """Stanje Davis Cup susreta iz vec odigranih meceva.

    Vraca {} ako to nije Davis Cup ili se nista ne moze utvrditi. Inace:
        {a, b, a_wins, b_wins, doubles_played, decided, at_risk, text}
    `decided`  = jedna zemlja vec ima 3 pobjede u SINGLOVIMA (susret je gotov)
    `at_risk`  = vodeca ima 2, pa je moguce da je susret odlucen u parovima"""
    tid = str(tournament_id or "")
    if not tid:
        return {}
    # BRANA (dodana odmah po testiranju 19.09.2026 11:45): bez nje je funkcija na
    # U.S. Openu vratila "TIE ALREADY DECIDED: USA has won 3 rubbers" — jer tamo
    # `countryAcr` postoji za svakog igraca pa se brojanje "pobjeda po zemlji" uredno
    # izvrti na 126 meceva. Besmislica bi usla ravno u prompt. Ova funkcija smije
    # raditi ISKLJUCIVO na ekipnim natjecanjima, prepoznatim po imenu.
    _nm = str(tournament_name or "").lower()
    if not any(x in _nm for x in TEAM_EVENT_KEYWORDS):
        return {}
    key = (tid, tournament_name or "")
    if key in _dc_tie_cache:
        return _dc_tie_cache[key]

    # Zemlje iz imena: "Davis Cup, World Group, Q2, CAN-FRA"
    a = b = ""
    for part in reversed(str(tournament_name or "").split(",")):
        part = part.strip()
        if "-" in part:
            bits = [x.strip() for x in part.split("-")]
            if len(bits) == 2 and all(1 <= len(x) <= 4 and x.isalpha() for x in bits):
                a, b = bits[0].upper(), bits[1].upper()
                break

    data = _get(f"/atp/tournament/results/{tid}")
    d = (data or {}).get("data") or {}
    wins: dict = {}
    for m in (d.get("singles") or []):
        # U `results` je player1 UVIJEK pobjednik (provjereno 13.09.2026, 1255/1255).
        c = ((m.get("player1") or {}).get("countryAcr") or "").upper()
        if c and c != "N/A":
            wins[c] = wins.get(c, 0) + 1
    doubles_played = len([m for m in (d.get("doubles") or []) if m.get("match_winner")])

    if not wins and not doubles_played:
        _dc_tie_cache[key] = {}
        return {}

    if not a:
        order = sorted(wins.items(), key=lambda x: -x[1])
        a = order[0][0] if order else ""
        b = order[1][0] if len(order) > 1 else ""
    aw, bw = wins.get(a, 0), wins.get(b, 0)
    decided = max(aw, bw) >= 3
    at_risk = (not decided) and max(aw, bw) >= 2 and doubles_played >= 0

    lead = a if aw > bw else (b if bw > aw else "")
    if decided:
        text = (f"TIE ALREADY DECIDED: {lead} has won 3 rubbers. This match is a DEAD RUBBER "
                f"— it changes nothing in the tie.")
    elif at_risk:
        text = (f"Singles rubbers so far: {a} {aw} - {bw} {b}"
                + (f", plus {doubles_played} doubles rubber(s) whose side cannot be "
                   f"determined from the feed" if doubles_played else "")
                + f". First to 3 wins the tie, so {lead} is one rubber away. If {lead} "
                  f"takes the doubles, this match becomes a DEAD RUBBER.")
    else:
        text = (f"Singles rubbers so far: {a} {aw} - {bw} {b}"
                + (f", plus {doubles_played} doubles rubber(s), side undetermined"
                   if doubles_played else "")
                + ". The tie is still live — this match matters.")

    out = {"a": a, "b": b, "a_wins": aw, "b_wins": bw,
           "doubles_played": doubles_played, "decided": decided,
           "at_risk": at_risk, "text": text}
    _dc_tie_cache[key] = out
    return out


def get_player_surface_summary(player_id: str) -> dict:
    """
    Endpoint: GET /atp/player/surface-summary/{player_id}
    Vraća win% po podlozi, agregirano za zadnje 3 kalendarske godine.
    Format: {"clay": {"wins": 27, "losses": 7, "matches": 34, "win_pct": 79.4}, ...}
    """
    if not player_id:
        return {}
    if str(player_id) in _surface_summary_cache:
        return _surface_summary_cache[str(player_id)]
    data = _get(f"/atp/player/surface-summary/{player_id}")
    if not data:
        return {}

    import datetime as _dt
    current_year = _dt.date.today().year
    recent_years = {current_year, current_year - 1, current_year - 2}

    totals: dict = {}
    for year_data in data.get("data", []):
        if year_data.get("year") not in recent_years:
            continue
        for s in year_data.get("surfaces", []):
            court = s.get("court", "")
            wins = s.get("courtWins", 0) or 0
            losses = s.get("courtLosses", 0) or 0
            if court == "Clay":
                key = "clay"
            elif court == "Hard":
                key = "hard"
            elif court == "I.hard":
                key = "indoor_hard"
            elif court == "Grass":
                key = "grass"
            else:
                continue
            if key not in totals:
                totals[key] = [0, 0]
            totals[key][0] += wins
            totals[key][1] += losses

    result = {}
    for surface, (wins, losses) in totals.items():
        total = wins + losses
        result[surface] = {
            "wins": wins,
            "losses": losses,
            "matches": total,
            "win_pct": round(wins / total * 100, 1) if total > 0 else None,
        }
    _surface_summary_cache[str(player_id)] = result
    return result


_titles_cache: dict = {}


def get_player_titles(player_id: str) -> dict:
    """
    Endpoint: GET /atp/player/titles/{playerId}
    Karijerna finala po razini turnira (C1, 26.07.2026 — korisnikov prijedlog "tko ima više
    iskustva u završnicama"). titlesWon = osvojeni turniri, titlesLost = izgubljena finala,
    pa je (won + lost) = ukupno odigranih finala na toj razini.

    Vraća: {"main_won", "main_lost", "gs_won", "gs_lost", "big_won", "big_lost",
            "ch_won", "ch_lost"}
    main = ATP 250/500 + Masters; gs = Grand Slam; big = ATP Finals + Olimpijske;
    ch = Challenger/ITF >$10K.

    ── TIHA RUPA OD PRVOG DANA, ZATVORENA 26.09.2026 17:04 ──────────────────────
    Brojale su se SAMO razine 2 i 3. Endpoint vraca razine kao DISJUNKTNE retke, pa su
    Grand Slam (4), ATP Finals (7) i Olimpijske (9) ispadale iz "karijernih finala" —
    dakle upravo najveca finala. Provjereno na Zverevu 26.09.2026:
        Main tour 15-8 | Masters 7-6 | Grand Slam 2-4 | Tour finals 2-0 | Olympics 1-0
    Prompt mu je pokazivao 36 finala (22 osvojena); stvarno ih je 45 (27). Za Sheltona je
    finale US Opena 2026 bilo nevidljivo. Nadjeno kad je korisnik pitao gledamo li broj
    GS finala ("Shelton je imao prvo GS finale i Zverev je bio mirniji").
    Davis Cup (5) se NE broji: ondje "titlesWon/Lost" nisu finala turnira.
    """
    if not player_id:
        return {}
    key = str(player_id)
    if key in _titles_cache:
        return _titles_cache[key]
    data = _get(f"/atp/player/titles/{key}")
    out = {"main_won": 0, "main_lost": 0, "gs_won": 0, "gs_lost": 0,
           "big_won": 0, "big_lost": 0, "ch_won": 0, "ch_lost": 0}
    bucket = {2: "main", 3: "main", 4: "gs", 7: "big", 9: "big", 1: "ch"}
    for row in (data or {}).get("data", []) or []:
        b = bucket.get(safe_int(row.get("tourRankId")))
        if not b:
            continue
        out[f"{b}_won"] += safe_int(row.get("titlesWon")) or 0
        out[f"{b}_lost"] += safe_int(row.get("titlesLost")) or 0
    _titles_cache[key] = out
    return out


def get_player_tournament_record(player_id: str, tournament_id: str) -> dict:
    """
    Endpoint: GET /atp/player/tournament-record/{playerId}/{tournamentId}
    Vraća povijesni rekord igrača na konkretnom turniru (sve godine).
    """
    if not player_id or not tournament_id:
        return {}
    cache_key = (str(player_id), str(tournament_id))
    if cache_key in _tournament_record_cache:
        return _tournament_record_cache[cache_key]

    data = _get(f"/atp/player/tournament-record/{player_id}/{tournament_id}")
    if not data:
        _tournament_record_cache[cache_key] = {}
        return {}

    records = data.get("data", [])
    if not records:
        _tournament_record_cache[cache_key] = {}
        return {}

    total_wins = sum(r.get("wins", 0) or 0 for r in records)
    total_losses = sum(r.get("losses", 0) or 0 for r in records)

    best = max(records, key=lambda r: r.get("bestRoundId", 0))
    best_round = best.get("bestRound", "N/A")
    best_year = best.get("year", "")

    recent = sorted(records, key=lambda r: r.get("year", 0), reverse=True)[:3]
    recent_str = " / ".join(
        f"{r['year']}: {r.get('bestRound', '?')} ({r.get('wins', 0)}W/{r.get('losses', 0)}L)"
        for r in recent
    )

    result = {
        "total_wins": total_wins,
        "total_losses": total_losses,
        "appearances": len(records),
        "best_round": best_round,
        "best_year": best_year,
        "recent": recent_str,
    }
    _tournament_record_cache[cache_key] = result
    return result


_forecast_series_cache: dict = {}


def _entry_to_weather(e: dict) -> dict:
    m = e.get("main", {})
    return {
        "temp_c":    m.get("temp"),
        "humidity":  m.get("humidity"),
        "wind_kmh":  round(safe_float(e.get("wind", {}).get("speed", 0)) * 3.6, 1),
        "condition": e.get("weather", [{}])[0].get("main", ""),
        # pressure (05.08.2026, korisnikov prijedlog): tlak u hPa. SAMO SE BILJEZI — ne ulazi
        # u prompt i ne utjece ni na jedan pick. Hipoteza je da razlika izmedju tlaka na koji
        # je igrac naviknut i tlaka na mecu utjece na kondiciju; to se ne moze provjeriti bez
        # podataka, pa se prvo skuplja. Uz `pressure` (na razini mora) biljezi se i
        # `grnd_level` gdje ga API daje — na visinskim turnirima (Bogota, Quito, Gstaad) ta
        # dvojka se bitno razlikuje, a upravo je visina ono sto vec imamo u `altitude`.
        "pressure_hpa": m.get("pressure"),
        "pressure_ground_hpa": m.get("grnd_level"),
    }


def get_forecast_series(city: str) -> list:
    """Cijela 3-satna prognoza za grad, JEDAN API poziv po gradu po procesu.

    Vraca listu {"utc": datetime, "raw": entry}. Cache je nuzan jer se sada bira unos po
    SATU svakog meca, pa bi bez njega isti grad bio dohvacen po nekoliko puta dnevno.
    cnt=40 (bilo 16): 16 unosa je 48h, a od 01.08.2026. dohvacamo i prekosutra — trecem
    danu je popodnevna sesija tada ispadala IZVAN prozora, pa je za njega jedini dostupan
    unos bio rani jutarnji. 40 unosa = 5 dana, s marginom.
    """
    if not WEATHER_KEY or not city:
        return []
    key = city.lower().strip()
    if key in _forecast_series_cache:
        return _forecast_series_cache[key]
    out = []
    try:
        data = _get_external(
            "https://api.openweathermap.org/data/2.5/forecast",
            params={"q": city, "appid": WEATHER_KEY, "units": "metric", "cnt": 40}
        )
        for e in (data or {}).get("list", []):
            try:
                out.append({"utc": datetime.datetime.strptime(e["dt_txt"], "%Y-%m-%d %H:%M:%S"),
                            "raw": e})
            except (KeyError, ValueError):
                continue
    except Exception:
        out = []
    _forecast_series_cache[key] = out
    return out


def _pick_forecast_entry(series: list, utc_offset: int, target_local):
    """Bira zapis prognoze po korisnikovom pravilu (05.08.2026), ne po najblizem.

    OpenWeather daje zapise svaka 3 sata. Pravilo: uzmi ZADNJI zapis prije meca, a ako je
    mec **1 sat ili vise** nakon njega, pomakni se na SLJEDECI. Korisnikov primjer: mec u
    15:00 uz zapise u 14:00 i 17:00 -> razlika je tocno 1h -> uzima se 17:00 (iako je 14:00
    "blizi"). Obrazlozenje: mecevi krecu kasnije nego sto pise, pa je pristranost prema
    kasnijem zapisu realnija od simetricnog zaokruzivanja.

    Vraca (entry, gap_h) ili (None, None). gap_h je razmak izabranog zapisa od meca —
    biljezi se u snapshot da se vidi koliko je procjena udaljena.
    """
    if not series:
        return None, None
    dated = sorted(((i["utc"] + datetime.timedelta(hours=utc_offset), i) for i in series),
                   key=lambda x: x[0])
    prev_idx = None
    for idx, (local, _) in enumerate(dated):
        if local <= target_local:
            prev_idx = idx
        else:
            break
    if prev_idx is None:
        # Mec je prije prvog dostupnog zapisa (npr. prognoza tek pocinje) — uzmi prvi.
        chosen = dated[0]
    else:
        gap_h = (target_local - dated[prev_idx][0]).total_seconds() / 3600.0
        if gap_h >= 1.0 and prev_idx + 1 < len(dated):
            chosen = dated[prev_idx + 1]
        else:
            chosen = dated[prev_idx]
    return chosen[1], round(abs((chosen[0] - target_local).total_seconds()) / 3600.0, 1)


def weather_at_match_time(city: str, match_date: str, local_hour, utc_offset: int,
                          local_minute: int = 0) -> dict:
    """Prognoza za SAT KADA SE MEC IGRA, ne za podne.

    BUG KOJI OVO ISPRAVLJA (04.08.2026, korisnik uocio na Berrettiniju): stara implementacija
    je uzimala unos u 12:00 **UTC** bez obzira na sat meca. Montreal je UTC-4, pa je to
    08:00 ujutro po lokalnom. Provjereno na stvarnom odgovoru za 05.08.2026:

        08:00 lokalno (sto je kod uzimao):  vlaga 68%, temp 19.2 C
        14:00 lokalno (kada se mec igra):   vlaga 48%, temp 28.3 C
        17:00 lokalno (kada se mec igra):   vlaga 52%, temp 28.5 C

    Dakle 20pp greske na vlazi i 9 C na temperaturi, uvijek u istom smjeru: jutro je hladno
    i vlazno, popodne vruce i suho. Posljedica je bila sustavna — pravilo 14 ("daytime heat
    speeds the court up") cijelo je ljeto dobivalo jutarnju temperaturu pa je podcjenjivalo
    vrucinu, a pravila o vlazi/vjetru od 04.08. radila su na krivom ocitanju.

    Vazno: usporedjuje se LOKALNO vrijeme, ne UTC datum. Vecernja sesija u Montrealu
    (20:00 lok. = 00:00 UTC iduci dan) inace bi trazila unos pod pogresnim datumom — isti
    cross-day problem koji je vec dokumentiran kod screenshot gatea 27.07.

    Vraca standardni weather dict + `forecast_local_time` i `hours_off` (koliko je izabrani
    unos udaljen od sata meca) da se u snapshotu vidi koliko je procjena pouzdana.
    """
    series = get_forecast_series(city)
    if not series or utc_offset is None or local_hour is None:
        return {}
    try:
        d = datetime.datetime.strptime(str(match_date)[:10], "%Y-%m-%d")
    except ValueError:
        return {}
    target_local = d + datetime.timedelta(hours=int(local_hour), minutes=int(local_minute or 0))
    best, best_gap = _pick_forecast_entry(series, utc_offset, target_local)
    if best is None:
        return {}
    w = _entry_to_weather(best["raw"])
    local = best["utc"] + datetime.timedelta(hours=utc_offset)
    w["forecast_local_time"] = local.strftime("%Y-%m-%d %H:%M")
    w["hours_off"] = round(best_gap, 1)
    return w


def get_weather_for_tournament(city: str, forecast_date: str = None) -> dict:
    """
    Fallback kad sat meca ILI utc offset grada nisu poznati (tada se ne smije pogadjati sat).
    Za mecheve s poznatim vremenom koristi se `weather_at_match_time` — vidi bug opisan ondje.
    - forecast_date=None or today → current weather (/data/2.5/weather)
    - forecast_date=tomorrow     → forecast API, uzima podnevni unos (gruba procjena)
    """
    if not WEATHER_KEY or not city:
        return {}
    import datetime as _dt
    today_str = _dt.date.today().isoformat()
    use_forecast = forecast_date and forecast_date != today_str

    try:
        if use_forecast:
            entries = [i["raw"] for i in get_forecast_series(city)]
            if not entries:
                return {}
            entry = None
            for e in entries:
                if e.get("dt_txt", "").startswith(forecast_date):
                    entry = e
                    if "12:00" in e.get("dt_txt", ""):
                        break
            if not entry:
                return {}
            return _entry_to_weather(entry)
        else:
            data = _get_external(
                "https://api.openweathermap.org/data/2.5/weather",
                params={"q": city, "appid": WEATHER_KEY, "units": "metric"}
            )
            if data:
                # Isti oblik kao forecast grana (ukljucujuci tlak) — inace bi mecevi koji
                # padnu na ovaj fallback tiho ostali bez tlaka i razblazili buducu korelaciju.
                return _entry_to_weather(data)
    except Exception:
        pass
    return {}


# ── Parse helpers ─────────────────────────────────────────────────────────────

def _extract_player_name(g: dict, side: str) -> str:
    sides = {"home": ["home", "player1", "first_player", "event_first_player"],
             "away": ["away", "player2", "second_player", "event_second_player"]}
    for key in sides.get(side, []):
        val = g.get(key)
        if isinstance(val, dict):
            return val.get("name", "") or val.get("player_name", "")
        if isinstance(val, str) and val:
            return val
    return ""


def _extract_player_id(g: dict, side: str) -> str:
    sides = {"home": ["home", "player1", "first_player"],
             "away": ["away", "player2", "second_player"]}
    for key in sides.get(side, []):
        val = g.get(key)
        if isinstance(val, dict):
            return str(val.get("id", "") or val.get("player_id", ""))
        # Try explicit id fields
    id_key = "home_id" if side == "home" else "away_id"
    return str(g.get(id_key, "") or g.get(f"player{1 if side=='home' else 2}_id", ""))


def _extract_round(g: dict) -> str:
    r = g.get("round", {})
    if isinstance(r, dict):
        return r.get("name", "") or r.get("slug", "")
    return str(r or "")


def _extract_score(g: dict) -> Optional[str]:
    score = g.get("score", {}) or g.get("result", {})
    if isinstance(score, dict):
        home_s = score.get("home", "") or score.get("current", {}).get("home", "")
        away_s = score.get("away", "") or score.get("current", {}).get("away", "")
        if home_s or away_s:
            return f"{home_s}-{away_s}"
    if isinstance(score, str) and score:
        return score
    return None


def _normalize_surface(surface: str, tournament_name: str) -> str:
    # API returns surface as: "Clay", "Hard", "Grass", "I.hard"
    # Prioritise the surface value from the API; use name only as fallback
    s  = surface.lower().strip()
    tn = tournament_name.lower()
    if s == "clay" or (not s and ("clay" in tn or "roland" in tn or "french" in tn)):
        return "Clay"
    if s == "grass" or (not s and ("grass" in tn or "wimbledon" in tn or "queens" in tn)):
        return "Grass"
    if s == "i.hard" or "indoor" in s:
        return "Indoor Hard"
    if "hard" in s:
        return "Hard"
    # fallback to tournament name only if surface field is empty
    if "clay" in tn or "roland" in tn or "french" in tn:
        return "Clay"
    if "grass" in tn or "wimbledon" in tn:
        return "Grass"
    return "Hard"


def _get_tournament_level(name: str, category: str = "") -> str:
    """Razina turnira iz imena i API-jevog `tier`.

    ── PAD ZBOG `tier = None`, POPRAVLJEN 19.09.2026 11:20 ─────────────────────
    Ovo je funkcija rusila CIJELI daily run 19.09.2026. `category.lower()` pada na
    `AttributeError` kad API vrati `tier = None`, a to radi za **svaki Davis Cup
    turnir** (provjereno na 7 susreta istog dana: CAN-FRA, CZE-USA, GER-CRO, CHI-ESP,
    AUT-BEL, GBR-ECU, KOR-IND — svi `tier=None`).

    `_get_tournament_level` se zove iz `get_matches_for_date`, koji je PRVI poziv
    dnevnog runa. Dakle run nije "preskakao Davis Cup" nego je umirao prije nego sto
    bi uopce dohvatio Grand Slam i ATP mecheve. Od pocetka tjedna Davis Cupa to bi se
    ponavljalo svaki dan.

    Deseti put isti obrazac (krivi/prazan kljuc iz API-ja), samo prvi put GLASAN
    umjesto tihog — vidi biljesku o tihim null kljucevima. Zato su od danas oba ulaza
    zasticena, ne samo `category`.

    ── DAVIS CUP JE OD 19.09.2026 VLASTITA RAZINA ──────────────────────────────
    Prije bi pao na zadnji `return "ATP 250"` i tiho se pomijesao s pravim ATP 250
    turnirima. To je stetno iz tri razloga, svi mjerljivi:
      1. Sve analize po RAZINI (ROI, stopa pogodaka) dobile bi 14 dnevnih meceva
         drukcijeg tipa u ATP 250 kosaru.
      2. Susret je "turnir" od 2-5 meceva, pa bi `_fit_ladder` (obrisan 26.09.2026,
         runda je od tada rucni unos) njegove `roundId`
         13/14 mapirao u "SF"/"F" — a K11 (rupa u R16/QF) reze korpus PO RUNDI.
         Dva lazna finala dnevno unistila bi to mjerenje.
      3. Davis Cup nema nista od onoga sto kod nas radi: 0 redaka u
         `tournament_history` (od 799), a The Odds API ga uopce ne nosi, pa nema ni
         konsenzusnog bonusa. Mora se moci odvojeno pratiti.

    ── ITF FUTURES, USPUT NADJENO 19.09.2026 ───────────────────────────────────
    `tier="Future"` (M15/M25) takodjer je padao na `"ATP 250"`, pa ga `_is_main_tour`
    NIJE hvatao (ono trazi rijec "future" u RAZINI, a razina je bila "ATP 250").
    U praksi nas je stitio screenshot gate — korisnik nikad ne screenshota M15 Belem —
    ali pogresna oznaka je bila ondje. Od danas je vlastita razina s limitom 0.
    """
    cat = (category or "").lower()
    n   = (name or "").lower()

    # Davis Cup / ekipna natjecanja PRVO — ime je jedini pouzdan trag jer je tier None.
    # 13.12.2026 20:43: popis imena živi na JEDNOM mjestu (`utils.helpers.TEAM_EVENT_KEYWORDS`);
    # od danas su sva ekipna natjecanja potpuno izvan modela (NEVER_ANALYZED_LEVELS).
    if any(x in n for x in TEAM_EVENT_KEYWORDS):
        return "Davis Cup"
    if any(x in cat for x in ["qual", "quali"]) or any(x in n for x in ["qualif", "quali"]):
        return "ATP Qualifying"
    # ATP FINALS (14.12.2026 09:32, nađeno u zimskoj reviziji): do danas nije imao pravilo pa je padao na
    # zadnji redak "ATP 250" — svih 15 analiza Torina 2026 zapisano je kao ATP 250, pa je i model u
    # promptu dobio krivu razinu, a K18b (hard ATP 250) brojao je 7 mečeva Finala (bez njih −5,3pp
    # umjesto +0,5pp). Next Gen ATP Finals NAMJERNO ostaje kako je bio (drukčija pravila igre).
    if ("finals" in cat and "next gen" not in n) or (
            any(x in n for x in ["atp finals", "tour finals"]) and "next gen" not in n):
        return "ATP Finals"
    if "grand slam" in cat or any(x in n for x in ["roland garros", "french open", "wimbledon",
                                                     "us open", "australian open"]):
        return "Grand Slam"
    if "masters 1000" in cat or "1000" in cat:
        return "ATP Masters 1000"
    if "500" in cat or "atp 500" in cat:
        return "ATP 500"
    if "challenger" in cat:
        return "ATP Challenger"
    if "future" in cat or "itf" in cat:
        return "ITF Futures"
    if "250" in cat or "atp 250" in cat:
        return "ATP 250"
    return "ATP 250"


# ── Tournament Draw History (F/SF/QF/R16, zadnje 3 sezone) ────────────────────

def get_tournament_seasons(tournament_id: str) -> list:
    """
    Dohvat liste sezona za turnir.
    Endpoint: GET /atp/tournament/seasons/{tournamentId}
    Vraća: [{season_id, year, name}] sortirano od najnovijih.
    """
    data = _get(f"/atp/tournament/seasons/{tournament_id}")
    if not data:
        return []
    raw = data.get("data", [])
    if not isinstance(raw, list):
        return []
    seasons = []
    for s in raw:
        try:
            date_str = s.get("date") or s.get("startDate") or ""
            year = int(date_str[:4]) if len(date_str) >= 4 else 0
            sid = s.get("id")
            if year and sid:
                seasons.append({"season_id": int(sid), "year": year, "name": s.get("name", "")})
        except (ValueError, TypeError):
            continue
    return sorted(seasons, key=lambda x: x["year"], reverse=True)


def _label_draw_rounds(matches: list) -> list:
    """
    Dodjeljuje oznake rundi (F/SF/QF/R16) na temelju pozicije od kraja turnira.
    Pozicija 0 (najviši roundId) = Finale, 1 = Polufinale, 2 = Četvrtfinale, 3 = R16.
    Radi za bilo koju veličinu draw-a (GS 128, ATP 250 32/48 itd.).
    """
    from collections import defaultdict
    by_round: dict = defaultdict(list)
    for m in matches:
        if m.get("result_type") in ("completed", "retired"):
            by_round[m.get("roundId", 0)].append(m)

    sorted_rounds = sorted(by_round.keys(), reverse=True)
    label_map = {0: "F", 1: "SF", 2: "QF", 3: "R16"}

    labeled = []
    for pos, rid in enumerate(sorted_rounds):
        label = label_map.get(pos)
        if label:
            for m in by_round[rid]:
                labeled.append({**m, "round_name": label})
    return labeled


def get_tournament_draw_history(tournament_id: str, tournament_name: str, years: int = 3) -> list:
    """
    Dohvaća F/SF/QF/R16 rezultate za zadnje N završenih sezona turnira.

    Koristi:
      1. GET /atp/tournament/seasons/{tournamentId} → lista sezona s ID-ovima
      2. GET /atp/tournament/results/{seasonId}     → mečevi te sezone

    Vraća: [{tournament_name, season_id, season_year, round_name,
              winner_name, winner_id, loser_name, loser_id, score}]
    """
    current_year = datetime.date.today().year

    seasons = get_tournament_seasons(tournament_id)
    if not seasons:
        print(f"  Nema sezona za {tournament_name} (ID: {tournament_id}) — preskačem.")
        return []

    past_seasons = [s for s in seasons if s["year"] < current_year][:years]
    if not past_seasons:
        return []

    base_name = tournament_name.split(" - ")[0].strip()
    all_results = []

    for season in past_seasons:
        season_id = season["season_id"]
        year = season["year"]

        data = _get(f"/atp/tournament/results/{season_id}")
        if not data:
            print(f"  Nema rezultata za {base_name} {year} (season_id={season_id}).")
            continue

        raw = data.get("data", {})
        matches = raw.get("singles", []) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
        if not matches:
            continue

        labeled = _label_draw_rounds(matches)

        for m in labeled:
            winner_id_str = str(m.get("match_winner", ""))
            p1 = m.get("player1") or {}
            p2 = m.get("player2") or {}
            p1_id = str(m.get("player1Id", p1.get("id", "")))
            p2_id = str(m.get("player2Id", p2.get("id", "")))

            if p1_id == winner_id_str:
                winner, loser, w_id, l_id = p1, p2, p1_id, p2_id
            else:
                winner, loser, w_id, l_id = p2, p1, p2_id, p1_id

            winner_name = winner.get("name", "")
            loser_name = loser.get("name", "")
            if not winner_name or not loser_name:
                continue

            all_results.append({
                "tournament_name": base_name,
                "season_id": season_id,
                "season_year": year,
                "round_name": m["round_name"],
                "winner_name": winner_name,
                "winner_id": w_id,
                "loser_name": loser_name,
                "loser_id": l_id,
                "score": m.get("result", ""),
            })

        n_this_year = sum(1 for r in all_results if r["season_year"] == year)
        print(f"  {base_name} {year}: {n_this_year} draw rezultata (F/SF/QF/R16)")

    return all_results


_court_pace_cache: dict = {}

# VREMENSKA ZONA GRADA DOMACINA. Koristi se SAMO za pretvorbu vremena pocetka meca u
# LOKALNO vrijeme turnira (31.07.2026, korisnikov zahtjev): mec koji korisniku u Zagrebu
# pocinje u 4 ujutro u Washingtonu se igra u 17h po suncu i vrucini — prognoza i sesija
# (dan/noc) moraju se vezati na lokalni sat mjesta. Nepoznat grad -> {} (nema nagadjanja).
#
# ── POPRAVLJENO 26.09.2026 17:04 (bila ZNANA GRESKA od 04.08.2026, rok listopad 2026) ──
# Do danas je ovdje stajala mapa FIKSNIH CJELOBROJNIH pomaka (`_CITY_UTC_OFFSET`), koja ne
# moze pratiti ljetno/zimsko vrijeme, polusatne zone ni zakonske promjene. Izmjereno
# 04.08.: 14 od 37 gradova krivo. Za ostatak sezone 2026 (kalendar provjeren 26.09.):
#     Almaty (19.10.)                 mapa +6, stvarno +5 (Kazahstan od 2024.)
#     Basel, Bec (26.10.), Pariz      mapa +2, stvarno +1 (zimsko vrijeme od 25.10.)
#     Bruxelles, Lyon, Stockholm,     NISU BILI U MAPI -> bez lokalnog sata, sesije i
#     Torino (ATP Finals)             prognoze po satu meca
#     Monte-Carlo, Rio de Janeiro     u mapi pod "monte carlo" i "rio", a API pise
#                                     "monte-carlo" i "rio de janeiro" -> nikad pogodjeni
# Sada: IANA zona po gradu, a pomak se racuna ZA TRENUTAK MECA preko pytz (vec ovisnost,
# vidi `utils/helpers.ZAGREB_TZ`). Adelaide daje +10,5; Los Cabos -7; Basel 25.10. prije
# 03:00 +2, poslije +1. Gradovi iz kalendara 2026 (glavni tour) su svi pokriveni; Davis
# Cup nema grad u nazivu i ostaje bez lokalnog sata, kao i dosad.
_CITY_TZ = {
    # Sjeverna Amerika
    "washington": "America/New_York", "cincinnati": "America/New_York",
    "new york": "America/New_York", "winston-salem": "America/New_York",
    "atlanta": "America/New_York", "miami": "America/New_York",
    "delray beach": "America/New_York", "toronto": "America/Toronto",
    "montreal": "America/Toronto", "indian wells": "America/Los_Angeles",
    "san diego": "America/Los_Angeles", "dallas": "America/Chicago",
    "houston": "America/Chicago", "los cabos": "America/Mazatlan",
    "acapulco": "America/Mexico_City",
    # Juzna Amerika
    "buenos aires": "America/Argentina/Buenos_Aires", "cordoba": "America/Argentina/Cordoba",
    "rio": "America/Sao_Paulo", "rio de janeiro": "America/Sao_Paulo",
    "santiago": "America/Santiago",
    # Europa
    "london": "Europe/London", "eastbourne": "Europe/London",
    "paris": "Europe/Paris", "lyon": "Europe/Paris", "metz": "Europe/Paris",
    "marseille": "Europe/Paris", "montpellier": "Europe/Paris",
    "madrid": "Europe/Madrid", "barcelona": "Europe/Madrid", "mallorca": "Europe/Madrid",
    "rome": "Europe/Rome", "turin": "Europe/Rome",
    "monte carlo": "Europe/Monaco", "monte-carlo": "Europe/Monaco",
    "hamburg": "Europe/Berlin", "munich": "Europe/Berlin", "stuttgart": "Europe/Berlin",
    "halle": "Europe/Berlin", "vienna": "Europe/Vienna", "kitzbuhel": "Europe/Vienna",
    "basel": "Europe/Zurich", "geneva": "Europe/Zurich", "gstaad": "Europe/Zurich",
    "umag": "Europe/Zagreb", "belgrade": "Europe/Belgrade",
    "bastad": "Europe/Stockholm", "stockholm": "Europe/Stockholm",
    "rotterdam": "Europe/Amsterdam", "'s-hertogenbosch": "Europe/Amsterdam",
    "antwerp": "Europe/Brussels", "brussels": "Europe/Brussels",
    "estoril": "Europe/Lisbon", "lisbon": "Europe/Lisbon",
    "bucharest": "Europe/Bucharest", "sofia": "Europe/Sofia",
    # Afrika i Bliski istok
    "marrakech": "Africa/Casablanca", "doha": "Asia/Qatar", "dubai": "Asia/Dubai",
    "tel aviv": "Asia/Jerusalem",
    # Azija
    "tokyo": "Asia/Tokyo", "beijing": "Asia/Shanghai", "shanghai": "Asia/Shanghai",
    "chengdu": "Asia/Shanghai", "hangzhou": "Asia/Shanghai", "hong kong": "Asia/Hong_Kong",
    "almaty": "Asia/Almaty", "astana": "Asia/Almaty",
    # Oceanija
    "melbourne": "Australia/Melbourne", "sydney": "Australia/Sydney",
    "adelaide": "Australia/Adelaide", "brisbane": "Australia/Brisbane",
    "auckland": "Pacific/Auckland",
}


def local_match_time(iso_utc: str, city: str) -> dict:
    """Pretvori UTC vrijeme početka meča u LOKALNO vrijeme turnira + sesiju (dan/noć).

    Povod (31.07.2026): polje `timeGame` iz fixtures API-ja je UVIJEK null, pa je
    context_snapshot.match_time bio prazan otkad je uveden (18.07.) — varijabla "sat meča"
    zapravo nikad nije postojala. Puni timestamp ipak stoji u polju `date`
    (npr. "2026-08-01T03:00:00.000Z"), pa ga ovdje pretvaramo u lokalni sat grada domaćina.

    Vraća {"local_time": "HH:MM", "session": "day|night", "utc_offset": sati, "local_date"}
    ili {} ako grad nije poznat (nikad ne nagađamo — bolje bez podatka nego s krivim).
    `utc_offset` je cijeli broj osim za polusatne zone (Adelaide 10.5); od 26.09.2026
    racuna se za trenutak meca, ne kao konstanta grada — vidi blok iznad `_CITY_TZ`."""
    if not iso_utc or not city:
        return {}
    zone = _CITY_TZ.get(city.lower().strip())
    if not zone:
        return {}
    try:
        base = datetime.datetime.fromisoformat(str(iso_utc).replace("Z", "+00:00"))
    except ValueError:
        return {}
    if base.tzinfo is None:
        base = base.replace(tzinfo=datetime.timezone.utc)
    import pytz
    local = base.astimezone(pytz.timezone(zone))
    offset = local.utcoffset().total_seconds() / 3600.0
    offset = int(offset) if offset == int(offset) else offset
    # Sesija: dnevna do 18h lokalno, inače noćna (US hard noćne sesije su hladnije i sporije)
    session = "day" if 6 <= local.hour < 18 else "night"
    # local_date (04.08.2026): LOKALNI datum turnira, koji NIJE uvijek isti kao datum meča u
    # API-ju/screenshotu. Večernja sesija u Montrealu (19:00 ET) pada u sljedeći UTC dan, pa
    # bi prognoza tražena po "datumu meča" pogodila krivi dan. Isti cross-day problem koji je
    # 27.07. već uhvaćen kod screenshot gatea.
    return {"local_time": local.strftime("%H:%M"), "session": session, "utc_offset": offset,
            "local_date": local.strftime("%Y-%m-%d")}


def get_court_pace(tournament_id: str, tournament_name: str = "") -> dict:
    """Proxy za brzinu terena: udio setova odigranih u tiebreaku na ovom turniru ove sezone.

    Zašto ovako (31.07.2026): Tennis_Surface_Analysis.docx kaže da je "tretiranje svih hard
    terena jednako najčešća greška u modeliranju te podloge", a pravi Court Pace Index
    (Hawkeye CPI) nije javno dostupan ni na jednom pristupačnom API-ju. Rezultate turnira
    ionako dohvaćamo svaku večer, pa se iz score stringova broj tiebreakova računa BEZ
    IJEDNOG dodatnog API poziva. Izmjereno: Washington (hard) 15.8% setova u tiebreaku vs
    Estoril (clay) 7.5% — signal jasno razlikuje brze od sporih terena.

    Vraća {"tb_pct": float, "sets": int, "label": "fast|medium|slow"} ili {} bez podataka."""
    if not tournament_id:
        return {}
    if tournament_id in _court_pace_cache:
        return _court_pace_cache[tournament_id]
    results = get_current_season_results(tournament_id)
    tb = sets = 0
    for r in results:
        score = str(r.get("score") or "")
        for token in score.split():
            if "-" not in token:
                continue
            sets += 1
            if "(" in token:
                tb += 1
    out = {}
    if sets >= 20:      # ispod ~20 setova uzorak je prešaren da bi značio išta
        pct = round(tb / sets * 100, 1)
        # Pragovi iz izmjerenog raspona: clay ~7%, medium hard ~12%, fast hard ~16%+
        label = "fast" if pct >= 14 else ("slow" if pct < 9 else "medium")
        out = {"tb_pct": pct, "sets": sets, "label": label}
    _court_pace_cache[tournament_id] = out
    return out


def get_current_season_results(tournament_id: str) -> list:
    """Svi odigrani mečevi TEKUĆE sezone turnira: parovi imena + pobjednik.

    Endpointi: GET /atp/tournament/seasons/{tournamentId} → season_id tekuće godine,
               GET /atp/tournament/results/{seasonId}     → mečevi s match_winner.

    Povod (26.07.2026): /atp/fixtures je čisti raspored i NIKAD ne nosi pobjednika
    (provjereno sirovim odgovorom — ključevi su samo id/date/roundId/playerXId/live/...),
    pa je večernji korak razrješavanja analyzed_matches od 18.07. razriješio 0/421
    analiza: kalibracijska tablica prazna, hard-revalidacijski okidač slijep. Ovo je
    jedini izvor pobjednika koji ne traži player_id — 2 API poziva po turniru.
    """
    if not tournament_id:
        return []
    current_year = datetime.date.today().year
    seasons = get_tournament_seasons(tournament_id)
    season = next((s for s in seasons if s.get("year") == current_year), None)
    if not season:
        return []
    data = _get(f"/atp/tournament/results/{season['season_id']}")
    if not data:
        return []
    raw = data.get("data", {})
    matches = raw.get("singles", []) if isinstance(raw, dict) else (raw if isinstance(raw, list) else [])
    out = []
    for m in matches:
        w_id = str(m.get("match_winner") or "")
        p1 = m.get("player1") or {}
        p2 = m.get("player2") or {}
        p1_id = str(m.get("player1Id", p1.get("id", "")))
        p2_id = str(m.get("player2Id", p2.get("id", "")))
        p1_name = p1.get("name", "")
        p2_name = p2.get("name", "")
        if not w_id or not p1_name or not p2_name:
            continue
        winner = p1_name if w_id == p1_id else p2_name if w_id == p2_id else ""
        if not winner:
            continue
        out.append({"player1": p1_name, "player2": p2_name,
                    "winner": winner, "score": str(m.get("result") or "")})
    return out
