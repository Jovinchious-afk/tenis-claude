# -*- coding: utf-8 -*-
"""Jedini plaćeni probni poziv zimske ere fc3fb0a5 (14.12.2026 09:33; revizija 13.12.2026, P4).

Korisnik: "napravi sve što smatraš da je najbolje" (13.12.2026). CLAUDE.md pravilo 6: nakon izmjene
prompta premjeriti duljinu odgovora naspram `_ANALYSIS_MAX_TOKENS` i napraviti jedan živi poziv.
Meč: Zverev – Medvedev, ATP Finals SF 21.11.2026 (stari pick Zverev 58%, pobijedio). Poziv ide kroz
PRAVU `predictor.analyze_match` s JEDNIM pokušajem (4.000 tokena, bez ponavljanja). Ulazi iz
`context_snapshot` toga meča (dump 13.12.2026); H2H, povijest ždrijeba i trend forme nisu u snapshotu
-> "not loaded for this test". Provjera OBLIKA (JSON, duljina, nema bloka težina), ne točnosti.
Ništa se ne sprema u bazu. Izlaz: revizije/2026-12-13/zivi_poziv/.
    python revizije/2026-12-13/skripte/r_zivi_poziv_p4.py --suho   # besplatno, lažni klijent
    python revizije/2026-12-13/skripte/r_zivi_poziv_p4.py          # jedan plaćeni poziv
"""

import datetime as dt
import json
import os
import sys

ROOT = r"C:\Users\jovin\Desktop\Tenis Claude"
OUT = os.path.join(ROOT, "revizije", "2026-12-13", "zivi_poziv")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

if os.path.exists(os.path.join(OUT, "odgovor.json")) and "--ponovi" not in sys.argv:
    print("Probni poziv je već napravljen (odgovor.json postoji) — ne zovem model ponovno.")
    sys.exit(0)

from dotenv import load_dotenv  # noqa: E402
load_dotenv(os.path.join(ROOT, ".env"))
from agent import predictor as pr  # noqa: E402


am = json.load(open(os.path.join(ROOT, ".cache", "rev_2026-12-13", "analyzed_matches.json"), encoding="utf-8"))
r = next(x for x in am if x["player1"] == "Alexander Zverev" and "Medvedev" in x["player2"]
         and x["match_date"] == "2026-11-21")
cs = r["context_snapshot"]
sc = {x["display_name"]: x for x in json.load(open(os.path.join(
    ROOT, ".cache", "rev_2026-12-13", "player_scouting.json"), encoding="utf-8"))}


def side(s, name):
    tform = {"matches": cs.get(f"{s}_tourn_form_matches"), "serve_won": cs.get(f"{s}_tourn_form_serve_won"),
             "ace_rate": cs.get(f"{s}_tourn_form_ace_rate"), "bp_saved": cs.get(f"{s}_tourn_form_bp_saved"),
             "bp_conv": cs.get(f"{s}_tourn_form_bp_conv")}
    return {"age": cs.get(f"{s}_age"), "hand": cs.get(f"{s}_hand"), "nationality": cs.get(f"{s}_nationality"),
            "ranking": cs.get(f"{s}_ranking"), "elo_overall": cs.get(f"{s}_elo_overall"),
            "elo_hard": cs.get(f"{s}_elo_surface"), "avg_opp_elo": cs.get(f"{s}_avg_opp_elo"),
            # RapidAPI (karijera) — model ih u novoj eri NE vidi kad TML postoji; ostaju za snapshot
            "serve_points_won": cs.get(f"{s}_serve_pts_won"), "hold_pct": cs.get(f"{s}_hold_pct"),
            "return_points_won": cs.get(f"{s}_return_won"), "first_serve_pct": cs.get(f"{s}_first_serve_pct"),
            "first_serve_points_won": cs.get(f"{s}_first_serve_won"),
            "second_serve_points_won": cs.get(f"{s}_second_serve_won"),
            "aces_per_game": cs.get(f"{s}_aces_per100"), "break_points_saved": cs.get(f"{s}_bp_saved"),
            "break_points_converted": cs.get(f"{s}_bp_converted"),
            "tiebreak_record": cs.get(f"{s}_tiebreak_record"), "decider_record": cs.get(f"{s}_decider_record"),
            "scouting": sc.get(name) or {}, "titles": cs.get(f"{s}_titles") or {},
            "height_cm": cs.get(f"{s}_height_cm"), "weight_kg": cs.get(f"{s}_weight_kg"),
            "plays": cs.get(f"{s}_plays"), "matches_7d": cs.get(f"{s}_matches_7d"), "sets_7d": cs.get(f"{s}_sets_7d"),
            "tournament_path": cs.get(f"{s}_tournament_path"), "tournament_form": tform, "news": "No news",
            "form_recent": {"matches": []}, "surface_summary": {}, "tournament_record": {}}


