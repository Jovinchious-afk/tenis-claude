import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from dotenv import load_dotenv

load_dotenv()


def send_daily_ticket_email(ticket_data: dict, matches: list) -> bool:
    """Šalje dnevni tiket na email. Vraća True ako je uspješno poslano."""
    subject = f"🎾 Tennis Ticket {ticket_data.get('ticket_date', '')} — Odds: {ticket_data.get('total_odds', 0):.2f} | Potential return: €{ticket_data.get('potential_win', 0):.2f}"
    body = _build_ticket_html(ticket_data, matches)
    return _send_email(subject, body)


def send_analysis_only_email(ticket_data: dict, matches: list) -> bool:
    """Šalje analysis-only email — premalo mečeva za tiket, ali evo predikcija."""
    n = len(matches)
    date_str = ticket_data.get("ticket_date", "")
    subject = (
        f"📊 Tennis Agent — Analysis Only {date_str} "
        f"({n} match{'es' if n != 1 else ''}, no ticket)"
    )
    body = _build_analysis_only_html(ticket_data, matches)
    return _send_email(subject, body)


def send_results_email(resolved_matches: list, ticket: dict) -> bool:
    """Šalje email s rezultatima tiketa."""
    status_emoji = "✅" if ticket.get("status") == "won" else "❌"
    subject = f"{status_emoji} Ticket results {ticket.get('ticket_date', '')} — {ticket.get('status', '').upper()}"
    body = _build_results_html(ticket, resolved_matches)
    return _send_email(subject, body)


def _send_email(subject: str, html_body: str) -> bool:
    gmail_user = os.environ.get("GMAIL_USER")
    gmail_password = os.environ.get("GMAIL_APP_PASSWORD")
    recipient = os.environ.get("GMAIL_USER")

    if not gmail_user or not gmail_password:
        print("Email nije poslan: GMAIL_USER ili GMAIL_APP_PASSWORD nisu postavljeni")
        return False

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = gmail_user
    msg["To"] = recipient
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(gmail_user, gmail_password)
            server.sendmail(gmail_user, recipient, msg.as_string())
        print(f"Email poslan: {subject}")
        return True
    except Exception as e:
        print(f"Greška pri slanju emaila: {e}")
        return False


from utils.helpers import pick_ledger, is_no_selection, MIN_PICK_CONFIDENCE, is_nos_autsajder


def _nos_tag(m) -> str:
    """P1 (13.12.2026 20:48): oznaka za nogu koju je nos igrao protiv modela."""
    return ('<span style="background:#7c3aed;color:white;padding:1px 6px;border-radius:4px;'
            'font-size:10px;margin-left:6px;">NOS-AUTSAJDER</span>' if is_nos_autsajder(m) else "")


def _ledger_html(matches: list) -> str:
    """(4) Sluzbeni popis pickova IZ BAZE, iznad teksta koji je napisao model
    (29.08.2026 13:05). Povod: write-up je istog jutra za dva meca imenovao
    protivnika naseg picka. Uzrok je popravljen, ovo je trajna referenca."""
    rows = pick_ledger(matches)
    if not rows:
        return ""
    items = "".join(
        '<li style="margin-bottom:4px;"><strong>{pick}</strong> '
        '<span style="color:#6b7280;">— {p1} vs {p2} · {odds:.2f} · {conf:.0f}%</span>{tag}</li>'.format(
            pick=r["pick"], p1=r["player1"], p2=r["player2"],
            odds=r["odds"], conf=r["confidence"],
            tag=('<span style="background:#a16207;color:white;padding:1px 6px;'
                 'border-radius:4px;font-size:10px;margin-left:6px;">NO SELECTION</span>'
                 if r["no_selection"] else "")
            + ('<span style="background:#7c3aed;color:white;padding:1px 6px;border-radius:4px;'
               'font-size:10px;margin-left:6px;">NOS-AUTSAJDER</span>' if r.get("nos_autsajder") else ""))
        for r in rows)
    return ('<div style="background:#f1f5f9;border-left:4px solid #0f172a;padding:12px 15px;'
            'margin-bottom:16px;border-radius:4px;">'
            '<strong>Picks as recorded</strong> '
            '<span style="color:#6b7280;font-size:12px;">(source: database, not the text below)</span>'
            '<ol style="margin:8px 0 0 18px;padding:0;font-size:13px;">' + items + '</ol></div>')


