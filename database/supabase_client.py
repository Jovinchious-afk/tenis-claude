"""
Supabase REST API klijent — direktni HTTP pozivi, bez supabase Python paketa.
Koristi samo 'requests' koji je standardno dostupan. Kompatibilan s Python 3.14+.
"""
import os
import json
import datetime
import requests
from typing import Optional
from dotenv import load_dotenv

load_dotenv()


def _get_config():
    url = os.environ.get("SUPABASE_URL") or _streamlit_secret("SUPABASE_URL")
    key = os.environ.get("SUPABASE_KEY") or _streamlit_secret("SUPABASE_KEY")
    if not url or not key:
        raise ValueError("SUPABASE_URL i SUPABASE_KEY moraju biti postavljeni u .env ili Streamlit Secrets")
    return url.rstrip("/"), key


def _streamlit_secret(key: str) -> Optional[str]:
    try:
        import streamlit as st
        return st.secrets.get(key)
    except Exception:
        return None


def _headers(key: str, prefer: str = None, content_type: bool = True) -> dict:
    h = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
    }
    if content_type:
        h["Content-Type"] = "application/json"
    if prefer:
        h["Prefer"] = prefer
    return h


def _rest(method: str, table: str, params: dict = None, body=None, prefer: str = None) -> list:
    url, key = _get_config()
    endpoint = f"{url}/rest/v1/{table}"
    headers = _headers(key, prefer=prefer)
    try:
        r = requests.request(
            method,
            endpoint,
            headers=headers,
            params=params,
            json=body,
            timeout=15
        )
        r.raise_for_status()
        if r.content:
            return r.json() if isinstance(r.json(), list) else [r.json()] if r.json() else []
        return []
    except requests.HTTPError as e:
        print(f"Supabase HTTP greška [{method} {table}]: {e.response.status_code} — {e.response.text[:200]}")
        return []
    except Exception as e:
        print(f"Supabase greška [{method} {table}]: {e}")
        return []


def _select(table: str, select: str = "*", filters: dict = None, order: str = None,
            limit: int = None) -> list:
    params = {"select": select}
    if order:
        params["order"] = order
    if limit:
        params["limit"] = str(limit)
    if filters:
        params.update(filters)
    return _rest("GET", table, params=params)


def _insert(table: str, data) -> list:
    body = data if isinstance(data, list) else [data]
    return _rest("POST", table, body=body, prefer="return=representation")


def _update(table: str, data: dict, filters: dict) -> list:
    params = {}
    params.update(filters)
    return _rest("PATCH", table, params=params, body=data, prefer="return=representation")


def _upsert(table: str, data: dict, on_conflict: str = None) -> list:
    params = {}
    prefer = "return=representation,resolution=merge-duplicates"
    if on_conflict:
        params["on_conflict"] = on_conflict
    return _rest("POST", table, params=params, body=data, prefer=prefer)


# ── Tickets ───────────────────────────────────────────────────────────────────

def save_ticket(ticket_data: dict) -> dict:
    result = _insert("tickets", ticket_data)
    return result[0] if result else {}