p1, p2 = side("p1", r["player1"]), side("p2", r["player2"])
match = {"player1": r["player1"], "player2": r["player2"], "surface": "Indoor Hard", "tournament": r["tournament"],
         "level": "ATP Finals", "round": "SF", "date": "2026-11-21",
         "odds_p1": r["bookmaker_odds_p1"], "odds_p2": r["bookmaker_odds_p2"], "local_time": "14:00",
         "session": "day", "weather": "indoor",
         "court_pace_str": f"{cs.get('court_pace_label')} court (tiebreak share not stored in snapshot)",
         "p1_tourn_best_3y": cs.get("p1_tourn_best_3y"), "p2_tourn_best_3y": cs.get("p2_tourn_best_3y"),
         "schedule_provisional": False, "draw_history": []}

# Polja koja se ne daju rekonstruirati iz snapshota (formatirani nizovi) — upisuju se spremljeni nizovi.
_NL = "not loaded for this test"
OVR = {"p1_form_5": cs["p1_form_5"], "p1_form_10": cs["p1_form_10"], "p2_form_5": cs["p2_form_5"],
       "p2_form_10": cs["p2_form_10"], "p1_surface_record": cs["p1_surface_record"],
       "p2_surface_record": cs["p2_surface_record"], "p1_days_rest": cs["p1_days_rest"],
       "p2_days_rest": cs["p2_days_rest"], "p1_surface_form": _NL, "p2_surface_form": _NL,
       "h2h_overall": _NL, "h2h_surface": _NL, "h2h_last": _NL, "h2h_trend": _NL, "h2h_reliability": _NL,
       "h2h_detailed_stats": _NL, "tournament_draw_history": _NL, "p1_tournament_history": _NL,
       "p2_tournament_history": _NL}
PROMPT = {}


class _T(str):
    def format(self, *a, **kw):
        kw.update(OVR)
        PROMPT["user"] = str.format(self, *a, **kw)
        return PROMPT["user"]


pr.ANALYSIS_PROMPT_TEMPLATE = _T(pr.ANALYSIS_PROMPT_TEMPLATE)
pr._ANALYSIS_MAX_TOKENS = (4000,)          # točno jedan plaćeni poziv, bez ponavljanja
weights = {"elo_ranking": 19, "h2h_context": 4, "recent_form": 17, "serve_return": 23,
           "surface_style": 18, "fatigue_injuries": 12, "tournament_trajectory": 7}   # hard v18 (aktivne)


if "--suho" in sys.argv:   # besplatna proba: lažni klijent, ništa se ne sprema
    class _B:
        type = "text"
        text = json.dumps({"pick": r["player1"], "confidence": 61, "key_factors": ["x"], "analysis": "x"})
    class _U:
        output_tokens = input_tokens = 1
    class _R:
        content, stop_reason, usage = [_B()], "end_turn", _U()
    class _M:
        def create(self, **kw):
            PROMPT["system"] = kw["system"][0]["text"]
            return _R()
    class _C:
        messages = _M()
    pr._get_client = lambda: _C()
    pr.analyze_match(match, p1, p2, {}, weights, "")
    u = PROMPT["user"]
    print("MODEL WEIGHTS u promptu:", "MODEL WEIGHTS" in u or "MODEL WEIGHTS" in PROMPT["system"])
    print("strong filter u promptu:", "strong filter" in PROMPT["system"])
    print("duljina user:", len(u), "| system:", len(PROMPT["system"]))
    sys.exit(0)

res = pr.analyze_match(match, p1, p2, {}, weights, "")

os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "prompt_user.txt"), "w", encoding="utf-8") as fo:
    fo.write(PROMPT.get("user", ""))
with open(os.path.join(OUT, "odgovor.json"), "w", encoding="utf-8") as fo:
    json.dump({"vrijeme": dt.datetime.now().strftime("%d.%m.%Y %H:%M"), "rezultat": res,
               "stari": {"pick": r.get("predicted_winner"), "confidence": r.get("predicted_confidence"),
                         "rules_hash": (cs.get("model_stamp") or {}).get("rules_hash"),
                         "full_analysis": r.get("full_analysis")}},
              fo, ensure_ascii=False, indent=1, default=str)

snap = res.get("context_snapshot") or {}
meta = snap.get("analysis_call") or {}
print("\nmeta:", meta)
print("era:", snap.get("model_stamp"))
print("pick:", res.get("pick"), "| conf:", res.get("confidence"), "| stari:", r.get("predicted_winner"),
      r.get("predicted_confidence"))
print("\nKEY FACTORS:")
for k in res.get("key_factors") or []:
    print(" -", k)
print("\nANALYSIS:", res.get("analysis"))