def _build_ticket_html(ticket: dict, matches: list) -> str:
    rows = ""
    for m in matches:
        _ns = is_no_selection(m)
        value_badge = ('<span style="background:#22c55e;color:white;padding:2px 6px;border-radius:4px;font-size:11px;">VALUE ✓</span>'
                       if m.get("value_bet") and not _ns else "")
        rows += f"""
        <tr>
          <td style="padding:10px;border-bottom:1px solid #e5e7eb;">
            <strong>{m.get('pick', '')}</strong>{" to win" if not _ns else '<span style="background:#a16207;color:white;padding:1px 6px;border-radius:4px;font-size:10px;margin-left:6px;">NO SELECTION</span>'}{_nos_tag(m)}<br>
            <small style="color:#6b7280;">{m.get('player1','')} vs {m.get('player2','')}</small><br>
            <small style="color:#6b7280;">{m.get('tournament','')} · {m.get('surface','')} · {m.get('round','')}</small>
          </td>
          <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:center;">
            <strong style="font-size:18px;">{m.get('odds', 0):.2f}</strong><br>
            {value_badge}
          </td>
          <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:center;">
            {m.get('confidence', 0):.0f}%
          </td>
          <td style="padding:10px;border-bottom:1px solid #e5e7eb;">
            <small style="color:#6b7280;">{m.get('risk_notes', '')}</small><br>
            <small style="color:#9ca3af;">{m.get('handicap_option') or ''}</small>
          </td>
        </tr>"""

    return f"""
    <html><body style="font-family:Arial,sans-serif;max-width:700px;margin:0 auto;padding:20px;">
      <h2 style="color:#1d4ed8;">🎾 Daily Tennis Ticket — {ticket.get('ticket_date','')}</h2>
      <table style="width:100%;border-collapse:collapse;margin-bottom:20px;">
        <tr style="background:#f3f4f6;">
          <th style="padding:10px;text-align:left;">Match</th>
          <th style="padding:10px;text-align:center;">Odds</th>
          <th style="padding:10px;text-align:center;">Confidence</th>
          <th style="padding:10px;text-align:left;">Notes</th>
        </tr>
        {rows}
      </table>
      {_ledger_html(matches)}
      <div style="background:#1d4ed8;color:white;padding:15px;border-radius:8px;text-align:center;">
        <strong>Combined odds: {ticket.get('total_odds',0):.2f}</strong> &nbsp;|&nbsp;
        Stake: €{ticket.get('stake',50):.0f} &nbsp;|&nbsp;
        <strong>Potential return: €{ticket.get('potential_win',0):.2f}</strong>
      </div>
      <p style="color:#6b7280;font-size:12px;margin-top:20px;">
        Automatically generated by Tennis Agent. This is not financial advice.
      </p>
    </body></html>"""