def update_ticket_status(ticket_id: str, status: str, actual_win: float = None) -> None:
    data = {"status": status}
    if actual_win is not None:
        data["actual_win"] = actual_win
    if status in ("won", "lost"):
        data["resolved_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    _update("tickets", data, {"id": f"eq.{ticket_id}"})


# B1.7 (14.12.2026 10:30, neovisni QA zimske revizije): ponovni dnevni run istog dana više NE BRIŠE stari
# tiket — stari dobiva status `zamijenjen` i ostaje u bazi s nogama (Design Doc P1, stavka 6). Takav tiket
# ne ulazi ni u listić ni u statistiku: `get_tickets` i `get_ticket_by_date` ga po zadanom preskaču.
SUPERSEDED_STATUS = "zamijenjen"


def get_tickets(limit: int = 50, status: str = None) -> list:
    """Tiketi od najnovijeg. Bez `status`: svi OSIM zamijenjenih (14.12.2026 10:30). Zamijenjeni se
    dohvaćaju izričito: `get_tickets(status="zamijenjen")`."""
    filters = {}
    if status:
        filters["status"] = f"eq.{status}"
    else:
        filters["status"] = f"neq.{SUPERSEDED_STATUS}"
    tickets = _select("tickets", select="*", filters=filters, order="ticket_date.desc", limit=limit)
    for t in tickets:
        matches = _select("ticket_matches", filters={"ticket_id": f"eq.{t['id']}"})
        t["ticket_matches"] = matches
    return tickets


def get_ticket_by_date(date_str: str) -> Optional[dict]:
    """VAŽEĆI tiket za dan: zamijenjeni se preskaču, a od više važećih uzima se najnoviji
    (14.12.2026 10:30; prije: prvi koji baza vrati, bez reda)."""
    results = _select("tickets", filters={"ticket_date": f"eq.{date_str}",
                                          "status": f"neq.{SUPERSEDED_STATUS}"},
                      order="created_at.desc", limit=1)
    if not results:
        return None
    t = results[0]
    t["ticket_matches"] = _select("ticket_matches", filters={"ticket_id": f"eq.{t['id']}"})
    return t


# P1 — POVIJEST TIKETA SE NE GUBI (13.12.2026 20:48; korisnik u zimskoj reviziji: "zapisivanje stvarno
# odigranih parova i očuvanje povijesti tiketa smatram najvećim prioritetom"). Do danas je ponovni dnevni
# run istog dana (i gumb za brisanje na listiću) TRAJNO brisao raniji tiket i sve njegove noge — ako je
# prvi tiket već bio uplaćen, o njemu nije ostao trag. Sada se tiket prije brisanja sprema u
# `tickets_povijest` (append-only; tablica iz migracije 13.12.2026 u database/schema.sql). Ponovni run
# ostaje dopušten (zabranu je korisnik ranije odbio). Ako tablica još ne postoji, ispiše se upozorenje i
# radi se kao prije — dnevni run nikad ne smije pasti zbog arhive.
def archive_ticket(ticket: dict, reason: str) -> bool:
    """Spremi tiket i njegove noge u `tickets_povijest`. True = spremljeno."""
    if not ticket or not ticket.get("id"):
        return False
    try:
        legs = ticket.get("ticket_matches")
        if legs is None:
            legs = _select("ticket_matches", filters={"ticket_id": f"eq.{ticket['id']}"})
        head = {k: v for k, v in ticket.items() if k != "ticket_matches"}
        row = {"ticket_id": str(ticket["id"]),
               "ticket_date": (str(ticket.get("ticket_date") or "")[:10] or None),
               "reason": str(reason or "")[:200], "ticket": head, "legs": legs or []}
        if _insert("tickets_povijest", row):
            print(f"  Tiket {row['ticket_date']} ({len(legs or [])} nogu) spremljen u tickets_povijest: {reason}")
            return True
    except Exception as e:  # noqa: BLE001 — arhiva nikad ne ruši run
        print(f"  Arhiva tiketa: greška ({str(e)[:80]})")
    print("  !!! Tiket NIJE arhiviran u tickets_povijest (tablica ne postoji? Pokreni migraciju 13.12.2026 "
          "iz database/schema.sql).")
    return False


def supersede_ticket(ticket: dict, reason: str) -> str:
    """Ponovni run istog dana (B1.7, 14.12.2026 10:30): stari tiket se NE briše nego dobiva status
    `zamijenjen` — noge ostaju povezane s njim, večernji rezultati ih i dalje rješavaju, a kopija s
    razlogom i vremenom ide i u `tickets_povijest`.

    Dok migracija (blok 13.12.2026 u database/schema.sql, točka 4) ne doda status u CHECK, baza odbija
    `zamijenjen` — tada se radi kao do sada: arhiva pa brisanje, uz glasno upozorenje.
    Vraća: "zamijenjen" | "arhiviran i obrisan" | "obrisan" | "" (nema tiketa)."""
    tid = str((ticket or {}).get("id") or "")
    if not tid:
        return ""
    rows = _update("tickets", {"status": SUPERSEDED_STATUS}, {"id": f"eq.{tid}"})
    if any(str((r or {}).get("status")) == SUPERSEDED_STATUS for r in rows or []):
        archive_ticket(ticket, reason)  # kopija sa starim statusom, razlogom i vremenom; neuspjeh ne smeta
        print(f"  Stari tiket {ticket.get('ticket_date')} (ID {tid}) NIJE obrisan: status 'zamijenjen', "
              f"noge sačuvane ({reason}).")
        return SUPERSEDED_STATUS
    print("  !!! Baza ne prihvaća status 'zamijenjen' (migracija iz database/schema.sql, blok 13.12.2026, "
          "još nije pokrenuta?) — stari tiket arhiviram i brišem KAO PRIJE.")
    archived = archive_ticket(ticket, reason)
    delete_ticket(tid)
    return "arhiviran i obrisan" if archived else "obrisan"


def delete_ticket(ticket_id: str) -> bool:
    """Briše tiket i sve njegove mečeve iz baze. Prije toga pozovi `archive_ticket` (od 13.12.2026 20:48).
    Dnevni run ga od 14.12.2026 10:30 ne zove izravno nego preko `supersede_ticket` (samo kao rezervu)."""
    try:
        _rest("DELETE", "ticket_matches", params={"ticket_id": f"eq.{ticket_id}"})
        _rest("DELETE", "tickets", params={"id": f"eq.{ticket_id}"})
        return True
    except Exception as e:
        print(f"Greška brisanja tiketa {ticket_id}: {e}")
        return False


# ── Ticket Matches ────────────────────────────────────────────────────────────

# Stupci dodani 2026-07-26 (A1) koji možda još ne postoje na starijim instancama baze.
# Ako insert padne zbog njih, ponavljamo bez njih — spremanje tiketa NIKAD ne smije pasti
# zbog opcionalnog polja (vidi ALTER TABLE u database/schema.sql).
_OPTIONAL_TM_COLS = ("player1_id", "player2_id", "market_snapshot")
# P1 (13.12.2026 20:48): izvor noge ("model" / "nos-autsajder") i modelov pick. Novi stupci traže migraciju
# (blok "13.12.2026" u database/schema.sql). Dok je korisnik ne pokrene, upis prvo pokuša BEZ SAMO ovih
# dvaju (da se ne izgube player ID-evi i market_snapshot), a tek onda bez svih opcionalnih.
_NEW_TM_COLS_2026_12 = ("pick_source", "model_pick")


def _strip_cols(matches: list, cols: tuple) -> list:
    return [{k: v for k, v in m.items() if k not in cols} for m in matches]


def save_market_lines(rows: list) -> int:
    """Sprema cijene POJEDINACNIH kladionica u `market_lines`. Vraca broj upisanih.

    Best-effort, isti obrazac kao `save_match_stats`: ako tablica jos ne postoji, upis se
    tiho preskace i ostatak runa radi normalno (vidi CREATE TABLE u database/schema.sql).
    Upsert po (event_id, bookmaker, captured_at) — ponovno pokretanje istog dana ne stvara
    duplikate.
    """
    if not rows:
        return 0
    try:
        # U komadima: jedan run zna dati 1500+ redaka (32 meca x 46 kladionica).
        n = 0
        for i in range(0, len(rows), 500):
            _upsert("market_lines", rows[i:i + 500],
                    on_conflict="event_id,bookmaker,captured_at")
            n += len(rows[i:i + 500])
        return n
    except Exception as e:
        print(f"  market_lines preskoceno ({str(e)[:70]}) — pokreni CREATE TABLE iz schema.sql.")
        return 0


def save_ticket_matches(matches: list) -> bool:
    """Upis nogu tiketa. Vraca True ako su noge spremljene.

    GLASNO OD 26.09.2026 20:50 — do tada je neuspjeh bio TIH: `_rest` na HTTP gresci vraca
    praznu listu, fallback isto, i funkcija bi se vratila bez traga. Tako je 26.09. pravi
    tiket (Hurkacz, Vacherot, Marozsan @4,56) ostao bez ijedne noge jer je `match_time`
    dobio 24 znaka u stupcu VARCHAR(20) (vidi `ticket_builder._leg_time`). Sada: obrambeno
    rezanje tekstualnih polja na sirinu stupca, i ako upis ipak padne — vika u logu.
    """
    if not matches:
        return True
    _widths = {"match_time": 20, "round": 80, "risk_level": 20, "result": 20,
               "tournament_level": 50, "surface": 50}
    matches = [{k: (v[:_widths[k]] if k in _widths and isinstance(v, str) else v)
                for k, v in m.items()} for m in matches]
    result = _insert("ticket_matches", matches)
    if result:
        return True
    # 13.12.2026 20:48: prvo bez SAMO novih stupaca (P1) — migracija možda još nije pokrenuta.
    no_new = _strip_cols(matches, _NEW_TM_COLS_2026_12)
    if no_new != matches:
        print("  Upis nogu bez pick_source/model_pick (pokreni migraciju 13.12.2026 iz database/schema.sql). "
              "Izvor noge i dalje piše u risk_notes ('NOS-AUTSAJDER').")
        if _insert("ticket_matches", no_new):
            return True
    # Fallback: možda tablica nema opcionalne stupce — probaj bez njih
    stripped = _strip_cols(matches, _OPTIONAL_TM_COLS + _NEW_TM_COLS_2026_12)
    if stripped != matches:
        print("  Upis tiketa bez opcionalnih stupaca (player1_id/player2_id/market_snapshot "
              "ne postoje — pokreni ALTER TABLE iz database/schema.sql).")
        if _insert("ticket_matches", stripped):
            return True
    print("!!! NOGE TIKETA NISU SPREMLJENE — tiket postoji, ali se bez nogu NE MOZE "
          "razrijesiti. Pogledaj Supabase gresku iznad i popravi prije sljedeceg runa.")
    return False


def update_match_result(match_id: str, result: str, actual_winner: str,
                        actual_score: str = None) -> None:
    data = {
        "result": result,
        "actual_winner": actual_winner,
        "resolved_at": datetime.datetime.now(datetime.timezone.utc).isoformat()
    }
    if actual_score:
        data["actual_score"] = actual_score
    _update("ticket_matches", data, {"id": f"eq.{match_id}"})


def save_match_stats(match_id: str, match_stats: dict) -> None:
    """Best-effort: sprema sirove post-match statistike u match_stats (JSONB).
    Namjerno ODVOJENO od update_match_result — ako stupac match_stats još ne
    postoji u bazi, ovo tiho padne, ali upis rezultata (won/lost) ostaje siguran."""
    if not match_stats:
        return
    _update("ticket_matches", {"match_stats": match_stats}, {"id": f"eq.{match_id}"})


def save_loss_analysis(match_id: str, analysis: str) -> None:
    _update("ticket_matches", {"loss_analysis": analysis, "analysis_done": True}, {"id": f"eq.{match_id}"})


def get_pending_matches() -> list:
    today = datetime.date.today().isoformat()
    return _select("ticket_matches", filters={
        "result": "eq.pending",
        "match_date": f"lte.{today}"
    })


def get_lost_matches_needing_analysis() -> list:
    """Izgubljene noge bez analize gubitka. Noge ZAMIJENJENIH tiketa (ponovni run istog dana) se
    preskaču (14.12.2026 10:30): isti meč je gotovo uvijek i na novom tiketu, a analiza je plaćeni
    poziv — bez ovoga bi se isti gubitak analizirao dvaput."""
    legs = _select("ticket_matches", filters={
        "result": "eq.lost",
        "analysis_done": "eq.false"
    })
    if not legs:
        return legs
    zam = {str(t.get("id")) for t in _select("tickets", select="id",
                                             filters={"status": f"eq.{SUPERSEDED_STATUS}"})}
    return [l for l in legs if str(l.get("ticket_id")) not in zam]


def reset_loss_analyses() -> int:
    """Resetira sve analize gubitaka da se mogu ponovo generirati s ispravnim podacima."""
    result = _rest("PATCH", "ticket_matches",
                   params={"result": "eq.lost", "analysis_done": "eq.true"},
                   body={"analysis_done": False, "loss_analysis": None},
                   prefer="return=representation")
    count = len(result)
    print(f"Reset {count} loss analyses for re-generation.")
    return count


def get_analyzed_lost_matches(limit: int = 20) -> list:
    return _select("ticket_matches", filters={
        "result": "eq.lost",
        "analysis_done": "eq.true"
    }, order="resolved_at.desc", limit=limit)


def get_won_matches(limit: int = 40) -> list:
    """Razriješeni dobitni parovi — koristi se za učenje iz uspješnih tipova
    (kontrast naspram gubitaka pri korekciji težina)."""
    return _select("ticket_matches", filters={
        "result": "eq.won"
    }, order="resolved_at.desc", limit=limit)


def get_recent_lost_matches(days: int = 14) -> list:
    """Izgubljeni pickovi zadnjih N dana — za Fery veto (hard revizija 2026-07-18,
    korekcija istog dana: 21→14 dana, dovoljno za pokriti trajanje Grand Slama).
    Igrač koji nas je srušio 2+ puta u istom turniru ne smije se više fade-ati u
    njemu. Vraća player1/player2/pick/actual_winner/tournament/match_date."""
    since = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    return _select("ticket_matches",
                   select="player1,player2,pick,actual_winner,tournament,match_date",
                   filters={"result": "eq.lost", "match_date": f"gte.{since}"})


# ── Model Weights ─────────────────────────────────────────────────────────────

def _surface_key(surface: str) -> str:
    """Normalise surface string to 'clay' | 'grass' | 'hard'."""
    s = surface.lower().strip()
    if "clay" in s:       return "clay"
    if "grass" in s:      return "grass"
    return "hard"  # hard, indoor hard, default


def get_active_weights(surface: str = "hard") -> dict:
    """Load active weights for the given surface. Falls back to hard if not found."""
    sk = _surface_key(surface)
    # Try surface-specific record first (surface stored inside weights JSON)
    results = _select("model_weights", filters={"is_active": "eq.true", "weights->>surface": f"eq.{sk}"}, order="version.desc", limit=1)
    if not results:
        # Fallback: any active record without surface key (legacy v1-v3)
        results = _select("model_weights", filters={"is_active": "eq.true"}, order="version.desc", limit=1)
    if results:
        raw = results[0].get("weights", {})
        w = json.loads(raw) if isinstance(raw, str) else dict(raw)
        w.pop("surface", None)  # remove surface tag before returning numeric weights
        return w
    from config.model_config import DEFAULT_WEIGHTS
    return DEFAULT_WEIGHTS


def get_active_weight_version(surface: str = "hard"):
    """Broj verzije aktivnih težina za podlogu (npr. 15) ili None.

    Svrha (26.07.2026): žig u context_snapshot.model_stamp — omogućuje kasnije EGZAKTNO
    rezanje kalibracijskog korpusa po erama modela (dosad se era rekonstruirala iz datuma
    revizija u MODEL_CHANGELOG-u, što radi, ali ručno je)."""
    sk = _surface_key(surface)
    results = _select("model_weights", select="version",
                      filters={"is_active": "eq.true", "weights->>surface": f"eq.{sk}"},
                      order="version.desc", limit=1)
    if not results:
        results = _select("model_weights", select="version",
                          filters={"is_active": "eq.true"}, order="version.desc", limit=1)
    return results[0].get("version") if results else None


def get_active_weight_version_date(surface: str = "hard") -> str:
    """Returns the created_at date of the active weights for a given surface."""
    sk = _surface_key(surface)
    results = _select("model_weights", select="created_at",
                      filters={"is_active": "eq.true", "weights->>surface": f"eq.{sk}"},
                      order="version.desc", limit=1)
    if not results:
        results = _select("model_weights", select="created_at",
                          filters={"is_active": "eq.true"}, order="version.desc", limit=1)
    if results:
        return (results[0].get("created_at") or "")[:10]
    return "2000-01-01"


def save_new_weights(weights: dict, reason: str, triggered_by: str, surface: str = "hard") -> None:
    """Save new surface-specific weights. Deactivates only the previous record for that surface."""
    sk = _surface_key(surface)
    weights_to_save = {"surface": sk, **{k: v for k, v in weights.items() if k != "surface"}}
    # Deactivate only same-surface active weights
    old = _select("model_weights", select="id", filters={"is_active": "eq.true", "weights->>surface": f"eq.{sk}"})
    for row in old:
        _update("model_weights", {"is_active": False}, {"id": f"eq.{row['id']}"})
    current = _select("model_weights", select="version", order="version.desc", limit=1)
    next_version = (current[0]["version"] + 1) if current else 2
    _insert("model_weights", {
        "version": next_version,
        "weights": weights_to_save,
        "is_active": True,
        "update_reason": reason,
        "triggered_by": triggered_by
    })


def get_weight_history() -> list:
    return _select("model_weights", order="version.desc", limit=20)


# ── Performance Log ───────────────────────────────────────────────────────────

def upsert_performance_log(log_data: dict) -> None:
    _upsert("performance_log", log_data, on_conflict="log_date")


def get_performance_history(days: int = 60) -> list:
    since = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    return _select("performance_log", filters={"log_date": f"gte.{since}"}, order="log_date")


# ── Analyzed Matches ──────────────────────────────────────────────────────────

def stable_match_key(match_date, player1: str, player2: str) -> str:
    """Stabilan, nepromjenjiv ključ meča: datum + oba igrača (normalizirano, sortirano).

    KRITIČNO (31.07.2026): dosad se kao ključ upserta koristio API-jev fixture `id`, ali
    on NIJE stabilan — API ga s vremenom PRENAMJENJUJE drugom meču. Dokaz: id=1216 je u
    našoj bazi bio Majchrzak-Paul (28.07.), a u API-ju danas pripada meču Echargui-Lee
    (25.07.). Kad se ID reciklira, upsert prepiše imena i predikciju novim mečem, ali
    actual_winner/prediction_correct ostanu od STAROG meča → 55/78 hard analiza je nosilo
    pobjednika s clay turnira (npr. Majchrzak-Paul -> 'Quentin Halys'). Kalibracijska
    tablica za hard bila je 70% smeće, a auto-feedback je iz toga učio.
    Ovaj ključ ovisi samo o stvarnom identitetu meča i ne može se reciklirati."""
    d = str(match_date or "")[:10]
    a = _norm_player_key(player1)
    b = _norm_player_key(player2)
    lo, hi = sorted([a, b])          # sortirano → otporno na zamjenu p1/p2 između runova
    return f"{d}|{lo}|{hi}"


def _norm_player_key(name: str) -> str:
    """Ime igrača svedeno na ključ: bez dijakritika, mala slova, jedan razmak.

    Koristi istu transliteraciju kao data_fetcher._strip_diacritics (đ→dj itd.) da isti
    igrač NIKAD ne dobije dva različita ključa ovisno o tome piše li izvor "Međedović"
    ili "Medjedovic" — inače bi se stvorila dva zapisa za isti meč."""
    from agent.data_fetcher import _strip_diacritics
    s = _strip_diacritics(str(name or ""))
    return " ".join(s.lower().replace("-", " ").split())


def find_existing_analysis(tournament: str, player1: str, player2: str,
                           match_date, window_days: int = 3,
                           select: str = "id,external_match_id,match_date,player1,player2,tournament") -> dict:
    """Traži VEĆ POSTOJEĆU analizu istog meča u rasponu ±window_days dana.

    ZAŠTO (07.08.2026, korisnikov nalaz): `stable_match_key` sadrži datum, a datum NIJE
    stabilan. Mečeve dohvaćamo za danas+sutra(+prekosutra), pa isti meč prvo vidimo pod
    provizornim datumom, a idući dan pod stvarnim — API ga pomakne kad se raspored slegne
    ili kad padne kiša. Ključ se time promijeni, upsert promaši postojeći redak i nastane
    DRUGI zapis za isti meč. Izmjereno na 399 redaka: 45 parova, 90 redaka (22,6% korpusa),
    a kod 44 od 45 su OBA retka razriješena istim pobjednikom — jer `_build_season_winner_lookup`
    traži pobjednika po imenima, bez datuma. Kalibracija je te mečeve brojala dvaput
    (Montreal: 82 "razriješena" retka = zapravo 62 meča; cap_enforced 11W-1L = zapravo 8W-1L,
    P 0,034 -> 0,104).

    Identitet meča je zato od danas trojka (turnir, par igrača, ±3 dana), a NE `external_match_id`
    — taj je sada samo neizmjenjivi ID retka. Prag od 3 dana je korisnikov; provjeren na
    postojećim podacima: svih 45 duplikata pada unutar 3 dana, nijedan izvan.

    Siguran je jer se u eliminacijskom ždrijebu isti par ne može sresti dvaput. Round-robin
    (ATP Finals) je jedina iznimka, ali ondje se par sretne jednom po skupini pa ni to ne
    smeta unutar 3 dana.
    """
    if not (tournament and player1 and player2 and match_date):
        return {}
    try:
        d = datetime.date.fromisoformat(str(match_date)[:10])
    except ValueError:
        return {}
    lo = (d - datetime.timedelta(days=window_days)).isoformat()
    hi = (d + datetime.timedelta(days=window_days)).isoformat()
    # Filtrira se SAMO po datumu, a turnir/igrači se uspoređuju u Pythonu. Razlog: nazivi
    # turnira sadrže razmake, crtice i apostrofe ("Libema Open - 's-Hertogenbosch"), pa bi
    # `eq.` filter ovisio o tome kako PostgREST tumači te znakove. Prozor je ionako 7 dana
    # (nekoliko desetaka redaka), pa je usporedba u Pythonu jeftinija od tog rizika.
    # `select` je parametar od 26.09.2026 20:28: analiza gubitka (feedback_analyzer)
    # istim pravilom identiteta meca trazi i OBJE kvote i `context_snapshot` (runda,
    # konsenzus). Ista funkcija, isto pravilo — ne drugi, prepisani nacin uparivanja.
    if "tournament" not in select:
        select += ",tournament"
    for _need in ("player1", "player2", "match_date"):
        if _need not in select.split(","):
            select += f",{_need}"
    rows = _select("analyzed_matches",
                   select=select,
                   filters={"and": f"(match_date.gte.{lo},match_date.lte.{hi})"})
    want = tuple(sorted([_norm_player_key(player1), _norm_player_key(player2)]))
    tkey = " ".join(str(tournament).lower().split())
    for r in rows:
        if " ".join(str(r.get("tournament") or "").lower().split()) != tkey:
            continue
        if tuple(sorted([_norm_player_key(r.get("player1")),
                         _norm_player_key(r.get("player2"))])) == want:
            return r
    return {}


def _cuvaj_povijest_nosa(data: dict, existing: dict) -> None:
    """P1 — TRAG TIKETA SE NE SMIJE IZGUBITI PONOVNOM ANALIZOM (13.12.2026 20:48).

    Isti meč se analizira i idući dan (tiket 09.11., ponovna analiza 10.11.), a upsert prepiše cijelu
    `context_snapshot`. Time je nestajao `nos_odluka` s oznakom `na_tiketu` / `bez_nosa_na_tiketu`:
    revizija 13.12.2026 našla je 13 od 39 prepisanih snimki od 09.11. i 2 izgubljene oznake tiketa
    (Kecmanović, Alcaraz–Cobolli), pa je K27b brojao 4 nos-autsajdera umjesto 5.
    Sada se prethodni `nos_odluka` (i njegova povijest) premješta u `nos_odluka_povijest` (zadnjih 10),
    a `nos_na_tiketu_prvo` čuva PRVU oznaku tiketa. Nikad ne ruši upis."""
    try:
        cs = data.get("context_snapshot")
        if not isinstance(cs, dict) or not existing:
            return
        def _js(v):
            if isinstance(v, str):
                try:
                    return json.loads(v)
                except ValueError:
                    return None
            return v
        old_now, old_hist = _js(existing.get("nos_now")), _js(existing.get("nos_hist"))
        hist = [h for h in (old_hist if isinstance(old_hist, list) else []) if isinstance(h, dict)]
        if isinstance(old_now, dict) and old_now:
            hist.append(old_now)
        if not hist:
            return
        cs["nos_odluka_povijest"] = hist[-10:]
        prvo = next((h.get("na_tiketu") for h in hist if h.get("na_tiketu")), None)
        if prvo:
            cs["nos_na_tiketu_prvo"] = prvo
    except Exception as e:  # noqa: BLE001
        print(f"  (povijest nosa nije sačuvana: {str(e)[:60]})")


def save_analyzed_match(match_data: dict) -> None:
    """Upsert analize. Ključ je STABILAN (datum+igrači), ne API fixture id — vidi
    stable_match_key za razlog. external_match_id se prepisuje ovdje da pozivatelji
    ne moraju znati za promjenu.

    Od 07.08.2026 prije upisa traži postojeći zapis istog meča u ±3 dana (vidi
    `find_existing_analysis`). Ako ga nađe, ZADRŽAVA njegov `external_match_id` pa upsert
    pogodi taj redak umjesto da otvori novi — ali `match_date` se osvježi na NOVIJI datum,
    jer je to datum kad je meč stvarno odigran, a na njega vežemo vrijeme i vremenske uvjete.
    """
    data = dict(match_data)
    data["external_match_id"] = stable_match_key(
        data.get("match_date"), data.get("player1"), data.get("player2"))
    # P1 (13.12.2026 20:48): uz postojeći redak čita se i njegov zapis nosa (mali JSON odsječci, ne cijela
    # snimka), da ga ponovna analiza ne izbriše — vidi `_cuvaj_povijest_nosa`.
    existing = find_existing_analysis(
        data.get("tournament"), data.get("player1"), data.get("player2"), data.get("match_date"),
        select="id,external_match_id,match_date,player1,player2,tournament,"
               "nos_now:context_snapshot->nos_odluka,nos_hist:context_snapshot->nos_odluka_povijest")
    _cuvaj_povijest_nosa(data, existing)
    if existing and existing.get("external_match_id") != data["external_match_id"]:
        old_date = str(existing.get("match_date") or "")[:10]
        new_date = str(data.get("match_date") or "")[:10]
        data["external_match_id"] = existing["external_match_id"]
        # Noviji datum pobjeđuje; stariji ostaje samo ako je novi prazan.
        if old_date > new_date:
            data["match_date"] = existing["match_date"]
        print(f"  Spojeno s postojećom analizom ({old_date} -> {new_date}): "
              f"{data.get('player1')} vs {data.get('player2')}")
    try:
        _upsert("analyzed_matches", data, on_conflict="external_match_id")
    except Exception:
        # Defenzivni fallback (05.08.2026): player1_id/player2_id su novi stupci i traže
        # ALTER TABLE u Supabaseu. Dok ga korisnik ne pokrene, upsert bi padao na 400 i
        # analiza se NE BI spremila — a to je gore od izostanka jednog polja. Isti obrazac
        # kao `save_ticket_matches` od 26.07. Kad stupci postoje, ova grana se nikad ne pogodi.
        stripped = {k: v for k, v in data.items() if k not in ("player1_id", "player2_id")}
        if len(stripped) == len(data):
            raise
        print("  analyzed_matches: player1_id/player2_id još ne postoje — spremam bez njih "
              "(pokreni ALTER TABLE iz schema.sql).")
        _upsert("analyzed_matches", stripped, on_conflict="external_match_id")


def save_analyzed_match_stats(row_id: str, match_stats: dict) -> bool:
    """Best-effort upis post-match statistike u analyzed_matches (05.08.2026).

    Namjerno ODVOJENO od `update_analyzed_match_result`: ako stupac `match_stats` još ne
    postoji (traži ALTER TABLE), razrješavanje ishoda mora proći svejedno — ishod je
    važniji od statistike. Isti obrazac kao `save_match_stats` za ticket_matches.
    """
    if not row_id or not match_stats:
        return False
    try:
        _update("analyzed_matches", {"match_stats": match_stats}, {"id": f"eq.{row_id}"})
        return True
    except Exception as e:
        print(f"  analyzed_matches.match_stats preskočeno ({str(e)[:60]}) — "
              f"pokreni ALTER TABLE iz schema.sql.")
        return False


def get_unresolved_analyzed_matches(days: int = 8) -> list:
    """Analize bez ishoda (actual_winner NULL) zadnjih N dana — evening update ih
    razrješava (hard revizija 2026-07-18). Prije toga je 419/419 analiza stajalo bez
    rezultata pa je feedback petlja učila samo na uskom, selektiranom uzorku tiketa."""
    since = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    # tournament je potreban da _build_season_winner_lookup (26.07.2026) može grupirati
    # parove po turniru i otkriti tournament_id kad turnir nestane iz fixtures feeda
    return _select("analyzed_matches",
                   # player1_id/player2_id (05.08.2026) su nužni da večernji update može
                   # dohvatiti post-match statistiku i za mečeve koji NISU bili na tiketu.
                   select="id,external_match_id,match_date,player1,player2,"
                          "predicted_winner,tournament,player1_id,player2_id",
                   filters={"actual_winner": "is.null", "match_date": f"gte.{since}"})


def update_analyzed_match_result(row_id: str, actual_winner: str, prediction_correct,
                                 player1: str = None, player2: str = None) -> bool:
    """Upis ishoda u analyzed_matches (prediction_correct može biti None za void).

    SANITY GUARD (31.07.2026): ako su proslijeđena imena igrača, pobjednik MORA biti
    jedan od njih. Prije ove provjere 55 hard analiza je tiho dobilo pobjednika iz
    posve drugog meča (posljedica recikliranja fixture id-a — vidi stable_match_key),
    a nitko to nije primijetio jer se ishod nigdje ne uspoređuje s igračima.
    Vraća True ako je zapisano, False ako je odbijeno."""
    if player1 is not None and player2 is not None:
        w = _norm_player_key(actual_winner)
        if w and w not in (_norm_player_key(player1), _norm_player_key(player2)):
            print(f"  ODBIJEN neispravan ishod: '{actual_winner}' nije igrač u meču "
                  f"{player1} vs {player2} — preskačem (mogući nesklad izvora).")
            return False
    _update("analyzed_matches",
            {"actual_winner": actual_winner, "prediction_correct": prediction_correct},
            {"id": f"eq.{row_id}"})
    return True


def get_all_scouting() -> dict:
    """Svi scouting profili (player_scouting tablica, uvoz iz korisnikovog Excela preko
    scripts/import_scouting.py) — dict keyed by normalizirano ime. Jedan poziv po daily runu.
    Vraća {} ako tablica ne postoji ili je prazna (pipeline radi normalno bez scoutinga)."""
    try:
        rows = _select("player_scouting", limit=200)
        return {r["player_name"]: r for r in rows if r.get("player_name")}
    except Exception as e:
        print(f"Scouting profili nedostupni ({e}) — nastavljam bez njih.")
        return {}


def get_resolved_analyzed_matches(limit: int = 2000) -> list:
    """Sve razriješene analize (prediction_correct NIJE null) iz ŠIREG korpusa
    analyzed_matches — NE samo tiket pickovi (preporuka F, 18.07.2026: kalibracijska
    tablica na Model Statistike stranici prije je koristila samo ticket_matches, uzak,
    selektirani uzorak). void ishodi (prediction_correct is.null nakon voida) su već
    isključeni jer void upisuje None, ne True/False."""
    # 13.12.2026 20:43: + tournament, tournament_level — da Model statistike može izbaciti ekipna
    # natjecanja (korisnikova odluka 13.12.2026).
    return _select("analyzed_matches",
                   select="predicted_confidence,prediction_correct,surface,match_date,tournament,tournament_level",
                   filters={"prediction_correct": "not.is.null"},
                   order="match_date.desc",
                   limit=limit)


def get_resolved_for_context(limit: int = 3000) -> list:
    """Razrijesene analize s OBJE kvote i pickom — za redak konteksta na Dnevnom listicu
    (pojas cijene, nas dosje s igracem) i za cinjenice u analizi gubitka (26.09.2026 20:28).
    Racuna se u `utils.helpers` (`band_edge_context`, `player_dossier`); nista od toga NE
    ulazi u predikciju."""
    return _select("analyzed_matches",
                   select="predicted_winner,player1,player2,bookmaker_odds_p1,bookmaker_odds_p2,"
                          "prediction_correct,match_date,round,surface,tournament_level",
                   filters={"prediction_correct": "not.is.null"},
                   order="match_date.desc",
                   limit=limit)


def _select_all(table: str, params: dict, max_pages: int = 60) -> list:
    """Svi retci upita, stranicu po stranicu (Supabase vraća najviše 1.000 redaka po pozivu)."""
    out, page = [], 0
    while page < max_pages:
        p = dict(params)
        p.update({"offset": str(page * 1000), "limit": "1000"})
        chunk = _rest("GET", table, params=p)
        out.extend(chunk)
        if len(chunk) < 1000:
            break
        page += 1
    return out


# NOS-PLOČA (01.11.2026 17:37, revizija 01.11.2026, korisnikov "provedi P1, P2 i P2b"): samo polja
# snapshota koja trebaju znakovi (`agent/nos_ploca.py`), preko PostgREST JSON putanja — pun
# `context_snapshot` svih analiza je ~7 MB, a ovo je nekoliko desetaka kB. `nos` je spremljena ploča
# (od 02.11.2026), ostala polja služe da se ploča izračuna i za starije analize (OPIS, ne dokaz).
_NOS_PLOCA_SELECT = (
    "id,predicted_winner,player1,player2,bookmaker_odds_p1,bookmaker_odds_p2,prediction_correct,"
    "match_date,created_at,round,surface,tournament,tournament_level,"
    "nos:context_snapshot->nos_ploca,"
    "n1:context_snapshot->>p1_nationality,n2:context_snapshot->>p2_nationality,"
    "es1:context_snapshot->>p1_elo_surface,es2:context_snapshot->>p2_elo_surface,"
    "r1:context_snapshot->>p1_return_won,r2:context_snapshot->>p2_return_won,"
    "s1:context_snapshot->>p1_serve_pts_won,s2:context_snapshot->>p2_serve_pts_won,"
    "age1:context_snapshot->>p1_age,age2:context_snapshot->>p2_age,"
    "rest1:context_snapshot->>p1_days_rest,rest2:context_snapshot->>p2_days_rest,"
    "inj1:context_snapshot->p1_gnews->>injury_n2,inj2:context_snapshot->p2_gnews->>injury_n2,"
    "nose:context_snapshot->nose->>ticket_suitability,ses:context_snapshot->>session,"
    "elos:context_snapshot->>elo_suspect")


def get_rows_for_nos_ploca(resolved_only: bool = True) -> list:
    """Analize s poljima za nos-ploču (vidi `_NOS_PLOCA_SELECT`). Samo čita."""
    params = {"select": _NOS_PLOCA_SELECT, "order": "match_date.asc"}
    if resolved_only:
        params["prediction_correct"] = "not.is.null"
    try:
        return _select_all("analyzed_matches", params)
    except Exception as e:
        print(f"  Nos-ploča: retci nedostupni ({str(e)[:60]})")
        return []


# NOS-ODLUKA (08.11.2026 12:34, korisnikova odluka "nos mora dobiti moć odluke"): ista polja kao nos-ploča i još
# scouting pouzdanost obje strane, lokalni sat, Noseova razlika naspram cijene i detektor ozljeda v3 —
# sve što treba `agent/nos_odluka.znakovi` da nauči težine (`scripts/nos_tezine.py`). Samo čita.
_NOS_ODLUKA_SELECT = (
    _NOS_PLOCA_SELECT + ","
    "sc1:context_snapshot->>p1_scouting_confidence,sc2:context_snapshot->>p2_scouting_confidence,"
    "lt:context_snapshot->>local_time,nd:context_snapshot->nose->vs_market->>diff_pp,"
    "inj3_1:context_snapshot->p1_gnews->>injury_n3,inj3_2:context_snapshot->p2_gnews->>injury_n3")


def get_rows_for_nos_odluka(od_datuma: str) -> list:
    """Riješene analize od `od_datuma` (GGGG-MM-DD) s poljima za nos-odluku. Samo čita."""
    params = {"select": _NOS_ODLUKA_SELECT, "order": "match_date.asc",
              "prediction_correct": "not.is.null", "match_date": f"gte.{od_datuma}"}
    try:
        return _select_all("analyzed_matches", params)
    except Exception as e:
        print(f"  Nos-odluka: retci nedostupni ({str(e)[:60]})")
        return []


def get_market_lines_between(date_from: str, date_to: str) -> list:
    """Snimke kladionica (`market_lines`) za mečeve s početkom u [date_from, date_to) — za CLV
    (`agent/clv.py`; 01.11.2026 17:37). Samo čita; neuspjeh vraća prazan popis."""
    try:
        return _select_all("market_lines", {
            "select": "event_id,player1,player2,bookmaker,odds_p1,odds_p2,hours_to_start,"
                      "captured_at,commence_time",
            "and": f"(commence_time.gte.{date_from},commence_time.lt.{date_to})",
            "order": "captured_at.asc"})
    except Exception as e:
        print(f"  market_lines nedostupne ({str(e)[:60]})")
        return []


def get_ticket_status(ticket_id: str) -> dict:
    """Status i datum tiketa kojem noga pripada (26.09.2026 20:28).

    Analiza gubitka mora znati je li noga bila na PRAVOM tiketu (ulog) ili samo na
    analysis-only listi. Bez toga je 25.09. napisala da Sonego @2,10 "nije izdan na
    tiket" — a bio je, na pravom tiketu od 24.09. s ulogom 50 EUR."""
    if not ticket_id:
        return {}
    rows = _select("tickets", select="id,status,ticket_date,stake,total_odds",
                   filters={"id": f"eq.{ticket_id}"}, limit=1)
    return rows[0] if rows else {}


# ── ELO Cache ─────────────────────────────────────────────────────────────────

def get_elo_cache() -> dict:
    """Fetch all ELO entries from Supabase cache. Returns dict keyed by NORMALIZED player name.

    POPRAVAK 04.10.2026 19:11 (revizija 04.10., korisnik odobrio) — dva tiha kvara:
      1. Citalo se `limit=2000`, ali Supabase (PostgREST) vraca najvise 1.000 redaka po upitu.
         Tablica je 04.10. imala 1.138 redaka, pa je 138 NAJNOVIJIH tiho otpadalo.
         Sada se cita po stranicama dok ima redaka.
      2. Isto ime postojalo je dvaput: stari zapis s neprekidnim razmakom (NBSP, upisan prije
         popravka 08.09.) i novi s obicnim razmakom. Kljuc rjecnika bio je sirovo ime, pa su
         obje verzije ulazile, a `find_player_elo` je vracao PRVU — staru (535 od 546 igraca).
         Osvjezavanje ELO-a 04.10. zato nije djelovalo: model je vidio ELO od 29.08.
         Sada je kljuc normalizirano ime i pobjeduje NOVIJI zapis (`updated_at`).
    Vidi revizije/2026-10-04/REVIZIJA_2026-10-04.md, tocka 5.
    """
    rows, off = [], 0
    while True:
        chunk = _rest("GET", "elo_cache", params={
            "select": "player_name,elo_overall,elo_hard,elo_clay,elo_grass,updated_at",
            # drugi kljuc (jedinstveno ime) drzi redoslijed stabilnim izmedju stranica —
            # cijeli batch upserta dijeli isti `updated_at`
            "order": "updated_at.desc.nullslast,player_name.asc",
            "offset": str(off), "limit": "1000"})
        if not isinstance(chunk, list):
            break
        rows.extend(chunk)
        if len(chunk) < 1000:
            break
        off += 1000
    result = {}
    for r in rows:                      # najnoviji prvi -> prvi zapis imena pobjeduje
        name = " ".join(str(r.get("player_name") or "").replace("\xa0", " ").lower().split())
        if name and name not in result:
            result[name] = {
                "elo_overall": r.get("elo_overall") or 1500,
                "elo_hard":    r.get("elo_hard")    or 1500,
                "elo_clay":    r.get("elo_clay")    or 1500,
                "elo_grass":   r.get("elo_grass")   or 1500,
            }
    return result


def upsert_elo_cache(entries: list) -> None:
    """Upsert list of ELO dicts with keys: player_name, elo_overall, elo_hard, elo_clay, elo_grass.

    `updated_at` se upisuje IZRIJEKOM (07.08.2026). Prije toga se oslanjalo na
    `DEFAULT NOW()` iz sheme, a taj okida samo pri INSERT-u — pa je stupac bilježio kad je
    igrač PRVI PUT viđen, ne kad je ELO osvježen. Posljedica: 521 od 567 redaka nosilo je
    31.05. i nije se dalo utvrditi je li cache star tjedan ili dva mjeseca, iako
    `elo_ranking` nosi 19% težine na hardu. Korisnik skriptu pokreće ručno prije turnira,
    pa mu treba vidljiv trag kada je to zadnji put bilo."""
    if not entries:
        return
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    # Batch in chunks of 200
    for i in range(0, len(entries), 200):
        batch = [{**e, "updated_at": now} for e in entries[i:i+200]]
        _rest("POST", "elo_cache", body=batch,
              prefer="return=minimal,resolution=merge-duplicates",
              params={"on_conflict": "player_name"})


def elo_cache_age_days():
    """Koliko je dana prošlo od zadnjeg osvježavanja ELO cachea (None ako se ne zna).

    Gleda NAJNOVIJI `updated_at` — jedan zapis dovoljan je jer skripta upsertira cijelu
    tablicu odjednom. Redci upisani prije 07.08.2026 nose datum prvog viđenja, pa za njih
    ova brojka pretjeruje; ispravlja se pri prvom sljedećem pokretanju skripte."""
    rows = _select("elo_cache", select="updated_at", order="updated_at.desc", limit=1)
    if not rows or not rows[0].get("updated_at"):
        return None
    try:
        ts = datetime.datetime.fromisoformat(str(rows[0]["updated_at"]).replace("Z", "+00:00"))
        return (datetime.datetime.now(datetime.timezone.utc) - ts).days
    except ValueError:
        return None


# ── Screenshot Odds (ručno unesene kvote sa screenshotova kladionice) ─────────

def save_screenshot_odds(match_date: str, odds_dict: dict) -> None:
    """
    Sprema/dopunjuje kvote izvučene iz screenshota za dani datum (YYYY-MM-DD).
    Mergira s postojećim zapisom za taj dan (više uploada istog dana se akumuliraju),
    pa upserta preko on_conflict=match_date.
    """
    existing = get_screenshot_odds(match_date)
    merged = {**existing, **odds_dict}
    _upsert("screenshot_odds", {"match_date": match_date, "odds_data": merged}, on_conflict="match_date")


def get_screenshot_odds(match_date: str) -> dict:
    """Dohvat kvota sa screenshota za dani datum (YYYY-MM-DD). Vraća {} ako ne postoji."""
    results = _select("screenshot_odds", filters={"match_date": f"eq.{match_date}"}, limit=1)
    if results:
        return results[0].get("odds_data") or {}
    return {}


def delete_screenshot_odds(match_date: str) -> bool:
    """Briše sve spremljene screenshot kvote za dani datum (YYYY-MM-DD)."""
    try:
        _rest("DELETE", "screenshot_odds", params={"match_date": f"eq.{match_date}"})
        return True
    except Exception as e:
        print(f"Greška brisanja screenshot kvota za {match_date}: {e}")
        return False


def cleanup_old_screenshot_odds(keep_from_date: str) -> int:
    """
    Briše screenshot kvote čiji je match_date prošao (stariji od keep_from_date, YYYY-MM-DD).
    Sprječava nakupljanje zastarjelih uploada — pozvati jednom dnevno (npr. iz run_daily.py).
    """
    try:
        deleted = _rest("DELETE", "screenshot_odds", params={"match_date": f"lt.{keep_from_date}"},
                        prefer="return=representation")
        return len(deleted)
    except Exception as e:
        print(f"Greška čišćenja starih screenshot kvota: {e}")
        return 0


# ── Tournament History (draw results — F/SF/QF/R16, zadnje 3 sezone) ─────────

def save_tournament_history(records: list) -> int:
    """Batch upsert draw rezultata turnira. Vraća broj stvarno upsertanih redaka.

    fetched_at se OSVJEŽAVA pri svakom upsertu (A5, 26.07.2026). Prije se slao samo pri
    prvom insertu, pa je ostajao zamrznut na datumu prvog dohvata — zbog čega tjedni
    throttle u has_tournament_history nikad ne bi resetirao brojač i turnir bez najnovije
    sezone (npr. Estoril, koji u API-ju nema 2025) bi se opet dohvaćao svaki dan."""
    if not records:
        return 0
    _DB_COLS = {"tournament_name", "season_id", "season_year", "round_name",
                "winner_name", "loser_name", "score"}
    _now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    clean = [{**{k: v for k, v in r.items() if k in _DB_COLS}, "fetched_at": _now}
             for r in records]
    saved = 0
    for i in range(0, len(clean), 50):
        batch = clean[i:i + 50]
        result = _rest(
            "POST", "tournament_history", body=batch,
            prefer="return=representation,resolution=merge-duplicates",
            params={"on_conflict": "season_id,winner_name,loser_name,round_name"},
        )
        saved += len(result)
    return saved


def get_tournament_draw(tournament_name: str, min_year: int) -> list:
    """
    Dohvat cachiranih draw rezultata (F/SF/QF/R16) za zadani turnir od min_year.
    Radi case-insensitive match na base imenu (npr. "Wimbledon" matchira "Wimbledon - London").
    Vraća [] ako tablica ne postoji ili nema podataka.
    """
    base_name = tournament_name.split(" - ")[0].strip()
    try:
        return _select(
            "tournament_history",
            filters={
                "tournament_name": f"ilike.%{base_name}%",
                "season_year": f"gte.{min_year}",
            },
            order="season_year.desc",
            limit=120,
        )
    except Exception as e:
        print(f"Greška dohvata tournament_history za {tournament_name}: {e}")
        return []


def has_tournament_history(tournament_name: str) -> bool:
    """Provjeri postoje li upotrebljivi draw podaci — ako ne, treba re-fetch.

    Prije (do 26.07.2026) je tražio STROGO prošlu sezonu (current_year - 1). Problem: neki
    turniri tu sezonu jednostavno nemaju u API-ju (Millennium Estoril Open ima 2022/2023/2024,
    2025. ne postoji), pa je provjera vraćala False svaki dan → puni re-fetch i re-upsert
    istih ~45 zapisa SVAKI daily run, a 2025. se ionako nikad nije pojavila.

    Sada: dovoljno je da postoji BILO KOJA sezona unutar zadnje 3 (A5). Time se gubi
    automatski re-fetch čim nova sezona završi, pa se to rješava zasebno: ako su podaci
    stariji od (current_year - 1), dopuštamo jedan re-fetch pokušaj TJEDNO umjesto dnevno.
    """
    base_name = tournament_name.split(" - ")[0].strip()
    today = datetime.date.today()
    try:
        rows = _select(
            "tournament_history",
            select="id,season_year,fetched_at",
            filters={
                "tournament_name": f"ilike.%{base_name}%",
                "season_year": f"gte.{today.year - 3}",
            },
            order="season_year.desc",
            limit=1,
        )
        if not rows:
            return False  # nema ničega → dohvati
        newest_season = rows[0].get("season_year") or 0
        if newest_season >= today.year - 1:
            return True  # svježe, ništa ne treba
        # Podaci postoje ali su stariji (npr. Estoril bez 2025) — pokušaj re-fetch najviše
        # jednom tjedno umjesto svaki dan, da se ne troše API pozivi uzalud.
        fetched = str(rows[0].get("fetched_at") or "")[:10]
        try:
            age_days = (today - datetime.date.fromisoformat(fetched)).days
        except ValueError:
            return False  # nepoznata starost → dopusti dohvat (kao i prije izmjene)
        return age_days < 7
    except Exception:
        return False
