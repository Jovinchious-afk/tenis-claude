"""
Stranica 2: Arhiva Listića
Svi prošli tiketi s W/L statusom i running totals.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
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
    from utils.helpers import pick_ledger, is_no_selection, is_nos_autsajder, nos_autsajder_model_pick
except ImportError:
    import importlib
    import utils.helpers as _stale_helpers
    importlib.reload(_stale_helpers)
    from utils.helpers import pick_ledger, is_no_selection, is_nos_autsajder, nos_autsajder_model_pick
import pandas as pd
from database import supabase_client as db


def _names_match(a: str, b: str) -> bool:
    if not a or not b:
        return False
    a, b = a.lower().strip(), b.lower().strip()
    return a == b or a.split()[-1] == b.split()[-1]


def _recompute_ticket_status(ticket: dict) -> None:
    if ticket.get("status") == "analysis_only":
        return
    updated = db.get_ticket_by_date(ticket.get("ticket_date", ""))
    if not updated:
        return
    matches = updated.get("ticket_matches", [])
    lost_count = sum(1 for m in matches if m.get("result") == "lost")
    pending_count = sum(1 for m in matches if m.get("result") == "pending")
    if lost_count > 0:
        db.update_ticket_status(updated["id"], "lost", 0)
    elif pending_count == 0:
        actual_win = updated.get("stake", 50) * updated.get("total_odds", 1)
        db.update_ticket_status(updated["id"], "won", actual_win)
    else:
        db.update_ticket_status(updated["id"], "pending")


def _analysis_outcome(t: dict) -> str:
    matches = t.get("ticket_matches", [])
    non_void = [m.get("result", "pending") for m in matches if m.get("result") != "void"]
    if not non_void or any(r == "pending" for r in non_void):
        return "📊 ANALYSIS"
    if any(r == "lost" for r in non_void):
        return "❌ LOST ANALYSIS"
    return "✅ WON ANALYSIS"

st.set_page_config(page_title="Archive | Tennis Agent", page_icon="🎾", layout="wide")
st.title("📋 Ticket Archive")

tickets = db.get_tickets(limit=100)

if not tickets:
    st.info("Nema tiketa u arhivi.")
    st.stop()

# Summary metrics
won = [t for t in tickets if t.get("status") == "won"]
lost = [t for t in tickets if t.get("status") == "lost"]
pending = [t for t in tickets if t.get("status") == "pending"]
analysis_only = [t for t in tickets if t.get("status") == "analysis_only"]
resolved = won + lost

total_staked = len(resolved) * 50.0
total_returned = sum(t.get("actual_win", 0) or 0 for t in won)
roi = ((total_returned - total_staked) / total_staked * 100) if total_staked > 0 else 0
balance = total_returned - total_staked

col1, col2, col3, col4, col5, col6 = st.columns(6)
with col1:
    st.metric("Total tickets", len(resolved))
with col2:
    st.metric("Won", len(won), delta=f"{len(won)/len(resolved)*100:.0f}%" if resolved else "0%")
with col3:
    st.metric("Lost", len(lost))
with col4:
    roi_hex = "#22c55e" if roi >= 0 else "#ef4444"
    sign = "+" if balance >= 0 else ""
    st.markdown(f"""
    <div style="padding:4px 0">
        <div style="font-size:0.85rem;color:#9ca3af;margin-bottom:4px;">ROI</div>
        <div style="font-size:2rem;font-weight:700;color:{roi_hex};line-height:1.1">{roi:.1f}%</div>
        <div style="font-size:0.85rem;color:{roi_hex};">{sign}€{balance:.2f}</div>
    </div>
    """, unsafe_allow_html=True)
with col5:
    st.metric("Pending", len(pending))
with col6:
    st.metric("Analysis days", len(analysis_only))

if pending:
    st.info(f"{len(pending)} ticket(s) still waiting for results.")

st.markdown("---")

# Tablica — resolved + analysis_only, sortirani po datumu
rows = []
running_balance = 0.0
table_tickets = sorted(resolved + analysis_only, key=lambda t: t.get("ticket_date", ""))

for t in table_tickets:
    status = t.get("status", "")
    won_t = status == "won"
    is_ao = status == "analysis_only"
    actual_win = t.get("actual_win", 0) or 0
    if not is_ao:
        running_balance += (actual_win - 50) if won_t else -50
    matches = t.get("ticket_matches", [])
    picked = [m.get("pick", "") for m in matches]

    rows.append({
        "Date": t.get("ticket_date", ""),
        "Status": "✅ WON" if won_t else (_analysis_outcome(t) if is_ao else "❌ LOST"),
        "Picks": len(matches),
        "Combined odds": "—" if is_ao else f"{t.get('total_odds', 0):.2f}",
        "Pot. return": "—" if is_ao else f"€{t.get('potential_win', 0):.2f}",
        "Returned": f"€{actual_win:.2f}" if won_t else "—",
        "Running balance": "—" if is_ao else f"€{running_balance:.2f}",
        "Selections": ", ".join(picked),
    })

df_tickets = pd.DataFrame(rows)

def _color_row(row):
    status = str(row.get("Status", ""))
    if "LOST ANALYSIS" in status:
        return ["background-color: #fed7aa; color: #7c2d12"] * len(row)
    if "WON ANALYSIS" in status:
        return ["background-color: #bbf7d0; color: #14532d"] * len(row)
    if "ANALYSIS" in status:
        return ["background-color: #ddd6fe; color: #3b0764"] * len(row)
    if "WON" in status:
        return ["background-color: #bbf7d0; color: #14532d"] * len(row)
    if "LOST" in status:
        return ["background-color: #fca5a5; color: #7f1d1d"] * len(row)
    return [""] * len(row)

st.dataframe(
    df_tickets.style.apply(_color_row, axis=1),
    use_container_width=True,
    hide_index=True,
    height=500,
)

# ZAMIJENJENI TIKETI (14.12.2026 10:32, B1.7 neovisnog QA-a): ponovni dnevni run istog dana stari tiket
# više ne briše nego mu da status "zamijenjen". Ovdje se samo prikazuju — ne ulaze ni u jedan broj gore.
try:
    _zam = db.get_tickets(limit=50, status=db.SUPERSEDED_STATUS)
except Exception:  # noqa: BLE001 — prikaz nikad ne ruši stranicu
    _zam = []
if _zam:
    with st.expander(f"🔁 Zamijenjeni tiketi ({len(_zam)}) — ponovni run istog dana; NE ulaze u statistiku",
                     expanded=False):
        st.caption("Ako si uplatio raniji tiket istog dana, ovdje je njegov sadržaj (noge se i dalje rješavaju).")
        st.dataframe(pd.DataFrame([{
            "Date": z.get("ticket_date", ""),
            "Created": str(z.get("created_at") or "")[:16].replace("T", " "),
            "Picks": len(z.get("ticket_matches") or []),
            "Combined odds": f"{(z.get('total_odds') or 0):.2f}",
            "Selections": ", ".join(f"{m.get('pick', '')} ({m.get('result', 'pending')})"
                                    for m in z.get("ticket_matches") or []),
        } for z in _zam]), use_container_width=True, hide_index=True)

st.markdown("---")

# Detalji odabranog tiketa
st.subheader("Ticket details")
ticket_dates = [t.get("ticket_date", "") for t in tickets]
selected_date = st.selectbox("Select ticket:", ticket_dates)

selected = next((t for t in tickets if t.get("ticket_date") == selected_date), None)
if selected:
    matches = selected.get("ticket_matches", [])
    status = selected.get("status", "pending")

    # Ticket-level status override
    if status in ("won", "lost"):
        with st.expander("⚙️ Ticket status override", expanded=False):
            st.caption("Correct ticket type if it was misclassified:")
            if st.button("📊 Mark as Analysis Only", key=f"ao_{selected['id']}"):
                db.update_ticket_status(selected["id"], "analysis_only", 0)
                st.success("Ticket marked as analysis_only")
                st.rerun()

    if selected.get("ticket_summary"):
        label = "📊 Analysis write-up" if selected.get("status") == "analysis_only" else "📝 Ticket write-up"
        with st.expander(label, expanded=True):
            # (4) Sluzbeni popis pickova iz baze iznad proze — vidi
            # pages/1_Dnevni_Listic.py i MODEL_CHANGELOG 2026-08-29 12:10.
            # U arhivi je ovo VAZNIJE nego na dnevnom listicu: sazetci od 29.06. i
            # 22.08.2026 nose krivo imenovanog pobjednika i NISU retroaktivno
            # prepisani, pa je ovaj popis jedini pouzdan izvor za stare tikete.
            _led = pick_ledger(matches)
            if _led:
                st.caption("Picks as recorded (source: database, not the text below)")
                st.markdown("\n".join(
                    f"{e['n']}. **{e['pick']}** — {e['player1']} vs {e['player2']} "
                    f"· {e['odds']:.2f} · {e['confidence']:.0f}%"
                    + ("  ·  ⚠️ NO SELECTION" if e["no_selection"] else "")
                    # 14.12.2026 10:32 (neovisni QA): oznaka nosove noge i u službenom popisu
                    + ("  ·  🐽 NOS-AUTSAJDER (protiv modela)" if e.get("nos_autsajder") else "")
                    for e in _led))
                st.markdown("")
            st.markdown(selected["ticket_summary"])
        st.markdown("---")

    for m in matches:
        m_result = m.get("result", "pending")
        if m_result == "won":
            icon = "✅"
        elif m_result == "lost":
            icon = "❌"
        elif m_result == "void":
            icon = "🟡"
        else:
            icon = "⏳"

        _ns = " · ⚠️ NO SELECTION" if is_no_selection(m) else ""
        # P1 (13.12.2026 20:48): noga nos-autsajdera mora se vidjeti kao takva (nos je igrao protiv modela).
        if is_nos_autsajder(m):
            _mp = nos_autsajder_model_pick(m)
            _ns = " · 🐽 NOS-AUTSAJDER" + (f" (model: {_mp})" if _mp else "")
        with st.expander(f"{icon} {m.get('pick','')}{_ns} — {m.get('tournament','')} ({m.get('surface','')})", expanded=False):
            c1, c2 = st.columns(2)
            with c1:
                st.write(f"**Match:** {m.get('player1','')} vs {m.get('player2','')}")
                st.write(f"**Pick:** {m.get('pick','')}"
                         + (" — NO SELECTION (below the 50% floor)" if is_no_selection(m) else ""))
                st.write(f"**Odds:** {m.get('odds',0):.2f}")
                st.write(f"**Confidence:** {m.get('confidence',0):.0f}%")
            with c2:
                st.write(f"**Round:** {m.get('round','')}")
                st.write(f"**Date:** {m.get('match_date','')}")
                if m_result == "void":
                    st.markdown("**Result:** 🟡 Walkover / Postponed")
                else:
                    st.write(f"**Result:** {m_result}")
                if m.get("actual_winner"):
                    st.write(f"**Winner:** {m.get('actual_winner','')}")

            # Manual result override (pending or correct a wrong resolved result)
            if m_result != "void":
                st.markdown("---")
                label = "Manually set result:" if m_result == "pending" else "Override result (correct error):"
                st.caption(label)
                col_w, col_l, col_v = st.columns(3)
                match_id = m.get("id", "")
                pick = m.get("pick", "")
                p1 = m.get("player1", "")
                p2 = m.get("player2", "")
                with col_w:
                    if st.button("✅ Won", key=f"won_{match_id}", disabled=(m_result == "won")):
                        db.update_match_result(match_id, "won", pick)
                        _recompute_ticket_status(selected)
                        st.success("Marked as won")
                        st.rerun()
                with col_l:
                    if st.button("❌ Lost", key=f"lost_{match_id}", disabled=(m_result == "lost")):
                        actual = p2 if _names_match(pick, p1) else p1
                        db.update_match_result(match_id, "lost", actual)
                        _recompute_ticket_status(selected)
                        st.success("Marked as lost")
                        st.rerun()
                with col_v:
                    if st.button("🟡 Void", key=f"void_{match_id}"):
                        db.update_match_result(match_id, "void", "Walkover / Postponed")
                        _recompute_ticket_status(selected)
                        st.success("Marked as void")
                        st.rerun()