def _build_analysis_only_html(ticket: dict, matches: list) -> str:
    date_str = ticket.get("ticket_date", "")
    rows = ""
    for m in matches:
        _ns = is_no_selection(m)
        value_badge = (
            '<span style="background:#22c55e;color:white;padding:2px 6px;border-radius:4px;font-size:11px;">VALUE ✓</span>'
            if m.get("value_bet") and not _ns else ""
        )
        rows += f"""
        <tr>
          <td style="padding:10px;border-bottom:1px solid #e5e7eb;">
            <strong>{m.get('pick', '')}</strong>{" to win" if not _ns else '<span style="background:#a16207;color:white;padding:1px 6px;border-radius:4px;font-size:10px;margin-left:6px;">NO SELECTION</span>'}{_nos_tag(m)}<br>
            <small style="color:#6b7280;">{m.get('player1','')} vs {m.get('player2','')}</small><br>
            <small style="color:#6b7280;">{m.get('tournament','')} · {m.get('surface','')} · {m.get('round','')}</small>
          </td>
          <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:center;">
            <strong style="font-size:18px;">{m.get('odds', 0):.2f}</strong><br>
            {value_badge}
          </td>
          <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:center;">
            {m.get('confidence', 0):.0f}%
          </td>
          <td style="padding:10px;border-bottom:1px solid #e5e7eb;">
            <small style="color:#6b7280;">{m.get('risk_notes', '')}</small>
          </td>
        </tr>"""

    summary_html = ""
    if ticket.get("ticket_summary"):
        summary_html = f"""
        <div style="background:#f8fafc;border-left:4px solid #6366f1;padding:15px;margin-bottom:20px;border-radius:4px;">
          <strong>Analysis:</strong><br>
          <span style="color:#374151;">{ticket['ticket_summary']}</span>
        </div>"""

    hypo_html = ""
    if ticket.get("hypothetical_summary"):
        hypo_html = f"""
        <div style="background:#fff7ed;border-left:4px solid #f59e0b;padding:15px;margin:20px 0;border-radius:4px;">
          <strong>🎯 If I had to risk it...</strong><br>
          <span style="color:#374151;">{ticket['hypothetical_summary']}</span>
        </div>"""

    return f"""
    <html><body style="font-family:Arial,sans-serif;max-width:700px;margin:0 auto;padding:20px;">
      <h2 style="color:#6366f1;">📊 Tennis Analysis — {date_str}</h2>
      <p style="background:#ede9fe;color:#4c1d95;padding:10px 15px;border-radius:8px;">
        ⚠️ <strong>No ticket today</strong> — insufficient main-tour matches for a full accumulator.
        These predictions are tracked for model learning purposes.
      </p>
      {_ledger_html(matches)}
      {summary_html}
      <table style="width:100%;border-collapse:collapse;margin-bottom:20px;">
        <tr style="background:#f3f4f6;">
          <th style="padding:10px;text-align:left;">Match</th>
          <th style="padding:10px;text-align:center;">Odds</th>
          <th style="padding:10px;text-align:center;">Confidence</th>
          <th style="padding:10px;text-align:left;">Notes</th>
        </tr>
        {rows}
      </table>
      {hypo_html}
      <p style="color:#6b7280;font-size:12px;margin-top:20px;">
        Results will be tracked automatically. Loss analysis will run in the evening if any pick is incorrect.
      </p>
    </body></html>"""


def _build_results_html(ticket: dict, matches: list) -> str:
    rows = ""
    for m in matches:
        result_color = "#22c55e" if m.get("result") == "won" else "#ef4444"
        result_text = "✅ HIT" if m.get("result") == "won" else "❌ MISS"
        rows += f"""
        <tr>
          <td style="padding:10px;border-bottom:1px solid #e5e7eb;">
            <strong>{m.get('pick', '')}</strong><br>
            <small>{m.get('player1','')} vs {m.get('player2','')}</small><br>
            <small style="color:#6b7280;">{m.get('tournament','')}</small>
          </td>
          <td style="padding:10px;border-bottom:1px solid #e5e7eb;text-align:center;color:{result_color};">
            <strong>{result_text}</strong><br>
            <small>{m.get('actual_winner','') or '-'}</small>
          </td>
        </tr>"""

    status_color = "#22c55e" if ticket.get("status") == "won" else "#ef4444"
    return f"""
    <html><body style="font-family:Arial,sans-serif;max-width:700px;margin:0 auto;padding:20px;">
      <h2 style="color:{status_color};">Ticket results — {ticket.get('ticket_date','')}</h2>
      <table style="width:100%;border-collapse:collapse;">{rows}</table>
      <p style="color:#6b7280;font-size:12px;margin-top:20px;">
        Detailed loss analysis available in the Streamlit app.
      </p>
    </body></html>"""
