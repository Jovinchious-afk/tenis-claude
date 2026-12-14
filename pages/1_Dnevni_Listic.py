"""
Stranica 1: Dnevni Listić
Prikazuje trenutni/najnoviji tiket s detaljima svakog para.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from database import supabase_client as db
# ZASTARJELI MODUL U MEMORIJI — zasto ovaj try/except postoji (29.08.2026 12:45)
# Streamlit stranice se pri SVAKOJ navigaciji iznova citaju s diska, ali moduli koje
# uvoze ostaju u `sys.modules` od pokretanja aplikacije. Kad se u `utils/helpers.py`
# doda novo ime, Streamlit Cloud odmah posluzi NOVU stranicu, a ona ga trazi od STAROG
# modula u memoriji -> ImportError, sve dok se aplikacija rucno ne restarta.
# Dogodilo se 29.08.2026 u 12:40 na Dnevnom listicu i Arhivi (`pick_ledger`,
# `is_no_selection`, `MIN_PICK_CONFIDENCE`), dok su ostale stranice radile jer uvoze
# samo stara imena. `utils.helpers` je modul cistih funkcija bez stanja, pa je reload
# siguran; guard se pali samo u kvaru i sam se gasi cim modul postane svjez.
try:
    from utils.helpers import (today_zagreb, format_date, format_date_hr, pick_ledger, is_no_selection,
                               MIN_PICK_CONFIDENCE, band_edge_context, player_dossier, price_band_label,
                               is_nos_autsajder, nos_autsajder_model_pick)
except ImportError:
    import importlib
    import utils.helpers as _stale_helpers
    importlib.reload(_stale_helpers)
    from utils.helpers import (today_zagreb, format_date, format_date_hr, pick_ledger, is_no_selection,
                               MIN_PICK_CONFIDENCE, band_edge_context, player_dossier, price_band_label,
                               is_nos_autsajder, nos_autsajder_model_pick)

st.set_page_config(page_title="Daily Ticket | Tennis Agent", page_icon="🎾", layout="wide")


# ── KONTEKST SAMO ZA KORISNIKA (26.09.2026 20:28, revizija L2/L3) ────────────────
# Dva retka po picku, izricito IZVAN odluke — model ih ne vidi, tiket ih ne koristi:
#  (1) nas povijesni edge u pojasu kvote ovog picka (jedina struktura koju je revizija
#      nasla u "slicnim slucajevima": pojas cijene; HMC je cetiri puta dao r~0);
#  (2) nas dosje s igracem (korisnikova ideja 2) — izmjereno da NE predvidja sljedeci
#      mec, ali korisnik zeli vidjeti povijest.
# Racuna se iz `analyzed_matches` (razrijesene analize s obje kvote), kesirano 1 h.
@st.cache_data(ttl=3600, show_spinner=False)
def _context_rows():
    fn = getattr(db, "get_resolved_for_context", None)
    if fn is None:   # zastarjeli modul u memoriji Streamlit Clouda — isti obrazac kao gore
        import importlib
        importlib.reload(db)
        fn = getattr(db, "get_resolved_for_context", None)
    try:
        return fn() if fn else []
    except Exception:
        return []


def _context_line(m: dict) -> str:
    rows = _context_rows()
    if not rows:
        return ""
    parts = []
    be = band_edge_context(rows, m.get("odds"))
    if be and be.get("n"):
        parts.append(f"kvota {price_band_label(be['band'])}: naš edge {be['edge']:+.1f}pp (n={be['n']})")
    pick = m.get("pick") or ""
    d = player_dossier(rows, pick) if pick else {}
    if d.get("as_pick_n"):
        parts.append(f"{pick} kao naš pick {d['as_pick_w']}-{d['as_pick_n'] - d['as_pick_w']}"
                     f" ({d.get('as_pick_edge', 0):+.0f}pp)")
    if d.get("as_opp_n"):
        parts.append(f"kao protivnik srušio nas {d['beat_us']}/{d['as_opp_n']}")
    if not parts:
        return ""
    return "📊 Samo za tebe (model ovo NE vidi): " + " · ".join(parts)


# ── NOSE U SJENI (18.10.2026 12:47, korisnikova odluka 1a) ───────────────────────
# Cetiri odvojene procjene iz `agent/nose.py`, zapisane u dnevnom runu NAKON slaganja tiketa
# (`context_snapshot["nose"]`). Samo prikaz: ne mijenja pick ni tiket. Uz svako upozorenje stoji
# razina dokaza (povijest), jer nijedno nije potvrdjeno na nasim buducim mecevima (kapija K24).
@st.cache_data(ttl=600, show_spinner=False)
def _nose_record(tournament: str, p1: str, p2: str, match_date: str) -> dict:
    try:
        r = db.find_existing_analysis(tournament, p1, p2, match_date, select="id,context_snapshot")
    except Exception:
        return {}
    return ((r or {}).get("context_snapshot") or {}).get("nose") or {}


def _nose_line(m: dict) -> str:
    n = _nose_record(m.get("tournament", ""), m.get("player1", ""), m.get("player2", ""),
                     str(m.get("match_date", ""))[:10])
    if not n:
        return ""
    try:
        from agent.nose import describe
    except Exception:
        return ""
    return "👃 " + describe(n)


# ── NOS-PLOČA U SJENI (01.11.2026 17:44, korisnikov "provedi P1, P2 i P2b" nakon revizije 01.11.2026) ──
# Znakovi vidljivi PRIJE meča (`agent/nos_ploca.py`), svaki s razinom dokaza: ⚠️ moguća mina,
# 🟢 moguća prilika, ℹ️ opis. Dnevni run ih od 02.11.2026 sprema u `context_snapshot["nos_ploca"]`;
# za starije analize ploča se računa iz polja snapshota. Samo prikaz za korisnika: model ih ne vidi,
# tiket ih ne koristi; sudac je K26 (CLV i edge u istom pojasu cijene).
@st.cache_data(ttl=600, show_spinner=False)
def _nos_ploca_line(tournament: str, p1: str, p2: str, match_date: str, pick: str) -> str:
    try:
        from agent import nos_ploca as _np
        r = db.find_existing_analysis(
            tournament, p1, p2, match_date,
            select="id,player1,player2,predicted_winner,bookmaker_odds_p1,bookmaker_odds_p2,"
                   "surface,tournament,round,match_date,context_snapshot")
        if not r:
            return ""
        line = _np.opis(_np.board_for_pick(r, pick))
        # 08.11.2026 (nos-odluka, korisnikova odluka): što je nos odlučio za taj pick
        no = ((r.get("context_snapshot") or {}).get("nos_odluka") or {})
        if no.get("ocjena") is not None and not no.get("error"):
            dop = ", ".join(f"{s} {w:+.1f}" for s, w in no.get("doprinosi") or [])
            line += (f"\n\n🧭 Nos-odluka: {no.get('odluka')} — pouzdanost modela {no.get('conf_model'):.0f} → "
                     f"za tiket {no.get('conf_tiket'):.0f}" + (f" ({dop})" if dop else ""))
            au = no.get("autsajder") or {}
            if au.get("igrac"):
                line += (f" · nos-autsajder: {au['igrac']} @{au.get('kvota')} "
                         f"(Nose +{au.get('prednost_pp')}pp naspram cijene)")
        return line
    except Exception:
        return ""


@st.cache_data(ttl=3600, show_spinner=False)
def _nos_ploca_tally() -> tuple:
    """(bilanca svih riješenih, broj od 02.11.2026) — samo potrebna polja snapshota."""
    try:
        from agent import nos_ploca as _np
        fn = getattr(db, "get_rows_for_nos_ploca", None)
        if fn is None:   # zastarjeli modul u memoriji Streamlit Clouda — isti obrazac kao gore
            import importlib
            importlib.reload(db)
            fn = getattr(db, "get_rows_for_nos_ploca", None)
        rows = _np.rows_with_boards(fn() if fn else [])
        new = [x for x in rows if x["date"] >= _np.START_DATE]
        return _np.tally(rows), _np.tally(new), len(rows), len(new)
    except Exception:
        return {}, {}, 0, 0


st.title("🎾 Daily Ticket")


def _status_badge(status: str) -> str:
    # "zamijenjen" (14.12.2026 10:32): stari tiket nakon ponovnog runa istog dana; listić ga inače ne prikazuje
    colors = {"won": "#22c55e", "lost": "#ef4444", "pending": "#f59e0b", "void": "#9ca3af", "analysis_only": "#6366f1",
              "zamijenjen": "#6b7280"}
    labels = {"won": "✅ WON", "lost": "❌ LOST", "pending": "⏳ PENDING", "void": "⚪ VOID", "analysis_only": "📊 ANALYSIS ONLY",
              "zamijenjen": "🔁 ZAMIJENJEN"}
    c = colors.get(status, "#9ca3af")
    l = labels.get(status, status.upper())
    return f'<span style="background:{c};color:white;padding:3px 10px;border-radius:12px;font-size:13px;font-weight:bold;">{l}</span>'


def _risk_color(risk: str) -> str:
    return {"low": "#22c55e", "medium": "#f59e0b", "high": "#ef4444",
            "nizak": "#22c55e", "srednji": "#f59e0b", "visok": "#ef4444"}.get(risk.lower() if risk else "", "#9ca3af")


today_str = format_date(today_zagreb())
ticket = db.get_ticket_by_date(today_str)

if not ticket:
    st.info("No ticket for today. Run the Daily Ticket action on GitHub to generate one.")
    st.markdown("---")
    st.subheader("Latest available ticket")
    tickets = db.get_tickets(limit=1)
    ticket = tickets[0] if tickets else None

if not ticket:
    st.warning("No tickets in database. Check that the agent has been run.")
    st.stop()

matches = ticket.get("ticket_matches", [])
status = ticket.get("status", "pending")
ticket_date = ticket.get("ticket_date", "")

# Header
col1, col2, col3, col4, col5 = st.columns([2, 1, 1, 1, 1])
with col1:
    st.subheader(f"Tiket — {format_date_hr(today_zagreb()) if ticket_date == today_str else ticket_date}")
    st.markdown(_status_badge(status), unsafe_allow_html=True)
with col2:
    if status == "analysis_only":
        st.metric("Matches analysed", len(matches))
    else:
        st.metric("Combined odds", f"{ticket.get('total_odds', 0):.2f}")
with col3:
    if status == "analysis_only":
        best_conf = max((m.get("confidence", 0) for m in matches), default=0)
        st.metric("Best confidence", f"{best_conf:.0f}%")
    else:
        st.metric("Potential return", f"€{ticket.get('potential_win', 0):.2f}")
with col4:
    won_count = sum(1 for m in matches if m.get("result") == "won")
    st.metric("Correct picks", f"{won_count}/{len(matches)}")
with col5:
    if st.button("🗑️ Delete ticket", type="secondary", use_container_width=True):
        # P1 (13.12.2026 20:48): prije brisanja tiket ide u arhivu `tickets_povijest` (povijest se ne gubi).
        db.archive_ticket(ticket, "ručno brisanje na Dnevnom listiću")
        if db.delete_ticket(str(ticket.get("id", ""))):
            st.success("Ticket deleted.")
            st.rerun()
        else:
            st.error("Error deleting ticket.")

if status == "analysis_only":
    # 18.10.2026 12:47 (revizija B4): tekst je tvrdio da je razlog uvijek premalo meceva; od
    # 04.10. najcesce je razlog prag pouzdanosti (nijedna kombinacija nije prosla pravila).
    st.info(
        "📊 **Analysis only** — no ticket today: too few main-tour matches, or no combination "
        "passed the ticket rules (confidence floor, 3-6 legs, total odds 4-50). The summary below "
        "says which. Predictions are tracked for model learning; results and loss analysis run automatically."
    )

st.markdown("---")

# Summary
if ticket.get("ticket_summary"):
    expander_label = "📊 Analysis write-up" if status == "analysis_only" else "📝 Ticket write-up"
    with st.expander(expander_label, expanded=True):
        # (4) SLUZBENI POPIS PICKOVA — crta se IZ BAZE, ne iz teksta ispod
        # (29.08.2026 13:05). Povod: write-up je istog jutra za dva meca imenovao
        # protivnika naseg picka. Uzrok je popravljen u ticket_builderu, ali ovo
        # ostaje kao trajna referenca — korisnik nikad ne treba zakljucivati sto
        # je sluzbena odluka iz proze koju je napisao model.
        _ledger = pick_ledger(matches)
        if _ledger:
            _lines = []
            for _e in _ledger:
                _tag = "  ·  ⚠️ NO SELECTION" if _e["no_selection"] else ""
                # 14.12.2026 10:32 (neovisni QA): i službeni popis mora reći da je noga nosova, ne modelova
                if _e.get("nos_autsajder"):
                    _tag += "  ·  🐽 NOS-AUTSAJDER (protiv modela)"
                _lines.append(
                    f"{_e['n']}. **{_e['pick']}** — {_e['player1']} vs {_e['player2']} "
                    f"· {_e['odds']:.2f} · {_e['confidence']:.0f}%{_tag}"
                )
            st.caption("Picks as recorded (source: database, not the text below)")
            st.markdown("\n".join(_lines))
            st.markdown("")
        st.markdown(ticket["ticket_summary"])

        # Reviewer notes — always show if available
        rev_decision = ticket.get("reviewer_decision", "")
        rev_changes = ticket.get("reviewer_changes", "")
        rev_warning = ticket.get("reviewer_warning", "")

        if rev_decision or rev_changes or rev_warning:
            st.markdown("---")
            st.markdown("**🤖 Analyst Reviewer:**")
            if rev_decision and rev_decision != "CONFIRM":
                st.info(f"**Decision: {rev_decision}** — {rev_changes}")
            elif rev_changes and rev_changes != "No changes made.":
                st.info(f"**Decision: {rev_decision}** — {rev_changes}")
            if rev_warning:
                st.warning(f"⚠️ {rev_warning}")

st.markdown("---")

# Parovi
for i, m in enumerate(matches):
    m_result = m.get("result", "pending")
    border_color = {"won": "#22c55e", "lost": "#ef4444", "pending": "#94a3b8"}.get(m_result, "#94a3b8")

    with st.container():
        st.markdown(f"""<div style="border-left:4px solid {border_color};padding-left:12px;margin-bottom:16px;">""", unsafe_allow_html=True)

        c1, c2, c3, c4, c5 = st.columns([3, 1, 1, 1, 2])

        _no_sel = is_no_selection(m)
        _nos_aut = is_nos_autsajder(m)   # P1 (13.12.2026 20:48)

        with c1:
            if _nos_aut:
                # P1 (13.12.2026 20:48): nos je igrao PROTIVNIKA modelova picka — to se mora vidjeti.
                _mp = nos_autsajder_model_pick(m)
                st.markdown(f"**{i+1}. {m.get('pick', '')}** to win "
                            f"<span style=\"background:#7c3aed;color:white;padding:2px 8px;"
                            f"border-radius:6px;font-size:11px;\">NOS-AUTSAJDER</span>",
                            unsafe_allow_html=True)
                st.caption("🐽 Nos igra protiv modela" + (f" — model je birao {_mp}" if _mp else ""))
            elif _no_sel:
                # (5) Pouzdanost ispod 50% znaci da model tvrdi da vlastiti pick
                # GUBI (29.08.2026 13:05). Predikcija se i dalje biljezi i boduje —
                # samo se ne prikazuje kao nesto sto bismo igrali.
                st.markdown(f"**{i+1}. {m.get('pick', '')}** — model's lean, "
                            f"<span style=\"background:#a16207;color:white;padding:2px 8px;"
                            f"border-radius:6px;font-size:11px;\">NO SELECTION</span>",
                            unsafe_allow_html=True)
            else:
                st.markdown(f"**{i+1}. {m.get('pick', '')}** to win")
            st.caption(f"{m.get('player1','')} vs {m.get('player2','')}")
            st.caption(f"🏆 {m.get('tournament','')} · {m.get('surface','')} · {m.get('round','')}")
            if m.get("match_date"):
                st.caption(f"📅 {m.get('match_date','')}" + (f" {m.get('match_time','')}" if m.get("match_time") else ""))

        with c2:
            st.metric("Kvota", f"{m.get('odds', 0):.2f}")
            # VALUE se racuna iz fair_odds, dakle iz pouzdanosti — ispod praga je
            # ta oznaka besmislena (tvrdila bi vrijednost na picku koji sam model
            # ne vjeruje da pobjeđuje).
            if m.get("value_bet") and not _no_sel:
                st.markdown('<span style="background:#3b82f6;color:white;padding:2px 8px;border-radius:6px;font-size:11px;">VALUE ✓</span>', unsafe_allow_html=True)

        with c3:
            st.metric("Confidence", f"{m.get('confidence', 0):.0f}%")
            fair = m.get("fair_odds")
            if fair:
                st.caption(f"Fair odds: {fair:.2f}")

        with c4:
            risk = m.get("risk_level", "srednji")
            rc = _risk_color(risk)
            st.markdown(f'<span style="color:{rc};font-weight:bold;">{risk.upper()}</span>', unsafe_allow_html=True)
            st.markdown(_status_badge(m_result), unsafe_allow_html=True)

        with c5:
            if _no_sel:
                st.caption(f"🚫 Below the {MIN_PICK_CONFIDENCE:.0f}% floor — the model reads "
                           f"this as a coin-flip against its own pick. Tracked, not backed.")
            if m.get("risk_notes"):
                st.caption(f"⚠️ {m['risk_notes']}")
            if m.get("handicap_option"):
                st.caption(f"📊 Handicap: {m['handicap_option']}")
            if m.get("actual_winner") and m_result != "pending":
                st.caption(f"🏁 Winner: {m['actual_winner']}")
            _cl = _context_line(m)
            if _cl:
                st.caption(_cl)
            _nl = _nose_line(m)
            if _nl:
                st.caption(_nl)
            _npl = _nos_ploca_line(m.get("tournament", ""), m.get("player1", ""), m.get("player2", ""),
                                   str(m.get("match_date", ""))[:10], m.get("pick", ""))
            if _npl:
                st.caption(_npl)

        st.markdown("</div>", unsafe_allow_html=True)

    if m.get("key_factors"):
        with st.expander(f"Key factors — {m.get('pick','')}"):
            for factor in m.get("key_factors", []):
                st.write(f"• {factor}")

# Tablica nos-ploče: svaki znak, razina dokaza i kako je dosad prošao (01.11.2026 17:44, P2b). "Dosad"
# uključuje analize prije 02.11.2026 izračunate naknadno iz snapshota — OPIS, ne dokaz.
with st.expander("🐽 Nos-ploča — svi znakovi, razina dokaza i kako su dosad prošli "
                 "(samo za tebe; model je ne vidi, tiket je ne koristi)"):
    try:
        from agent import nos_ploca as _np_tab
        _t_all, _t_new, _n_all, _n_new = _nos_ploca_tally()
        st.caption(f"Bilanca na {_n_all} riješenih pickova (od 02.11.2026 sudac je K26: {_n_new} pickova). "
                   "Edge = pogođeno − devigirana cijena; 'u istom pojasu' = razlika naspram naših ostalih "
                   "pickova sa sličnom cijenom (za znakove koji su sami pojas cijene nema smisla, pa piše –). "
                   "Ispod ~30 pickova znak se ne smije čitati.")
        _rows_tab = ["| znak | vrsta | razina dokaza | dosad: pickova (pobjeda) | edge | u istom pojasu | od 02.11. |",
                     "|---|---|---|---|---|---|---|"]
        for _sid, _inf in _np_tab.INFO.items():
            _a, _b = _t_all.get(_sid) or {}, _t_new.get(_sid) or {}
            _e = f"{_np_tab._hr(_a['edge'], 1)}pp" if _a.get("edge") is not None else "–"
            _d = f"{_np_tab._hr(_a['band_diff'], 1)}pp" if _a.get("band_diff") is not None else "–"
            _e = ("+" + _e) if _a.get("edge") is not None and _a["edge"] >= 0 else _e
            _d = ("+" + _d) if _a.get("band_diff") is not None and _a["band_diff"] >= 0 else _d
            _rows_tab.append(f"| {_np_tab._IKONA[_inf['vrsta']]} {_inf['oznaka']} | {_inf['vrsta']} | "
                             f"{_inf['dokaz']} | {_a.get('n', 0)} ({_a.get('w', 0)}) | {_e} | {_d} | "
                             f"{_b.get('n', 0)} |")
        st.markdown("\n".join(_rows_tab))
    except Exception as _e_tab:
        st.caption(f"Nos-ploča trenutno nije dostupna ({str(_e_tab)[:60]}).")

# NOS-ODLUKA (08.11.2026, korisnikova odluka "nos mora dobiti moć odluke"): težine koje danas vrijede.
# GitHub ih uči svako jutro prije dnevnog runa; ovdje se prikazuje spremljena `config/nos_tezine.json`.
with st.expander("🧭 Nos-odluka — težine znakova koje pomiču pouzdanost za tiket (najviše ±6 boda)"):
    try:
        from agent import nos_odluka as _no_tab
        _tz = _no_tab.ucitaj_tezine()
        if not _tz:
            st.caption("Težine nisu dostupne — nos šuti (tiket po starom).")
        else:
            st.caption(f"Naučeno {_tz.get('napravljeno')} na {_tz.get('n_pickova')} riješenih pickova "
                       f"({_tz['prozor']['od']} – {_tz['prozor']['do']}). Uveden 08.11.2026 BEZ kapije, na tvoj "
                       "zahtjev; mina smije samo oduzimati, prilika samo dodavati, strop ±4 po znaku.")
            _rows_no = ["| znak | vrsta | pickova | učinak zasebno | težina |", "|---|---|---|---|---|"]
            for _s, _z in sorted(_tz["znakovi"].items(), key=lambda kv: -abs(kv[1]["tezina_pp"])):
                _u = "–" if _z.get("ucinak_pp") is None else f"{_z['ucinak_pp']:+.1f}pp"
                _rows_no.append(f"| {_z['oznaka']} | {_z['vrsta']} | {_z['n']} | {_u} | {_z['tezina_pp']:+.1f} |")
            st.markdown("\n".join(_rows_no))
    except Exception as _e_no:
        st.caption(f"Nos-odluka trenutno nije dostupna ({str(_e_no)[:60]}).")


# AUTSAJDERI PO RUNDI (08.11.2026, revizija 08.11., ideja 9 / P5 — korisnikova želja "pratiti"): koliko
# je autsajdera prošlo u svakoj rundi naspram onoga što je kvota očekivala, od kad su runde ručne
# (26.09.2026). Samo prikaz: povijest (12.436 mečeva) kaže da kvota to već zna (±1–2pp po rundi).
@st.cache_data(ttl=3600, show_spinner=False)
def _runde_tablica() -> list:
    try:
        rows = db.get_rows_for_nos_ploca(resolved_only=True) or []
    except Exception:
        return []
    acc = {}
    for r in rows:
        if str(r.get("match_date") or "")[:10] < "2026-09-26":
            continue
        rd = str(r.get("round") or "").strip().upper()
        try:
            o1, o2 = float(r.get("bookmaker_odds_p1") or 0), float(r.get("bookmaker_odds_p2") or 0)
        except (TypeError, ValueError):
            continue
        if rd not in ("R128", "R64", "R32", "R16", "QF", "SF", "F") or o1 <= 1 or o2 <= 1 or o1 == o2:
            continue
        q1 = (1 / o1) / (1 / o1 + 1 / o2)
        p1_won = (r.get("predicted_winner") == r.get("player1")) == bool(r.get("prediction_correct"))
        dog_is_p1 = q1 < 0.5
        a = acc.setdefault(rd, [0, 0, 0.0])
        a[0] += 1
        a[1] += 1 if (p1_won == dog_is_p1) else 0
        a[2] += min(q1, 1 - q1)
    return [(rd, *acc[rd]) for rd in ("R128", "R64", "R32", "R16", "QF", "SF", "F") if rd in acc]


with st.expander("📊 Autsajderi po rundi — koliko ih prolazi naspram onoga što kvota očekuje (od 26.09.2026)"):
    _rt = _runde_tablica()
    if not _rt:
        st.caption("Nema riješenih mečeva s ručnom rundom.")
    else:
        st.caption("Povijest (12.436 mečeva, revizija 08.11.2026): autsajderi u svakoj rundi prolaze koliko "
                   "kvota kaže (±1–2pp). Znati KOLIKO ih prođe ne govori KOJI.")
        _rows_rt = ["| runda | mečeva | autsajder prošao | kvota očekivala | razlika |", "|---|---|---|---|---|"]
        for _rd, _n, _w, _e in _rt:
            _rows_rt.append(f"| {_rd} | {_n} | {_w} ({100 * _w / _n:.0f}%) | {_e:.1f} ({100 * _e / _n:.0f}%) | "
                            f"{100 * (_w - _e) / _n:+.1f}pp |")
        st.markdown("\n".join(_rows_rt))

# ── VIJESTI O IGRACIMA S LISTICA (13.09.2026 11:55) ─────────────────────────────
#
# IZMJERENO 25.10.2026 11:21 (revizija 25.10., točka 8): za 80 igrača Lyona/Bruxellesa/Almatyja
# stari ESPN/BBC panel dao je 12 pogodaka (pokriva 6 igrača). Samo 4 su o pravom igraču i mlađa od
# 14 dana (33%); 4 su o Monfilsu jer prezime "Fils" pogađa "Monfils"; najstariji 104 dana (feed seže
# do 170 dana unatrag, a datum se nije provjeravao). Kriterij zapisan unaprijed (>= 50%) -> pada.
# ZAMIJENJENO 25.10.2026 11:42 (P1, korisnikov "provedi"): panel više ne dohvaća ništa izvana. Čita
# Google News naslove koje dnevni run već sprema uz svaku analizu (`p*_gnews`), a
# `agent.player_news.display_items` ostavlja samo "priče" i stvarne ozljede (detektor v2) iz zadnja 3
# dana, s datumom i izvorom; najave, rezultati i kladionice (76% naslova) su izostavljeni. Na
# Lyonu/Bruxellesu/Almatyju to je 50 naslova za 30 od 154 igrača, od toga 3 ozljede.
#
# NAMJERNO ODVOJENO OD MODELA. Korisnik je pitao zelimo li vijesti kao SEDMI odjeljak u
# `key_factors` (uz rating / serve / form / matchup / tournament history / own read).
# Odgovor je bio NE, i to iz mjerenja, ne iz nacela — razvrstavanje 66 stavki oba feeda
# (13.09.2026 11:55) pokazalo je da je 61% rezultata koje vec imamo u podacima o formi,
# 29% kolumni, 5% trzisnih prognoza koje su DOKAZANO stetne, 5% umora koji vec mjerimo,
# i samo 2% ozljeda. Sedmi odjeljak bi dakle bio prazan gotovo uvijek, a kad ne bi bio,
# uglavnom bi nosio naraciju. Uz to bi promijenio `rules_hash` i prerezao korpus.
#
# ALI korisnik zeli VIDJETI sto pise, i to je posve legitimno i besplatno: ovaj panel je
# za COVJEKA, ne za model. Ne dira prompt, ne dira `rules_hash`, ne ulazi ni u jednu
# odluku. Filtar je ovdje SIRI nego u promptu (namjerno) — covjek sam procjenjuje sto
# je vazno, a model ne smije.
with st.expander("📰 Vijesti o igracima s listica (Google News, zadnja 3 dana — samo za citanje, "
                 "model ovo NE vidi)"):
    st.caption("Samo priče i stvarne ozljede o igračima s listića; najave, rezultati i "
               "kladioničarski naslovi su namjerno izostavljeni (76% svih naslova, revizija "
               "25.10.2026). Vrijednost ovih vijesti nije izmjerena — čitaj ih kao opis.")

    @st.cache_data(ttl=600, show_spinner=False)
    def _gnews_record(tournament: str, p1: str, p2: str, match_date: str) -> tuple:
        """(p1_gnews, p2_gnews) iz snapshota analize — naslovi koje je dnevni run već spremio."""
        try:
            r = db.find_existing_analysis(tournament, p1, p2, match_date, select="id,context_snapshot")
        except Exception:
            return {}, {}
        cs = (r or {}).get("context_snapshot") or {}
        return cs.get("p1_gnews") or {}, cs.get("p2_gnews") or {}

    from agent.player_news import display_items as _display_news
    _shown, _players = 0, 0
    for _m in matches:
        _md = str(_m.get("match_date", ""))[:10]
        for _g in _gnews_record(_m.get("tournament", ""), _m.get("player1", ""),
                                _m.get("player2", ""), _md):
            if not _g:
                continue
            _players += 1
            _its = _display_news(_g, _md)
            if not _its:
                continue
            _shown += 1
            st.markdown(f"**{str(_g.get('q') or '').replace(chr(34), '').replace(' tennis', '')}**")
            for _it in _its:
                _icon = "🩹" if _it["kind"] == "ozljeda" else "•"
                st.markdown(f"{_icon} {_it['t']}  \n<span style='color:#888;font-size:12px'>"
                            f"{_it['d']} · {_it['s'] or ''}"
                            f"{' · riječi: ' + ', '.join(_it['inj']) if _it['inj'] else ''}</span>",
                            unsafe_allow_html=True)
    if not _shown:
        st.info(f"Za {_players} igrača s listića nema svježih priča ni vijesti o ozljedama.")

st.markdown("---")
if status != "analysis_only":
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**Stake:** €{ticket.get('stake', 50):.0f}")
        st.markdown(f"**Combined odds:** {ticket.get('total_odds', 0):.2f}")
    with col2:
        st.markdown(f"**Potential return:** €{ticket.get('potential_win', 0):.2f}")
        if status == "won":
            st.markdown(f"**Actual return:** €{ticket.get('actual_win', 0):.2f}")
