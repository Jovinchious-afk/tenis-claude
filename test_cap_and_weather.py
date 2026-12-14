# -*- coding: utf-8 -*-
"""Testovi za reviziju 04.08.2026: tvrdi clamp na cap + bilježenje uvjeta.

Pokretanje:  python test_cap_and_weather.py
"""
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from agent.predictor import (_enforce_stated_caps, ANALYSIS_PROMPT_TEMPLATE,
                             _ANALYSIS_SYSTEM_TEMPLATE)

_fails = []


def check(name, cond, detail=""):
    print(f"  {'OK  ' if cond else 'PAD '} {name}" + (f"  — {detail}" if detail and not cond else ""))
    if not cond:
        _fails.append(name)


def base(conf, caps=None, **kw):
    r = {"pick": "Player A", "confidence": conf, "key_factors": [], "analysis": "",
         "risk_notes": ""}
    if caps is not None:
        r["applied_caps"] = caps
    r.update(kw)
    return r


print("\n=== 1. Clamp spušta na najniži proglašeni cap ===")

# Landaluce: cap 64 proglašen, emitirano 65 -> mora pasti na 64
r = base(65, [{"rule": "2", "cap": 64}])
_enforce_stated_caps(r)
check("Landaluce 65 -> 64", r["confidence"] == 64, f"dobiveno {r['confidence']}")
check("cap_enforced zabilježen", r.get("cap_enforced", {}).get("from") == 65)

# Fucsovics: cap 60, emitirano 63 -> pada na 60, tj. ispod praga 63 i ispada iz selekcije
r = base(63, [{"rule": "12", "cap": 60}])
_enforce_stated_caps(r)
check("Fucsovics 63 -> 60 (ispod praga 63)", r["confidence"] == 60)

# Van Assche: dva capa, uzima se najniži
r = base(63, [{"rule": "13", "cap": 60}, {"rule": "2", "cap": 64}])
_enforce_stated_caps(r)
check("dva capa -> uzima najniži (60)", r["confidence"] == 60)
check("zabilježeno pravilo najnižeg capa", r.get("cap_enforced", {}).get("rule") == "13")

print("\n=== 2. Clamp NE dira ono što ne smije ===")

r = base(65, [{"rule": "2", "cap": 68}])
_enforce_stated_caps(r)
check("confidence ispod capa ostaje netaknut", r["confidence"] == 65)
check("nema cap_enforced kad nije trebalo", r.get("cap_enforced") is None)

r = base(65, [])
_enforce_stated_caps(r)
check("prazna lista capova = bez učinka", r["confidence"] == 65)

r = base(65)  # polje potpuno izostavljeno (stari model / neuspjeli parse)
_enforce_stated_caps(r)
check("izostavljen applied_caps = bez učinka (graceful)", r["confidence"] == 65)

r = base(65, [{"rule": "x", "cap": 0}, {"rule": "y", "cap": 999}, {"rule": "z"}])
_enforce_stated_caps(r)
check("besmislene vrijednosti se ignoriraju, ne ruše pick", r["confidence"] == 65)

r = base(0, [{"rule": "2", "cap": 60}])
_enforce_stated_caps(r)
check("preskočen meč (conf 0) se ne dira", r["confidence"] == 0)

r = {"pick": None, "confidence": 65, "applied_caps": [{"rule": "2", "cap": 60}]}
_enforce_stated_caps(r)
check("bez picka nema clampa", r["confidence"] == 65)

print("\n=== 3. Prozna mreža SAMO upozorava, nikad ne spušta ===")

r = base(65, [], key_factors=["Rule 16 caps confidence at 60% here."])
_enforce_stated_caps(r)
check("proza NE mijenja confidence", r["confidence"] == 65)
check("proza je zabilježena kao neslaganje", r.get("cap_prose_mismatch") is not None)

r = base(65, [], key_factors=["Rule 13 cap of 60% does not apply — return is 47%."])
_enforce_stated_caps(r)
check("negirani cap se NE prijavljuje", r.get("cap_prose_mismatch") is None)

r = base(64, [{"rule": "2", "cap": 64}], key_factors=["Capped at 64% per rule 2."])
_enforce_stated_caps(r)
check("cap koji JE proglašen ne ide u prozno neslaganje",
      r.get("cap_prose_mismatch") is None)

print("\n=== 4. Poredak: fair_odds mora vidjeti spušteni broj ===")
from agent.predictor import _normalize_fair_odds

r = base(65, [{"rule": "2", "cap": 60}])
m = {"player1": "Player A", "player2": "Player B", "odds_p1": 1.9, "odds_p2": 1.9}
_enforce_stated_caps(r)
_normalize_fair_odds(r, m)
check("fair_odds izveden iz 60, ne iz 65", r["fair_odds"] == round(100 / 60, 2),
      f"dobiveno {r['fair_odds']}")

print("\n=== 5. Prompt nosi nova pravila ===")
t = _ANALYSIS_SYSTEM_TEMPLATE + ANALYSIS_PROMPT_TEMPLATE
check("applied_caps u JSON shemi", '"applied_caps"' in t)
check("upute za deklariranje capova", "DECLARE YOUR CAPS" in t)
check("'technically triggered' izrijekom znači TRIGGERED", "technically triggered" in t)
check("pravilo o vremenu prisutno", "WEATHER AND CONDITIONS MAY ONLY LOWER" in t)
check("vrijeme ne smije dizati confidence", "never warm it" in t)
check("court pace/sesija izuzeti iz restrikcije", "keep their two-way use" in t)
check("cap je strop, ne polazište (scouting)", "A CAP IS A CEILING, NOT A STARTING POINT" in t)

print("\n=== 5b. Pravilo o vjetru (Tennis_Surface_Analysis.docx) ===")
check("sekcija WIND postoji (od 27.09.2026 12:13 naslov bez datuma)", "WIND:" in t
      and "WIND (added" not in t)
check("smjer: spin kaznjen, flat nagradjen", "high-margin spin games" in t)
check("prag 15-25 km/h", "15-25 km/h" in t)
check("prag >25 km/h", "above ~25 km/h" in t)
check("vjetar smije samo spustati", "wind may only LOWER confidence" in t)
check("bez stila se pravilo NE primjenjuje", "you cannot apply this rule" in t)
check("pragovi oznaceni kao nemjereni kod nas", "NOT from our own measured corpus" in t)

print("\n=== 5c. Scouting: budzet skalira s confidenceom profila ===")
check("budzet skalira", "BUDGET SCALES WITH THE PROFILE" in t)
check("Med-Low je asimetrican", "it may raise DOUBT about a pick" in t)
check("dokumentirana tri profila", "Van Assche" in t and "Halys" in t and "Majchrzak" in t)
check("naveden udio Med-Low u tablici", "50 of 150" in t)

print("\n=== 5d. Gate i dalje izbacuje Low/Insufficient ===")
from agent.predictor import _format_scouting, _SCOUTING_MIN_CONFIDENCE
check("Low je izvan gatea", "Low" not in _SCOUTING_MIN_CONFIDENCE)
check("Insufficient je izvan gatea", "Insufficient" not in _SCOUTING_MIN_CONFIDENCE)
check("Med-Low i dalje prolazi (asimetricno, ne zabranjeno)",
      "Med-Low" in _SCOUTING_MIN_CONFIDENCE)
check("Low profil daje 'no reliable' poruku",
      "No reliable scouting profile" in _format_scouting({"confidence": "Low", "style": "x"}))
check("Med-Low profil se prikazuje s oznakom confidencea",
      "Med-Low" in _format_scouting({"confidence": "Med-Low", "style": "Baseliner"}))

print("\n=== 7. Prognoza se bira po SATU MECA, ne po podnevu ===")
import datetime as _dt
from agent import data_fetcher as _df

# Stvarni oblik odgovora: dt_txt je UTC. Montreal = UTC-4.
_series = []
for h in range(0, 48, 3):
    utc = _dt.datetime(2026, 8, 5, 0, 0) + _dt.timedelta(hours=h)
    loc = utc + _dt.timedelta(hours=-4)
    # jutro vlazno i hladno, popodne suho i vruce — kao u stvarnim podacima
    hum = 68 if loc.hour < 11 else 48
    tmp = 19.2 if loc.hour < 11 else 28.3
    _series.append({"utc": utc, "raw": {"main": {"temp": tmp, "humidity": hum},
                                        "wind": {"speed": 2.0}, "weather": [{"main": "Clear"}],
                                        "dt_txt": utc.strftime("%Y-%m-%d %H:%M:%S")}})
_orig = _df.get_forecast_series
_df.get_forecast_series = lambda city: _series
try:
    w = _df.weather_at_match_time("Montreal", "2026-08-05", 14, -4)
    check("popodnevni mec dobiva POPODNEVNU vlagu (48%, ne 68%)", w.get("humidity") == 48,
          f"dobiveno {w.get('humidity')}")
    check("popodnevni mec dobiva popodnevnu temperaturu", w.get("temp_c") == 28.3)
    check("biljezi se za koji sat vrijedi", (w.get("forecast_local_time") or "")[11:13] in ("14", "15", "13"))
    # NB: `w["hours_off"] or 99` bi za tocno 0.0 dalo 99 (0 je falsy) — usporedi izravno.
    check("hours_off je 0 kad se sat tocno poklapa", w.get("hours_off") == 0.0,
          f"dobiveno {w.get('hours_off')}")

    wm = _df.weather_at_match_time("Montreal", "2026-08-05", 8, -4)
    check("jutarnji mec i dalje dobiva jutarnju vlagu", wm.get("humidity") == 68)

    # vecernja sesija: 20:00 lokalno = 00:00 UTC IDUCI dan — ne smije promasiti datum
    we = _df.weather_at_match_time("Montreal", "2026-08-05", 20, -4)
    check("vecernja sesija ne pada na krivi UTC datum",
          bool(we) and (we.get("forecast_local_time") or "").startswith("2026-08-05"),
          f"dobiveno {we.get('forecast_local_time')}")

    check("bez offseta se NE pogadja", _df.weather_at_match_time("Montreal", "2026-08-05", 14, None) == {})
    check("bez sata se NE pogadja", _df.weather_at_match_time("Montreal", "2026-08-05", None, -4) == {})
finally:
    _df.get_forecast_series = _orig

print("\n=== 7b. Odabir zapisa prognoze: zadnji prije meca, +1h granica ===")
# Zapisi (Montreal, lokalno): 11:00, 14:00, 17:00, 20:00, 23:00
_ser = []
for h in range(0, 48, 3):
    utc = _dt.datetime(2026, 8, 5, 15, 0) + _dt.timedelta(hours=h)   # 15:00 UTC = 11:00 lok
    _ser.append({"utc": utc, "raw": {"main": {"temp": 20 + h, "humidity": 50 + h},
                                     "wind": {"speed": 2.0}, "weather": [{"main": "Clear"}],
                                     "dt_txt": utc.strftime("%Y-%m-%d %H:%M:%S")}})
_o = _df.get_forecast_series
_df.get_forecast_series = lambda city: _ser
try:
    def pick(h, m=0):
        w = _df.weather_at_match_time("Montreal", "2026-08-05", h, -4, m)
        return (w.get("forecast_local_time") or "")[11:]
    check("mec tocno na zapisu (11:00) -> 11:00", pick(11) == "11:00", pick(11))
    check("mec 30 min nakon zapisa (14:30) -> ostaje 14:00", pick(14, 30) == "14:00", pick(14, 30))
    check("korisnikov primjer: 15:00 uz zapis 14:00 -> SLJEDECI (17:00)", pick(15) == "17:00", pick(15))
    check("mec 59 min nakon (14:59) -> jos uvijek 14:00", pick(14, 59) == "14:00", pick(14, 59))
    check("mec 2h nakon (13:10 od 11:00) -> sljedeci (14:00)", pick(13, 10) == "14:00", pick(13, 10))
    check("mec 20 min nakon (14:20) -> ostaje 14:00", pick(14, 20) == "14:00", pick(14, 20))
    check("mec 1h30 nakon (15:30) -> sljedeci (17:00)", pick(15, 30) == "17:00", pick(15, 30))
    check("mec prije prvog zapisa -> uzima prvi, ne puca", pick(6) == "11:00", pick(6))
finally:
    _df.get_forecast_series = _o

print("\n=== 8. Common opponents (samo log, ne prompt) ===")
from agent.run_daily import _common_opponents

A = [{"opponent": "Carlos Alcaraz", "won": True, "finished": True},
     {"opponent": "Jack Draper", "won": False, "finished": True},
     {"opponent": "Nekog Drugog", "won": True, "finished": True}]
B = [{"opponent": "Carlos Alcaraz", "won": False, "finished": True},
     {"opponent": "Jack Draper", "won": False, "finished": True}]
co = _common_opponents(A, B)
check("nalazi 2 zajednicka protivnika", co.get("n_common") == 2, str(co))
check("P1 zapis 1-1", co.get("p1_record") == "1-1")
check("P2 zapis 0-2", co.get("p2_record") == "0-2")
check("edge pozitivan za boljeg (P1)", (co.get("edge_pp") or 0) > 0)
check("bez preklapanja vraca prazno",
      _common_opponents([{"opponent": "X", "won": True, "finished": True}],
                        [{"opponent": "Y", "won": True, "finished": True}]) == {})
check("neodigrani mecevi se ignoriraju",
      _common_opponents([{"opponent": "X", "won": True, "finished": False}],
                        [{"opponent": "X", "won": True, "finished": True}]) == {})
check("prazan ulaz ne puca", _common_opponents([], []) == {})
check("None ne puca", _common_opponents(None, None) == {})

print("\n=== 9. Vrijeme sa screenshota je izvor istine ===")
from agent.data_fetcher import _parse_clock, screenshot_start_utc, find_screenshot_time, local_match_time

check("'uto 17:00' -> 17:00", _parse_clock("uto 17:00") == "17:00")
check("'9:05' -> 09:05 (vodeca nula)", _parse_clock("9:05") == "09:05")
check("'sri 20.30' (tocka) -> 20:30", _parse_clock("sri 20.30") == "20:30")
check("prazno -> ''", _parse_clock("") == "" and _parse_clock(None) == "")
check("besmislen sat se odbija", _parse_clock("99:99") == "")
check("tekst bez sata se odbija", _parse_clock("uto") == "")

# 17:00 Zagreb ljeti (CEST, +2) = 15:00 UTC = 11:00 ET -> tocno sluzbeni pocetak sesije
u = screenshot_start_utc("2026-08-04", "17:00")
check("17:00 Zagreb (ljeto) -> 15:00 UTC", u.startswith("2026-08-04T15:00"), u)
lt = local_match_time(u, "montreal")
check("-> 11:00 lokalno u Montrealu", lt.get("local_time") == "11:00", str(lt))
check("-> oznaceno kao dnevna sesija", lt.get("session") == "day")

# zima: Zagreb je +1, pa isti sat daje drugi UTC — zato pytz, ne konstanta
uw = screenshot_start_utc("2026-01-15", "17:00")
check("zimi 17:00 Zagreb -> 16:00 UTC (pomak se racuna, ne fiksira)",
      uw.startswith("2026-01-15T16:00"), uw)

# cross-day: 01:00 Zagreb = 23:00 UTC prethodnog dana = 19:00 ET prethodnog dana
uc = screenshot_start_utc("2026-08-05", "01:00")
ltc = local_match_time(uc, "montreal")
check("vecernja sesija: 01:00 Zagreb -> 19:00 ET PRETHODNOG dana",
      ltc.get("local_time") == "19:00" and ltc.get("local_date") == "2026-08-04",
      f"{ltc.get('local_date')} {ltc.get('local_time')}")
check("local_date se vraca uz vrijeme", "local_date" in lt)

# lookup kroz vise dana
ss = {"2026-08-04": {"a|b": {"p1": "Baez Sebastian", "p2": "Bellucci Mattia",
                             "p1_odds": 1.8, "p2_odds": 2.0, "start_time": "17:00"}},
      "2026-08-05": {"c|d": {"p1": "Neki Igrac", "p2": "Drugi Igrac",
                             "p1_odds": 1.5, "p2_odds": 2.5}}}
check("nalazi vrijeme za par", find_screenshot_time("Sebastian Baez", "Mattia Bellucci", ss).startswith("2026-08-04T15:00"))
check("radi i s obrnutim redoslijedom igraca",
      find_screenshot_time("Mattia Bellucci", "Sebastian Baez", ss).startswith("2026-08-04T15:00"))
check("par bez start_time -> ''", find_screenshot_time("Neki Igrac", "Drugi Igrac", ss) == "")
check("nepoznat par -> ''", find_screenshot_time("Roger Federer", "Rafael Nadal", ss) == "")
check("prazan ulaz ne puca", find_screenshot_time("A", "B", {}) == "")

print("\n=== 9b. Mecevi iza ponoci (korisnik ih namjerno sprema pod 'danas') ===")
# 2026-08-04 je UTORAK. "sri 00:00" spremljen pod utorak = 05.08. 00:00 Zagreb.
u_sri = screenshot_start_utc("2026-08-04", "00:00", "sri")
check("'sri 00:00' pod utorkom -> 05.08., ne 04.08.",
      u_sri.startswith("2026-08-04T22:00"), u_sri)   # 00:00 Zagreb 05.08 = 22:00 UTC 04.08
lt_sri = local_match_time(u_sri, "montreal")
check("-> 18:00 ET u utorak (vecernja sesija)",
      lt_sri.get("local_time") == "18:00" and lt_sri.get("local_date") == "2026-08-04",
      f"{lt_sri.get('local_date')} {lt_sri.get('local_time')}")
check("bez kratice dana ostaje na datumu spremanja (staro ponasanje)",
      screenshot_start_utc("2026-08-04", "00:00").startswith("2026-08-03T22:00"))
check("'uto' pod utorkom ne pomice datum",
      screenshot_start_utc("2026-08-04", "17:00", "uto").startswith("2026-08-04T15:00"))
check("kratica s dijakritikom ('ČET') se prepoznaje",
      screenshot_start_utc("2026-08-04", "01:00", "ČET").startswith("2026-08-05T23:00"))
check("kratica predaleko unaprijed (>2 dana) se ODBIJA, ne nagadja",
      screenshot_start_utc("2026-08-04", "12:00", "sub") == "")
check("nepoznata kratica se ignorira, vrijeme ostaje",
      screenshot_start_utc("2026-08-04", "17:00", "xyz").startswith("2026-08-04T15:00"))

from agent.data_fetcher import _parse_day_abbr
check("_parse_day_abbr normalizira", _parse_day_abbr("ČET") == "cet" and _parse_day_abbr("sri") == "sri")
check("_parse_day_abbr odbija smece", _parse_day_abbr("abc") == "" and _parse_day_abbr(None) == "")

ss2 = {"2026-08-04": {"x|y": {"p1": "Nakashima Brandon", "p2": "Altmaier Daniel",
                              "p1_odds": 1.27, "p2_odds": 3.8,
                              "start_time": "00:00", "start_day": "sri"}}}
check("lookup prosljedjuje kraticu dana",
      find_screenshot_time("Brandon Nakashima", "Daniel Altmaier", ss2).startswith("2026-08-04T22:00"))

print("\n=== 10. Statistike meca u analizi gubitka ===")
from agent.feedback_analyzer import _format_match_stats as FMS, _ratio, WEIGHTS_AUTO_UPDATE_ENABLED

_S = {"player1Stats": {"player1Id": 111, "aces": 9, "doubleFaults": 6, "firstServe": 49,
                       "firstServeOf": 88, "winningOnFirstServe": 36, "winningOnFirstServeOf": 49,
                       "breakPointWonGm": 3, "breakPointChanceGm": 4, "totalPointsWon": 79},
      "player2Stats": {"player2Id": 222, "aces": 5, "doubleFaults": 2, "firstServe": 34,
                       "firstServeOf": 67, "winningOnFirstServe": 22, "winningOnFirstServeOf": 34,
                       "breakPointWonGm": 2, "breakPointChanceGm": 9, "totalPointsWon": 76}}

out = FMS("Atmane", "Draper", _S, 111, 222)
check("blok se generira (prije je BUG vracao prazno)", len(out) > 0)
check("camelCase polja se citaju", "Dvostruke greške" in out and "=6" in out)
check("racuna se postotak, ne samo broj", "49/88 (55.7%)" in out, out[:120])
check("Atmane je prvi kad ID-evi odgovaraju", out.index("Atmane") < out.index("Draper"))

# zamijenjen redoslijed: nasi ID-evi obrnuti -> mora zamijeniti statistike
sw = FMS("Draper", "Atmane", _S, 222, 111)
check("zamijenjen redoslijed se ISPRAVLJA po ID-u",
      "Draper=5" in sw and "Atmane=9" in sw, sw[:160])

check("ID-evi koji se ne poklapaju ni u jednom smjeru -> prazno",
      FMS("A", "B", _S, 999, 888) == "")
check("nasi ID-evi nepoznati, a statistika ih ima -> prazno (ne riskiramo zamjenu)",
      FMS("A", "B", _S) == "")
check("prazna statistika -> prazno", FMS("A", "B", {}) == "" and FMS("A", "B", None) == "")
check("_ratio racuna postotak", _ratio(35, 59) == "35/59 (59.3%)")
check("_ratio odbija dijeljenje s nulom", _ratio(3, 0) is None and _ratio(None, 5) is None)
check("polja koja su null se izostavljaju (nema 'N/A | N/A' redaka)", "Winneri" not in out)

# Brzine servisa: postoje samo POSLIJE meca i samo na ~38% turnira (mjeraci).
_S2 = {"player1Stats": dict(_S["player1Stats"], averageFirstServeSpeed=195,
                            averageSecondServeSpeed=152, fastestServe=211),
       "player2Stats": dict(_S["player2Stats"], averageFirstServeSpeed=178,
                            averageSecondServeSpeed=149, fastestServe=196)}
sp = FMS("A", "B", _S2, 111, 222)
check("brzina 1. servisa se prikazuje", "Prosj. brzina 1. servisa" in sp and "A=195" in sp)
check("brzina 2. servisa se prikazuje", "Prosj. brzina 2. servisa" in sp and "B=149" in sp)
check("najbrzi servis se prikazuje", "Najbrži servis" in sp and "A=211" in sp)
check("bez brzina se retci izostavljaju", "Prosj. brzina" not in out)

print("\n=== 10b. Zamrznuto azuriranje tezina ===")
check("WEIGHTS_AUTO_UPDATE_ENABLED je False (zamrznuto 05.08.)",
      WEIGHTS_AUTO_UPDATE_ENABLED is False)
from agent import feedback_analyzer as _fa
check("_maybe_update_weights odmah vraca False dok je zamrznuto",
      _fa._maybe_update_weights([{"x": 1}] * 20) is False)

print("\n=== 6. Hard pravilo 2 nosi ogradu o capu ===")
from agent.predictor import _surface_specific_rules
h = _surface_specific_rules("Hard")
check("64% označen kao CEILING", "This 64% is a CEILING, not a base" in h)
check("Landaluce dokumentiran", "Landaluce" in h)

print("\n=== 6b. Pravilo 12 usklađeno s kodom (0/3, ne 1/3) ===")
check("hard pravilo 12 trazi STROGO 0/3", "strictly 0/3 each" in h)
check("izricito kaze da 1/3 NE okida", "ONE-OF-THREE IS NOT ENOUGH" in h)
check("stara sira formulacija maknuta iz hard pravila 12",
      "BOTH players show 1/3 or worse" not in h)
check("mjerenje dokumentirano u pravilu", "ALL SIX WON" in h and "11W-1L" in h)

# Kod je izvor istine za prag — provjeri da se stvarno poklapaju.
from agent.run_daily import _is_declining
m = lambda res: [{"won": x, "finished": True} for x in res]
check("kod: 0/3 je declining", _is_declining(m([False, False, False])) is True)
check("kod: 1/3 NIJE declining", _is_declining(m([True, False, False])) is False)

# clay/grass namjerno ostaju siri — nemamo mjerenje za te podloge
c = _surface_specific_rules("Clay")
g = _surface_specific_rules("Grass")
check("clay namjerno NIJE diran (nema mjerenja)", "1/3 or worse" in c)
check("grass namjerno NIJE diran (nema mjerenja)", "1/3 or worse" in g)

print("\n=== 11. Runde: grupiranje, ljestvica, brojanje prije gatea (07.08.2026) ===")
print("  (uklonjeno 26.09.2026 17:04 — runda je rucni unos, vidi odjeljak 44)")

print("\n=== 12. Spajanje duplikata analiza (±3 dana) ===")
import inspect
from database import supabase_client as _db
check("find_existing_analysis postoji", hasattr(_db, "find_existing_analysis"))
_src = inspect.getsource(_db.save_analyzed_match)
check("save_analyzed_match trazi postojeci zapis prije upisa",
      "find_existing_analysis" in _src)
check("zadrzava postojeci external_match_id",
      'data["external_match_id"] = existing["external_match_id"]' in _src)
check("prozor je 3 dana",
      inspect.signature(_db.find_existing_analysis).parameters["window_days"].default == 3)
check("elo_cache_age_days postoji", hasattr(_db, "elo_cache_age_days"))
check("upsert_elo_cache izricito upisuje updated_at",
      '"updated_at": now' in inspect.getsource(_db.upsert_elo_cache))

print("\n=== 13. Break lopte + servis/povrat (07.08.2026) ===")
from agent import predictor as _pr

# ── PROVJERE SADRZAJA GLEDAJU OBA PREDLOSKA (08.09.2026 12:07) ──────────────────
# Prompt je toga dana podijeljen na `_ANALYSIS_SYSTEM_TEMPLATE` (fiksne upute, kesira
# se) i `ANALYSIS_PROMPT_TEMPLATE` (podaci o mecu). Provjere koje pitaju "je li ovo
# pravilo u promptu" moraju gledati SPOJENI tekst — inace bi tiho prestale provjeravati
# ono zbog cega postoje, jer je vecina pravila u sistemskom dijelu.
# `_FULL_PROMPT` je tocno ono sto model procita, istim redoslijedom.
_FULL_PROMPT = _pr._ANALYSIS_SYSTEM_TEMPLATE + _pr.ANALYSIS_PROMPT_TEMPLATE
from agent import data_fetcher as _df

# (a) nazivi polja: kod mora traziti ono sto API stvarno vraca
_src = inspect.getsource(_df.get_player_stats)
check("trazi breakPointFacedGm (ne breakPointOf)", 'bps.get("breakPointFacedGm")' in _src)
check("trazi breakPointSavedGm", 'bps.get("breakPointSavedGm")' in _src)
check("trazi breakPointChanceGm", 'bpr.get("breakPointChanceGm")' in _src)
check("trazi breakPointWonGm", 'bpr.get("breakPointWonGm")' in _src)
check("stari krivi nazivi vise se ne koriste",
      'bps.get("breakPointOf")' not in _src and 'bpr.get("breakPoint")' not in _src)

# (b) ponderirani povrat mora biti NIZI od neponderiranog (1. servis nosi vise poena)
_o1of, _o1w, _o2of, _o2w = 30954, 21400, 19187, 9285      # stvarni Norrie brojevi
_r1 = (_o1of - _o1w) / _o1of * 100
_r2 = (_o2of - _o2w) / _o2of * 100
_unw = (_r1 + _r2) / 2
_wei = ((_o1of - _o1w) + (_o2of - _o2w)) / (_o1of + _o2of) * 100
check("ponderirani povrat je nizi od neponderiranog", _wei < _unw)
check("razlika je oko 2,4pp (Norrie)", 2.0 < (_unw - _wei) < 2.8,
      f"{_unw - _wei:.2f}")

# (c) 07.08. je BP bio zamrznut; UKLJUCEN 08.08.2026 11:35 nakon hard revizije
check("_BP_TO_PROMPT je True (ukljuceno 08.08.)", _pr._BP_TO_PROMPT is True)
_psrc = inspect.getsource(_pr.build_analysis_prompt) if hasattr(_pr, "build_analysis_prompt") else ""
_all = open("agent/predictor.py", encoding="utf-8").read()
check("prompt cita BP kroz zastavicu, ne izravno",
      'p1_bp_saved=p1.get("break_points_saved") if _BP_TO_PROMPT else None' in _all)
check("p2 isto", 'p2_bp_saved=p2.get("break_points_saved") if _BP_TO_PROMPT else None' in _all)

# (d) context_snapshot v8 nosi i ono sto prompt vidi i ispravljene vrijednosti
for f in ("p1_serve_pts_won", "p1_hold_pct", "p1_hold_pct_from_bp", "p1_return_won",
          "p1_return_won_weighted", "p1_bp_saved", "p1_bp_converted", "p1_first_serve_pct",
          "bp_in_prompt"):
    check(f"snapshot biljezi {f}", f'"{f}"' in _all)
check("context_version podignut na 24 (v17 27.08., v18/v19 13.09., v20 19.09., v21/v22 26.09., v23 27.09., v24 08.11.)",
      '"context_version": 24' in _all)

# (e) nove vrijednosti ne smiju procuriti u prompt template
check("prompt template nema novih polja",
      "hold_pct_from_bp" not in _FULL_PROMPT
      and "return_won_weighted" not in _FULL_PROMPT)

print("\n=== 14. Otvorene stavke zapisane u kodu (07.08.2026) ===")
_tb = open("agent/ticket_builder.py", encoding="utf-8").read()
_mc = open("config/model_config.py", encoding="utf-8").read()
_dfsrc = open("agent/data_fetcher.py", encoding="utf-8").read()
check("prag selekcije 63% nosi nalaz uz sebe", "OTVORENO PITANJE ZA REVIZIJU" in _tb
      and "13W-4L" in _tb)
check("tezine nose ogradu o servisu i umoru", "fatigue_injuries" in _mc
      and "SUPROTNIM" in _mc and "+2,33pp" in _mc)
check("late-round pravilo nosi ogradu o krivim rundama",
      "OGRADA NA PRAVILO" in _all and "42,6%" in _all)
check("pristranost povrata zapisana uz izracun", "POZNATA PRISTRANOST" in _dfsrc)
check("ograda na hold proxy zapisana uz izracun", "OGRADA NA OVAJ PROXY" in _dfsrc)
check("krivi nazivi API polja dokumentirani", "breakPointOf" in _dfsrc)

# ── ZIG ERE MODELA (uvedeno kao konstanta 08.09.2026 12:07) ─────────────────────
# Do danas je hash bio upisan kao doslovna nizanka na 12 mjesta u ovom paketu. Svaka je
# od tih provjera cuvala istu stvar: "moja izmjena NIJE dirala tekst koji model cita".
# Kad se prompt jednom stvarno promijeni, dvanaest mjesta treba rucno ispraviti — sto je
# poziv na gresku. Sada je jedno mjesto, a povijest era ostaje zapisana ovdje.
#
# POVIJEST:
#   a0424315  22.08.2026 - 08.09.2026  (158 analiza)
#   61999517  08.09.2026 12:07, ZIVJELA 0 ANALIZA — prompt podijeljen na system+user
#             radi kesiranja, uklonjen mrtvi `ranking_trend`, popravljene dvije
#             pozicijske reference. Nijedan run nije prosao kroz nju.
#   6ca9a0ab  od 08.09.2026 12:07 — popravljeno proturjecje u oznakama slotova 4 i 5
#             (JSON primjer je nosio oznake od prije 22.08., specifikacija nove).
#             Napravljeno ODMAH jer era 61999517 nije imala nijednu analizu, pa rez
#             korpusa nije nastao; odgadjanje bi znacilo drugu promjenu hasha kasnije.
#   b2139075 / adb358d0  13.09.2026 — statistika s turnira (K12) i vijesti u odluku
#   d4f7a350  19.09.2026 11:50 — Davis Cup blok (za ATP nominalno isti tekst)
#   bce5693b  26.09.2026 20:28 — revizija: scouting vise ne salje "favours / struggles
#             against" (izmjereno: ne nosi nista povrh cijene) i asovi su ispravno
#             oznaceni "Aces per 100 serve pts" (prije "Aces/match" za istu brojku);
#             pravilo o trzisnom autsajderu kaze da bez konsenzusa vrijedi screenshot cijena.
#   d7e45052  26.09.2026 21:27 — ciscenje prompta: maknuti blok "povijest turnira je
#             najjaca varijabla", hard pravila 4/13/16, blokovi o kasnim rundama i o
#             autsajderima, recenice o pragu 63; odjeljci 4+5 spojeni u "4. Context".
#             Era bce5693b nije imala nijednu analizu, pa rez korpusa nije nastao.
#   9696c4ee  26.09.2026 21:40 — JSON primjer za applied_caps vise ne navodi "rule 16"
#             (pravilo maknuto u d7e45052); d7e45052 nije imala nijednu analizu.
#   bccf4742  27.09.2026 12:13 — povijesni laboratorij: pravilo o domacem terenu (hard 11)
#             svedeno na "vec je u cijeni", uputa o statistici s turnira svedena na opis
#             (K12, r=+0,004), datumi i vikacki naslovi maknuti iz teksta, hard pravilo 2
#             bez relativne povijesti. Clay 84792fca, grass b22b1375.
#   fc3fb0a5  14.12.2026 09:29 — zimska era (revizija 13.12., P4), samo brisanje: blok tezina van,
#             rejting (ELO/rang/omjer) = JEDNA kategorija i u pravilu za 70%+, forma x kvaliteta
#             protivnika vise nije potvrda (hard 2 / clay 1 traze obje preostale kategorije),
#             umor vise nije filter ni potvrda. Clay b513dd20, grass a36d3ff7.
_ERA_RULES_HASH = "fc3fb0a5"

# Verzija oblika `context_snapshot`. Do 13.09.2026 je bila doslovno upisana na 8
# mjesta u dva testna paketa, pa je svako podizanje znacilo lov po datotekama.
# Povijest: v15 22.08. | v16 26.08. | v17 27.08. | v18 13.09. 10:44 | v19 13.09. 12:20
# (v18 = izvor runde, izvor gradje, vijesti po igracu — sve tri su do tada bile
#  pokvarene, pa se biljezi ODAKLE vrijednost dolazi.)
# v20 19.09. (Davis Cup) | v21 26.09. 17:04 (ruka/sezona/GS) | v22 26.09. 20:28
# (market_source, p*_aces_per100 umjesto uvijek-nultog p*_aces, visina/tezina None umjesto 0)
_CTX_VERSION = 22


# NAJVAZNIJE: ograda o late-round pravilu NE SMIJE biti unutar prompt templatea —
# rules_hash je md5 nad njim, a i model bi je citao kao uputu.
check("ograda je IZVAN prompt templatea (rules_hash netaknut)",
      "OGRADA NA PRAVILO" not in _FULL_PROMPT)
import hashlib as _hl
_h = _hl.md5((_surface_specific_rules("Hard") + _FULL_PROMPT)
             .encode("utf-8")).hexdigest()[:8]
# Ako ovo padne, prompt se PROMIJENIO. To je u redu kad je namjerno — tada osvjezi
# vrijednost ovdje i zabiljezi izmjenu u MODEL_CHANGELOG. Ako nije bilo namjerno, vrati je.
check("hard rules_hash odgovara zigu ere", _h == _ERA_RULES_HASH, _h)

print("\n=== 15. Natpisi podloge u selekciji (07.08.2026) ===")
from agent import ticket_builder as _tbm
_mk = lambda s: {"match": {"surface": s}}
check("hard se zove 'hard' (prije: 'grass')", _tbm._surface_label(_mk("Hard")) == "hard")
check("indoor hard se zove 'hard'", _tbm._surface_label(_mk("Indoor Hard")) == "hard")
check("clay se zove 'clay'", _tbm._surface_label(_mk("Clay")) == "clay")
check("grass se zove 'grass'", _tbm._surface_label(_mk("Grass")) == "grass")
check("nepoznata podloga daje '?', ne pogadja", _tbm._surface_label(_mk("Carpet")) == "?")
_tbsrc = open("agent/ticket_builder.py", encoding="utf-8").read()
# stari natpisi smiju ostati SAMO u docstringu koji objasnjava popravak
_code = "\n".join(l for l in _tbsrc.splitlines()
                  if not l.strip().startswith("#") and "pisao \"Grass/clay" not in l
                  and "izbor bio je" not in l)
check("stari skupni natpis maknut iz koda", "Grass/clay disciplina" not in _code)
check("stari grass/clay ternar maknut iz koda",
      '"clay" if _is_clay(p) else "grass"' not in _code)
check("floor pokriva sve tri podloge",
      all(_tbm._needs_conf_floor(_mk(s)) for s in ("Hard", "Clay", "Grass")))

print("\n=== 16. Stavke na popisu za reviziju zapisane u kodu ===")
_rdsrc = open("agent/run_daily.py", encoding="utf-8").read()
_wf = open(".github/workflows/daily_ticket.yml", encoding="utf-8").read()
check("avg_opponent_elo nosi biljesku o pristranosti",
      "ZA REVIZIJU" in _rdsrc and "PREVISOK" in _rdsrc)
check("PYTHONUNBUFFERED je aktiviran 08.08. (07.08. je bila samo biljeska)",
      'PYTHONUNBUFFERED: "1"' in _wf)
check("timeout je 35 (popravljeno nakon prekida 02.08.)", "timeout-minutes: 35" in _wf)
check("timeout ostaje 35 (nije se diralo 08.08.)", "timeout-minutes: 35" in _wf)

print("\n=== 17. Revizija 08.08.2026: sto je ukljuceno, sto nije ===")
import hashlib as _h2
_prsrc = open("agent/predictor.py", encoding="utf-8").read()
_tb2 = open("agent/ticket_builder.py", encoding="utf-8").read()
_rd2 = open("agent/run_daily.py", encoding="utf-8").read()
_wf2 = open(".github/workflows/daily_ticket.yml", encoding="utf-8").read()

# A — bez utjecaja na pickove
check("ELO se biljezi u snapshot", '"p1_elo_overall"' in _prsrc and '"elo_gap_surface"' in _prsrc)
check("context_version podignut na 24", '"context_version": 24' in _prsrc)
check("broj protivnika u avg_opp_elo se biljezi", "_avg_opponent_elo_n" in _rd2)
check("PYTHONUNBUFFERED aktiviran", 'PYTHONUNBUFFERED: "1"' in _wf2)
check("hard okidac vise ne vristi na 30", "_HARD_NEXT_TRIGGER = 180" in _rd2)
# ELO NE smije uci u prompt (samo biljezenje)
check("ELO polja NISU u prompt templateu",
      "elo_gap_surface" not in _FULL_PROMPT
      and "avg_opp_elo_n" not in _FULL_PROMPT)

# B — mijenja pickove
check("break lopte idu u prompt", _pr._BP_TO_PROMPT is True)
check("zona opreza suzena na 1.43-1.60", _tbm._HARD_CAUTION_ZONE == (1.43, 1.60))
check("max 1 po tiketu ostaje", _tbm._HARD_CAUTION_ZONE_MAX == 1)
check("1.60-1.90 vise NIJE u zoni opreza",
      not (_tbm._HARD_CAUTION_ZONE[0] <= 1.75 <= _tbm._HARD_CAUTION_ZONE[1]))
check("1.50 je JOS UVIJEK u zoni opreza",
      _tbm._HARD_CAUTION_ZONE[0] <= 1.50 <= _tbm._HARD_CAUTION_ZONE[1])

# D — namjerno NEpromijenjeno
check("edge cap ostaje 28 (kocnica na uvjerenje, ne na kvotu)", _tbm._UNDERDOG_EDGE_CAP == 28.0)
check("underdog prag ostaje 2.00", _tbm._UNDERDOG_MIN_ODDS == 2.00)
# REVIDIRANO 08.09.2026 12:07 — donja dva testa su do tada tvrdila prag 63 i granice
# 4-6/6-40. Oboje je promijenjeno namjerno i uz korisnikovo odobrenje (mjerenja u
# config/model_config.py iznad TICKET_CONFIG-a), pa testovi sada cuvaju NOVE vrijednosti.
# REVIDIRANO 04.10.2026 19:22 — prag VRACEN na 63 (K1 okidac, korisnikova odluka; mjerenja
# u config/model_config.py iznad TICKET_CONFIG-a). Test cuva NOVO stanje i trazi obrazlozenje.
check("prag selekcije vracen na 63 (K1, 04.10.2026)", _tbm.TICKET_CONFIG["min_confidence"] == 63.0
      if hasattr(_tbm, "TICKET_CONFIG") else True)
check("povratak praga nosi obrazlozenje s mjerenjem", "VRACENO NA 63" in _mc and "-17,9pp" in _mc)
check("granice tiketa: 3-6 parova, kvota 4-50",
      _mc.count('"min_matches": 3') == 1 and _mc.count('"max_matches": 6') == 1
      and '"min_combined_odds": 4.0' in _mc and '"max_combined_odds": 50.0' in _mc)
check("promjena praga nosi obrazlozenje s mjerenjem", "-12,5%" in _mc and "ZASTO PRAG 60" in _mc)
check("promjena raspona nosi obrazlozenje s mjerenjem", "ZASTO RASPON" in _mc and "-34,6%" in _mc)
check("return_points_won JOS NIJE ispravljen u promptu", "POZNATA PRISTRANOST" in _dfsrc)

# zamka: rules_hash se NIJE promijenio, pa se era mora rezati po bp_in_prompt
_hh = _h2.md5((_surface_specific_rules("Hard") + _FULL_PROMPT)
              .encode("utf-8")).hexdigest()[:8]
# Prompt JE mijenjan 13.08.2026 (strop 64 + trzisna provjera) -> hash se MORAO promijeniti.
# Ako ovo padne, prompt je diran: osvjezi vrijednost i zabiljezi izmjenu u MODEL_CHANGELOG.
check("hard rules_hash odgovara zigu ere", _hh == _ERA_RULES_HASH, _hh)
check("zamka o rezanju ere dokumentirana", "ZAMKA ZA BUDUĆU ANALIZU" in _prsrc)
check("bp_in_prompt se biljezi kao oznaka ere", '"bp_in_prompt": _BP_TO_PROMPT' in _prsrc)

print("\n=== 18. Screenshot-iskljucivost po PARU (11.08.2026 18:44) ===")
import io as _io2, contextlib as _cl
from agent.run_daily import _gate_by_screenshot as _gate
_ss = {"Jodar Rafael|Fils Arthur":
       {"p1": "Jodar Rafael", "p2": "Fils Arthur", "p1_odds": 2.1, "p2_odds": 1.7},
       "Mensik Jakub|Shelton Ben":
       {"p1": "Mensik Jakub", "p2": "Shelton Ben", "p1_odds": 2.0, "p2_odds": 1.75}}
_mkm = lambda a, b, d, t: {"player1": a, "player2": b, "date": d, "tournament": t, "round": "R128"}
_pool_matches = [
    _mkm("Rafael Jodar", "Arthur Fils", "2026-08-11", "Montreal"),
    _mkm("Jakub Mensik", "Ben Shelton", "2026-08-12", "Montreal"),   # poslije ponoci
    _mkm("Billy Harris", "Kyrian Jacquet", "2026-08-11", "Cincinnati"),
    _mkm("Marcos Giron", "Henrique Rocha", "2026-08-12", "Cincinnati"),
]
def _rungate(a, b):
    _b = _io2.StringIO()
    with _cl.redirect_stdout(_b):
        return _gate([dict(x) for x in _pool_matches], a, b)

_k = _rungate(_ss, {})
_names = {x["player1"] for x in _k}
check("screenshot samo DANAS: par s API datumom SUTRA ipak prolazi (poslije ponoci)",
      "Jakub Mensik" in _names)
check("screenshot samo DANAS: nescreenshotani SUTRASNJI mec PADA (bug od 11.08.)",
      "Marcos Giron" not in _names)
check("screenshot samo DANAS: nescreenshotani DANASNJI mec pada",
      "Billy Harris" not in _names)
check("prolaze tocno screenshotani parovi", len(_k) == 2)
check("BEZ screenshota ne prolazi NISTA (prije: prolazilo sve)", _rungate({}, {}) == [])
check("screenshot samo SUTRA gata jednako", len(_rungate({}, _ss)) == 2)
# potpis vise ne prima datume — datum nije kriterij
import inspect as _i2
_par = list(_i2.signature(_gate).parameters)
check("potpis bez datumskih parametara",
      _par == ["matches", "screenshot_today", "screenshot_tomorrow"], str(_par))
check("rani izlaz kad nema nijednog meca", "zaustavljam prije analize" in _rd2 if "_rd2" in dir()
      else "zaustavljam prije analize" in open("agent/run_daily.py", encoding="utf-8").read())

print("\n=== 19. Kvalifikacije: runda vise ne odlucuje (26.09.2026) ===")
# 26.09.2026 17:04: zastita koja je kvalifikacije prepoznavala iz RUNDE je OBRISANA
# (runda je rucni unos korisnika). Kvalifikacije drzi vani screenshot-gate i razina
# turnira ("ATP Qualifying"). Testovi ispod cuvaju NOVO ponasanje: runda vise nikad
# ne odlucuje o tome je li mec glavni zdrijeb.
_mkp = lambda lvl, rnd: {"match": {"level": lvl, "round": rnd}}
check("runda vise ne odlucuje: Masters 'R128' prolazi (96-zdrijeb, prvo kolo)",
      _tbm._is_main_tour(_mkp("ATP Masters 1000", "R128")) is True)
check("Grand Slam R128 prolazi", _tbm._is_main_tour(_mkp("Grand Slam", "R128")) is True)
check("QF prolazi", _tbm._is_main_tour(_mkp("ATP 250", "QF")) is True)
check("prazna runda (nije upisana) prolazi — analiza ide dalje",
      _tbm._is_main_tour(_mkp("ATP 250", "")) is True)
check("kvalifikacije i dalje padaju — po RAZINI, ne po rundi",
      _tbm._is_main_tour(_mkp("ATP Qualifying", "R32")) is False)
check("Challenger i dalje pada", _tbm._is_main_tour(_mkp("ATP Challenger", "SF")) is False)

print("\n=== 20. Strop pouzdanosti: 64% -> 70% (revizija 17.08.2026 11:46) ===")
# Strop je 13.08. postavljen na 64 jer je razred 65-67% davao 50,0% (n=20, ROI -34,8%).
# Revizija 17.08. izmjerila je nuspojavu: pouzdanost je postala konstanta (Brier 0,2308
# naspram 0,2305 za konstantu 0,64; 61% analiza na tocno 64), pa je selekcija oslijepila.
# Strop je podignut na 70; zahtjev za DEKLARACIJOM iznad stropa ostaje nepromijenjen.
from agent.predictor import _enforce_confidence_ceiling as _ceil, _market_line, _CONF_CEILING
_mk = lambda c, **kw: {**{"pick": "A", "confidence": c}, **kw}
_r = _mk(74); _ceil(_r)
check("74 bez obrazlozenja pada na 70", _r["confidence"] == 70.0)
check("clamp se biljezi", (_r.get("ceiling_enforced") or {}).get("from") == 74.0)
_r = _mk(67); _ceil(_r)
check("67 sada PROLAZI (13.08.-17.08. bilo srezano na 64)", _r["confidence"] == 67)
_r = _mk(70); _ceil(_r)
check("70 se ne dira", _r["confidence"] == 70 and _r.get("ceiling_enforced") is None)
_r = _mk(60); _ceil(_r)
check("ispod stropa se ne dira", _r["confidence"] == 60)
_ok = {"confirmations": ["hard ELO +180", "serve pts 68.4% vs 61.3%"],
       "what_would_beat_it": "ako servira ispod 60% prvog"}
_r = _mk(76, above_64_basis=_ok); _ceil(_r)
check("76 s DVIJE mjerene potvrde + downside prolazi", _r["confidence"] == 76)
_r = _mk(76, above_64_basis={"confirmations": ["serves well", "moves well"],
                             "what_would_beat_it": "x"}); _ceil(_r)
check("potvrde bez brojke ne vrijede", _r["confidence"] == 70.0)
_r = _mk(76, above_64_basis={"confirmations": ["hard ELO +180", "serve pts 68.4%"]}); _ceil(_r)
check("bez recenice o porazu ne prolazi", _r["confidence"] == 70.0)
_r = _mk(76, above_64_basis={"confirmations": ["hard ELO +180"],
                             "what_would_beat_it": "x"}); _ceil(_r)
check("jedna potvrda nije dovoljna", _r["confidence"] == 70.0)
_r = _mk(0, above_64_basis=None); _ceil(_r)
check("preskocen mec (conf 0) se ne dira", _r["confidence"] == 0)
check("strop je 70", _CONF_CEILING == 70.0)
# redoslijed: strop PRVI, pa capovi, pa mjerene kazne (17.08.2026 11:46)
_all2 = open("agent/predictor.py", encoding="utf-8").read()
check("mjerene kazne idu POSLIJE capova",
      _all2.index("_enforce_stated_caps(result)") < _all2.index("_apply_measured_penalties(result"))
check("strop se primjenjuje PRIJE capova",
      _all2.index("_enforce_confidence_ceiling(result)") < _all2.index("_enforce_stated_caps(result)"))

print("\n=== 21. Trzisna cijena kao PROVJERA, ne ulaz ===")
_ml = _market_line(1.28, 3.60, "Rublev", "Shang")
check("prikazuje impliciranu vjerojatnost, ne kvotu", "78%" in _ml and "1.28" not in _ml)
check("bez kvota vraca N/A", _market_line(0, 0, "A", "B") == "N/A")
check("prompt nosi Market check redak", "Market check (NOT an input" in _FULL_PROMPT)
check("prompt izricito kaze da NIJE ulaz",
      "must NOT enter your estimate" in _FULL_PROMPT)
check("prompt trazi obrazlozenje samo iznad 10pp",
      "differs by more than 10pp" in _FULL_PROMPT)
check("mjerenje 2W-6L zapisano u pravilu", "2W-6L" in _FULL_PROMPT)
check("stara zabrana oslanjanja na kvotu i dalje stoji",
      "independent of bookmaker odds" in _FULL_PROMPT)
check("nova polja u JSON shemi",
      '"above_64_basis"' in _FULL_PROMPT
      and '"market_check"' in _FULL_PROMPT)
check("context_version podignut na 24", '"context_version": 24' in _all2)

print("\n=== 22. Runde na razini TURNIRA (13.08.2026) ===")
print("  (uklonjeno 26.09.2026 17:04 — runda je rucni unos, vidi odjeljak 44)")

print("\n=== 25. Analysis-only write-up: sazetak ne smije okrenuti pick (29.08.2026) ===")
import agent.ticket_builder as _tb

# --- prepoznavanje imena ---
check("prvo ime se preskace (Arthur Fery vs Arthur Fils se ne spajaju)",
      _tb._name_tokens("Arthur Fery") == ["fery"]
      and _tb._name_tokens("Arthur Fils") == ["fils"])
check("jednorjecno prezime prezivi ('Wu')", _tb._name_tokens("Yibing Wu") == ["wu"])
check("crtica se cijepa (Auger-Aliassime)",
      set(_tb._name_tokens("Felix Auger Aliassime")) == {"auger", "aliassime"})
check("cestice ispadaju (Van De Zandschulp)",
      "van" not in _tb._name_tokens("Botic Van De Zandschulp")
      and "zandschulp" in _tb._name_tokens("Botic Van De Zandschulp"))
check("posvojni nastavak se skida, zadnje slovo NE ('Fils' != 'fil')",
      _tb._norm_word("Fils") == "fils" and _tb._norm_word("Borges's") == "borges")

_m = lambda p1, p2, pick, **kw: dict(
    {"player1": p1, "player2": p2, "pick": pick, "odds": 1.80, "confidence": 60.0,
     "risk_notes": "test risk", "key_factors": [], "tournament": "T", "surface": "Hard",
     "round": "R32"}, **kw)
_vukic = _m("Aleksandar Vukic", "Rei Sakamoto", "Aleksandar Vukic")
_wu = _m("Yibing Wu", "Adam Walton", "Yibing Wu")
check("protivnik se nalazi bez obzira na stranu",
      _tb._opponent_of(_vukic) == "Rei Sakamoto"
      and _tb._opponent_of(_m("Martin Landaluce", "Jacob Fearnley", "Jacob Fearnley"))
          == "Martin Landaluce")

# --- detekcija okretanja: cetiri STVARNA slucaja iz povijesti ---
check("lovi '**Sakamoto** over Vukic'",
      len(_tb._writeup_flips(
          "1. **Sakamoto** over Vukic \u2014 Sakamoto's 61% hard win rate beats Vukic's 46.9%.",
          [_vukic])) == 1)
check("lovi '**Walton** over Wu'",
      len(_tb._writeup_flips(
          "3. **Walton** over Wu \u2014 quality-adjusted form favours Walton.", [_wu])) == 1)
check("lovi '**Fucsovics to win** \u2014 despite ... Safiullin'",
      len(_tb._writeup_flips(
          "**Fucsovics to win** \u2014 despite market consensus favouring Safiullin, "
          "Fucsovics's title and freshness outweigh Safiullin's form edge.",
          [_m("Roman Safiullin", "Marton Fucsovics", "Roman Safiullin")])) == 1)
check("lovi vodeci podebljani '**Tarvet** \u2014 ... override Rinderknech'",
      len(_tb._writeup_flips(
          "**Tarvet** \u2014 69.2% grass record and 3/3 rhythm override Rinderknech's ELO.",
          [_m("Arthur Rinderknech", "Oliver Tarvet", "Arthur Rinderknech")])) == 1)

# --- NE smije prijaviti ispravne recenice (izmjereno: 8 laznih na prvoj heuristici) ---
check("ustupna uvodna recenica NIJE okretanje ('Despite Bellucci's ..., Baez's ...')",
      _tb._writeup_flips(
          "**Baez vs Bellucci:** Despite Bellucci's superior hold percentage, Baez's "
          "elite tiebreak record becomes the decisive edge.",
          [_m("Sebastian Baez", "Mattia Bellucci", "Sebastian Baez")]) == [])
check("zaglavlje 'X vs Y' se ne cita kao tvrdnja",
      _tb._writeup_flips(
          "**Zhang vs Brooksby:** Brooksby's collapse renders his ELO edge meaningless, "
          "with Zhang's trajectory pointing to an upset.",
          [_m("Zhizhen Zhang", "Jenson Brooksby", "Zhizhen Zhang")]) == [])
check("'Fils to beat Norrie' je ISPRAVNO (ime na koje se kladi je prvo)",
      _tb._writeup_flips(
          "**Fils to beat Norrie** \u2014 a 138-point ELO gap overrides Norrie's threat.",
          [_m("Arthur Fils", "Cameron Norrie", "Arthur Fils")]) == [])
check("'Borges over Darderi' je ISPRAVNO",
      _tb._writeup_flips(
          "**Borges over Darderi** \u2014 Borges's 23.8pp hard win-rate gap is decisive.",
          [_m("Nuno Borges", "Luciano Darderi", "Nuno Borges")]) == [])
check("'Auger-Aliassime over Tabilo' je ISPRAVNO (crtica)",
      _tb._writeup_flips(
          "**Auger-Aliassime over Tabilo:** a dominant +50 clay ELO gap makes FAA "
          "the clear favourite despite Tabilo's credentials.",
          [_m("Felix Auger Aliassime", "Alejandro Tabilo", "Felix Auger Aliassime")]) == [])
check("cist tekst bez tvrdnje se ne dira",
      _tb._writeup_flips("Vukic and Sakamoto both hold serve well.", [_vukic]) == [])

# --- kirurski popravak ---
_bad = ("No ticket today.\n"
        "1. **Sakamoto** over Vukic \u2014 his hard record is superior.\n"
        "2. **Faria** over Brooksby \u2014 clear surface edge.")
_flips = _tb._writeup_flips(_bad, [_vukic, _m("Jaime Faria", "Jenson Brooksby", "Jaime Faria")])
_fixed = _tb._repair_flips(_bad, [_vukic, _m("Jaime Faria", "Jenson Brooksby", "Jaime Faria")], _flips)
check("popravak uklanja okretanje", _tb._writeup_flips(
    _fixed, [_vukic, _m("Jaime Faria", "Jenson Brooksby", "Jaime Faria")]) == [])
check("popravak imenuje NAS pick", "Aleksandar Vukic" in _fixed)
check("popravak cuva numeraciju", "1. **Aleksandar Vukic**" in _fixed)
check("popravak NE dira ispravne recenice", "**Faria** over Brooksby" in _fixed)
check("popravak cuva uvodnu recenicu", _fixed.startswith("No ticket today."))

# --- rezanje ulaza ---
_kf = ["1. Rating: " + "x" * 900, "2. Serve: " + "y" * 900, "6. Own read: " + "z" * 900]
check("bira 'Own read' faktor", _tb._own_read(_m("A B", "C D", "A B", key_factors=_kf)).startswith("Own read"))
check("bez 'Own read' uzima zadnji", _tb._own_read(
    _m("A B", "C D", "A B", key_factors=["1. Rating: aaa", "2. Serve: bbb"])) == "Serve: bbb")
check("rez je ogranicen", len(_tb._own_read(_m("A B", "C D", "A B", key_factors=_kf))) <= 640)
check("bez faktora ne puca", _tb._own_read(_m("A B", "C D", "A B")) == "")

_big = [_m("Aleksandar Vukic", "Rei Sakamoto", "Aleksandar Vukic",
           key_factors=["%d. Faktor: %s" % (k, "q" * 900) for k in range(1, 7)])
        for _ in range(12)]
_pr_len = len(_tb._analysis_only_prompt(_big))
_kf_len = sum(len(", ".join(x["key_factors"])) for x in _big)
check("ulaz je bitno manji od zbroja key_factors (>60% usteda)",
      _pr_len < 0.4 * _kf_len, "%d vs %d" % (_pr_len, _kf_len))

# --- prompt je u nacinu IZVJESTAVANJA, ne odlucivanja ---
_p = _tb._analysis_only_prompt([_vukic])
check("prompt kaze da su odluke vec donesene", "ALREADY been made" in _p and "already decided" in _p)
check("prompt oznacava pick kao SELECTION", "SELECTION: Aleksandar Vukic" in _p)
check("prompt izricito zabranjuje imenovanje protivnika",
      "Never name the opponent as the winner" in _p)
check("prompt dopusta 'coin-flip' formulaciju bez mijenjanja imena", "coin-flip" in _p)
check("prompt cuva zabranu demonima (stari popravak zamjena imena)",
      "demonyms" in _p)
check("stari nacin ODLUCIVANJA je uklonjen",
      "if I had to bet" not in _p and "your pick" not in _p
      and "AVAILABLE MATCHES" not in _p)

# --- zamka: ovo je sloj prikaza, model se NE mijenja ---
check("write-up popravak NE dira rules_hash",
      _pr._model_stamp("hard")["rules_hash"] == _ERA_RULES_HASH)

print("\n=== 26. Sluzbeni popis pickova + prag 50% (29.08.2026) ===")
from utils.helpers import is_no_selection, pick_ledger, MIN_PICK_CONFIDENCE
from utils import email_sender as _es
import io as _io26

check("prag je 50", MIN_PICK_CONFIDENCE == 50.0)
check("49% je no-selection", is_no_selection({"confidence": 49.0}) is True)
check("49.9% je no-selection", is_no_selection({"confidence": 49.9}) is True)
check("50% NIJE no-selection (granica ukljuciva)", is_no_selection({"confidence": 50.0}) is False)
check("65% NIJE no-selection", is_no_selection({"confidence": 65.0}) is False)
check("bez pouzdanosti se NE oznacava", is_no_selection({}) is False
      and is_no_selection({"confidence": None}) is False)
check("prazan ulaz ne puca", is_no_selection(None) is False)

_lm = [{"pick": "Yibing Wu", "player1": "Yibing Wu", "player2": "Adam Walton",
        "odds": 1.85, "confidence": 49.0, "value_bet": True},
       {"pick": "Cameron Norrie", "player1": "Luca Van Assche", "player2": "Cameron Norrie",
        "odds": 1.42, "confidence": 65.0, "value_bet": True}]
_led = pick_ledger(_lm)
check("ledger numerira od 1", [e["n"] for e in _led] == [1, 2])
check("ledger nosi pick iz baze, ne iz teksta",
      [e["pick"] for e in _led] == ["Yibing Wu", "Cameron Norrie"])
check("ledger oznacava samo pick ispod praga",
      [e["no_selection"] for e in _led] == [True, False])
check("prazna lista daje prazan ledger", pick_ledger([]) == [] and pick_ledger(None) == [])

# --- ticket_builder: pick ispod praga ne ulazi ni u hipotetski tiket ---
check("_conf_floor_ok odbija 49%", _tb._conf_floor_ok({"confidence": 49.0}) is False)
check("_conf_floor_ok prima 63%", _tb._conf_floor_ok({"confidence": 63.0}) is True)
check("_selection_ok koristi conf floor",
      "_conf_floor_ok(p)" in inspect.getsource(_tb._selection_ok))

# --- write-up prompt ---
_ns_m = {"pick": "Yibing Wu", "player1": "Yibing Wu", "player2": "Adam Walton",
         "odds": 1.85, "confidence": 49.0, "value_bet": True, "risk_notes": "converged serve",
         "key_factors": ["6. Own read: coin flip"], "tournament": "US Open",
         "surface": "Hard", "round": "R64"}
_ok_m = dict(_ns_m, pick="Cameron Norrie", player1="Luca Van Assche", player2="Cameron Norrie",
             confidence=65.0)
_p26 = _tb._analysis_only_prompt([_ns_m, _ok_m])
check("prompt oznacava unos ispod praga", "[NOT BACKED — below the 50% floor]" in _p26)
check("oznaka stoji SAMO na tom unosu", _p26.count("NOT BACKED — below") == 1)
check("VALUE se gasi na unosu ispod praga",
      _p26.split("2. SELECTION")[0].count("VALUE") == 0
      and "VALUE" in _p26.split("2. SELECTION")[1])
check("prompt objasnjava sto je [NOT BACKED]",
      "coin-flip against its own lean" in _p26
      and "Do not present it as a recommendation" in _p26)
check("prompt i dalje trazi da se imenuje NAS igrac",
      "Still name that player as the side the model leaned to" in _p26)
check("postotak nije dvostruko escapean", "50%%" not in _p26)

# --- rezervna deterministicka recenica ---
_dl_ns = _tb._deterministic_line(_ns_m)
check("rezervna recenica kaze da nije podrzano",
      "not backed" in _dl_ns and "below our 50% floor" in _dl_ns)
check("rezervna recenica i dalje imenuje NAS pick", _dl_ns.startswith("**Yibing Wu**"))
check("normalan pick ostaje 'over'", "over" in _tb._deterministic_line(_ok_m)
      and "not backed" not in _tb._deterministic_line(_ok_m))
check("provjera okretanja i dalje prolazi na rezervnoj recenici",
      _tb._writeup_flips(_dl_ns, [_ns_m]) == [])

# --- mail ---
_tk = {"ticket_date": "2026-08-29", "ticket_summary": "Test summary.", "status": "analysis_only"}
_html = _es._build_analysis_only_html(_tk, _lm)
check("mail nosi sluzbeni popis pickova", "Picks as recorded" in _html)
check("popis dolazi PRIJE teksta modela",
      _html.index("Picks as recorded") < _html.index("Test summary."))
check("mail oznacava NO SELECTION", "NO SELECTION" in _html)
check("mail gasi VALUE na picku ispod praga",
      _html[_html.index("<table"):].split("Cameron Norrie")[0].count("VALUE") == 0)
check("mail zadrzava VALUE na urednom picku", "VALUE" in _html)
_html2 = _es._build_ticket_html({"ticket_date": "2026-08-29", "total_odds": 5.0,
                                 "stake": 50, "potential_win": 250.0}, _lm)
check("i tiket-mail nosi popis pickova", "Picks as recorded" in _html2)

# --- Streamlit stranice ---
_dl_src = _io26.open(r"pages/1_Dnevni_Listic.py", encoding="utf-8").read()
_ar_src = _io26.open(r"pages/2_Arhiva.py", encoding="utf-8").read()
check("dnevni listic crta popis iz baze", "pick_ledger(matches)" in _dl_src
      and "source: database, not the text below" in _dl_src)
check("dnevni listic oznacava NO SELECTION", "NO SELECTION" in _dl_src)
check("dnevni listic gasi VALUE ispod praga",
      'm.get("value_bet") and not _no_sel' in _dl_src)
check("arhiva crta popis iz baze", "pick_ledger(matches)" in _ar_src)
check("arhiva oznacava NO SELECTION", "NO SELECTION" in _ar_src)

# --- zamka: predikcija se i dalje BILJEZI i BODUJE ---
check("nista ne brise pick iz ticket_matches",
      "no_selection" not in inspect.getsource(_tb.build_analysis_only_ticket))
check("prag NE dira rules_hash", _pr._model_stamp("hard")["rules_hash"] == _ERA_RULES_HASH)

print("\n=== 27. Streamlit: zastarjeli utils.helpers u sys.modules (29.08.2026) ===")
import io as _io27
import utils.helpers as _real_h

_pages = {"pages/1_Dnevni_Listic.py": ["pick_ledger", "is_no_selection", "MIN_PICK_CONFIDENCE"],
          "pages/2_Arhiva.py": ["pick_ledger", "is_no_selection"]}
for _path, _names in _pages.items():
    _src27 = _io27.open(_path, encoding="utf-8").read()
    check("%s ima guard oko uvoza" % _path.split("/")[-1],
          "except ImportError:" in _src27 and "importlib.reload(_stale_helpers)" in _src27)

# Stvarna simulacija kvara: modul u memoriji nema nova imena.
_saved = {k: getattr(_real_h, k) for k in ("pick_ledger", "is_no_selection", "MIN_PICK_CONFIDENCE")}
for _k in _saved:
    delattr(_real_h, _k)
try:
    from utils.helpers import pick_ledger as _boom
    _raised = False
except ImportError:
    _raised = True
check("simulacija je stvarna (uvoz doista pukne)", _raised)

_src27 = _io27.open("pages/2_Arhiva.py", encoding="utf-8").read()
_a = _src27.index("try:\n    from utils.helpers import pick_ledger")
_b = _src27.index("import pandas as pd")
_ns27 = {}
_failed27 = None
try:
    exec(compile(_src27[_a:_b], "<guard>", "exec"), _ns27)
except Exception as _e27:
    _failed27 = _e27
check("guard se oporavlja bez restarta aplikacije",
      _failed27 is None and "pick_ledger" in _ns27 and "is_no_selection" in _ns27,
      str(_failed27))
check("reload je vratio imena i u sam modul",
      all(hasattr(_real_h, _k) for _k in _saved))
for _k, _v in _saved.items():          # sigurnosna mreza ako reload ne bi uspio
    if not hasattr(_real_h, _k):
        setattr(_real_h, _k, _v)
check("funkcije nakon oporavka i dalje rade",
      _ns27["is_no_selection"]({"confidence": 49.0}) is True
      and _ns27["is_no_selection"]({"confidence": 65.0}) is False)

print("\n=== 28. Post-match statistika: poravnanje po IGRACU (30.08.2026) ===")
from agent.data_fetcher import align_match_stats, _block_id, _stats_blocks
from agent.feedback_analyzer import _format_match_stats, _build_season_winner_lookup
import agent.feedback_analyzer as _fa
import copy as _copy

# Stvarni odgovor za Fery-Buse 29.08.2026: API je vratio BUSEA (79113) kao "player1Stats",
# iako je nas player1 Fery (79065). Ovo je uzorak koji mora ostati zauvijek testiran.
_RAW = {"player1Stats": {"player1Id": 79113, "aces": 2, "totalPointsWon": 57,
                         "breakPointWonGm": 4, "breakPointChanceGm": 7},
        "player2Stats": {"player2Id": 79065, "aces": 0, "totalPointsWon": 39,
                         "breakPointSavedGm": 3, "breakPointFacedGm": 7}}
FERY, BUSE = "79065", "79113"

_al, _why = align_match_stats(_RAW, FERY, BUSE)
check("prepoznaje zamijenjen redoslijed", _al is not None and _why == "zamijenjen redoslijed")
check("player1Stats postaje NAS player1 (Fery, 0 asova)",
      _al["player1Stats"]["aces"] == 0 and _al["player1Stats"]["totalPointsWon"] == 39)
check("player2Stats postaje NAS player2 (Buse, 2 asa)",
      _al["player2Stats"]["aces"] == 2 and _al["player2Stats"]["totalPointsWon"] == 57)
check("svaki blok nosi nedvosmislen our_player_id",
      _al["player1Stats"]["our_player_id"] == FERY
      and _al["player2Stats"]["our_player_id"] == BUSE)
check("_align nosi dokaz", _al["_align"]["verified"] is True
      and _al["_align"]["swapped"] is True
      and _al["_align"]["our_p1_id"] == FERY and _al["_align"]["api_p1_id"] == "79113")
check("izvorni dict se NE mijenja", _RAW["player1Stats"]["aces"] == 2
      and "our_player_id" not in _RAW["player1Stats"])

_al2, _why2 = align_match_stats(_RAW, BUSE, FERY)
check("obrnut par -> nema zamjene", _al2["_align"]["swapped"] is False
      and _al2["player1Stats"]["aces"] == 2)

# --- ODBIJANJA: nikad se ne pogadja ---
for _args, _frag in (((_RAW, "111", "222"), "ne poklapaju"),
                     ((_RAW, None, BUSE), "vlastite"),
                     ((_RAW, FERY, FERY), "ista"),
                     (({}, FERY, BUSE), "prazna"),
                     (({"player1Stats": {"aces": 1}, "player2Stats": {"aces": 2}}, FERY, BUSE),
                      "nema ID-eve")):
    _r, _w = align_match_stats(*_args)
    check("odbija: %s" % _frag, _r is None and _frag in _w, _w)

# jedan igrac se poklapa, drugi ne -> i dalje odbijeno (djelomicno poklapanje NIJE dokaz)
_r, _w = align_match_stats(_RAW, FERY, "99999")
check("djelomicno poklapanje ID-eva se odbija", _r is None)

# --- CITAC ---
_out = _format_match_stats("Arthur Fery", "Ignacio Buse", _al, FERY, BUSE)
check("citac pripisuje 0 asova Feryju, 2 Buseu",
      "Ace: Arthur Fery=0 | Ignacio Buse=2" in _out)
check("citac pripisuje ukupne poene tocno",
      "Ukupni poeni: Arthur Fery=39 | Ignacio Buse=57" in _out)
_out_legacy = _format_match_stats("Arthur Fery", "Ignacio Buse", _RAW, FERY, BUSE)
check("stari (sirovi) redci i dalje rade jednako", _out_legacy == _out)
check("_align za DRUGI par -> prazno, ne pogadja se",
      _format_match_stats("A", "B", _al, "111", "222") == "")
check("bez nasih ID-eva na sirovom retku -> prazno",
      _format_match_stats("A", "B", _RAW, None, None) == "")

# --- POVRATNI UPIS tournament_id-a ---
_saved = _fa.get_current_season_results
_fa.get_current_season_results = lambda tid: []
try:
    _rows = [{"tournament": "Winston-Salem Open - Winston-Salem", "match_date": "2026-08-28",
              "player1": "Ignacio Buse", "player2": "Benjamin Bonzi"},
             {"tournament": "Winston-Salem Open - Winston-Salem", "match_date": "2026-08-29",
              "player1": "Arthur Fery", "player2": "Ignacio Buse"}]
    # fixtures je imao SAMO prvi par (drugi je ispao iz feeda) — tocno slucaj od 29.08.
    _p2t = {("ignacio buse", "benjamin bonzi"): "21348",
            ("benjamin bonzi", "ignacio buse"): "21348"}
    _n_before = len(_p2t)
    _fa._build_season_winner_lookup(_rows, _p2t)
    check("tid je dopunjen za par kojeg fixtures nije imao",
          _p2t.get(("arthur fery", "ignacio buse")) == "21348")
    check("dopunjen je i obrnuti smjer",
          _p2t.get(("ignacio buse", "arthur fery")) == "21348")
    check("postojeci unosi se ne diraju",
          _p2t[("ignacio buse", "benjamin bonzi")] == "21348" and len(_p2t) > _n_before)
finally:
    _fa.get_current_season_results = _saved

# --- pisci koriste poravnati put ---
_fsrc = inspect.getsource(_fa.run_evening_update)
check("korak 2 (ticket_matches) koristi poravnati dohvat",
      "get_match_stats_aligned(tournament_id, p1_id, p2_id)" in _fsrc)
check("korak 2b (analyzed_matches) koristi poravnati dohvat",
      "get_match_stats_aligned(tid, p1_id, p2_id)" in _fsrc)
check("nijedan pisac ne zove sirovi get_match_stats",
      "= get_match_stats(" not in _fsrc)
_bsrc = _io26.open(r"scripts/backfill_match_stats.py", encoding="utf-8").read()
check("backfill skripta koristi poravnati dohvat",
      "get_match_stats_aligned(tid, p1_id, p2_id)" in _bsrc
      and "get_match_stats(" not in _bsrc.replace("get_match_stats_aligned(", ""))
check("backfill sprema ID-eve tek kad je poravnanje uspjelo",
      _bsrc.index("stat[\"upisano\"] += 1") < _bsrc.index("dopunjeni player ID-evi"))

check("backfill ima mod za poravnanje unatrag (bez API poziva)",
      "def realign(" in _bsrc and "align_match_stats(ms, p1_id, p2_id)" in _bsrc)
check("realign preskace retke bez dokazivog poravnanja",
      "preskoceno: " in _bsrc)
check("realign ne dira retke koji vec nose _align",
      '(ms.get("_align") or {}).get("verified")' in _bsrc)

check("realign upisuje ID-eve PRIJE statistike (polovican upis ostaje bezopasan)",
      _bsrc.index("REDOSLIJED JE NAMJERAN") < _bsrc.index('if save(r["id"], out):'))

print("\n=== 29. Revizija hard modela 30.08.2026: dvije kazne + Med-Low veto ===")
from agent.predictor import (_apply_measured_penalties, _CONF_BAND_LO, _CONF_BAND_HI,
                             _CONF_BAND_PENALTY, _TB_LEAD_PENALTY, _TB_LEAD_MIN_GAP_PP,
                             _TB_LEAD_MIN_SAMPLE)


def _pen(conf, tb_pick=(3, 3), tb_opp=(3, 3), scout="High", mp=0.70):
    r = {"pick": "Ana Anic", "confidence": conf}
    m = {"player1": "Ana Anic", "player2": "Bruno Bric", "market_p": mp}
    a = {"scouting": {"confidence": scout},
         "tiebreak_record": {"won": tb_pick[0], "lost": tb_pick[1]}}
    b = {"scouting": {"confidence": "High"},
         "tiebreak_record": {"won": tb_opp[0], "lost": tb_opp[1]}}
    _apply_measured_penalties(r, m, a, b)
    rules = [x["rule"] for x in (r.get("measured_penalties") or {}).get("applied", [])]
    return r["confidence"], rules


check("pragovi su 65/68 i kazna 5pp",
      (_CONF_BAND_LO, _CONF_BAND_HI, _CONF_BAND_PENALTY) == (65.0, 68.0, 5.0))
check("TB kazna 4pp, prag 10pp, min 3 tie-breaka",
      (_TB_LEAD_PENALTY, _TB_LEAD_MIN_GAP_PP, _TB_LEAD_MIN_SAMPLE) == (4.0, 10.0, 3))

# --- pojas 65-68 ---
c, rl = _pen(66)
check("66%% pada na 61%% (pojas 65-68)", c == 61.0 and "conf_band_65_68" in rl, str((c, rl)))
c, rl = _pen(65)
check("65%% je UNUTAR pojasa (donja granica ukljuciva)", c == 60.0, str((c, rl)))
c, rl = _pen(68)
check("68%% je IZVAN pojasa (gornja granica iskljuciva)", c == 68 and not rl, str((c, rl)))
c, rl = _pen(64)
check("64%% se ne dira", c == 64 and not rl, str((c, rl)))
c, rl = _pen(70)
check("70%% se ne dira", c == 70 and not rl, str((c, rl)))

# --- tie-break vodstvo ---
c, rl = _pen(64, tb_pick=(5, 1), tb_opp=(2, 4))
check("TB vodstvo 83%% vs 33%% -> BEZ kazne (uklonjeno 06.09.2026)",
      c == 64 and "tiebreak_lead" not in rl, str((c, rl)))
c, rl = _pen(64, tb_pick=(2, 0), tb_opp=(0, 3))
check("premali uzorak TB (2 meca) -> BEZ kazne", c == 64 and "tiebreak_lead" not in rl, str((c, rl)))
c, rl = _pen(64, tb_pick=(3, 3), tb_opp=(3, 3))
check("izjednacen TB -> bez kazne", c == 64 and not rl, str((c, rl)))
c, rl = _pen(64, tb_pick=(2, 4), tb_opp=(5, 1))
check("pick ZAOSTAJE u TB -> bez kazne (nalaz je jednosmjeran)",
      c == 64 and "tiebreak_lead" not in rl, str((c, rl)))
c, rl = _pen(64, tb_pick=(4, 3), tb_opp=(3, 3))
check("vodstvo 57%% vs 50%% (<10pp) -> bez kazne", c == 64, str((c, rl)))

# --- redoslijed: pojas se racuna NAKON ostalih kazni ---
c, rl = _pen(71, tb_pick=(5, 1), tb_opp=(2, 4))
check("71%% ostaje 71 (TB kazne vise nema, pojas se ne aktivira)",
      c == 71 and not rl, str((c, rl)))
c, rl = _pen(66, tb_pick=(5, 1), tb_opp=(2, 4))
check("66%% -> samo pojas(-5) -> 61 (TB vise ne sudjeluje)",
      c == 61.0 and rl == ["conf_band_65_68"], str((c, rl)))
c, rl = _pen(70, scout="Med-Low")
check("70%% -> Med-Low(-4) -> 66 -> pojas(-5) -> 61", c == 61.0 and len(rl) == 2, str((c, rl)))

# --- Med-Low veto u selekciji ---
check("_scouting_ok VISE NE odbija Med-Low (veto ukinut 06.09.2026)",
      _tb._scouting_ok({"measured_penalties": {"applied": [{"rule": "scouting_med_low"}]}}) is True)
check("_scouting_ok propusta ostale kazne",
      _tb._scouting_ok({"measured_penalties": {"applied": [{"rule": "market_underdog"}]}}) is True)
check("_scouting_ok propusta pick bez kazni", _tb._scouting_ok({}) is True)
check("_selection_ok koristi _scouting_ok",
      "_scouting_ok(p)" in inspect.getsource(_tb._selection_ok))
check("kazna -4pp OSTAJE u prediktoru (analiza treba brojku)",
      _pen(64, scout="Med-Low")[0] == 60.0)

# --- zamka: model se NIJE promijenio ---
check("revizija NE dira rules_hash", _pr._model_stamp("hard")["rules_hash"] == _ERA_RULES_HASH)
check("ANALYSIS_PROMPT_TEMPLATE ne spominje nove kazne",
      "conf_band_65_68" not in _FULL_PROMPT
      and "tiebreak_lead" not in _FULL_PROMPT)

print()
print("=== 30. Fery veto UKINUT iz selekcije (30.08.2026 12:37) ===")
from agent import run_daily as _rd


def _cand(beat_p1=False, beat_p2=False, pick="Ana Anic", conf=70.0):
    """Kandidat koji prolazi sve ostale filtre — mijenja se samo Fery zastavica."""
    return {"pick": pick, "confidence": conf,
            "match": {"player1": "Ana Anic", "player2": "Bruno Bric",
                      "level": "ATP 250", "surface": "Hard", "round": "R32",
                      "odds_available": True, "has_screenshot_odds": True,
                      "p1_beat_us": beat_p1, "p2_beat_us": beat_p2}}


# --- zastavica se i dalje CITA ispravno (funkcija nije pokvarena) ---
check("_opponent_beat_us prepoznaje zastavicu na protivniku",
      _tb._opponent_beat_us(_cand(beat_p2=True)) is True)
check("_opponent_beat_us ne reagira na zastavicu na NASEM picku",
      _tb._opponent_beat_us(_cand(beat_p1=True)) is False)
check("_opponent_beat_us bez zastavica je False",
      _tb._opponent_beat_us(_cand()) is False)
check("_opponent_beat_us radi i kad je nas pick player2",
      _tb._opponent_beat_us(_cand(beat_p1=True, pick="Bruno Bric")) is True)

# --- ali selekcija je vise NE koristi ---
_sel_src = chr(10).join(l for l in inspect.getsource(_tb._selection_ok).splitlines()
                        if not l.strip().startswith("#"))
check("_selection_ok NE zove _opponent_beat_us (izvan komentara)",
      "_opponent_beat_us" not in _sel_src)
check("kandidat s Fery zastavicom sada PROLAZI selekciju",
      _tb._selection_ok(_cand(beat_p2=True)) is True)
check("kontrola: isti kandidat bez zastavice prolazi",
      _tb._selection_ok(_cand()) is True)
check("zastavica ne mijenja ishod selekcije ni u jednom smjeru",
      _tb._selection_ok(_cand(beat_p2=True)) == _tb._selection_ok(_cand()))

# --- ostali filtri i dalje rezu (nismo slucajno otvorili vrata) ---
check("Med-Low pick sada PROLAZI selekciju (veto ukinut 06.09.2026)",
      _tb._selection_ok(dict(_cand(),
                             measured_penalties={"applied": [{"rule": "scouting_med_low"}]})) is True)
check("prag pouzdanosti i dalje reze", _tb._selection_ok(_cand(conf=40.0)) is False)
check("Challenger i dalje reze",
      _tb._selection_ok({"pick": "Ana Anic", "confidence": 70.0,
                         "match": {"player1": "Ana Anic", "player2": "Bruno Bric",
                                   "level": "ATP Challenger", "surface": "Hard",
                                   "odds_available": True}}) is False)
check("mec bez kvote i dalje reze",
      _tb._selection_ok({"pick": "Ana Anic", "confidence": 70.0,
                         "match": {"player1": "Ana Anic", "player2": "Bruno Bric",
                                   "level": "ATP 250", "surface": "Hard",
                                   "odds_available": False}}) is False)

# --- mjerenje je zapisano u kodu, ne samo u changelogu ---
_src_tb = inspect.getsource(_tb._opponent_beat_us)
check("docstring nosi datum I vrijeme izmjene", "30.08.2026 12:37" in _src_tb)
check("docstring nosi obje izmjerene skupine",
      "93,3%" in _src_tb and "56,8%" in _src_tb)
check("docstring nosi kontrolu cijene i runde",
      "-2,8pp" in _src_tb and "-14,7pp" in _src_tb)
check("docstring nosi uvjet za povratak veta", "veto se vraća" in _src_tb)
check("run_daily vise ne tvrdi da pick nece uci na tiket",
      "neće ući na tiket" not in inspect.getsource(_rd))
check("run_daily i dalje racuna zastavice (potrebne za premjeravanje)",
      'match["p1_beat_us"]' in inspect.getsource(_rd))

print()
print("=== 31. Predlozak prompta: bez manjka i bez viska (31.08.2026 18:31) ===")
import ast as _ast
from string import Formatter as _Fmt

_src = io.open(inspect.getsourcefile(_pr), encoding="utf-8").read()
_Q3 = chr(34) * 3
# 08.09.2026 12:07: predlozaka je sada DVA. Provjera mora pokriti oba, i to u oba
# smjera — placeholder bez argumenta rusi produkciju (KeyError), argument bez
# placeholdera je mrtva varijabla (tocno takva je bio `ranking_trend`).
_ph_by_tpl, _kw_by_tpl = {}, {}
for _name in ("_ANALYSIS_SYSTEM_TEMPLATE", "ANALYSIS_PROMPT_TEMPLATE"):
    _body = _src.split(_name + " = " + _Q3, 1)[1].split(_Q3)[0]
    _ph_by_tpl[_name] = {f for _, f, _, _ in _Fmt().parse(_body) if f}
    _kw_by_tpl[_name] = None
for _node in _ast.walk(_ast.parse(_src)):
    if (isinstance(_node, _ast.Call) and isinstance(_node.func, _ast.Attribute)
            and _node.func.attr == "format"
            and isinstance(_node.func.value, _ast.Name)
            and _node.func.value.id in _kw_by_tpl):
        _kw_by_tpl[_node.func.value.id] = {a.arg for a in _node.keywords if a.arg}

_ph = _ph_by_tpl["ANALYSIS_PROMPT_TEMPLATE"]
_kw = _kw_by_tpl["ANALYSIS_PROMPT_TEMPLATE"]
for _name in _kw_by_tpl:
    check("poziv .format() na %s je pronadjen" % _name, _kw_by_tpl[_name] is not None)
# 14.12.2026 09:29 (zimska era): 100 -> 93, jer je blok tezina (7 polja w_*) izbacen iz prompta.
check("korisnicki predlozak ima ocekivani broj polja (93)",
      len(_ph) == 93, "nadjeno %d" % len(_ph))
check("sistemski predlozak ima tocno jedno polje (pravila podloge)",
      _ph_by_tpl["_ANALYSIS_SYSTEM_TEMPLATE"] == {"surface_specific_rules"},
      "nadjeno %s" % sorted(_ph_by_tpl["_ANALYSIS_SYSTEM_TEMPLATE"]))
for _name in _kw_by_tpl:
    _p, _k = _ph_by_tpl[_name], _kw_by_tpl[_name] or set()
    check("%s: nijedan placeholder nije bez argumenta" % _name,
          not (_p - _k), "manjka: %s" % sorted(_p - _k))
    check("%s: nijedan argument nije bez placeholdera" % _name,
          not (_k - _p), "visak: %s" % sorted(_k - _p))
check("ranking_trend vise nije ni u jednom predlosku",
      not any("ranking_trend" in x for x in (_ph | _ph_by_tpl["_ANALYSIS_SYSTEM_TEMPLATE"])))
check("p1_last_match / p2_last_match vise se ne prosljedjuju",
      "p1_last_match" not in _kw and "p2_last_match" not in _kw)
check("podatak last_match_date nije izbrisan iz koda", "last_match_date" in _src)

_zone_src = inspect.getsource(_tb._hard_caution_zone_count)
# Docstring NAMJERNO jos spominje 1,43-1,90 — ali kao opis nedosljednosti s promptom,
# ne kao tvrdnju o vlastitom rasponu. Provjerava se da je stara TVRDNJA nestala.
check("stara tvrdnja 'oprezna zona 1.43-1.90' je uklonjena",
      "oprezna zona 1.43-1.90" not in _zone_src)
check("spominjanje 1,43-1,90 stoji samo uz prompt-nedosljednost",
      ("1.43-1.90" not in _zone_src) or ("pravilo 3 u promptu" in _zone_src))
check("opis oprezne zone navodi stvarni raspon 1,43-1,60", "1,43-1,60" in _zone_src)
check("konstanta oprezne zone je i dalje (1.43, 1.60)",
      _tb._HARD_CAUTION_ZONE == (1.43, 1.60))
check("opis biljezi otvorenu nedosljednost s promptom",
      "OTVORENA NEDOSLJEDNOST" in _zone_src)
check("rules_hash netaknut ovim izmjenama",
      _pr._model_stamp("hard")["rules_hash"] == _ERA_RULES_HASH)

print()
print("=== 32. Revizija 06.09.2026: uklonjeno ono sto nije repliciralo ===")

# --- kazna za TB vodstvo je UKLONJENA, ali alat i konstante ostaju ---
check("TB kazna se ne primjenjuje ni pri ekstremnom vodstvu",
      _pen(64, tb_pick=(8, 0), tb_opp=(0, 8))[0] == 64)
check("`tiebreak_lead` se vise ne pojavljuje u primijenjenim kaznama",
      "tiebreak_lead" not in _pen(64, tb_pick=(8, 0), tb_opp=(0, 8))[1])
check("razlog uklanjanja je zapisan u kodu",
      "pala je izvan uzorka" in inspect.getsource(_pr._apply_measured_penalties))
check("zapisane su obje brojke (stara i nova)",
      "-7,2pp" in inspect.getsource(_pr._apply_measured_penalties)
      and "+7,9pp" in inspect.getsource(_pr._apply_measured_penalties))

# --- pojas 65-68 OSTAJE (replicirao se na cijelom korpusu) ---
check("pojas 65-68 i dalje kaznjava", _pen(66)[0] == 61.0)
check("pojas 65-68 i dalje daje ispravno ime pravila", "conf_band_65_68" in _pen(66)[1])

# --- trzisni autsajder OSTAJE (jedini nalaz s istim predznakom u obje ere) ---
# 75 -> 70 (kazna -5pp), a 70 NIJE u pojasu 65-68 pa se pojas ne aktivira
_r = {"pick": "Ana Anic", "confidence": 75.0}
_pr._apply_measured_penalties(_r, {"player1": "Ana Anic", "player2": "Bruno Bric",
                                   "market_p": 0.40}, {}, {})
check("kazna za trzisnog autsajdera OSTAJE (-5pp)", _r["confidence"] == 70.0, str(_r))
# 70 -> 65 (kazna) -> 65 JE u pojasu -> jos -5 -> 60; kazne se i dalje zbrajaju
_r2 = {"pick": "Ana Anic", "confidence": 70.0}
_pr._apply_measured_penalties(_r2, {"player1": "Ana Anic", "player2": "Bruno Bric",
                                    "market_p": 0.40}, {}, {})
check("autsajder + pojas se zbrajaju (70 -> 65 -> 60)",
      _r2["confidence"] == 60.0
      and [a["rule"] for a in _r2["measured_penalties"]["applied"]] == ["market_underdog",
                                                                        "conf_band_65_68"],
      str(_r2))

# --- Med-Low: veto pao, kazna ostala ---
check("Med-Low kazna -4pp OSTAJE u prediktoru", _pen(64, scout="Med-Low")[0] == 60.0)
check("_scouting_ok je sada bezuvjetno True", _tb._scouting_ok({}) is True
      and _tb._scouting_ok({"measured_penalties": {"applied": [{"rule": "scouting_med_low"}]}}) is True)
check("razlog ukidanja veta zapisan, s pragom za povratak",
      "PRAG ZA PONOVNO UVODJENJE VETA" in inspect.getsource(_tb._scouting_ok))

# --- GS prag OSTAJE na 65 (moja preporuka za 63 je povucena) ---
check("hard GS prag je i dalje 65", _tb._HARD_GS_MIN_CONF == 65.0)
check("obrazlozenje GS praga sadrzi izmjereni pojas 63-65",
      "-10,3pp" in inspect.getsource(_tb._hard_gs_conf_ok))

# --- analiza gubitaka: kontrolna skupina + omjer winneri/greske ---
_fa_src = inspect.getsource(_fa)
check("bazne stope sadrze kontrolnu tablicu pobjeda/poraza",
      "THE CONTROL TABLE" in _fa_src)
check("bazne stope imenuju varijable koje NE razdvajaju", "IDENTICAL" in _fa_src)
# 26.09.2026 20:28: brojka je osvjezena (0 od 3 -> 3 od 12), smisao isti.
check("bazne stope nose upozorenje o replikaciji",
      "REPLICATION WARNING" in _fa_src and "3 of our last 12" in _fa_src)
check("omjer winneri/greske je u statistici meca", "_wue(" in _fa_src)
_st = {"player1Stats": {"winners": 55, "unforcedErrors": 59, "our_player_id": 1},
       "player2Stats": {"winners": 41, "unforcedErrors": 54, "our_player_id": 2},
       "_align": {"verified": True, "our_p1_id": "1", "our_p2_id": "2"}}
_out = _fa._format_match_stats("Ana Anic", "Bruno Bric", _st, "1", "2")
check("omjer se stvarno ispisuje", "0.93" in _out and "0.76" in _out, _out[:120])

check("rules_hash i dalje netaknut", _pr._model_stamp("hard")["rules_hash"] == _ERA_RULES_HASH)

print()
print("=== 33. Registar kandidata + bazne stope o cijeni i kvotama (06.09.2026 10:55) ===")

_di = io.open(r"c:/Users/jovin/Desktop/Tenis Claude/DECISION_INPUTS.md", encoding="utf-8").read()
for _k in ("### K1 ", "### K2 ", "### K3 ", "### K4 ", "### K5 ", "### K6 ", "### K7 "):
    check("registar sadrzi kandidata %s" % _k.strip(" #"), _k in _di)
check("svaki kandidat ima zapisan prag",
      _di.count("PRAG") >= 6, "nadjeno %d" % _di.count("PRAG"))
check("K5 nosi izmjereni pojas 1,35-1,43", "1,35-1,43" in _di)
check("K6 nosi ogradu o monotonosti", "nije monotona" in _di or "monotonos" in _di)
check("odbaceno kretanje kvota je zapisano s brojkom", "+0,007" in _di)
check("odbacene su i kratke kvote kao 'problem'", "varijanca" in _di)

_b = _fa._LOSS_BASE_RATES
# 01.11.2026 (P1, korisnikov "provedi"): pojasevi se u analizi gubitka vise ne raspravljaju, ali
# blok ostaje — nazivi pojaseva i zabrana izvodjenja pojasa iz pouzdanosti cuvaju se dalje.
check("bazne stope: pojasevi kvote se ne raspravljaju (osim na nos-ploci)",
      "PRICE BANDS - NOT DISCUSSED" in _b and "NOSE BOARD" in _b)
check("bazne stope imenuju rupu 1,35-1,60",
      "1.35-1.43" in _b and "1.43-1.60" in _b)
check("bazne stope kazu da kratke kvote nisu obrazac", "VARIANCE" in _b)
check("bazne stope zabranjuju objasnjenje 'trziste se pomaknulo'",
      "ODDS MOVEMENT CARRIES NOTHING" in _b and "P=0.927" in _b)
check("bazne stope i dalje nose kontrolnu tablicu", "THE CONTROL TABLE" in _b)
check("bazne stope nisu narasle preko razumnog (prompt budzet)",
      len(_b) < 12000, "%d znakova" % len(_b))

check("rules_hash i dalje netaknut", _pr._model_stamp("hard")["rules_hash"] == _ERA_RULES_HASH)

print()
print("=== 34. Otvoreni zapisi u kodu: zatvoreni nose nalaz (06.09.2026 11:20) ===")

_src_pr = io.open(inspect.getsourcefile(_pr), encoding="utf-8").read()
_src_tb = io.open(inspect.getsourcefile(_tb), encoding="utf-8").read()
_src_fa = io.open(inspect.getsourcefile(_fa), encoding="utf-8").read()
import agent.run_daily as _rd2
_src_rd = io.open(inspect.getsourcefile(_rd2), encoding="utf-8").read()

# --- zatvorene stavke moraju nositi i ishod, ne samo oznaku ---
for _tag, _txt, _where in (
        ("temperatura x servis", "PREMJERENO I PALO", _src_pr),
        ("mentalna izdrzljivost", "PREMJERENO NA PUNOM HARVESTU I PALO", _src_pr),
        ("hold jaz 7pp+", "PREMJERENO 06.09.2026 11:20 I PALO", _src_pr),
        ("visoke kvote na hardu", "PREMJERENO, ISHOD NEUTRALAN", _src_tb),
        ("opterecenje x runda", "PREMJERENO 06.09.2026 11:20, n=107", _src_rd),
        ("bazne stope", "UCINJENO 06.09.2026 10:27", _src_fa)):
    check("zatvorena stavka '%s' nosi ishod" % _tag, _txt in _where)

# --- vise se ne smiju vodit kao otvorene ---
check("temperatura x servis vise ne trazi 'Premjeriti ~30 dana'",
      "Premjeriti ~30 dana" not in _src_pr)
check("mentalna izdrzljivost vise ne trazi harvest",
      "sto jos nije napravljeno" not in _src_pr)
check("visoke kvote na hardu vise ne cekaju revalidaciju",
      "revalidirati \u010dim skupimo prve hard pickove" not in _src_tb)
check("stavke 4 i 5 vise nisu 'ODGODJENO'",
      "UCINJENO 29.08.2026" in _src_tb)
check("strukturna mana analize gubitaka je oznacena kao popravljena",
      "POPRAVLJENA 06.09.2026 10:27" in _src_fa)

# --- stavke koje OSTAJU otvorene moraju to i dalje jasno reci ---
for _tag, _txt, _where in (
        ("R16/QF opterecenje", "OSTAJE OTVORENA do iduceg Grand Slama", _src_rd),
        ("Med-Low veto", "PRAG ZA PONOVNO UVODJENJE VETA", _src_tb),
        ("oprezna zona vs prompt", "OTVORENA NEDOSLJEDNOST", _src_tb)):
    check("otvorena stavka '%s' je i dalje oznacena" % _tag, _txt in _where)

check("rules_hash netaknut nakon zatvaranja zapisa",
      _pr._model_stamp("hard")["rules_hash"] == _ERA_RULES_HASH)


# ==========================================================================
print("\n=== 35. Revizija hard modela 08.09.2026 12:07 ===")

import copy as _copy35
import agent.run_daily as _rd35
_rd35src = open("agent/run_daily.py", encoding="utf-8").read()

# --- A. Struktura tiketa i prag ---
check("tiket: 3-6 parova", _tbm.TICKET_CONFIG["min_matches"] == 3
      and _tbm.TICKET_CONFIG["max_matches"] == 6)
check("tiket: kombinirana kvota 4-50",
      _tbm.TICKET_CONFIG["min_combined_odds"] == 4.0
      and _tbm.TICKET_CONFIG["max_combined_odds"] == 50.0)
check("clay fatigue prag vise nije hardkodiran na 63",
      "return (conf - penalty) >= 63.0" not in _tbsrc
      and "TICKET_CONFIG[" + chr(34) + "min_confidence" + chr(34) + "]" in _tbsrc)

# --- B. Konsenzus trzista ---
_m35 = {"player1": "Ana Anic", "player2": "Bruno Bric", "odds_p1": 1.60,
        "odds_p2": 2.40, "market_p": 0.70}
check("konsenzus: pick=p1 daje pozitivan gap",
      abs(_tbm._consensus_gap_pp({"pick": "Ana Anic", "match": _m35}) - 10.0) < 0.5)
check("konsenzus: pick=p2 daje zrcalni gap",
      abs(_tbm._consensus_gap_pp({"pick": "Bruno Bric", "match": _m35}) + 10.0) < 0.5)
check("konsenzus: bez market_p vraca None",
      _tbm._consensus_gap_pp({"pick": "Ana Anic", "match": {
          "player1": "Ana Anic", "odds_p1": 1.6, "odds_p2": 2.4}}) is None)
check("konsenzus: neispravne kvote vracaju None (ne bacaju)",
      _tbm._consensus_gap_pp({"pick": "Ana Anic", "match": {
          "player1": "Ana Anic", "odds_p1": 0, "odds_p2": 2.4,
          "market_p": 0.7}}) is None)
_b35 = {"confidence": 65, "fair_odds": 1.5, "pick": "Ana Anic",
        "match": {"player1": "Ana Anic", "player2": "Bruno Bric",
                  "odds_p1": 1.60, "odds_p2": 2.40}}
_c_no = tuple(_copy35.deepcopy(_b35) for _ in range(3))
_c_yes = tuple(_copy35.deepcopy(_b35) for _ in range(3))
for _x in _c_yes:
    _x["match"]["market_p"] = 0.70
# REVIDIRANO 18.10.2026 12:50 — bonus UGASEN (korisnikova odluka 3a, revizija 18.10., drugi dio):
# konsenzus se na novim podacima nije potvrdio (od 08.09. n=40, -0,4pp). Do danas je ovdje stajalo
# "konsenzus podize bodovanje". Test sada cuva NOVO stanje i dokazuje da je odluka reverzibilna.
check("konsenzus VISE NE podize bodovanje (bonus 0 od 18.10.2026)",
      _tbm._score_combo(_c_yes) == _tbm._score_combo(_c_no))
_old_b35 = _tbm._CONSENSUS_GAP_BONUS
try:
    _tbm._CONSENSUS_GAP_BONUS = _tbm._CONSENSUS_GAP_BONUS_DO_18_10
    check("stari bonus (4) vraca se jednom konstantom i tada radi kao prije",
          _tbm._CONSENSUS_GAP_BONUS_DO_18_10 == 4.0
          and _tbm._score_combo(_c_yes) > _tbm._score_combo(_c_no))
finally:
    _tbm._CONSENSUS_GAP_BONUS = _old_b35
check("bodovanje radi i kad trzista nema",
      isinstance(_tbm._score_combo(_c_no), float))

# --- C/D/E. Runde (dvostruko brojanje, GS R128, _infer_rounds) — uklonjeno
# 26.09.2026 17:04: runda je rucni unos, vidi odjeljak 44.

# --- F. Zapisi nose datum, vrijeme i mjerenje ---
check("konsenzusni signal nosi ogradu o monotonosti",
      "MONOTONOST NIJE CISTA" in _tbsrc)
check("konsenzusni signal nosi prag za ponovnu provjeru",
      "listopada 2026" in _tbsrc)

check("rules_hash netaknut nakon revizije 08.09.",
      _pr._model_stamp("hard")["rules_hash"] == _ERA_RULES_HASH)


# ==========================================================================
print("\n=== 36. Prompt caching + uklonjen ranking_trend (08.09.2026 12:07) ===")

import inspect as _insp36
_src36 = _src_pr

# --- A. Struktura: dva predloska, cist rez ---
check("postoji sistemski predlozak", hasattr(_pr, "_ANALYSIS_SYSTEM_TEMPLATE"))
check("sistemski predlozak nosi upute",
      "=== INSTRUCTIONS ===" in _pr._ANALYSIS_SYSTEM_TEMPLATE)
check("korisnicki predlozak vise NE nosi upute",
      "=== INSTRUCTIONS ===" not in _pr.ANALYSIS_PROMPT_TEMPLATE)
check("korisnicki predlozak nosi podatke o mecu",
      "=== MATCH ===" in _pr.ANALYSIS_PROMPT_TEMPLATE)
check("sistemski predlozak NE nosi podatke o mecu",
      "=== MATCH ===" not in _pr._ANALYSIS_SYSTEM_TEMPLATE)

# --- B. Oba se renderiraju bez KeyError ---
_vals36 = {f: "X" for _, f, _, _ in _Fmt().parse(_pr.ANALYSIS_PROMPT_TEMPLATE) if f}
try:
    _pr.ANALYSIS_PROMPT_TEMPLATE.format(**_vals36)
    _ok36 = True
except KeyError:
    _ok36 = False
check("korisnicki predlozak se renderira bez KeyError", _ok36)
for _s36 in ("hard", "clay", "grass"):
    _out36 = _pr._ANALYSIS_SYSTEM_TEMPLATE.format(
        surface_specific_rules=_pr._surface_specific_rules(_s36))
    check("sistemski predlozak se renderira za %s" % _s36, len(_out36) > 20000)

# --- C. Kesiranje: system se salje s cache_control ---
_cm36 = _insp36.getsource(_pr._call_analysis_model)
check("poziv prima system parametar", "system: str = None" in _cm36)
check("system se salje s oznakom za kesiranje",
      "cache_control" in _cm36 and "ephemeral" in _cm36)
check("bez system parametra ponasanje je kao prije (nema praznog bloka)",
      "if system else {}" in _cm36)
check("biljezi se koliko je kesirano", "cache_write" in _cm36 and "cache_read" in _cm36)
check("pozivno mjesto predaje system", "system=system_prompt" in _src36)
check("system se gradi iz pravila podloge",
      "_ANALYSIS_SYSTEM_TEMPLATE.format(" in _src36)

# --- D. Fiksni dio je dovoljno velik da se uopce kesira (minimum 1024 tokena) ---
_sys_hard36 = _pr._ANALYSIS_SYSTEM_TEMPLATE.format(
    surface_specific_rules=_pr._surface_specific_rules("hard"))
check("fiksni dio je iznad minimuma za kesiranje",
      len(_sys_hard36) / 3.4 > 1024, "~%d tokena" % (len(_sys_hard36) / 3.4))
# Prag 3x -> 2x (26.09.2026 21:27): ciscenje prompta skratilo je fiksni dio s 42.228 na
# 32.690 znakova (omjer 3,84 -> 2,97). Namjera provjere — da se kesiranje isplati jer je
# fiksni dio vecina poziva — i dalje vrijedi; prag je bio opis stanja, ne zahtjev.
check("fiksni dio je vecina prompta",
      len(_sys_hard36) > 2 * len(_pr.ANALYSIS_PROMPT_TEMPLATE))

# --- E. ranking_trend je posve uklonjen ---
check("ranking_trend nije ni u jednom predlosku",
      "ranking_trend" not in _pr._ANALYSIS_SYSTEM_TEMPLATE
      and "ranking_trend" not in _pr.ANALYSIS_PROMPT_TEMPLATE)
check("ranking_trend se vise ne cita iz podataka igraca",
      "p1_ranking_trend=" not in _src36 and "p2_ranking_trend=" not in _src36)
check("ranking_trend se vise ne upisuje u snapshot",
      '"p1_ranking_trend"' not in _src36)
check("uklanjanje nosi obrazlozenje s mjerenjem",
      "ZASTO MAKNUTO A NE NAPUNJENO" in _src36 and "IGNORIRA" in _src36)
check("ranking (bez trenda) je i dalje u promptu",
      "{p1_ranking}" in _pr.ANALYSIS_PROMPT_TEMPLATE)

# --- F. Pozicijske reference popravljene (upute su sada PRIJE podataka) ---
check("nema vise \"the data above\"",
      "the data above" not in _pr._ANALYSIS_SYSTEM_TEMPLATE)
check("nema vise \"in Conditions above\"",
      "in Conditions above" not in _pr._ANALYSIS_SYSTEM_TEMPLATE)
check("zamjene su bez pozicijske rijeci",
      "and the match data" in _pr._ANALYSIS_SYSTEM_TEMPLATE
      and "in the Conditions section" in _pr._ANALYSIS_SYSTEM_TEMPLATE)
check("uvod upucuje na sljedecu poruku",
      "next message" in _pr._ANALYSIS_SYSTEM_TEMPLATE)

# --- G. rules_hash pokriva OBA predloska ---
_ms36 = _insp36.getsource(_pr._model_stamp)
check("hash racuna oba predloska",
      "_ANALYSIS_SYSTEM_TEMPLATE" in _ms36 and "ANALYSIS_PROMPT_TEMPLATE" in _ms36)
check("nova era je zabiljezena",
      _pr._model_stamp("hard")["rules_hash"] == _ERA_RULES_HASH)

_src_pr_df37 = io.open("agent/data_fetcher.py", encoding="utf-8").read()

# ==========================================================================
print("\n=== 37. ELO: neprekidni razmak u imenima (08.09.2026 12:07) ===")

import agent.data_fetcher as _df37
_NB37 = chr(160)   # U+00A0

# Lazni cache tocno onakav kakav Tennis Abstract stvarno daje.
_elo37 = {
    "carlos" + _NB37 + "alcaraz": {"elo_overall": 2100, "elo_hard": 2073.3,
                                   "elo_clay": 2000, "elo_grass": 1990},
    "darwin" + _NB37 + "blanch":  {"elo_overall": 1400, "elo_hard": 1403.4,
                                   "elo_clay": 1380, "elo_grass": 1370},
    "dali" + _NB37 + "blanch":    {"elo_overall": 1250, "elo_hard": 1253.7,
                                   "elo_clay": 1240, "elo_grass": 1230},
    "alex" + _NB37 + "de" + _NB37 + "minaur": {"elo_overall": 1900,
                                   "elo_hard": 1950, "elo_clay": 1800, "elo_grass": 1850},
}

# --- A. Tocno podudaranje radi UNATOC neprekidnom razmaku u kljucu ---
check("ELO: tocno ime pogadja i kad kljuc ima neprekidni razmak",
      _df37.find_player_elo("Carlos Alcaraz", _elo37)["elo_hard"] == 2073.3)
check("ELO: ime s vise rijeci pogadja",
      _df37.find_player_elo("Alex De Minaur", _elo37)["elo_hard"] == 1950)

# --- B. Dijeljeno prezime: svaki igrac dobiva SVOJ rejting ---
# Ovo je bio stvarni kvar: korak 3 je prihvacao podudaranje POCETNOG SLOVA
# ("D" iz "Dali" naspram "Darwin"), pa je Dali dobivao Darwinov ELO.
check("ELO: Dali Blanch dobiva SVOJ rejting",
      _df37.find_player_elo("Dali Blanch", _elo37)["elo_hard"] == 1253.7)
check("ELO: Darwin Blanch dobiva SVOJ rejting",
      _df37.find_player_elo("Darwin Blanch", _elo37)["elo_hard"] == 1403.4)
check("ELO: dva igraca istog prezimena NEMAJU isti rejting",
      _df37.find_player_elo("Dali Blanch", _elo37)["elo_hard"]
      != _df37.find_player_elo("Darwin Blanch", _elo37)["elo_hard"])

# --- C. Nepoznat igrac i dalje pada na zadanih 1500 (ponasanje nepromijenjeno) ---
check("ELO: nepoznat igrac vraca zadanih 1500",
      _df37.find_player_elo("Nepostojeci Igrac", _elo37)["elo_hard"] == 1500)
check("ELO: prazno ime ne baca", _df37.find_player_elo("", _elo37)["elo_hard"] == 1500)
check("ELO: None ne baca", _df37.find_player_elo(None, _elo37)["elo_hard"] == 1500)

# --- D. Dijakritika i crtice i dalje rade (regresija) ---
_elo37b = dict(_elo37)
_elo37b["pablo" + _NB37 + "carreno" + _NB37 + "busta"] = {
    "elo_overall": 1700, "elo_hard": 1710, "elo_clay": 1750, "elo_grass": 1650}
check("ELO: crtica u imenu se i dalje razrjesava",
      _df37.find_player_elo("Carreno-Busta", _elo37b)["elo_hard"] == 1710)

# --- E. Pisac takodjer cisti (da kes od sljedeceg osvjezenja bude cist) ---
_upd37 = io.open("scripts/update_elo_cache.py", encoding="utf-8").read()
check("update_elo_cache cisti neprekidni razmak pri upisu",
      "\\xa0" in _upd37 and "player_name" in _upd37)
check("pisac nosi obrazlozenje s datumom", "08.09.2026 12:07" in _upd37)

# --- F. Zapis u citacu je oznacen kao rijesen ---
check("citac vise ne tvrdi da kvar ceka US Open",
      "NIJE POPRAVLJENO, ceka poslije US Opena" not in _src_pr_df37)
check("citac nosi izmjerenu stetu",
      "Dali Blanch" in _src_pr_df37 and "1253,7" in _src_pr_df37)


# --- H. Oznake slotova 4 i 5: primjer i specifikacija se SLAZU (08.09.2026 12:07) ---
# Prije popravka su u promptu stajale dvije razlicite upute: specifikacija je govorila
# "4. Matchup & conditions / 5. Tournament history", a JSON primjer koji model prepisuje
# jos je nosio oznake od prije 22.08. ("4. Style matchup / 5. Fatigue & conditions").
# Izmjereno: 2-3 analize po slotu od 146 slijedile su zastarjeli primjer.
# Od 26.09.2026 21:27 slotovi 4 i 5 su SPOJENI u "4. Context", own read je 5. (K8).
check("JSON primjer nosi oznake slotova iz specifikacije",
      chr(34) + "4. Context" in _pr._ANALYSIS_SYSTEM_TEMPLATE
      and chr(34) + "5. Own read" in _pr._ANALYSIS_SYSTEM_TEMPLATE)
check("stare oznake slotova vise ne postoje nigdje u promptu",
      "Style matchup" not in _FULL_PROMPT and "Fatigue & conditions" not in _FULL_PROMPT)
check("specifikacija i primjer koriste ISTE oznake",
      _pr._ANALYSIS_SYSTEM_TEMPLATE.count("4. Context") >= 2
      and _pr._ANALYSIS_SYSTEM_TEMPLATE.count("5. Own read") >= 2
      and "6. Own read" not in _pr._ANALYSIS_SYSTEM_TEMPLATE)
# --- Ciscenje prompta 26.09.2026 21:27: izmjereno kriva pravila vise nisu u promptu ---
_hard_full = _pr._ANALYSIS_SYSTEM_TEMPLATE + _pr._HARD_RULES_V1
check("povijest turnira vise nije 'najjaca varijabla'", "STRONGEST SINGLE" not in _hard_full)
check("hard pravila 4, 13 i 16 maknuta",
      "TIEBREAK LOTTERY RULE" not in _hard_full and "SERVE-DOMINANT OPPONENT CAP" not in _hard_full
      and "CONVERGED SERVE" not in _hard_full)
check("blokovi o kasnim rundama i autsajderima maknuti",
      "LATE-ROUND PRICING DISCIPLINE" not in _hard_full
      and "WHEN A BIG UNDERDOG IS A LEGITIMATE PICK" not in _hard_full)
check("prompt vise ne govori o pragu za tiket",
      "min 63% confidence" not in _hard_full and "selection drops it" not in _hard_full
      and "Only 63%+ enters tickets" not in _hard_full)
check("pravilo 11 (domaci teren) svedeno na 'vec je u cijeni' (27.09.2026 12:13, K2 + povijesni lab)",
      "11. HOME PLAYERS" in _pr._HARD_RULES_V1 and "HOME-CROWD RULE" not in _pr._HARD_RULES_V1
      and "7. HOME PLAYERS" in _pr._CLAY_RULES_V1 and "HOME-CROWD RULE" not in _pr._CLAY_RULES_V1
      and "HOME-CROWD RULE" not in _pr._surface_specific_rules("grass"))
check("ciscenje nosi obrazlozenje s mjerenjem u kodu",
      "CISCENJE PROMPTA (26.09.2026 21:27" in _src36)
check("popravak nosi obrazlozenje s mjerenjem",
      "PROTURJECJE U OZNAKAMA SLOTOVA" in _src36 and "141/146" in _src36)

check("rules_hash netaknut ELO popravkom",
      _pr._model_stamp("hard")["rules_hash"] == _ERA_RULES_HASH)


# ==========================================================================
print("\n=== 38. Zapisi odluka moraju ostati u kodu (08.09.2026 12:07) ===")

# Ovi testovi ne provjeravaju ponasanje nego SJECANJE. Nalaz koji nije zapisan na
# mjestu gdje ce ga netko traziti izgubljen je — a mi smo vec vise puta ponavljali
# ista mjerenja. Ako neki od ovih padne, netko je obrisao obrazlozenje, ne kod.

check("zapisano ZASTO konsenzus ne ide u prompt",
      "ZASTO KONSENZUS NE IDE U PROMPT" in _tbsrc)
check("ta odluka nosi mjerenje koje ju opravdava",
      "-2,2%" in _tbsrc and "-7,7%" in _tbsrc)
check("zapisan uvjet pod kojim se odluka smije preispitati",
      "AKO SE OVO IKAD PONOVNO OTVORI" in _tbsrc)

check("zapisano mjerenje o samim odjeljcima key_factors",
      "STO SMO IZMJERILI O SAMIM ODJELJCIMA" in _src36)
check("kandidat K8 je opisan u kodu", "K8:" in _src36 and "23,8%" in _src36)
check("kandidat K9 je opisan u kodu", "K9:" in _src36 and "racionalizacija" in _src36)
check("K9 nosi svoju ogradu (duljina moze biti proxy)",
      "proxy za tezinu meca" in _src36)
check("zapisano zasto se K8/K9 NISU proveli",
      "stopa replikacije nam je 1 od 6" in _src36)

# --- registar kandidata mora nositi K8 i K9 s pragovima ---
_di38 = io.open("DECISION_INPUTS.md", encoding="utf-8").read()
check("K8 je u registru kandidata", "### K8" in _di38)
check("K9 je u registru kandidata", "### K9" in _di38)
check("K8 ima prag zapisan PRIJE podataka",
      "PRAG ZA POTVRDU (zapisano prije podataka)" in _di38)
check("K9 ima prag i ogradu", "PRAG ZA POTVRDU" in _di38 and "OGRADA" in _di38)
check("K1 je oznacen kao potvrdjen i proveden",
      "POTVRĐEN 08.09.2026 12:07, UŠAO U KOD" in _di38)
check("K6 i K7 su oznaceni kao pali",
      "PAO**" in _di38 and _di38.count("ISHOD PROVJERE NA US OPENU") >= 3)


_tbsrc39 = io.open("agent/ticket_builder.py", encoding="utf-8").read()
_src39 = io.open("agent/data_fetcher.py", encoding="utf-8").read()
_prsrc39 = io.open("agent/predictor.py", encoding="utf-8").read()
_di39 = io.open("DECISION_INPUTS.md", encoding="utf-8").read()

# ==========================================================================
print("\n=== 39. Revizija 13.09.2026 10:44: runde iz zdrijeba, gradja, vijesti ===")

import agent.data_fetcher as _df39
import agent.run_daily as _rd39

# --- (a)-(d) runde iz zdrijeba — uklonjeno 26.09.2026 17:04 (runda je rucni
# unos, vidi odjeljak 44). Ostatak odjeljka (gradja, vijesti, snapshot) vrijedi.

# --- (e) gradja: scouting pa ZIVI API kao fallback ---
from agent.predictor import _format_build as _fb39
check("scouting ima prednost pred API-jem",
      _fb39({"height_cm": 193, "weight_kg": 88, "plays": "Left-Handed"},
            {"height_cm": 150, "weight_kg": 50, "plays": "Right-Handed"}).startswith("193 cm"))
check("prazan scouting pada na API (stvarni slucaj Alcaraz/Sinner/Djokovic)",
      _fb39({}, {"height_cm": 183, "weight_kg": 74,
                 "plays": "Right-Handed, Two-Handed Backhand"})
      == "183 cm, 74 kg, Right-Handed, Two-Handed Backhand")
check("bez ijednog izvora ostaje N/A", _fb39({}, {}) == "N/A")
check("stari poziv s jednim argumentom i dalje radi", _fb39({"height_cm": 198}) == "198 cm")

# --- (f) get_player_info cita information.*, ne data.height ---
check("get_player_info cita information", 'p.get("information")' in _src39)
check("vraca height_cm/weight_kg/plays",
      all(k in _src39 for k in ('"height_cm":', '"weight_kg":', '"plays":')))
check("osmi tihi null kljuc je zapisan", "OSMI TIHI NULL KLJUC" in _src39)

# --- (g) vijesti: RSS radi, mrtvi HTML izvori maknuti, kanal vice kad pukne ---
check("vijesti idu na RSS feedove", "_NEWS_FEEDS" in _src39 and "feeds.bbci.co.uk" in _src39)
# Stari URL-ovi SMIJU stajati u obrazlozenju (zapis zasto su maknuti je vrijedan) —
# ne smiju biti IZVOR. Provjerava se dakle popis feedova, ne cijela datoteka.
_feeds39 = _src39.split("_NEWS_FEEDS = [")[1].split("]")[0]
check("mrtvi HTML izvori vise NISU izvor (samo zapis u komentaru)",
      "atpworldtour" not in _feeds39 and "tennisworld" not in _feeds39, _feeds39)
check("izvori su dva provjerena RSS feeda",
      "espn.com" in _feeds39 and "bbci.co.uk" in _feeds39)
check("kanal vice kad ne dobije nista", "UPOZORENJE vijesti" in _src39)
check("deveti tihi null kljuc je zapisan", "DEVETI TIHI NULL KLJUC" in _src39)
_kw39 = _src39.split("_NEWS_KEYWORDS = (")[1][:500]
check("'out of' je izbacen iz kljucnih rijeci (hvatao 'Out of this world')",
      '"out of"' not in _kw39)
check("'ruled out' je zamjena koja ne hvata smece", '"ruled out"' in _kw39)

# --- (h) era NIJE prelomljena: predlozak prompta nije diran ---
import hashlib as _hl39
from agent import predictor as _pr39
_h39 = _hl39.md5((_pr39._surface_specific_rules("hard") + _pr39._ANALYSIS_SYSTEM_TEMPLATE
                  + _pr39.ANALYSIS_PROMPT_TEMPLATE).encode("utf-8")).hexdigest()[:8]
check("rules_hash je i dalje era 6ca9a0ab (mijenjaju se VRIJEDNOSTI, ne predlozak)",
      _h39 == _ERA_RULES_HASH, _h39)

# --- (i) context_snapshot v18 biljezi ODAKLE svaka vrijednost dolazi ---
check("context_version podignut na 24", '"context_version": 24' in _prsrc39)
check("biljezi se round_source", '"round_source"' in _prsrc39)
check("biljezi se izvor gradje za oba igraca",
      '"p1_build_source"' in _prsrc39 and '"p2_build_source"' in _prsrc39)
check("biljeze se vijesti po igracu",
      '"p1_news"' in _prsrc39 and '"p2_news"' in _prsrc39)

# --- (j) value/edge_bonus: dokumentiran, ponasanje NEPROMIJENJENO ---
check("zapisano sto edge_bonus stvarno jest", "STO `edge_bonus` STVARNO JEST" in _tbsrc39)
check("zapisan Simpsonov paradoks i kontrola cijene",
      "Simpsonov paradoks" in _tbsrc39 and "-1,2pp" in _tbsrc39)
check("zapisano da je sortiranje po value INERTNO", "OVO SORTIRANJE JE INERTNO" in _tbsrc39)
check("prag 3.0 za edge NIJE mijenjan (ponasanje ostaje isto)",
      "if 3.0 <= edge <= edge_cap:" in _tbsrc39)

# --- (k) registar nosi K10 i tri zatvorena mjerenja ---
check("K10 je u registru", "### K10" in _di39)
check("K10 ima prag zapisan prije podataka",
      "PRAG ZA POTVRDU (zapisano prije podataka)" in _di39.split("### K10")[1][:3500])
check("zatvoreno: statistika s turnira ne predvidja (n=127, sve nula)",
      "IZMJERENO I ZATVORENO 13.09.2026" in _di39 and "r=+0,008 P=0,924" in _di39)
check("zatvoreno: kretanje linije ne predvidja ni s pravim tajmingom",
      "0,2021" in _di39 and "0,2044" in _di39)
check("zatvoreno: drugi AI model kao recenzent (Kimi)", "Kimi" in _di39)


# --- (l) vijesti: TRZISNI JEZIK je zabranjen, i zabrana ima prednost ---
# Rupa nastala i zatvorena istog dana: naslov "Against the odds: Rybakina's unexpected
# US Open title — from a questionable INJURY status..." prolazi filtar ozljeda i nosi
# rijec "odds" u prompt. Trzisno misljenje u promptu unistava konsenzusni signal
# (mjereno 08.09.2026: ROI +11,3% -> -2,2% -> -7,7%).
check("postoji popis zabranjenog trzisnog jezika", "_NEWS_EXCLUDE" in _src39)
_ex39 = _src39.split("_NEWS_EXCLUDE = (")[1].split(")")[0]
check("zabranjeni su odds/favorite/experts' pick/prediction",
      all(w in _ex39 for w in ('"odds"', '"favorite"', '"prediction"')))
check("zabrana ima PREDNOST pred kljucnim rijecima",
      "Zabrana IMA PREDNOST" in _src39 and "dropped += 1" in _src39)
check("zapisano zasto (veza s konsenzusnim mjerenjem)",
      "ZASTO KONSENZUS NE IDE U PROMPT" in _src39)

# ponasanje, ne samo tekst: stavka s ozljedom I kvotom mora ispasti
import agent.data_fetcher as _df39b
_kw39b = _df39b._NEWS_KEYWORDS
_ex39b = _df39b._NEWS_EXCLUDE
def _passes39(text):
    low = text.lower()
    if any(b in low for b in _ex39b):
        return False
    return any(k in low for k in _kw39b)
check("stavka s ozljedom I trzisnim jezikom se ODBACUJE",
      not _passes39("Against the odds: from a questionable injury status to world No. 1"))
check("cista vijest o ozljedi PROLAZI",
      _passes39("Alcaraz a doubt for the final after wrist treatment"))
check("'Experts picks: who will win' ne prolazi ni slucajno",
      not _passes39("Experts' picks: Who will win the US Open title?"))
check("obican rezultat bez ozljede ne prolazi",
      not _passes39("Zverev storms into semi-finals"))

# --- (m) vijesti u PRIKAZU su odvojene od modela ---
_pg39 = io.open("pages/1_Dnevni_Listic.py", encoding="utf-8").read()
check("dnevni listic ima panel s vijestima", "Vijesti o igracima s listica" in _pg39)
check("panel izricito kaze da model to NE vidi", "model ovo NE vidi" in _pg39)
check("zapisano zasto vijesti NISU sedmi odjeljak u key_factors",
      "NAMJERNO ODVOJENO OD MODELA" in _pg39 and "rules_hash" in _pg39)
check("panel je kesiran da ne vuce stranicu", "cache_data(ttl=" in _pg39)


# ==========================================================================
print("\n=== 40. Prosjek s turnira + vijesti kao ULAZ U ODLUKU (13.09.2026 12:20) ===")

import agent.data_fetcher as _df40
from agent.predictor import _fmt_tourn_form as _ftf40

_src40 = io.open("agent/data_fetcher.py", encoding="utf-8").read()
_pr40 = io.open("agent/predictor.py", encoding="utf-8").read()
_sys40 = _pr_sys_rendered if "_pr_sys_rendered" in dir() else None

# --- (a) formatiranje prosjeka s turnira ---
check("prazan prosjek daje N/A s razlogom",
      _ftf40({}).startswith("N/A") and "2 completed" in _ftf40({}))
check("None ne rusi formatiranje", _ftf40(None).startswith("N/A"))
_tf40 = {"matches": 4, "serve_won": 70.5, "first_in": 68.1, "ace_rate": 12.7,
         "bp_saved": 70.4, "bp_conv": 41.8, "opponents": ["A", "B", "C", "D"]}
_out40 = _ftf40(_tf40)
check("puni prosjek nosi broj meceva", "over 4 matches here" in _out40, _out40)
check("puni prosjek nosi servis, asove i break-pointe",
      all(x in _out40 for x in ("serve pts won 70.5%", "aces/100 serve pts 12.7",
                                "BP saved 70.4%", "BP converted 41.8%")), _out40)

# --- (b) prag od 2 meca: jedan mec NIJE prosjek ---
_orig40 = _df40._get
def _fake_results40(pid, n_matches):
    rows = []
    for i in range(n_matches):
        rows.append({"player1Id": pid, "player2Id": 900 + i, "match_winner": pid,
                     "date": "2026-09-0%d" % (i + 1),
                     "player2": {"name": "Opp %d" % i}})
    return {"data": {"singles": rows}}
def _run40(n):
    _df40._tournament_form_cache.clear()
    # 26.09.2026: rezultati turnira se od danas kesiraju po turniru (ne po igracu), pa
    # svaki lazni scenarij mora ocistiti i taj kes.
    _df40._tournament_results_cache.clear()
    _df40._get = lambda path, *a, **k: _fake_results40(77, n)
    _df40.get_match_stats_aligned = lambda t, a, b: (
        {"player1Stats": {"winningOnFirstServeOf": 40, "winningOnSecondServeOf": 20,
                          "winningOnFirstServe": 30, "winningOnSecondServe": 10,
                          "aces": 6, "breakPointSavedGm": 3, "breakPointFacedGm": 4,
                          "breakPointWonGm": 2, "breakPointChanceGm": 5,
                          "firstServe": 28, "firstServeOf": 40}}, "ok")
    try:
        return _df40.tournament_form_stats("T40", 77)
    finally:
        _df40._get = _orig40
_orig_align40 = _df40.get_match_stats_aligned
check("jedan odigran mec NE daje prosjek (prag je 2)", _run40(1) == {})
_r40 = _run40(3)
check("tri odigrana meca daju prosjek", _r40.get("matches") == 3, str(_r40))
check("servis se racuna iz stvarnih poena", _r40.get("serve_won") == 66.7, str(_r40.get("serve_won")))
check("obranjeni break-pointi se racunaju", _r40.get("bp_saved") == 75.0, str(_r40.get("bp_saved")))
check("popis protivnika se cuva (kvaliteta se mora moci procitati)",
      len(_r40.get("opponents", [])) == 3, str(_r40.get("opponents")))
_df40.get_match_stats_aligned = _orig_align40
_df40._tournament_form_cache.clear()
_df40._tournament_results_cache.clear()

# --- (c) prompt: nova polja i pravila ---
# Prompt prelama retke, pa se ove provjere rade na normaliziranim razmacima —
# inace pucaju cim se odlomak preformatira, a ne kad se znacenje izgubi.
_FLAT40 = " ".join(_FULL_PROMPT.split())
check("prompt ima redak o ovom turniru za oba igraca",
      _FULL_PROMPT.count("THIS TOURNAMENT so far:") == 2)
# 13.09.2026 13:40 pravilo je nosilo gradijent po dubini (r=+0,10 ... +0,44 na nasih 551 mecu).
# 27.09.2026 12:13 SVEDENO NA OPIS: na 970 ATP meceva dubine 3+ (povijesni laboratorij)
# razlika ne dodaje nista cijeni (r=+0,004) — po vlastitom pragu K12 (r < +0,05) izlazi iz
# odlucivanja. Podaci se i dalje prikazuju i biljeze; model ih smije koristiti samo za opis.
check("statistika s turnira: izricito da ne dodaje nista cijeni (povijesno mjerenje)",
      "added nothing to the bookmaker price (r = +0.004)" in _FLAT40)
check("statistika s turnira: ne mice pouzdanost, samo opis",
      "not to move your confidence" in _FLAT40)
check("statistika s turnira: stari poticaj 'several points of confidence' vise ne postoji",
      "several points of confidence" not in _FLAT40 and "SIZE MATTERS MORE THAN DIRECTION" not in _FLAT40
      and "r = +0.44" not in _FLAT40)
check("statistika s turnira: i dalje upozorava da protivnici nisu isti i kad je N/A",
      "The opponents differ" in _FLAT40 and 'It says "N/A" until a player has completed 2 matches here' in _FLAT40)

check("vijesti su sada ULAZ U ODLUKU, ne pozadina",
      "Injury / news line" in _FULL_PROMPT and "let it move your confidence" in _FULL_PROMPT)
check("vijesti smiju vise kad diraju odlucujuci udarac",
      "wrist or shoulder against a huge server" in _FLAT40)
check("tisina u vijestima NIJE pozitivan signal",
      "never treat a quiet news line as a positive signal" in _FLAT40)
check("promptu je receno da vijesti NIKAD ne nose kvote",
      "it will never contain odds, predictions or who anyone thinks is the favourite" in _FLAT40)

# --- (d) snapshot v19 biljezi obje varijable radi kasnijeg mjerenja ---
check("snapshot biljezi dubinu (broj meceva na turniru)",
      '"p1_tourn_form_matches"' in _pr40 and '"p2_tourn_form_matches"' in _pr40)
check("snapshot biljezi servis i break-pointe s turnira",
      '"p1_tourn_form_serve_won"' in _pr40 and '"p1_tourn_form_bp_saved"' in _pr40)
check("snapshot biljezi da vijesti od sada utjecu",
      '"news_influences_decision": True' in _pr40)
check("zapisano zasto varijabla ulazi unatoc nuli u mjerenju",
      "Korisnikov prigovor mjerenju" in _pr40 or "korisnikov prigovor" in _pr40.lower())
check("zapisan uvjet pod kojim varijabla IZLAZI",
      "varijabla izlazi" in _pr40)


# ==========================================================================
print("\n=== 41. Kretanje kvota odbaceno; berba zdrijeba (13.09.2026 12:50) ===")

_tb41 = io.open("agent/ticket_builder.py", encoding="utf-8").read()
_di41 = io.open("DECISION_INPUTS.md", encoding="utf-8").read()

# --- zapis o kretanju kvota mora ostati, sa svim brojkama ---
check("zapisano da je kretanje kvota iskopano do kraja",
      "KRETANJE KVOTA: ISKOPANO DO KRAJA I ODBACENO" in _tb41)
check("zapisan opseg podataka (da se ne kaze 'premalo podataka')",
      "6.028 serija" in _tb41 and "50 kladionica" in _tb41)
check("zapisan nalaz po kladionici i njegova poanta",
      "s P < 0,05:  NULA" in _tb41 and "ocekivalo 2,4" in _tb41)
check("zapisano zasto P=0,03 po pojasu NIJE nalaz",
      "sest testova" in _tb41 and "predznak je naopak" in _tb41)
check("zapisana zabrana ponavljanja", "NE PONAVLJATI bez novog razloga" in _tb41)
check("drugi izvor kvota je oznacen kao ODGODJEN, s uvjetom za otvaranje",
      "DRUGI IZVOR KVOTA: ODGODJENO" in _tb41 and "ako Odds API stvarno" in _tb41)
check("priznato da je prijedlog bio prejak",
      "prijedlog bio prejak" in _tb41)

# --- registar nosi isto ---
check("registar ima nalaz (d) o kretanju kvote", "**(d) NAČIN kretanja kvote" in _di41)
check("registar ima odluku (e) o drugom izvoru", "**(e) Drugi izvor kvota" in _di41)
# Tekst prelama redak, pa se provjerava na normaliziranim razmacima.
check("registar biljezi da je to treci put",
      "treći je put da se tržište kopa" in " ".join(_di41.split()))

# --- skripta za berbu zdrijeba postoji i objasnjava se ---
_hv41 = io.open("scripts/harvest_draw_stats.py", encoding="utf-8").read()
check("skripta za berbu zdrijeba postoji", len(_hv41) > 2000)
check("skripta objasnjava vezu s K12", "K12" in _hv41 and "dubina 3+" in _hv41)
check("skripta biljezi ocekivani rast uzorka",
      "23" in _hv41 and "114" in _hv41)
check("skripta je izricito ANALITICKA, ne produkcijska",
      "Produkcija" in _hv41 and "ne cita ovu datoteku" in _hv41)
check("skripta ne pogadja poravnanje",
      "NIKAD NE POGADJA" in _hv41 and "get_match_stats_aligned" in _hv41)
check("skripta je nastavljiva (ne pocinje iznova)",
      "nastavlja gdje je stala" in _hv41 or "if key in have" in _hv41)


# ==========================================================================
print("\n=== 42. Pad na tier=None + Davis Cup kao zasebna razina (19.09.2026) ===")

import agent.data_fetcher as _df42
import agent.run_daily as _rd42
import agent.ticket_builder as _tb42
from agent.predictor import _fmt_davis_cup as _dc42
from config.model_config import TOURNAMENT_LEVELS as _TL42, DAILY_MATCH_LIMITS as _DL42

# --- (a) PAD koji je rusio cijeli daily run ---
# `tier=None` dolazi za SVAKI Davis Cup turnir. `_get_tournament_level` se zove iz
# `get_matches_for_date`, prvog poziva runa — dakle run je umirao prije nego bi
# dohvatio i Grand Slam mecheve. Ovaj test postoji da se to ne vrati.
check("tier=None ne rusi razvrstavanje razine",
      _df42._get_tournament_level("Davis Cup, World Group, Q2, CAN-FRA", None) == "Davis Cup")
check("name=None takodjer ne rusi", _df42._get_tournament_level(None, None) == "ATP 250")
check("oba prazna ne rusi", _df42._get_tournament_level("", "") == "ATP 250")

# --- (b) razvrstavanje razina ---
check("Davis Cup je vlastita razina, ne ATP 250",
      _df42._get_tournament_level("Davis Cup, World Group, Q2, CZE-USA", None) == "Davis Cup")
check("ostala ekipna natjecanja idu u isti kos",
      _df42._get_tournament_level("United Cup", None) == "Davis Cup"
      and _df42._get_tournament_level("Laver Cup", None) == "Davis Cup")
check("ITF Futures vise ne pada na ATP 250",
      _df42._get_tournament_level("M15 Belem", "Future") == "ITF Futures")
check("pravi ATP 250 i dalje radi",
      _df42._get_tournament_level("Generali Open - Kitzbuhel", "ATP 250") == "ATP 250")
check("Grand Slam i dalje radi",
      _df42._get_tournament_level("U.S. Open - New York", "Grand Slam") == "Grand Slam")
check("Challenger i dalje radi",
      _df42._get_tournament_level("Tiburon Challenger", "Challenger 125") == "ATP Challenger")

# --- (c) razine u konfiguraciji i kapije ---
check("Davis Cup ima prioritet izmedju 500 i 250",
      _TL42["ATP 250"] < _TL42["Davis Cup"] < _TL42["ATP 500"])
# 13.12.2026 20:43 — NAMJERNO OKRENUTO: korisnik je ekipna natjecanja potpuno isključio (revizija 13.12.).
check("Davis Cup (ekipno) ima limit 0 — isključen 13.12.2026", _DL42["Davis Cup"]["today"] == 0)
check("ITF Futures ima limit 0", _DL42["ITF Futures"]["today"] == 0)
check("Davis Cup NE ide na tiket dok je prekidac ugasen",
      "Davis Cup" in _tb42._NON_TICKET_LEVELS)
check("ITF Futures ne ide na tiket", "ITF Futures" in _tb42._NON_TICKET_LEVELS)
# 13.12.2026 20:43 — NAMJERNO OKRENUTO (bilo: "Davis Cup IPAK prolazi _is_main_tour").
check("Davis Cup NE prolazi _is_main_tour — isključen 13.12.2026",
      not _tb42._is_main_tour({"match": {"level": "Davis Cup"}}))
check("ITF Futures ne prolazi _is_main_tour",
      not _tb42._is_main_tour({"match": {"level": "ITF Futures"}}))

# --- (d) runde za Davis Cup — uklonjeno 26.09.2026 17:04; 'DC' je sada
# korisnikov izbor na screenshotu (vidi odjeljak 44).

# --- (e) stanje susreta: MORA raditi samo na ekipnim natjecanjima ---
# Bez brane je ovo na U.S. Openu vratilo "TIE ALREADY DECIDED: USA has won 3 rubbers",
# jer se brojanje pobjeda po zemlji uredno izvrti na 126 meceva. Test cuva branu.
check("stanje susreta ne radi na obicnom turniru",
      _df42.davis_cup_tie_state("21349", "U.S. Open - New York") == {})
check("stanje susreta ne radi na Challengeru",
      _df42.davis_cup_tie_state("22027", "Tiburon Challenger") == {})

_orig42 = _df42._get
def _fake_tie(singles, doubles=0):
    rows = [{"player1": {"countryAcr": c}, "match_winner": 1} for c in singles]
    dbl = [{"player1": {"countryAcr": "N/A"}, "match_winner": 1} for _ in range(doubles)]
    return {"data": {"singles": rows, "doubles": dbl}}
def _tie(singles, doubles=0, tid="TX"):
    _df42._dc_tie_cache.clear()
    _df42._get = lambda p, *a, **k: _fake_tie(singles, doubles)
    try:
        return _df42.davis_cup_tie_state(tid, "Davis Cup, World Group, Q2, CAN-FRA")
    finally:
        _df42._get = _orig42

_t20 = _tie(["CAN", "CAN"])
check("2-0 je oznaceno kao RIZIK od mrtvog rubbera",
      _t20.get("at_risk") and not _t20.get("decided"), str(_t20))
_t11 = _tie(["CAN", "FRA"])
check("1-1 je ziv susret", not _t11.get("at_risk") and not _t11.get("decided"), str(_t11))
_t30 = _tie(["CAN", "CAN", "CAN"])
check("3-0 je ODLUCEN susret -> mrtav rubber", _t30.get("decided"), str(_t30))
check("odluceni susret to izricito kaze u tekstu", "DEAD RUBBER" in (_t30.get("text") or ""))
_td = _tie(["CAN", "FRA"], doubles=1)
check("parovi se broje zasebno (zemlja se ne moze pripisati)",
      _td.get("doubles_played") == 1 and "undetermined" in (_td.get("text") or ""), str(_td))
_df42._dc_tie_cache.clear()

# --- (f) prompt blok ---
check("obican mec NEMA Davis Cup blok (prompt ostaje identican)",
      _dc42({"level": "Grand Slam"}) == "" and _dc42({}) == "")
_b42 = _dc42({"level": "Davis Cup", "davis_cup_tie": _t20})
check("Davis Cup blok objasnjava da praznine NISU signal",
      "not evidence" in _b42.lower() or "NOT that the player" in _b42)
check("blok upozorava na domaci teren", "HOME TIE" in _b42)
check("blok objasnjava mrtve rubbere", "DEAD RUBBERS" in _b42)
check("blok nosi STVARNO stanje susreta, ne opce upozorenje",
      "CAN 2 - 0 FRA" in _b42, _b42[:80])
_b30 = _dc42({"level": "Davis Cup", "davis_cup_tie": _t30})
check("odluceni susret trazi izricito nizu pouzdanost",
      "Cap your confidence low" in _b30)

# --- (g) snapshot ---
_pr42 = io.open("agent/predictor.py", encoding="utf-8").read()
check("snapshot biljezi is_davis_cup", '"is_davis_cup"' in _pr42)
check("snapshot biljezi stanje susreta",
      '"dc_tie_decided"' in _pr42 and '"dc_tie_at_risk"' in _pr42)
check("zapisano zasto je rez korpusa NOMINALAN za ATP",
      "bajt-identican" in _pr42)

# --- (h) prekidac je na JEDNOM mjestu ---
_cfg42 = io.open("config/model_config.py", encoding="utf-8").read()
check("prekidac DAVIS_CUP_ON_TICKETS postoji", "DAVIS_CUP_ON_TICKETS" in _cfg42)
check("uz prekidac stoji mjereno obrazlozenje",
      "0 redaka od 799" in _cfg42 and "NEMA Davis Cup" in _cfg42)
check("zapisano kako ga upaliti", "postavi na True" in _cfg42)

# ==========================================================================
print("\n=== 43. Kapije razina se ne smiju razici (19.09.2026 14:07) ===")

import agent.ticket_builder as _tb43
from config.model_config import (TOURNAMENT_LEVELS as _TL43, ANALYSIS_LEVELS as _AL43,
                                 NEVER_ANALYZED_LEVELS as _NA43)

# POVOD: run u 11:57 zavrsio je bez ijedne predikcije. `run_daily` je imao vlastiti,
# rucno prepisan popis razina koji nije sadrzavao "Davis Cup", pa je svih 14 meceva
# ispalo prije dohvata podataka. Odjeljak 42 to NIJE uhvatio jer je provjeravao samo
# `ticket_builder._is_main_tour` — drugu kapiju, koja je bila ispravna.
# Ovaj odjeljak zato provjerava ODNOS medju kapijama, ne svaku zasebno.

# --- (a) sredisnja proturjecnost koja je izazvala kvar ---
# Ako `_is_main_tour` neku razinu PROPUSTA, to je obecanje da ce ona biti analizirana.
# Kapija u `run_daily` mora to obecanje moci ispuniti, inace meceve nikad ni ne vidi.
_visible = {lv for lv in _TL43 if _tb43._is_main_tour({"match": {"level": lv}})}
check("sve sto ticket_builder propusta, run_daily i dohvaca",
      _visible <= _AL43, f"razlika: {sorted(_visible - _AL43)}")
# 13.12.2026 20:43 — NAMJERNO OKRENUTO (bilo: "Davis Cup je u ANALYSIS_LEVELS", kvar od 19.09. 11:57).
# Odnos kapija (gornja provjera) i dalje vrijedi: Davis Cup sada ne propušta NIJEDNA kapija.
check("Davis Cup (i United Cup) NIJE u ANALYSIS_LEVELS — korisnikova odluka 13.12.2026",
      "Davis Cup" not in _AL43 and "Davis Cup" in _NA43)

# --- (b) svaka razina mora biti razvrstana, bez tihih rupa ---
check("ANALYSIS_LEVELS i NEVER_ANALYZED_LEVELS pokrivaju sve razine",
      _AL43 | _NA43 == set(_TL43), f"nerazvrstano: {sorted(set(_TL43) - _AL43 - _NA43)}")
check("skupovi se ne preklapaju", not (_AL43 & _NA43))
check("Challenger/Qualifying/ITF se ne analiziraju",
      {"ATP Challenger", "ATP Qualifying", "ITF Futures"} <= _NA43)
check("glavni tur se analizira",
      {"Grand Slam", "ATP Masters 1000", "ATP 500", "ATP 250"} <= _AL43)

# --- (c) popis vise ne smije biti prepisan na dva mjesta ---
_rd43 = io.open("agent/run_daily.py", encoding="utf-8").read()
check("run_daily nema vlastiti rucni popis razina", "_MAIN_TOUR_LEVELS" not in _rd43)
check("run_daily cita popis iz konfiguracije",
      "from config.model_config import ANALYSIS_LEVELS" in _rd43)
_tbs43 = io.open("agent/ticket_builder.py", encoding="utf-8").read()
check("ticket_builder izvodi svoj popis iz iste politike",
      "NEVER_ANALYZED_LEVELS as _NEVER" in _tbs43)
check("_NON_TICKET_LEVELS sadrzi sve sto se nikad ne analizira",
      _NA43 <= _tb43._NON_TICKET_LEVELS)

# --- (d) izvodi se ODUZIMANJEM: nova razina ulazi sama od sebe ---
# Namjerno nacelo — nepoznata razina mora upasti u analizu (glasno) umjesto da tiho
# ispadne. Isti razlog kao kod `tier=None`: kvar koji se vidi bolji je od tihog.
_cfg43 = io.open("config/model_config.py", encoding="utf-8").read()
check("ANALYSIS_LEVELS se izvodi oduzimanjem, ne nabrajanjem",
      "set(TOURNAMENT_LEVELS) - NEVER_ANALYZED_LEVELS" in _cfg43)
check("zabiljezen je kvar koji je ovo iznudio",
      "11:57" in _cfg43 and "0 main-tour scheduled" in _cfg43)

# --- (e) ispravljen krivi komentar uz DAILY_MATCH_LIMITS ---
# Pisalo je "ovo je limit ANALIZE" — netocno, cita ga samo `_apply_daily_limits` koji
# reze kandidate za tiket. Broj analiza ogranicava iskljucivo screenshot gate.
check("komentar uz DAILY_MATCH_LIMITS vise ne tvrdi da je limit analize",
      "Ovo je limit ANALIZE, ne tiketa" not in _cfg43)
check("umjesto toga stoji sto ga stvarno cita",
      "_apply_daily_limits" in _cfg43)


# ==========================================================================
print("\n=== 44. Runda je RUCNI UNOS sa screenshota (26.09.2026 17:04) ===")
# Korisnikova odluka: rundu vise ne pogadjamo ni na koji nacin. Zadnji kvar koji je
# presudio: Chengdu i Hangzhou 24.09.2026 — 12 meceva PRVOG dana zapisano kao "SF",
# a sljedeca dva dana "R64" na ATP 250 turnirima koji R64 nemaju.

import agent.run_daily as _rd44
import agent.data_fetcher as _df44
import agent.predictor as _pr44
import agent.ticket_builder as _tb44
from database import supabase_client as _db44
from utils import helpers as _h44

# --- (a) svi automatski nacini su OBRISANI, ne samo iskljuceni ---
for _name in ("_infer_rounds", "_verify_late_rounds", "_apply_draw_rounds",
              "_warn_impossible_rounds", "_count_by_tournament_day", "_ROUND_ORDER",
              "_LATE_ROUND_TOTAL", "_GS_ROUND_TOTAL"):
    check(f"run_daily vise nema `{_name}`", not hasattr(_rd44, _name))
for _name in ("_ROUND_ID_MAP", "_round_from_id", "_fit_ladder", "get_tournament_round_map",
              "resolve_round", "_ROUND_LADDER", "_tournament_round_map_cache"):
    check(f"data_fetcher vise nema `{_name}`", not hasattr(_df44, _name))
check("supabase_client vise nema get_tournament_rounds",
      not hasattr(_db44, "get_tournament_rounds"))
import os as _os44
check("skripta backfill_rounds_from_draw.py je obrisana",
      not _os44.path.exists("scripts/backfill_rounds_from_draw.py"))
import inspect as _in44
check("fixtures vise ne citaju roundId",
      "roundId" not in _in44.getsource(_df44.get_matches_for_date))
check("berba zdrijeba ne zove obrisanu mapu",
      "get_tournament_round_map" not in io.open("scripts/harvest_draw_stats.py",
                                                encoding="utf-8").read())

# --- (b) popis rundi: jedan izvor, interni kodovi nepromijenjeni ---
check("kodovi rundi su stari interni kodovi (korpus i prompt ih citaju)",
      _h44.ROUND_CODES == ["R128", "R64", "R32", "R16", "QF", "SF", "F", "RR", "DC"])
check("hrvatske oznake: R16 = 1/8 finala", _h44.round_label_hr("R16") == "1/8 finala")
check("hrvatske oznake: R32 = 1/16 finala", _h44.round_label_hr("R32") == "1/16 finala")
check("hrvatske oznake: R64 = 1/32 finala", _h44.round_label_hr("R64") == "1/32 finala")
check("oznaka -> kod", _h44.ROUND_CODE_BY_LABEL["1/4 finala"] == "QF")
check("normalizacija ne pogadja: 'R12' -> ''", _h44.normalize_round_code("R12") == "")
check("normalizacija: 'qf' -> 'QF'", _h44.normalize_round_code("qf") == "QF")
check("normalizacija: None -> ''", _h44.normalize_round_code(None) == "")

# --- (c) run_daily cita rundu IZ SCREENSHOTA, po imenima, u oba smjera ---
_ss44 = {
    "2026-09-26": {
        "Gaston Hugo|Rublev Andrey": {"p1": "Gaston Hugo", "p2": "Rublev Andrey",
                                      "p1_odds": 4.1, "p2_odds": 1.24,
                                      "start_time": "07:30", "round": "R16"},
        # procitan BEZ sata — runda mora i dalje doci
        "Medvedev Daniil|Royer Valentin": {"p1": "Medvedev Daniil", "p2": "Royer Valentin",
                                           "p1_odds": 1.2, "p2_odds": 4.5, "round": "R32"},
        # spremljen prije 26.09. — bez runde
        "Halys Quentin|Safiullin Roman": {"p1": "Halys Quentin", "p2": "Safiullin Roman",
                                          "p1_odds": 1.9, "p2_odds": 1.9, "start_time": "09:00"},
        # neispravan kod ne smije proci
        "Damm Martin|Hurkacz Hubert": {"p1": "Damm Martin", "p2": "Hurkacz Hubert",
                                       "p1_odds": 3.0, "p2_odds": 1.4, "round": "R12"},
    },
    "2026-09-27": {
        "Shapovalov Denis|Mannarino Adrian": {"p1": "Shapovalov Denis", "p2": "Mannarino Adrian",
                                              "p1_odds": 1.5, "p2_odds": 2.6, "round": "QF"},
    },
}
_api44 = [
    {"player1": "Andrey Rublev", "player2": "Hugo Gaston", "tournament": "Hangzhou Open",
     "round": "SF"},                                   # obrnut redoslijed + krivi API trag
    {"player1": "Daniil Medvedev", "player2": "Valentin Royer", "tournament": "Hangzhou Open"},
    {"player1": "Quentin Halys", "player2": "Roman Safiullin", "tournament": "Hangzhou Open"},
    {"player1": "Martin Damm", "player2": "Hubert Hurkacz", "tournament": "Chengdu Open"},
    {"player1": "Adrian Mannarino", "player2": "Denis Shapovalov", "tournament": "Chengdu Open"},
]
import io as _io44, contextlib as _cl44
_buf44 = _io44.StringIO()
with _cl44.redirect_stdout(_buf44):
    _out44 = _rd44._apply_manual_rounds([dict(x) for x in _api44], _ss44)
_log44 = _buf44.getvalue()
check("runda sa screenshota, i kad API ima drugi redoslijed imena",
      _out44[0]["round"] == "R16", _out44[0].get("round"))
check("API-jev trag runde se prepisuje, ne koristi", _out44[0]["round"] != "SF")
check("runda dolazi i za par procitan BEZ sata", _out44[1]["round"] == "R32")
check("rubrika 'sutra' se takodjer cita", _out44[4]["round"] == "QF")
check("izvor je oznacen kao 'manual'", _out44[0]["round_source"] == "manual")
check("par bez upisane runde: prazno, NE pogadja", _out44[2]["round"] == "")
check("par bez upisane runde: izvor 'missing'", _out44[2]["round_source"] == "missing")
check("neispravan kod (R12) se odbacuje", _out44[3]["round"] == "")
check("izostanak runde se ispisuje glasno", "NEMA upisanu rundu" in _log44
      and "Quentin Halys" in _log44 and "Martin Damm" in _log44)

# --- (d) prompt: opis runde vise ne ovisi o rednom broju na ljestvici ---
_c32 = _pr44._round_context("R32", "ATP 250")
check("R32 na ATP 250 vise NIJE 'Third round'", "Third round" not in _c32, _c32)
check("R32 je opisan kao OPENING round na 250/500", "OPENING round" in _c32)
check("Grand Slam je Best of 5", "Best of 5" in _pr44._round_context("SF", "Grand Slam"))
check("neupisana runda se modelu kaze izricito",
      "NOT ENTERED" in _pr44._round_context("", "ATP 250"))
check("svaki kod ima vlastiti opis",
      all("NOT ENTERED" not in _pr44._round_context(c, "ATP 500") for c in _h44.ROUND_CODES))
check("_round_context vise ne prima round_id",
      "round_id" not in str(_in44.signature(_pr44._round_context)))
check("snapshot biljezi round_source s novim zadanim 'missing'",
      '"round_source": match.get("round_source") or "missing"' in _in44.getsource(_pr44))

# --- (e) predlozak prompta nije diran -> era ostaje ista ---
check("rules_hash netaknut (mijenja se vrijednost runde, ne predlozak)",
      _pr44._model_stamp("hard")["rules_hash"] == _ERA_RULES_HASH)

# --- (f) Streamlit: padajuci izbornik za sve + po paru, spremanje trazi rundu ---
_pg44 = io.open("pages/5_Kvote_Screenshot.py", encoding="utf-8").read()
check("stranica ima izbornik za SVE parove", "Runda za **sve** parove" in _pg44)
check("stranica ima izbornik PO PARU (SelectboxColumn)", "SelectboxColumn" in _pg44)
check("spremanje odbija parove bez runde", "Runda nije upisana za" in _pg44)
check("runda se sprema uz par", '"round": rounds[k]' in _pg44)
check("vec spremljenim parovima runda se moze naknadno upisati", "Spremi runde" in _pg44)


# ==========================================================================
print("\n=== 45. Tri igraceve varijable: ruka protivnika, ATP sezona, GS (26.09.2026) ===")
import agent.player_context as _pc45

# --- (a) ruka ---
check("ljevak iz API teksta", _pc45.hand_code("Left-Handed, Two-Handed Backhand") == "L")
check("desnjak iz API teksta", _pc45.hand_code("Right-Handed, One-Handed Backhand") == "R")
check("nepoznata ruka ostaje prazna, ne pogadja", _pc45.hand_code("") == ""
      and _pc45.hand_code(None) == "")

# --- (b) zastita od curenja: isti mec pod drugim datumom se NE broji ---
_h45 = [
    {"date": "2026-09-24", "p1": "1", "p2": "9", "w": "1", "rank": 2, "rid": 4},   # 2 dana prije
    {"date": "2026-09-20", "p1": "1", "p2": "7", "w": "1", "rank": 2, "rid": 4},   # isti protivnik, 6 dana
    {"date": "2026-09-22", "p1": "7", "p2": "1", "w": "7", "rank": 2, "rid": 5},   # isti protivnik, 4 dana
    {"date": "2026-08-01", "p1": "1", "p2": "8", "w": "8", "rank": 1, "rid": 4},   # Challenger
    {"date": "2026-07-01", "p1": "1", "p2": "6", "w": "1", "rank": 2, "rid": 2},   # kvalifikacije
    {"date": "2025-10-01", "p1": "1", "p2": "5", "w": "1", "rank": 3, "rid": 6},   # prosla sezona
    {"date": "2024-08-01", "p1": "1", "p2": "4", "w": "1", "rank": 3, "rid": 6},   # izvan 2 godine
]
_safe45 = _pc45.safe_matches(_h45, "2026-09-26", opponent_id="7")
check("mec 2 dana prije se ne broji (moze biti isti mec)",
      not any(m["date"] == "2026-09-24" for m in _safe45))
check("mec protiv istog protivnika unutar 5 dana se ne broji",
      not any(m["date"] == "2026-09-22" for m in _safe45))
check("mec protiv istog protivnika 6 dana prije SE broji",
      any(m["date"] == "2026-09-20" for m in _safe45))
try:
    _pc45.safe_matches(_h45, None)
    check("bez as_of mora baciti gresku", False)
except ValueError:
    check("bez as_of mora baciti gresku", True)

# --- (c) sezona: samo tekuca godina, glavni zdrijeb, ATP razine ---
_s45 = _pc45.season_record(_h45, "1", "2026-09-26", opponent_id="7")
check("ATP sezona: 1 pobjeda (20.09.), Challenger i kvalifikacije ne ulaze",
      (_s45["tour_w"], _s45["tour_l"]) == (1, 0), str(_s45))
check("sve razine: Challenger poraz ulazi, kvalifikacije ne",
      (_s45["all_w"], _s45["all_l"]) == (1, 1), str(_s45))
check("prosla sezona ne ulazi u tekucu", _s45["year"] == 2026)

# --- (d) omjer po ruci protivnika ---
_hands45 = {"7": "L", "8": "R", "6": "R", "5": "L", "4": "L"}
_v45 = _pc45.vs_hand_record(_h45, "1", _hands45, "2026-09-26", opponent_id="7")
check("protiv ljevaka: 20.09. (pobjeda) + 2025-10 (pobjeda) = 2-0", _v45["L"] == {"w": 2, "l": 0},
      str(_v45))
check("protiv desnjaka: Challenger poraz + kvalifikacijska pobjeda = 1-1",
      _v45["R"] == {"w": 1, "l": 1}, str(_v45))
check("mec stariji od 2 godine ne ulazi", _v45["L"]["w"] + _v45["L"]["l"] == 2)
_v45b = _pc45.vs_hand_record(_h45, "1", {}, "2026-09-26")
check("nepoznata ruka ide u 'unknown', ne u L/R",
      _v45b["unknown"] > 0 and _v45b["L"] == {"w": 0, "l": 0})

# --- (e) Grand Slam: izdanje koje jos traje NE broji se ---
# Stvarni oblik zapisa (Zverev, US Open): broji se po `bestRoundId`, ne po oznaci.
_gs45 = {"USO": [{"year": 2020, "bestRoundId": 12, "bestRound": "Final", "wins": 6, "losses": 1},
                 {"year": 2021, "bestRoundId": 10, "bestRound": "1/2", "wins": 5, "losses": 1},
                 {"year": 2026, "bestRoundId": 12, "bestRound": "Winner", "wins": 7, "losses": 0},
                 {"year": 2014, "bestRoundId": 2, "bestRound": "Q2", "wins": 1, "losses": 1}],
         "AO": [{"year": 2025, "bestRoundId": 12, "bestRound": "Final", "wins": 6, "losses": 1}],
         "RG": [], "WIM": []}
_st45 = {("USO", 2026): "2026-08-31"}
_during = _pc45.gs_record(_gs45, "2026-09-12", _st45)      # usred US Opena 2026
_after = _pc45.gs_record(_gs45, "2026-09-26", _st45)
check("usred Slama tekuce izdanje se NE broji", _during["titles"] == 0 and _during["sf"] == 3,
      str(_during))
check("nakon Slama se broji", _after["titles"] == 1 and _after["sf"] == 4 and _after["f"] == 3,
      str(_after))
check("kvalifikacije nisu nastup u glavnom zdrijebu", _after["main_draws"] == 4, str(_after))
# Lazni "Winner" (Gaston, Roland Garros 2025: prvo kolo, 1-0, pa povlacenje) — 19 takvih
# izdanja u nasih 287 igraca. Ne smije postati ni polufinale ni naslov.
_fake45 = {"RG": [{"year": 2025, "bestRoundId": 4, "bestRound": "Winner", "wins": 1, "losses": 0}],
           "AO": [], "WIM": [], "USO": []}
_g45 = _pc45.gs_record(_fake45, "2026-09-26")
check("lazni 'Winner' u prvom kolu NIJE naslov ni polufinale",
      (_g45["sf"], _g45["f"], _g45["titles"], _g45["main_draws"]) == (0, 0, 0, 1), str(_g45))

# --- (f) finala: GS, ATP Finals i Olimpijske vise ne ispadaju ---
import agent.data_fetcher as _df45
_orig45 = _df45._get
_df45._get = lambda *a, **k: {"data": [
    {"tourRankId": 2, "titlesWon": "15", "titlesLost": "8"},
    {"tourRankId": 3, "titlesWon": "7", "titlesLost": "6"},
    {"tourRankId": 4, "titlesWon": "2", "titlesLost": "4"},
    {"tourRankId": 5, "titlesWon": "4", "titlesLost": "3"},
    {"tourRankId": 7, "titlesWon": "2", "titlesLost": "0"},
    {"tourRankId": 9, "titlesWon": "1", "titlesLost": "0"}]}
try:
    _df45._titles_cache.pop("T45", None)
    _t45 = _df45.get_player_titles("T45")
finally:
    _df45._get = _orig45
check("GS finala se broje (Zverev: 2-4)", (_t45["gs_won"], _t45["gs_lost"]) == (2, 4), str(_t45))
check("ATP Finals + Olimpijske se broje", (_t45["big_won"], _t45["big_lost"]) == (3, 0), str(_t45))
check("Davis Cup NIJE finale turnira", _t45["main_won"] == 22, str(_t45))
from agent.predictor import _format_titles as _ft45
_txt45 = _ft45(_t45)
check("prompt: 45 finala, 27 osvojenih (bilo 36/22)", "45 played, 27 won" in _txt45, _txt45)
check("prompt: GS finala navedena zasebno", "Grand Slam finals: 6 played, 2 won" in _txt45, _txt45)

# --- (g) snapshot biljezi sve tri varijable i finala ---
_src45 = io.open("agent/predictor.py", encoding="utf-8").read()
check("snapshot: p1_ctx/p2_ctx", '"p1_ctx"' in _src45 and '"p2_ctx"' in _src45)
check("snapshot: karijerna finala se konacno biljeze",
      '"p1_titles"' in _src45 and '"p2_titles"' in _src45)
check("run_daily racuna varijable istim modulom kao backfill",
      "pc.build(" in io.open("agent/run_daily.py", encoding="utf-8").read()
      and "pc.vs_hand_record" in io.open("scripts/backfill_player_context.py",
                                         encoding="utf-8").read())

# --- (h) varijable JOS NE ulaze u prompt (kapija): era ostaje ista ---
check("predlozak prompta ne spominje nove varijable",
      "vs_hand" not in _pr44.ANALYSIS_PROMPT_TEMPLATE
      and "season" not in _pr44.ANALYSIS_PROMPT_TEMPLATE.lower().replace("seasons", ""))
check("rules_hash netaknut", _pr44._model_stamp("hard")["rules_hash"] == _ERA_RULES_HASH)


# ==========================================================================
print("\n=== 46. Vremenske zone po trenutku meca, ne fiksni pomak (26.09.2026) ===")
# Bila ZNANA GRESKA od 04.08.2026 s rokom "listopad 2026". Slucajevi su stvarni turniri
# iz kalendara 2026 koji su bili krivi ili ih uopce nije bilo u mapi.
import agent.data_fetcher as _df46
_L46 = _df46.local_match_time
check("stara mapa fiksnih pomaka je uklonjena", not hasattr(_df46, "_CITY_UTC_OFFSET"))
check("Almaty je +5 (Kazahstan od 2024.; stara mapa +6)",
      _L46("2026-10-20T10:00:00.000Z", "Almaty").get("utc_offset") == 5)
check("Basel prije promjene sata +2", _L46("2026-10-24T12:00:00.000Z", "Basel").get("utc_offset") == 2)
check("Basel poslije 25.10. +1 (stara mapa +2)",
      _L46("2026-10-26T12:00:00.000Z", "Basel").get("utc_offset") == 1)
check("Pariz u studenom +1", _L46("2026-11-02T12:00:00.000Z", "Paris").get("utc_offset") == 1)
check("Adelaide +10,5 (polusatna zona)",
      _L46("2026-01-15T00:00:00.000Z", "Adelaide").get("local_time") == "10:30")
check("Los Cabos -7 (Meksiko bez ljetnog od 2022.)",
      _L46("2026-07-30T02:00:00.000Z", "Los Cabos").get("utc_offset") == -7)
check("Torino (ATP Finals) sada ima lokalni sat",
      _L46("2026-11-16T13:00:00.000Z", "Turin").get("local_time") == "14:00")
for _c46 in ("Brussels", "Lyon", "Stockholm", "Monte-Carlo", "Rio de Janeiro", "Eastbourne",
             "'s-Hertogenbosch", "Mallorca", "Brisbane", "Auckland", "Hong Kong"):
    check(f"'{_c46}' je pokriven (prije nije bio)", bool(_L46("2026-06-01T12:00:00.000Z", _c46)))
check("nepoznat grad i dalje vraca {} (nema nagadjanja)",
      _L46("2026-09-28T05:00:00.000Z", "Davis Cup, World Group") == {})
check("Montreal ljeti -4 (regresija)",
      _L46("2026-08-05T18:30:00.000Z", "montreal").get("local_time") == "14:30")


# ==========================================================================
print("\n=== 47. Brzi dohvat: paralelno po igracu, kesevi, neuspjeh != prazno (26.09.2026) ===")
import agent.run_daily as _rd47
import agent.player_context as _pc47
_df47 = _df46
check("razmak medju pozivima spusten (API dopusta 3.000/min)", _df47._MIN_CALL_INTERVAL <= 0.2)
check("razmak je zasticen bravom (vise niti)", hasattr(_df47, "_throttle_lock")
      and hasattr(_df47, "_wait_turn"))
check("run_daily dohvaca podatke po igracu paralelno", hasattr(_rd47, "_prefetch_players"))

_calls47 = []
_orig47 = _df47._get
def _fake47(path, *a, **k):
    _calls47.append(path)
    if "profile" in path:
        return {"data": {"name": "X", "information": {"plays": "Left-Handed"}}}
    if "tournament/results" in path:
        return {"data": {"singles": []}}
    return None                      # sve ostalo "pukne"
_df47._get = _fake47
try:
    for _c in (_df47._player_info_cache, _df47._tournament_results_cache,
               _df47._past_matches_page_cache, _pc47._history_cache, _pc47._gs_cache):
        _c.clear()
    _df47.get_player_info("P47"); _df47.get_player_info("P47")
    check("profil se kesira (drugi poziv ne ide na API)",
          sum("profile/P47" in c for c in _calls47) == 1, str(_calls47))
    _df47.tournament_form_stats("T47", "A"); _df47.tournament_form_stats("T47", "B")
    check("rezultati turnira se dohvacaju JEDNOM za sve igrace",
          sum("tournament/results/T47" in c for c in _calls47) == 1, str(_calls47))
    _g47 = _df47.get_past_matches_page("P47", 1)
    check("neuspjela stranica povijesti vraca None, ne praznu listu", _g47 == (None, False))
    check("neuspjeh se NE kesira", ("P47", 1) not in _df47._past_matches_page_cache)
    check("get_recent_form i dalje radi na neuspjehu (prazno, kao prije)",
          _df47.get_recent_form("P47", 10)["matches"] == [])
    _b47 = _pc47.build("P47", "Q47", "Right-Handed", "Left-Handed", "2026-09-26", _df47)
    check("player_context na neuspjehu biljezi GRESKU, ne sezonu 0-0",
          "error" in _b47 and "season" not in _b47, str(_b47))
    import io as _io47, contextlib as _cl47
    with _cl47.redirect_stdout(_io47.StringIO()):
        _rd47._prefetch_players([{"player1_id": "P47", "player2_id": "Q47",
                                  "tournament_id": "T47"}])
    check("paralelni dohvat guta greske (petlja ih rjesava sama)", True)
    check("neuspjeli kalendar Slamova se NE pamti (inace bi pao GS za cijeli run)",
          not _pc47._gs_meta)
finally:
    _pc47._gs_meta.clear()
    _df47._get = _orig47
    for _c in (_df47._player_info_cache, _df47._tournament_results_cache,
               _df47._past_matches_page_cache, _pc47._history_cache, _pc47._gs_cache):
        _c.clear()

print("\n=== 48. Revizija 26.09.2026: autsajder bez konsenzusa, cinjenice u analizi gubitka, zapis, scouting ===")
import inspect as _in48
from agent import predictor as _pr48
from agent import feedback_analyzer as _fa48
from utils import helpers as _h48

# --- H1: provjera trzisnog autsajdera radi i bez konsenzusa -------------------------
def _pen48(match, pick="Ana Anic", conf=63.0):
    r = {"pick": pick, "confidence": conf}
    _pr48._apply_measured_penalties(r, match, {"scouting": {"confidence": "High"}},
                                    {"scouting": {"confidence": "High"}})
    return r

_r = _pen48({"player1": "Ana Anic", "player2": "Bruno Bric", "odds_p1": 2.00, "odds_p2": 1.80})
check("bez konsenzusa: screenshot autsajder (2,00 vs 1,80) dobiva -5pp",
      _r["confidence"] == 58.0, str(_r))
check("izvor kazne zapisan kao 'screenshot'",
      (_r.get("measured_penalties") or {}).get("applied", [{}])[0].get("source") == "screenshot"
      and _r.get("market_source") == "screenshot", str(_r))
_r = _pen48({"player1": "Ana Anic", "player2": "Bruno Bric", "odds_p1": 1.85, "odds_p2": 1.85})
check("izjednacene screenshot kvote (1,85/1,85) NISU autsajder (strogo < 50%)",
      _r["confidence"] == 63.0 and _r.get("measured_penalties") is None, str(_r))
_r = _pen48({"player1": "Ana Anic", "player2": "Bruno Bric", "odds_p1": 2.10, "odds_p2": 1.70,
             "market_p": 0.60})
check("konsenzus ima prednost: kaze favorit -> bez kazne iako screenshot kaze autsajder",
      _r["confidence"] == 63.0 and _r.get("market_source") == "consensus", str(_r))
_r = _pen48({"player1": "Ana Anic", "player2": "Bruno Bric", "odds_p1": 1.50, "odds_p2": 2.60,
             "market_p": 0.40})
check("konsenzus-autsajder i dalje kaznjen (izvor 'consensus')",
      _r["confidence"] == 58.0
      and _r["measured_penalties"]["applied"][0].get("source") == "consensus", str(_r))
_r = _pen48({"player1": "Ana Anic", "player2": "Bruno Bric", "odds_p1": 1.80, "odds_p2": 2.00},
            pick="Bruno Bric")
check("strana picka je ispravna: pick = player2 @2,00 je autsajder",
      _r["confidence"] == 58.0, str(_r))
_r = _pen48({"player1": "Ana Anic", "player2": "Bruno Bric"})
check("bez konsenzusa i bez kvota: nema kazne, izvor 'none'",
      _r.get("measured_penalties") is None and _r.get("market_source") == "none", str(_r))
check("snapshot biljezi market_source", '"market_source"' in _in48.getsource(_pr48))
check("prompt zna da bez konsenzusa vrijedi screenshot cijena",
      "the same check uses the de-vigged SuperSport price" in (_ANALYSIS_SYSTEM_TEMPLATE + ANALYSIS_PROMPT_TEMPLATE))

# --- H3: zapis ----------------------------------------------------------------------
_src48 = _in48.getsource(_pr48)
check("asovi se biljeze iz aces_per_game pod novim imenom",
      '"p1_aces_per100": (safe_float(p1.get("aces_per_game")) or None)' in _src48)
check("stari uvijek-nulti kljuc p1_aces se vise ne pise", '"p1_aces":' not in _src48)
check("visina/tezina: prazno ostaje prazno (None, ne 0)",
      '"p1_height_cm": (safe_float(' in _src48 and _src48.count(") or None),") >= 4)
check("context_version je 24 (v23 27.09.2026 11:53, v24 08.11.2026)", '"context_version": 24,' in _src48)

# --- nova era prompta ----------------------------------------------------------------
check("asovi u promptu oznaceni kao 'per 100 serve pts'",
      "Aces per 100 serve pts: {p1_aces}" in ANALYSIS_PROMPT_TEMPLATE
      and "Aces/match" not in ANALYSIS_PROMPT_TEMPLATE)
_sc48 = _pr48._format_scouting({"confidence": "High", "style": "X", "best_surfaces": "Hard",
                                "strengths": "s", "weaknesses": "w",
                                "favourable_matchups": "FAVTXT", "tough_matchups": "TOUGHTXT"})
check("scouting u promptu NEMA 'favours/struggles' polja",
      "FAVTXT" not in _sc48 and "TOUGHTXT" not in _sc48 and "Style: X" in _sc48, _sc48)
_tpl48 = _ANALYSIS_SYSTEM_TEMPLATE + ANALYSIS_PROMPT_TEMPLATE
check("pravilo o stilovima vise ne upucuje na matchup polja",
      "favourable/tough matchup fields" not in _tpl48 and "no longer carry" in _tpl48)

# --- zajednicke funkcije (pojas cijene, dosje) -------------------------------------
check("pojas: 1,35 pripada 1,35-1,43", _h48.price_band(1.35) == (1.35, 1.43))
check("pojas: 1,20 pripada 1,20-1,35", _h48.price_band(1.20) == (1.20, 1.35))
check("pojas: 2,00 je 2,00+", _h48.price_band_label(_h48.price_band(2.00)) == "2.00+")
check("pojas: bez kvote -> None", _h48.price_band(None) is None and _h48.price_band(1.0) is None)
check("devig: 2,00 / 1,80 -> 47,4%", abs(_h48.devig_pick_prob(2.0, 1.8) - 0.47368) < 1e-4)
_rows48 = [
    {"predicted_winner": "A", "player1": "A", "player2": "B", "bookmaker_odds_p1": 1.25,
     "bookmaker_odds_p2": 4.0, "prediction_correct": True, "match_date": "2026-09-01"},
    {"predicted_winner": "A", "player1": "C", "player2": "A", "bookmaker_odds_p1": 4.5,
     "bookmaker_odds_p2": 1.22, "prediction_correct": False, "match_date": "2026-09-02"},
    {"predicted_winner": "B", "player1": "A", "player2": "B", "bookmaker_odds_p1": 1.5,
     "bookmaker_odds_p2": 2.6, "prediction_correct": False, "match_date": "2026-09-03"},
    {"predicted_winner": "X", "player1": "A", "player2": "B", "bookmaker_odds_p1": 1.3,
     "bookmaker_odds_p2": 3.0, "prediction_correct": True, "match_date": "2026-09-04"},  # pick izvan para
]
_be48 = _h48.band_edge_context(_rows48, 1.28)
check("edge pojasa racuna samo pickove u pojasu i s valjanim pickom",
      _be48["n"] == 2 and abs(_be48["wr"] - 50.0) < 1e-9, str(_be48))
_d48 = _h48.player_dossier(_rows48, "A")
check("dosje: A kao pick 1-1, kao protivnik nas srusio 1/1",
      (_d48["as_pick_n"], _d48["as_pick_w"], _d48["as_opp_n"], _d48["beat_us"]) == (2, 1, 1, 1),
      str(_d48))

# --- H2: cinjenice o mecu u analizi gubitka ---------------------------------------
_orig48 = (_fa48.db.find_existing_analysis, _fa48.db.get_ticket_status,
           _fa48.db.get_resolved_for_context, _fa48._CTX_ROWS_CACHE[:])
# 01.11.2026: analiza gubitka v3 cita i snimke trzista (CLV) i retke za nos-plocu — u testu bez mreze
_orig48b = (_fa48.db.get_market_lines_between, _fa48.db.get_rows_for_nos_ploca, _fa48._NOS_ROWS[:])
try:
    _fa48._CTX_ROWS_CACHE.clear()
    _fa48.db.get_market_lines_between = lambda *a, **k: []
    _fa48.db.get_rows_for_nos_ploca = lambda *a, **k: []
    _fa48._NOS_ROWS.clear()
    _fa48.db.get_resolved_for_context = lambda *a, **k: _rows48
    _fa48.db.find_existing_analysis = lambda *a, **k: {
        "player1": "Ben Shelton", "player2": "Carlos Alcaraz", "round": "SF",
        "bookmaker_odds_p1": 4.10, "bookmaker_odds_p2": 1.24,
        "context_snapshot": {"market_p": 0.221, "round_source": "manual"}}
    _fa48.db.get_ticket_status = lambda *a, **k: {"status": "analysis_only", "ticket_date": "2026-09-08"}
    _lm48 = {"pick": "Carlos Alcaraz", "player1": "Ben Shelton", "player2": "Carlos Alcaraz",
             "odds": 1.24, "confidence": 72, "tournament": "U.S. Open - New York",
             "match_date": "2026-09-08", "ticket_id": "t", "round": "QF",
             "actual_score": "6-7(5) 6-1 6-3 1-6 7-6"}
    _f48 = _fa48._loss_match_facts(_lm48)
    check("cinjenice: kvota picka i protivnika + devig cijena",
          "odds 1.24" in _f48 and "4.10" in _f48 and "76.8%" in _f48, _f48)
    # 01.11.2026 (P1): redak s pojasom i edgeom pojasa maknut (korisnik: "ne znaci nista");
    # umjesto njega jedna recenica o cijeni iz KVOTE PICKA (76,8% -> ~2 od 10 izgubi) i redak o CLV-u.
    check("cinjenice: nema retka o pojasu, jedna recenica o cijeni iz kvote picka",
          "Price band" not in _f48 and "1.35-1.43" not in _f48 and "PRICE SENTENCE" in _f48
          and "about 2 in 10 such picks lose" in _f48, _f48)
    check("cinjenice: zatvaranje nije snimljeno -> izricito, bez nagadjanja",
          "Closing line: NOT CAPTURED" in _f48, _f48)
    check("cinjenice: konsenzus poravnat na nas pick (1-0,221 = 77,9%)", "77.9%" in _f48, _f48)
    check("cinjenice: rucna runda ima prednost pred oznakom na tiketu (SF, ne QF)",
          "Round: SF (entered manually" in _f48, _f48)
    check("cinjenice: analysis-only lista je tako i oznacena", "ANALYSIS-ONLY" in _f48, _f48)
    check("cinjenice: bez predaje nema retka o predaji", "RETIREMENT" not in _f48, _f48)

    _fa48.db.find_existing_analysis = lambda *a, **k: {
        "player1": "Jenson Brooksby", "player2": "Lorenzo Sonego", "round": None,
        "bookmaker_odds_p1": 1.70, "bookmaker_odds_p2": 2.10,
        "context_snapshot": {"round_source": "cleared_wrong_auto"}}
    _fa48.db.get_ticket_status = lambda *a, **k: {"status": "lost", "ticket_date": "2026-09-24"}
    _lm48b = {"pick": "Lorenzo Sonego", "player1": "Jenson Brooksby", "player2": "Lorenzo Sonego",
              "odds": 2.10, "confidence": 60, "tournament": "Chengdu Open - Chengdu",
              "match_date": "2026-09-25", "ticket_id": "t2", "round": "R64",
              "actual_score": "5-7 7-5 6-2"}
    _f48b = _fa48._loss_match_facts(_lm48b)
    check("Sonego: pravi tiket je oznacen kao PRAVI tiket s ulogom", "REAL ticket" in _f48b, _f48b)
    check("Sonego: trzisni autsajder = YES", "Market underdog: YES" in _f48b, _f48b)
    check("Sonego: konsenzus NIJE bio dostupan", "NOT AVAILABLE" in _f48b, _f48b)
    check("Sonego: ociscena kriva runda je NEPOZNATA (ne 'R64' s tiketa)",
          "Round: UNKNOWN" in _f48b and "R64" not in _f48b, _f48b)
    _lm48b["actual_score"] = "6-2 7-5 3-2 ret."
    check("predaja se izricito navodi", "RETIREMENT" in _fa48._loss_match_facts(_lm48b))

    # prompt analize gubitka zaista nosi cinjenice i disciplinu
    class _Resp48:
        content = [type("B", (), {"text": "ok"})()]
    class _Msgs48:
        def __init__(self): self.last = None
        def create(self, **kw):
            self.last = kw
            return _Resp48()
    class _Cli48:
        def __init__(self): self.messages = _Msgs48()
    _cli48 = _Cli48()
    _orig_cli48 = _fa48._get_client
    _fa48._get_client = lambda: _cli48
    try:
        _fa48._analyze_lost_match(_lm48b, {})
        _p48 = _cli48.messages.last["messages"][0]["content"]
        check("prompt analize gubitka sadrzi MATCH FACTS i FACT DISCIPLINE",
              "MATCH FACTS" in _p48 and "FACT DISCIPLINE" in _p48)
        check("bazne stope su osvjezene (26.09.2026, pale oznacene)",
              "through 26.09.2026" in _p48 and "FAILED OUT OF SAMPLE" in _p48)
    finally:
        _fa48._get_client = _orig_cli48
finally:
    (_fa48.db.find_existing_analysis, _fa48.db.get_ticket_status,
     _fa48.db.get_resolved_for_context) = _orig48[:3]
    _fa48.db.get_market_lines_between, _fa48.db.get_rows_for_nos_ploca = _orig48b[:2]
    _fa48._NOS_ROWS[:] = _orig48b[2]
    _fa48._CTX_ROWS_CACHE.clear()
    _fa48._CTX_ROWS_CACHE.extend(_orig48[3])

# --- glasno umjesto tiho, mjerenje, prikaz ---------------------------------------
import agent.run_daily as _rd48
check("run_daily glasno ispisuje turnire bez konsenzusa",
      "KONSENZUS NEDOSTUPAN" in _in48.getsource(_rd48))
import importlib.util as _iu48
_spec48 = _iu48.spec_from_file_location("measure_candidates", "scripts/measure_candidates.py")
_mc48 = _iu48.module_from_spec(_spec48)
_spec48.loader.exec_module(_mc48)
_syn48 = [{"date": "2026-10-01", "odds": 1.8, "p": 0.55, "win": 0.0, "round": "R32",
           "round_source": "manual", "surface": "hard", "level": "ATP 250", "scout_pick": "High",
           "rest_pick": 3, "rest_opp": 3, "gap": None} for _ in range(30)]
check("K18 s 30 hard ATP 250 poraza -> POTVRDJEN", _mc48.k18(_syn48)[0][3] == "POTVRDJEN")
check("K18 s 5 meceva -> CEKA", _mc48.k18(_syn48[:5])[0][3] == "CEKA")
check("K17 s 30 High pickova koji pobjedjuju -> PAO",
      _mc48.k17([dict(x, win=1.0) for x in _syn48])[0][3] == "PAO")
_page48 = open("pages/1_Dnevni_Listic.py", encoding="utf-8").read()
check("Dnevni listic: kontekst samo za korisnika, izricito izvan odluke",
      "_context_line" in _page48 and "model ovo NE vidi" in _page48)
_regen48 = open("scripts/regen_loss_analyses.py", encoding="utf-8").read()
check("regeneracija analiza: --since, --include-no-stats i --backup",
      all(x in _regen48 for x in ("--since", "--include-no-stats", "--backup")))

# --- HITNO 26.09.2026 20:50: noge tiketa pale na match_time od 24 znaka -------------
from agent import ticket_builder as _tb48
check("sat noge: ISO sa screenshota -> 'HH:MM' po Zagrebu",
      _tb48._leg_time({"start_utc": "2026-09-26T08:30:00.000Z", "time": "x"}) == "10:30")
check("sat noge: API ISO kad nema screenshota", _tb48._leg_time({"time": "2026-09-27T05:30:00.000Z"}) == "07:30")
check("sat noge: prazno ostaje prazno", _tb48._leg_time({}) == "")
check("sat noge nikad dulji od 20 znakova",
      len(_tb48._leg_time({"time": "neparsabilan tekst koji je predug za stupac"})) <= 20)
_tbsrc48 = _in48.getsource(_tb48)
check("obje konstrukcije nogu koriste _leg_time", _tbsrc48.count('"match_time": _leg_time(m)') == 2
      and '"match_time": m.get("time"' not in _tbsrc48)
_orig_ins48 = _fa48.db._insert
_calls48 = []
try:
    _fa48.db._insert = lambda table, data: (_calls48.append(data) or [])
    import io as _io48b, contextlib as _cl48b
    _buf48 = _io48b.StringIO()
    with _cl48b.redirect_stdout(_buf48):
        _ok48 = _fa48.db.save_ticket_matches([{"match_time": "2026-09-26T08:30:00.000Z",
                                               "player1_id": "1", "pick": "A"}])
    check("neuspjeli upis nogu vraca False i VICE u logu",
          _ok48 is False and "NOGE TIKETA NISU SPREMLJENE" in _buf48.getvalue())
    check("prije upisa se tekst reze na sirinu stupca (match_time <= 20)",
          all(len(x[0]["match_time"]) <= 20 for x in _calls48 if x))
finally:
    _fa48.db._insert = _orig_ins48

print("\n=== 49. Vijesti po igracu (Google News) — SAMO biljezenje, model ne vidi (27.09.2026 11:53) ===")
import inspect as _in49
from agent import player_news as _pn49
from agent import predictor as _pr49
from agent import run_daily as _rd49
_rss49 = b"""<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>
<item><title>Machac confirms foot tear at Roland-Garros - tennismajors.com</title>
<pubDate>Tue, 02 Jun 2026 10:00:00 GMT</pubDate><source url="x">tennismajors.com</source></item>
<item><title>Spain's Alcaraz will play Davis Cup - Reuters</title>
<pubDate>Mon, 01 Jun 2026 10:00:00 GMT</pubDate><source url="x">Reuters</source></item>
<item><title>Zverev vs Machac prediction: odds, picks and injury update - NY Post</title>
<pubDate>Wed, 27 May 2026 10:00:00 GMT</pubDate><source url="x">NY Post</source></item>
<item><title>Machac withdraws from Madrid with illness - ATP</title>
<pubDate>Fri, 01 May 2026 10:00:00 GMT</pubDate><source url="x">ATP</source></item>
</channel></rss>"""
_r49 = _pn49.parse_feed(_rss49, "2026-06-02")
check("RSS: broje se samo clanci iz zadnjih 14 dana (1. svibnja ispada)", _r49["n"] == 3, str(_r49))
check("ozljeda prepoznata kao cijela rijec ('tear')",
      _r49["items"][0]["inj"] == ["tear"], str(_r49["items"][0]))
check("'Spain' NE pogadja 'pain', 'will' NE pogadja 'ill'",
      [x for x in _r49["items"] if "Spain" in x["t"]][0]["inj"] == [])
check("kladionicarski naslov oznacen bet=True istim popisom kao prompt (_NEWS_EXCLUDE)",
      [x for x in _r49["items"] if "prediction" in x["t"]][0]["bet"] is True)
check("injury_n ne broji kladionicarske naslove (samo prava vijest o ozljedi)", _r49["injury_n"] == 1)
_orig_get49 = _pn49.requests.get
try:
    def _boom49(*a, **k):
        raise ConnectionError("mreza pala")
    _pn49.requests.get = _boom49
    _pn49._cache.clear()
    _e49 = _pn49.player_news("Test Igrac", "2026-09-27")
    check("neuspjeh dohvata je {'error': ...}, ne prazno, i ne rusi run",
          "error" in _e49 and "n" not in _e49, str(_e49))
finally:
    _pn49.requests.get = _orig_get49
    _pn49._cache.clear()
_tmpl49 = (_pr49._surface_specific_rules("hard") + _pr49._ANALYSIS_SYSTEM_TEMPLATE
           + _pr49.ANALYSIS_PROMPT_TEMPLATE)
check("vijesti NE ulaze u prompt (kljuc gnews nije u predlosku)", "gnews" not in _tmpl49)
_prsrc49 = _in49.getsource(_pr49)
check("snapshot biljezi p1_gnews i p2_gnews",
      '"p1_gnews": p1.get("gnews") or None' in _prsrc49 and '"p2_gnews": p2.get("gnews") or None' in _prsrc49)
_rdsrc49 = _in49.getsource(_rd49)
check("dnevni run puni gnews za oba igraca",
      '"gnews": p1_gnews' in _rdsrc49 and '"gnews": p2_gnews' in _rdsrc49
      and "pn.player_news(match.get(\"player1\")" in _rdsrc49)
check("prompt koristi samo 'news', nikad 'gnews'",
      'p1_news=p1.get("news"' in _prsrc49 and 'p1.get("gnews")' not in _prsrc49.split('"context_version": 24')[0])

print("\n=== 50. Intuicija u sjeni (27.09.2026 12:30) — uci iz podataka, NE dira izbor ===")
import numpy as _np50
from agent import intuicija as _it50
_r50 = {"player1": "A Igrac", "player2": "B Igrac", "predicted_winner": "A Igrac",
        "predicted_confidence": 66, "bookmaker_odds_p1": 1.50, "bookmaker_odds_p2": 2.60,
        "tournament_level": "ATP 250", "surface": "Hard", "winner": "B Igrac",
        "context_snapshot": {"elo_gap_surface": 80.0, "p1_form_10": "7/10", "p2_form_10": "4/10",
                             "p1_days_rest": 2, "p2_days_rest": 30, "market_p": 0.62,
                             "p1_scouting_confidence": "High"}}
_s50 = _it50.side_rows(_r50)
check("svaka analiza daje dva retka (obje strane)", len(_s50) == 2)
check("cijene dviju strana zbrajaju se u 1", abs(_s50[0][1] + _s50[1][1] - 1) < 1e-9)
check("razlike su zrcalne (ELO, forma, konsenzus, Claudeovo razilazenje)",
      all(abs(_s50[0][0][k] + _s50[1][0][k]) < 1e-9 for k in ("elo_gap", "form_gap", "cons_gap", "conf_minus_p")))
check("pauza 21+ i ishod po strani", _s50[1][0]["rest21"] == 1.0 and _s50[0][0]["rest21_opp"] == 1.0
      and _s50[0][2] == 0.0 and _s50[1][2] == 1.0)
# Nauci poznati ucinak na sintetici: osobina "scout_high" dodaje +0,8 logit iznad cijene.
_rng50 = _np50.random.default_rng(7)
_rows50, _dates50 = [], []
for _i in range(3000):
    _p = float(_rng50.uniform(0.3, 0.8))
    _x = float(_rng50.integers(0, 2))
    _q = 1 / (1 + _np50.exp(-(_np50.log(_p / (1 - _p)) + 0.8 * _x)))
    _rows50.append(({"scout_high": _x}, _p, float(_rng50.random() < _q)))
    _dates50.append(f"2026-{1 + _i % 9:02d}-{1 + _i % 28:02d}")
_m50 = _it50.train(_rows50, ("scout_high",), _dates50)
_e_on = _it50.edge_pp({"scout_high": 1.0}, 0.5, None, _m50)["edge_pp"]
check("nauci planirani ucinak na sintetici (oko +19pp uz cijenu 0,5)", 10 < _e_on < 25, f"{_e_on}")
# Bez ucinka: ishod je tocno po cijeni -> model sutí ili daje sitnu procjenu.
_rows50b = [({"scout_high": float(_rng50.integers(0, 2))}, p, float(_rng50.random() < p))
            for p in _rng50.uniform(0.3, 0.8, 3000)]
_m50b = _it50.train(_rows50b, ("scout_high",), _dates50)
_e_b = abs(_it50.edge_pp({"scout_high": 1.0}, 0.5, None, _m50b)["edge_pp"])
check("bez stvarnog ucinka procjena ostaje mala (< 3pp) ili model suti", _e_b < 3 or _m50b.get("silent"), f"{_e_b}")
_pe50 = _it50.pair_edges(_s50[0][0], _s50[0][1], _s50[1][0], _s50[1][1], None, _m50)
check("procjene para zbrajaju se u 0 (tocno jedan pobjedjuje)",
      abs(_pe50[0]["edge_pp"] + _pe50[1]["edge_pp"]) < 0.05, str(_pe50))
_pred50 = {"pick": "A Igrac", "confidence": 66, "context_snapshot": dict(_r50["context_snapshot"]),
           "match": {"player1": "A Igrac", "player2": "B Igrac", "odds_p1": 1.50, "odds_p2": 2.60,
                     "level": "ATP 250", "surface": "Hard"}}
_sh50 = _it50.shadow_scores(_pred50, {"prior": {}, "own": _m50, "n_matches": 999})
check("sjena ne mijenja pick ni pouzdanost", _pred50["pick"] == "A Igrac" and _pred50["confidence"] == 66)
check("sjena biljezi obje strane, verziju i zastavicu za autsajdera",
      "pick" in _sh50 and "other" in _sh50 and _sh50["version"] == "int-v1" and "underdog_flag" in _sh50)
check("bez obje kvote: zapis greske, ne pad",
      "error" in _it50.shadow_scores({"pick": "A", "match": {"player1": "A", "player2": "B"}}, {}))
check("premalo analiza -> nas sloj suti", _it50.train(_rows50[:1], ("scout_high",), _dates50[:1]).get("silent"))
_rdsrc50 = _in49.getsource(_rd49)
_i_gen, _i_int, _i_save = (_rdsrc50.index("=== TIKET GENERIRAN ==="), _rdsrc50.index("INTUICIJA U SJENI"),
                           _rdsrc50.index("# 9. Spremi u Supabase"))
check("Intuicija se racuna TEK nakon sto je tiket slozen, a prije spremanja", _i_gen < _i_int < _i_save)
check("Intuicija ne ulazi u prompt", "intuicija" not in _tmpl49.lower())
check("prior datoteka postoji i ima koeficijente ili razlog sutnje",
      bool(_it50.load_prior().get("beta")) or bool(_it50.load_prior().get("silent")))
# Kapija K20 (27.09.2026 12:46): dvije provjere, 150 pa 300, pravilo na JEDNOM mjestu.
check("K20: ispod 150 ceka prvu provjeru", _it50.gate_status([(1.0, 0.0, "2026-10-01")] * 100)["verdict"].startswith("ČEKA"))
check("K20: provjere na 150 i 300, poslije svakih +300",
      _it50.next_check(0) == 150 and _it50.next_check(150) == 300 and _it50.next_check(300) == 600
      and _it50.next_check(650) == 900)
_rng50c = _np50.random.default_rng(11)
_strong = []
for _i in range(160):                       # jak signal: procjena dobro prati ostatak
    _e = float(_rng50c.normal(0, 5))
    _strong.append((_e, _e * 3 + float(_rng50c.normal(0, 20)), f"2026-{10 + _i // 60:02d}-{1 + _i % 28:02d}"))
_gs = _it50.gate_status(_strong)
check("K20: uz 150+ i jak signal prolazi (treba r >= 0,16)", _gs["passed"] and abs(_gs["need_r"] - max(0.12, 1.96 / 160 ** 0.5)) < 1e-9, str({k: _gs[k] for k in ("r", "need_r", "top", "bottom")}))
_noise = [(float(_rng50c.normal(0, 5)), float(_rng50c.normal(0, 45)), f"2026-11-{1 + _i % 28:02d}") for _i in range(160)]
check("K20: bez signala ne prolazi i uci dalje", not _it50.gate_status(_noise)["passed"]
      and "uči dalje" in _it50.gate_status(_noise)["verdict"])
import importlib.util as _ilu50
_spec50 = _ilu50.spec_from_file_location("intuicija_status_email", "scripts/intuicija_status_email.py")
_mail50 = _ilu50.module_from_spec(_spec50)
_spec50.loader.exec_module(_mail50)
import datetime as _dt50
check("mail samo na zakazani dan (15.11.2026, 15.01.2027) ili dan poslije",
      _mail50.is_scheduled(_dt50.date(2026, 11, 15)) and _mail50.is_scheduled(_dt50.date(2027, 1, 16))
      and not _mail50.is_scheduled(_dt50.date(2026, 9, 27)) and not _mail50.is_scheduled(_dt50.date(2027, 11, 15)))
_mcsrc50 = open("scripts/measure_candidates.py", encoding="utf-8").read()
check("measure_candidates koristi ISTO pravilo (gate_status), ne vlastitu kopiju",
      "from agent.intuicija import gate_status" in _mcsrc50)

print("\n=== 51. Revizija 04.10.2026: ELO podudaranje i keš, rang, prag 63, analiza gubitka (04.10.2026 19:27) ===")

import agent.data_fetcher as _df51
from database import supabase_client as _db51
_NB51 = chr(160)


def _e51(o, h):
    return {"elo_overall": o, "elo_hard": h, "elo_clay": o, "elo_grass": o}


_elo51 = {
    "jay" + _NB51 + "clarke": _e51(1421.2, 1397.5),
    "jaume munar": _e51(1766.7, 1748.0),
    "henrique rocha": _e51(1626.9, 1569.5),
    "jesper de jong": _e51(1683.1, 1610.0),
    "yunchaokete bu": _e51(1700.0, 1690.0),
    "diego dedura palomero": _e51(1561.2, 1350.6),
    "maximus jones": _e51(1600.0, 1590.0),
}


def _q51(n):
    return _df51.find_player_elo(n, _elo51)


# --- A. Munar: API ime s dva prezimena dobiva SVOJ ELO, ne Clarkeov ("clar" u "clarke") ---
check("ELO: 'Jaume Antoni Munar Clar' dobiva ELO 'jaume munar' (1748), ne 'jay clarke'",
      _q51("Jaume Antoni Munar Clar")["elo_hard"] == 1748.0, str(_q51("Jaume Antoni Munar Clar")))
check("ELO: prezime kao DIO rijeci vise ne pogadja ('clar' nije 'clarke')",
      _q51("Jaume Antoni Munar Clar")["elo_hard"] != 1397.5)
# --- B. Drugo ime, isto prezime: promasaj (1500), ne tudji ELO ---
check("ELO: Francisco Rocha ne dobiva ELO Henriquea Roche", _q51("Francisco Rocha")["elo_hard"] == 1500)
check("ELO: Sander Jong ne dobiva ELO Jespera de Jonga", _q51("Sander Jong")["elo_hard"] == 1500)
check("ELO: jedinstveno prezime uz DRUGO pocetno slovo imena je promasaj (Ben nije Maximus Jones)",
      _q51("Ben Jones")["elo_hard"] == 1500)
# --- C. Isti igrac, drukciji zapis imena ---
check("ELO: obrnuti redoslijed imena (Bu Yunchaokete = yunchaokete bu)", _q51("Bu Yunchaokete")["elo_hard"] == 1690.0)
check("ELO: krace API ime unutar duzeg kljuca (Diego Dedura)", _q51("Diego Dedura")["elo_hard"] == 1350.6)
# --- D. Zastita od nemoguceg ELO-a ---
check("zastita: rang 64 + ukupni ELO 1421 = nemoguce", _df51.elo_implausible({"elo_overall": 1421.2}, 64))
check("zastita: rang 64 + ukupni ELO 1767 = u redu", not _df51.elo_implausible({"elo_overall": 1766.7}, 64))
check("zastita: rang 150 se ne provjerava", not _df51.elo_implausible({"elo_overall": 1421.2}, 150))
check("zastita: nepoznat rang ne baca i ne okida", not _df51.elo_implausible({"elo_overall": 1421.2}, None)
      and not _df51.elo_implausible({}, "x"))

# --- E. get_elo_cache: cita SVE stranice, kljuc normaliziran, NOVIJI zapis pobjeduje ---
_orig51 = _db51._rest
_calls51 = []


def _fake_rest51(method, table, params=None, body=None, prefer=None):
    _calls51.append(dict(params or {}))
    off = int((params or {}).get("offset", 0))
    if off == 0:   # vec poredano po updated_at silazno, kao sto upit trazi
        rows = [{"player_name": "jaume munar", "elo_overall": 1766.7, "elo_hard": 1748, "elo_clay": 1,
                 "elo_grass": 1, "updated_at": "2026-10-04T15:36:15+00:00"}]
        rows += [{"player_name": "igrac %d" % i, "elo_overall": 1600, "elo_hard": 1600, "elo_clay": 1600,
                  "elo_grass": 1600, "updated_at": "2026-10-04T15:36:15+00:00"} for i in range(998)]
        rows += [{"player_name": "jaume" + _NB51 + "munar", "elo_overall": 1772.6, "elo_hard": 1752,
                  "elo_clay": 1, "elo_grass": 1, "updated_at": "2026-08-29T10:52:44+00:00"}]
        return rows
    if off == 1000:
        return [{"player_name": "enzo aguiard", "elo_overall": 1338.8, "elo_hard": 1327.1, "elo_clay": 1,
                 "elo_grass": 1, "updated_at": "2026-08-29T10:52:44+00:00"}]
    return []


try:
    _db51._rest = _fake_rest51
    _c51 = _db51.get_elo_cache()
finally:
    _db51._rest = _orig51
check("get_elo_cache: cita drugu stranicu (preko 1.000 redaka)", "enzo aguiard" in _c51
      and any(p.get("offset") == "1000" for p in _calls51), str(_calls51[:2]))
check("get_elo_cache: NBSP i obican zapis su ISTI igrac — noviji (04.10.) pobjeduje",
      _c51.get("jaume munar", {}).get("elo_hard") == 1748 and ("jaume" + _NB51 + "munar") not in _c51)
check("get_elo_cache: upit trazi najnovije prvo, stabilno po imenu",
      "updated_at.desc" in str(_calls51[0].get("order")) and "player_name" in str(_calls51[0].get("order")))

# --- F. run_daily: rang iz singl liste, zastita od nemoguceg ELO-a ---
_rd51 = io.open("agent/run_daily.py", encoding="utf-8").read()
check("run_daily: singl lista do 500 igraca", "get_atp_rankings(limit=500)" in _rd51)
check("run_daily: snapshot i zastita koriste ISTU funkciju ranga",
      _rd51.count('_rank_of(match["player1"], p1_info)') == 2
      and _rd51.count('_rank_of(match["player2"], p2_info)') == 2)
check("run_daily: lista je PRVI izvor ranga, profil rezerva",
      'return _rank_norm.get(key) or (info or {}).get("ranking") or 999' in _rd51)
check("run_daily: mec s nemogucim ELO-om se preskace",
      "df.elo_implausible(" in _rd51 and "ELO nemoguć za rang" in _rd51)

# --- G. K11 zatvoren i tudji ELO izvan mjerenja ---
_mc51 = io.open("scripts/measure_candidates.py", encoding="utf-8").read()
check("measure_candidates: analize s tudjim ELO-om ne ulaze u mjerenja", 'cs.get("elo_suspect")' in _mc51)
check("measure_candidates: K11 zatvoren 04.10.", "ZATVOREN 04.10." in _mc51)

# --- H. Analiza gubitka: R16/QF pao, pojasevi su opis, razina turnira i prag po datumu ---
import agent.feedback_analyzer as _fa51
check("bazne stope: R16/QF vise nije 'potvrdjena slabost'",
      "R16/QF is NOT a confirmed weakness" in _fa51._LOSS_BASE_RATES
      and "R16 + QF: -10.7pp vs price (n=71); after 26.08" not in _fa51._LOSS_BASE_RATES)
check("bazne stope: R16/QF u PALIM nalazima", "R16/QF as a weak round" in _fa51._LOSS_BASE_RATES)
check("bazne stope: pojasevi cijene su OPIS, ne potvrdjeno pravilo",
      "DESCRIPTIVE ONLY, NOT A CONFIRMED RULE" in _fa51._LOSS_BASE_RATES)
_o51 = (_fa51.db.find_existing_analysis, _fa51.db.get_ticket_status, _fa51.db.get_resolved_for_context,
        _fa51._CTX_ROWS_CACHE[:])
_o51b = _fa51.db.get_market_lines_between   # 01.11.2026: CLV redak u testu bez mreze
try:
    _fa51._CTX_ROWS_CACHE.clear()
    _fa51.db.get_market_lines_between = lambda *a, **k: []
    _fa51.db.get_resolved_for_context = lambda *a, **k: []
    _fa51.db.find_existing_analysis = lambda *a, **k: {
        "player1": "Taylor Fritz", "player2": "Jaume Antoni Munar Clar", "round": "R32",
        "bookmaker_odds_p1": 1.30, "bookmaker_odds_p2": 3.50, "context_snapshot": {"round_source": "manual"}}
    _fa51.db.get_ticket_status = lambda *a, **k: {"status": "lost", "ticket_date": "2026-09-30"}
    _lm51 = {"pick": "Taylor Fritz", "player1": "Taylor Fritz", "player2": "Jaume Antoni Munar Clar",
             "odds": 1.30, "confidence": 74, "tournament": "Japan Open Tennis Championships - Tokyo",
             "tournament_level": "ATP 500", "match_date": "2026-10-01", "ticket_id": "t51",
             "round": "R32", "actual_score": "6-7(7) 6-4 6-3"}
    _f51 = _fa51._loss_match_facts(_lm51)
    check("cinjenice: razina turnira je dana (Tokio = ATP 500)", "Tournament level: ATP 500" in _f51, _f51)
    check("cinjenice: prag tiketa na dan meca 01.10. = 60%", "Ticket floor on the match date: 60%" in _f51, _f51)
    _lm51["match_date"] = "2026-10-06"
    check("cinjenice: prag tiketa od 05.10. = 63%",
          "Ticket floor on the match date: 63%" in _fa51._loss_match_facts(_lm51))
    _lm51["match_date"] = "2026-09-01"
    check("cinjenice: prag tiketa prije 08.09. = 63%",
          "Ticket floor on the match date: 63%" in _fa51._loss_match_facts(_lm51))
    _lm51.pop("tournament_level")
    check("cinjenice: bez razine pise UNKNOWN (ne pogadja)",
          "Tournament level: UNKNOWN" in _fa51._loss_match_facts(_lm51))
finally:
    (_fa51.db.find_existing_analysis, _fa51.db.get_ticket_status, _fa51.db.get_resolved_for_context) = _o51[:3]
    _fa51.db.get_market_lines_between = _o51b
    _fa51._CTX_ROWS_CACHE[:] = _o51[3]

print()
print("=== 52. Revizija 18.10.2026, drugi dio: Nose u sjeni, konsenzus van, analiza gubitka, B4 ===")
# Dodano 18.10.2026 12:52. Nijedna od ovih izmjena ne dira prompt analize (era bccf4742).
import copy as _cp52
from agent import nose as _ns

# --- A. Analiza gubitka: tri zastarjela retka popravljena (korisnikov "kreni") ---
_b52 = _fa51._LOSS_BASE_RATES
check("bazne stope: ATP pobjede vise nisu 'the only one'", "the only one" not in _b52)
check("bazne stope: ATP pobjede izricito ZATVORENE", "CLOSED 27.09.2026" in _b52 and "11,139" in _b52)
check("bazne stope: konsenzus vise nije 'validated'", "our one validated" not in _b52
      and "NOT CONFIRMED on new data" in _b52 and "REMOVED on 18.10.2026" in _b52)
check("bazne stope: hard ATP 250 = nepotvrdjen kandidat s danasnjim brojkama",
      "Hard ATP 250: a CANDIDATE, unconfirmed (K18)" in _b52 and "+14.5pp (n=14)" in _b52)
check("bazne stope i dalje u budzetu", len(_b52) < 12000, "%d" % len(_b52))

# --- B. Nose: faza A ne vidi trziste ---
_cs52 = {"p1_elo_surface": 1920, "p1_elo_overall": 2000.8, "p2_elo_surface": 1936.4,
         "p2_elo_overall": 1956, "p1_serve_pts_won": 63.7, "p2_serve_pts_won": 65.5,
         "p1_return_won": 43.8, "p2_return_won": 42.7, "p1_first_serve_won": 70.1,
         "p2_first_serve_won": 75.0, "p1_second_serve_won": 53.6, "p2_second_serve_won": 50.7,
         "p1_form_10": "7/10", "p2_form_10": "9/10", "p1_form_quality": 0.555,
         "p2_form_quality": 0.815, "p1_tourn_form_matches": 4, "p2_tourn_form_matches": 4,
         "p1_tourn_form_serve_won": 67.0, "p2_tourn_form_serve_won": 67.2, "p1_sets_7d": 10,
         "p2_sets_7d": 10, "p1_days_rest": 1, "p2_days_rest": 1, "court_pace_label": "fast",
         "market_p": 0.66, "intuicija": {"pick": {"edge_pp": 1.0}}}
_pred52 = {"pick": "Daniil Medvedev", "context_snapshot": _cs52,
           "match": {"player1": "Rafael Jodar", "player2": "Daniil Medvedev", "surface": "Hard",
                     "level": "ATP Masters 1000", "odds_p1": 2.85, "odds_p2": 1.55}}
_a52 = _ns.shadow(_cp52.deepcopy(_pred52))
check("Nose: verzija nose-v1 i zamrznuti sazetak faze A", _a52.get("version") == "nose-v1"
      and len(_a52.get("frozen") or "") == 12, str(_a52)[:200])
check("Nose: cetiri procjene postoje",
      all(k in _a52 for k in ("pick_quality", "mine_risk", "upset_value", "ticket_suitability")))
check("Nose: Ticket Suitability je iz dopustenog skupa",
      _a52.get("ticket_suitability") in ("UKLJUČI", "UZ UPOZORENJE", "IZBJEGAVAJ", "NEMA PODATAKA"))
_p52b = _cp52.deepcopy(_pred52)
_p52b["match"]["odds_p1"], _p52b["match"]["odds_p2"] = 1.20, 4.50
_p52b["context_snapshot"]["market_p"] = 0.10
_p52b["context_snapshot"]["intuicija"] = {"pick": {"edge_pp": -9.0}}
_b52n = _ns.shadow(_p52b)
_strip = lambda d: {k: v for k, v in d.items() if k != "vs_market"}
check("Nose: faza A NE ovisi o kvoti, konsenzusu ni Intuiciji (isti sazetak)",
      _strip(_a52) == _strip(_b52n) and _a52["frozen"] == _b52n["frozen"])
check("Nose: faza B (cijena) se mijenja s kvotom",
      _a52["vs_market"]["p_market"] != _b52n["vs_market"]["p_market"])
_raised = False
try:
    _ns.assess({"p1": {"odds": 1.5}, "p2": {}, "fast": False, "best_of": 3}, 1)
except ValueError:
    _raised = True
check("Nose: faza A odbija ulaz s trzisnim poljem", _raised)
check("Nose: ulaz faze A sadrzi samo teniska polja",
      set(_ns.match_features(_cs52)["p1"]) == set(_ns._SIDE_FIELDS))
check("Nose: ELO 1500 = nepoznat (tihi null)",
      _ns.side_features({"p1_elo_surface": 1500, "p1_elo_overall": 1500}, "p1")["elo_s"] is None)
check("Nose: model poena — jednaki igraci 50%", abs(_ns.point_model_prob(0.64, 0.64) - 0.5) < 1e-9)
check("Nose: model poena — bolji server > 50% i simetrican",
      _ns.point_model_prob(0.66, 0.62) > 0.5
      and abs(_ns.point_model_prob(0.66, 0.62) + _ns.point_model_prob(0.62, 0.66) - 1) < 1e-9)
check("Nose: tezina ELO-a procijenjena na LAB P1 (0,80) i zapisana", _ns.W_ELO == 0.80
      and "P1 (ATP 2022–2023) prema ISHODU" in io.open("agent/nose.py", encoding="utf-8").read())
check("Nose: uz razilazenje s cijenom stoji povijesna razina dokaza",
      "cijena je bila u pravu" in _ns.describe(_a52) if (_a52["vs_market"].get("diff_pp") is not None
      and abs(_a52["vs_market"]["diff_pp"]) >= 5) else True)
check("Nose: kapija na malom uzorku kaze CEKA",
      all(v["status"] == "CEKA" for v in _ns.gate_status([]).values()))
# 18.10.2026 15:06 (kriticar): presuda K24 se ZAMRZAVA na prvih 150 oznacenih redaka po datumu —
# kasniji redovi je ne smiju promijeniti (ponovno gledanje dize laznu potvrdu s 2,4% na 7,5%).
_g_rows = ([{"suit": "IZBJEGAVAJ", "win": 0.0 if _i % 3 else 1.0, "p": 0.6, "opp_value": False,
             "diff": -0.1, "date": "2026-11-%02d" % (1 + _i // 10)} for _i in range(150)]
           + [{"suit": "UKLJUČI", "win": 1.0 if _i % 3 else 0.0, "p": 0.6, "opp_value": False,
               "diff": 0.0, "date": "2026-11-%02d" % (1 + _i // 30)} for _i in range(400)])
_g1a = _ns.gate_status(_g_rows)["G1"]
_g1b = _ns.gate_status(_g_rows + [{"suit": "IZBJEGAVAJ", "win": 1.0, "p": 0.6, "opp_value": False,
                                   "diff": -0.1, "date": "2027-03-01"} for _ in range(300)])["G1"]
check("Nose: presuda K24 zamrznuta na prvih 150 (kasniji redovi je ne mijenjaju)",
      _g1a["status"] == _g1b["status"] and _g1a["edge"] == _g1b["edge"] and "prvih 150" in _g1a["status"],
      "%s | %s" % (_g1a, _g1b))
check("Nose: K24 trazi i kontrolu pojasa cijene", _g1a.get("band_diff") is not None)

# --- C. Nose je U SJENI: racuna se nakon tiketa, tiket ga ne cita ---
_rd52 = io.open("agent/run_daily.py", encoding="utf-8").read()
# 08.11.2026: od nos-odluke (korisnikova odluka) Nose se računa PRIJE slaganja tiketa, nakon analize,
# jer ga čita `agent/nos_odluka.py`; Intuicija i dalje ide NAKON tiketa (ne smije utjecati na izbor).
check("run_daily: Nose se računa nakon analize i PRIJE slaganja tiketa (nos-odluka, 08.11.2026)",
      _rd52.find("predictions = analyze_matches_batch(") < _rd52.find("_nose.shadow(pred")
      < _rd52.find("ticket = build_ticket(") < _rd52.find("_int.shadow_scores(pred"))
check("run_daily: Nose se upisuje samo u context_snapshot['nose']",
      'pred["context_snapshot"]["nose"] = _n' in _rd52)
_tb52 = io.open("agent/ticket_builder.py", encoding="utf-8").read()
check("ticket_builder ne uvozi Nose (ne moze ga citati pri izboru)",
      "import nose" not in _tb52 and "from agent.nose" not in _tb52 and "agent import nose" not in _tb52)
check("stranica Dnevni listic prikazuje Nose uz oznaku 'u sjeni'",
      "_nose_line(m)" in io.open("pages/1_Dnevni_Listic.py", encoding="utf-8").read()
      and "u sjeni, nepotvrđeno" in io.open("agent/nose.py", encoding="utf-8").read())

# --- D. B4: sazetak dana bez tiketa kaze pravi razlog ---
_m52 = {"pick": "A B", "player1": "A B", "player2": "C D", "tournament": "T", "surface": "Hard",
        "round": "R32", "odds": 1.5, "confidence": 61, "key_factors": []}
_pnc = _tbm._analysis_only_prompt([_m52, _m52, _m52, _m52], reason="no_combo")
check("B4: bez kombinacije -> 'NOT a shortage of matches' i prag 63",
      "NOT a shortage of matches" in _pnc and "confidence floor 63%" in _pnc)
check("B4: bez razloga ostaje stari tekst (premalo meceva)",
      "are only 2 main-tour matches" in _tbm._analysis_only_prompt([_m52, _m52]))
check("B4: run_daily predaje pravi razlog", 'reason="no_combo"' in _rd52 and 'reason="too_few"' in _rd52)

# --- E. Mjerenja: K22, K24, L4 i KONS ---
_mc52 = io.open("scripts/measure_candidates.py", encoding="utf-8").read()
check("measure_candidates: K22, K24 i L4 postoje",
      all(k in _mc52 for k in ('"K22": k22', '"K24": k24', '"L4": l4')))
check("measure_candidates: KONS je oznacen kao uklonjen", "UKLONJEN 18.10." in _mc52)
check("rules_hash netaknut nakon revizije 18.10. (drugi dio)",
      _pr._model_stamp("hard")["rules_hash"] == _ERA_RULES_HASH)

print()
print("=== 53. TML forma 12 mj. (18.10.2026 15:43): prati se uz RapidAPI, Nose je koristi, prompt ne ===")
from agent import tml_forma as _tf53
_tab53 = {"podaci_do": "2026-10-18", "igraci": {
    "jaume munar": {"name": "Jaume Munar", "svpt": 900, "o_svpt": 900, "s": 0.63, "r": 0.39, "w1": 0.7, "w2": 0.52},
    "yunchaokete bu": {"name": "Yunchaokete Bu", "svpt": 800, "o_svpt": 800, "s": 0.64, "r": 0.36, "w1": 0.72, "w2": 0.5},
    "novak djokovic": {"name": "Novak Djokovic", "svpt": 1500, "o_svpt": 1500, "s": 0.676, "r": 0.350, "w1": 0.74, "w2": 0.55},
    "malo poena": {"name": "Malo Poena", "svpt": 120, "o_svpt": 130, "s": 0.6, "r": 0.4, "w1": 0.7, "w2": 0.5},
    "ivan horvat": {"name": "Ivan Horvat", "svpt": 900, "o_svpt": 900, "s": 0.6, "r": 0.4},
    "ivan horvat kovac": {"name": "Ivan Horvat Kovac", "svpt": 900, "o_svpt": 900, "s": 0.6, "r": 0.4}}}
check("TML: puno ime", _tf53.lookup("Novak Djokovic", _tab53).get("name") == "Novak Djokovic")
check("TML: riječi drugim redom (Bu Yunchaokete)", _tf53.lookup("Bu Yunchaokete", _tab53).get("name") == "Yunchaokete Bu")
check("TML: TML ime sadržano u našem (Jaume Antoni Munar Clar)",
      _tf53.lookup("Jaume Antoni Munar Clar", _tab53).get("name") == "Jaume Munar")
check("TML: dvosmisleno ime se NE pogađa", _tf53.lookup("Ivan Horvat Kovac Juric", _tab53) == {})
check("TML: ispod 300 poena nije upotrebljivo", not _tf53.usable(_tf53.lookup("Malo Poena", _tab53)))
_p53 = _cp52.deepcopy(_pred52)
_t53 = {"p1": _tf53.lookup("Novak Djokovic", _tab53), "p2": _tf53.lookup("Jaume Antoni Munar Clar", _tab53)}
_n53 = _ns.shadow(_p53, tml=_t53)
check("Nose: s TML-om za oba igrača ulaz je 'tml12'", (_n53.get("inputs") or {}).get("servis_povrat") == "tml12", str(_n53)[:160])
_n53b = _ns.shadow(_cp52.deepcopy(_pred52), tml={"p1": _t53["p1"], "p2": _tf53.lookup("Malo Poena", _tab53)})
check("Nose: kad jednome fali TML, oba ostaju na karijeri (izvori se ne miješaju)",
      (_n53b.get("inputs") or {}).get("servis_povrat") == "karijera")
_p53c = _cp52.deepcopy(_pred52)
_p53c["match"]["odds_p1"], _p53c["match"]["odds_p2"] = 1.10, 7.0
_n53c = _ns.shadow(_p53c, tml=_t53)
check("Nose: i s TML-om faza A ne ovisi o kvoti", _n53["frozen"] == _n53c["frozen"])
check("Nose: opis kaže koji je izvor servisa/povrata", "TML zadnjih 12 mjeseci" in _ns.describe(_n53))
check("Nose: usporedna karijerna varijanta postoji", "p_own" in _ns.shadow_karijera(_cp52.deepcopy(_pred52)))
_rd53 = io.open("agent/run_daily.py", encoding="utf-8").read()
check("run_daily: TML se bilježi prije Nosea, a oba PRIJE tiketa (nos-odluka, 08.11.2026)",
      _rd53.find('_cs["p1_tml12"]') < _rd53.find("_nose.shadow(pred, tml=") < _rd53.find("ticket = build_ticket("))
check("run_daily: biljezi se i karijerna varijanta Nosea", '["nose_karijera"]' in _rd53)
check("prompt NE čita TML (predictor ga ne spominje)",
      "tml_forma" not in io.open("agent/predictor.py", encoding="utf-8").read())
_wf53 = io.open(".github/workflows/daily_ticket.yml", encoding="utf-8").read()
check("workflow osvježava TML prije runa i ne ruši se ako ne uspije",
      "update_tml_form.py --preuzmi" in _wf53 and "continue-on-error: true" in _wf53 and "TML_FORMA_PATH" in _wf53
      and _wf53.find("update_tml_form.py") < _wf53.find("python agent/run_daily.py"))
import importlib.util as _ilu53, tempfile as _tmp53, datetime as _dt53
_spec53 = _ilu53.spec_from_file_location("_utf53", "scripts/update_tml_form.py")
_utf53 = _ilu53.module_from_spec(_spec53)
_spec53.loader.exec_module(_utf53)
_hdr = ("tourney_id,tourney_name,tourney_date,round,winner_id,winner_name,loser_id,loser_name,"
        "w_svpt,w_1stIn,w_1stWon,w_2ndWon,w_SvGms,w_bpSaved,w_bpFaced,w_ace,w_df,"
        "l_svpt,l_1stIn,l_1stWon,l_2ndWon,l_SvGms,l_bpSaved,l_bpFaced,l_ace,l_df\n")
_row = lambda tid, d, r, w, l, bad="": (f"{tid},T,{d},{r},{w},{w.upper()},{l},{l.upper()},"
                                        f"80,50,38,16,12,3,4,{bad or 5},2,80,48,33,15,12,4,6,3,3\n")
import os as _os53
_d53 = _tmp53.mkdtemp()
_f1, _f2 = _os53.path.join(_d53, "a.csv"), _os53.path.join(_d53, "b.csv")
with open(_f1, "w", encoding="utf-8") as _fh:
    _fh.write(_hdr + _row("t1", "20261001", "R32", "aa", "bb") + _row("t1", "20261002", "R16", "aa", "cc")
              + _row("t0", "20241001", "R32", "aa", "bb") + _row("t2", "20261003", "QF", "aa", "dd", bad="4y")
              + _row("t3", "20261004", "R32", "aa", "ee"))
with open(_f2, "w", encoding="utf-8") as _fh:   # turnir u tijeku: isti meč kao u godišnjoj datoteci
    _fh.write(_hdr + _row("t1", "20261001", "R32", "aa", "bb"))
_res53 = _utf53.build([(_f1, "main"), (_f2, "main")], _dt53.date(2026, 10, 18))
_aa = _res53["igraci"].get("aa", {})
check("TML tablica: stari meč (izvan 12 mj.) i duplikat iz turnira u tijeku ne broje se, pokvarena vrijednost ne ruši",
      _aa.get("n") == 3 and _res53["podaci_do"] == "2026-10-04", str(_aa))

print("\n=== 54. Revizija 25.10.2026: vijesti (detektor v2, panel), analiza gubitka, K13b/K18b (11:47) ===")
# Nijedna od ovih izmjena ne dira prompt PREDVIĐANJA (era bccf4742) ni odabir tiketa.
from agent import player_news as _pn54
import agent.feedback_analyzer as _fa54
# --- A. Strogi detektor ozljeda v2: stvarni naslovi 19.–25.10.2026 su specifikacija (DI K13b) ---
_spec54 = [
    ("Alexander Bublik", "Alexander Bublik retires suddenly as semi-final vs Daniil Medvedev ends in worrying scenes - Daily Express", True),
    ("Daniil Medvedev", "Alexander Bublik retires suddenly as semi-final vs Daniil Medvedev ends in worrying scenes - Daily Express", False),
    ("Alexander Bublik", "Medvedev into Almaty final after Bublik retirement, faces Basilashvili for trophy - ATP Tour", True),
    ("Daniil Medvedev", "Medvedev into Almaty final after Bublik retirement, faces Basilashvili for trophy - ATP Tour", False),
    ("Corentin Moutet", "Lyon: Corentin Moutet battles through cramps to take down Ugo Humbert in 3h20 thriller - TennisTemple", True),
    ("Ugo Humbert", "Lyon: Corentin Moutet battles through cramps to take down Ugo Humbert in 3h20 thriller - TennisTemple", False),
    ("Stan Wawrinka", "Stan Wawrinka handed nightmare draw in his penultimate tournament before retiring - Yahoo Sports", False),
    ("Stan Wawrinka", "Carlos Alcaraz reveals how Stan Wawrinka helped him while he was out for four months with a wrist injury - Yahoo Sports", False),
    ("Stan Wawrinka", "Stan Wawrinka reacts after winning first ATP match since May ahead of retirement in Basel - Tennishead", False),
    ("Daniil Medvedev", "Daniil Medvedev names the Grand Slam tournament where he would consider retiring from tennis - Tennishead", False),
    ("Stefanos Tsitsipas", "Stefanos Tsitsipas reacts to Gael Monfils suddenly retiring from tennis, 'I'm actually quite sad' - Tennishead", False),
    ("Arthur Fils", "Brussels: The Draw Is Out, and Fils Is Suddenly the Top Seed After a Major Withdrawal - TennisTemple", False),
    ("Arthur Fils", "Gael Monfils withdraws from Paris", False),
    ("Arthur Fils", "Draper's withdrawal hands Fils the top seed in Brussels", False),
    ("Jack Draper", "Draper's withdrawal hands Fils the top seed in Brussels", True),
    ("Daniil Medvedev", "“No Wild Cards” – Daniil Medvedev Rejects Special Treatment for Novak Djokovic", False),
    ("Tomas Machac", "Machac confirms foot tear at Roland-Garros - tennismajors.com", True),
    ("Novak Djokovic", "Đoković pulls out of Paris with knee issue", True),
    ("Jaume Antoni Munar Clar", "Munar withdraws from Vienna", True),
]
_bad54 = [(n, t) for n, t, e in _spec54 if bool(_pn54.strict_injury(t, n)) != e]
check("detektor v2: svih 19 stvarnih naslova razvrstano kako piše u DI K13b", not _bad54, str(_bad54))
_r54 = _pn54.parse_feed(_rss49, "2026-06-02", name="Tomas Machac")
check("parse_feed s imenom: inj2 po stavci, injury_n2 i inj_v=2",
      _r54.get("inj_v") == 2 and "injury_n2" in _r54 and all("inj2" in x for x in _r54["items"]), str(_r54))
check("parse_feed bez imena: stari zapis K13 ostaje isti (nema injury_n2)",
      "injury_n2" not in _pn54.parse_feed(_rss49, "2026-06-02") and _r54["injury_n"] == 1)
check("player_news predaje ime detektoru v2",
      "parse_feed(resp.content, match_date, name=name)" in _in49.getsource(_pn54))
# --- B. Prikaz na listiću: samo priče i stvarne ozljede, svježe, bez kladionica i rezultata ---
_g54 = {"q": '"Andrey Rublev" tennis', "items": [
    {"d": "2026-10-21", "s": "The Times", "t": "Andrey Rublev opens up on mental struggles, says he was at the bottom - The Times", "bet": False, "inj": []},
    {"d": "2026-10-21", "s": "X", "t": "Andrey Rublev opens up on mental struggles, says he was at the bottom - Copy", "bet": False, "inj": []},
    {"d": "2026-10-21", "s": "ATP", "t": "Rublev reaches Almaty QFs with win over Kovacevic - ATP Tour", "bet": False, "inj": []},
    {"d": "2026-10-21", "s": "NYP", "t": "Rublev vs Mannarino prediction: odds and picks - NY Post", "bet": True, "inj": []},
    {"d": "2026-10-10", "s": "Old", "t": "Andrey Rublev talks about his coach and the new season ahead - Old", "bet": False, "inj": []},
    {"d": "2026-10-20", "s": "TM", "t": "Rublev withdraws from doubles with shoulder pain - Tennis Majors", "bet": False, "inj": ["pain"]}]}
_d54 = _pn54.display_items(_g54, "2026-10-21")
check("prikaz: priča da, duplikat jednom, rezultat/kladionica/stara vijest ne, ozljeda da",
      [x["kind"] for x in _d54] == ["priča", "ozljeda"] and _d54[1]["inj"] == ["withdraws"], str(_d54))
_pg54 = io.open("pages/1_Dnevni_Listic.py", encoding="utf-8").read()
check("Dnevni listić: nema više ESPN/BBC dohvata, čita spremljeni Google News",
      "espn.com" not in _pg54 and "bbci.co.uk" not in _pg54 and "display_items" in _pg54
      and "p1_gnews" in _pg54 and "model ovo NE vidi" in _pg54)
# --- C. Analiza gubitka: bez zastarjelih brojki pojaseva, popis izmjerenog, bez nagađanja ---
_b54 = _fa54._LOSS_BASE_RATES
# 01.11.2026 (P1): i živa brojka pojasa maknuta je iz MATCH FACTS (korisnik: "ne znači ništa").
check("bazne stope: brojke pojaseva maknute (25.10.), a 01.11. i živa brojka iz MATCH FACTS",
      "+8.8pp" not in _b54 and "n= 72 | edge +4.8pp" not in _b54 and "numbers removed 25.10.2026" in _b54
      and "live band edge removed from the MATCH FACTS 01.11.2026" in _b54)
check("bazne stope: blok ALREADY MEASURED postoji i pokriva statistiku s turnira i ritam",
      "ALREADY MEASURED" in _b54 and "CURRENT tournament" in _b54 and "rhythm vs" in _b54)
check("bazne stope: K18 okinut na jednom tjednu, nije uveden", "NOT introduced" in _b54)
_fbsrc54 = _in49.getsource(_fa54)
check("bez statistike meča model dobiva izričito NOT AVAILABLE i zabranu nagađanja",
      "NOT AVAILABLE for this match" in _fbsrc54 and "never write \\\"almost certainly\\\"" in _fbsrc54)
check("'Worth measuring' samo izvan popisa ALREADY MEASURED", "NOT on the ALREADY MEASURED list" in _fbsrc54)
check("bazne stope i dalje u budžetu", len(_b54) < 12000, "%d" % len(_b54))
# --- D. Mjerila: K13b i K18b, presuda zamrznuta na prvih N po (datum, vrijeme analize) ---
_spec54b = _iu48.spec_from_file_location("measure_candidates54", "scripts/measure_candidates.py")
_mc54 = _iu48.module_from_spec(_spec54b)
_spec54b.loader.exec_module(_mc54)
check("measure_candidates: K13b i K18b postoje", "K13b" in _mc54.ALL and "K18b" in _mc54.ALL)
_syn54 = [{"date": "2026-10-27", "created": f"2026-10-27T10:{i:02d}", "odds": 1.8, "p": 0.55,
           "win": 0.0, "round": "R32", "round_source": "manual", "surface": "hard", "level": "ATP 250",
           "inj2_opp": 1} for i in range(30)]
check("K18b: 30 hard 250 poraza od 26.10. -> prijedlog", _mc54.k18b(_syn54)[0][3].startswith("POTVRDJEN"))
check("K18b: stari mečevi (prije 26.10.) se ne broje",
      _mc54.k18b([dict(x, date="2026-10-20") for x in _syn54])[0][3] == "CEKA (0/30)")
check("K18: prvi redak i dalje računa pravilo (test 48), drugi bilježi odluku",
      _mc54.k18(_syn48)[0][3] == "POTVRDJEN" and "NE uvodi se" in _mc54.k18(_syn48)[1][0])
_rest54 = [dict(x, inj2_opp=0, win=1.0, created=f"2026-10-27T11:{i:02d}") for i, x in enumerate(_syn54)]
check("K13b: protivnik s ozljedom, naš pick gubi -> PAO (razlika <= 0)",
      _mc54.k13b(_syn54 + _rest54)[0][3] == "PAO")
_shuf54 = list(reversed(_syn54 + [dict(_syn54[0], date="2026-10-28", win=1.0)]))
check("prvih N: stabilan poredak po (datum, vrijeme) ne ovisi o redoslijedu ulaza",
      _mc54._first_n(_shuf54, 30) == _mc54._first_n(list(reversed(_shuf54)), 30))
check("rules_hash netaknut nakon provedbe revizije 25.10.", _pr._model_stamp("hard")["rules_hash"] == _ERA_RULES_HASH)

print()
print("=== 55. Nos-ploča (P2), analiza gubitka v3 'provjera mine' (P1), prikaz (P2b), CLV, K26 (01.11.2026 17:50) ===")
# Korisnikov "provedi P1, P2 i P2b" nakon revizije 01.11.2026. Ništa od ovoga ne dira prompt
# PREDVIĐANJA ni odabir tiketa: ploča se računa nakon tiketa i model je ne vidi.
from agent import nos_ploca as _np55
from agent import clv as _clv55
_cs55 = {"p1_return_won": 44.6, "p1_serve_pts_won": 59.4, "p2_return_won": 40.0, "p2_serve_pts_won": 64.0,
         "p1_nationality": "ARG", "p2_nationality": "GER", "p1_elo_surface": 1800.0, "p2_elo_surface": 1790.0,
         "p1_age": 25, "p2_age": 30, "p1_days_rest": 3, "p2_days_rest": 25,
         "p1_gnews": {"injury_n2": 0, "inj_v": 2}, "p2_gnews": {"injury_n2": 1, "inj_v": 2},
         "nose": {"version": "nose-v1", "ticket_suitability": "UZ UPOZORENJE"}, "session": "night"}
_rec55 = {"pick": "Juan Manuel Cerundolo", "p1": "Juan Manuel Cerundolo", "p2": "Daniel Altmaier",
          "odds_p1": 1.70, "odds_p2": 2.10, "surface": "Indoor Hard",
          "tournament": "Swiss Indoors Basel - Basel", "round": "R32", "cs": _cs55}
_b55 = _np55.compute(_rec55)
check("ploča: točno očekivani znakovi (novčić, tanki ELO, profil točke 1, susjed, ozljeda i pauza "
      "protivnika, Nose, noćna)",
      set(_b55["znakovi"]) == {"novcic", "tanki_elo", "profil_t1_pick", "prot_susjed", "ozljeda_prot",
                               "pauza_prot", "nose_upozorenje", "nocna"} and not _b55["nedostaje"], str(_b55))
check("ploča: profil točke 1 vrijedi samo u dvorani",
      "profil_t1_pick" not in _np55.compute(dict(_rec55, surface="Hard"))["znakovi"])
check("ploča: ELO 1500 je zadana vrijednost -> 'nedostaje', ne 'tanki ELO'",
      "tanki_elo" in _np55.compute(dict(_rec55, cs=dict(_cs55, p2_elo_surface=1500.0)))["nedostaje"])
check("ploča: turnir bez grada (Davis Cup) -> domaći/susjed nedostaju",
      {"prot_domaci", "prot_susjed", "pick_domaci"} <= set(
          _np55.compute(dict(_rec55, tournament="Davis Cup, World Group, Q2, GER-CRO"))["nedostaje"]))
check("ploča: Talijan u Umagu je susjed preko glavnog grada (Rim–Umag < 600 km)",
      "prot_susjed" in _np55.compute(dict(_rec55, tournament="Plava Laguna Croatia Open - Umag",
                                           cs=dict(_cs55, p2_nationality="ITA")))["znakovi"])
check("ploča: domaći protivnik (Švicarac u Baselu)",
      "prot_domaci" in _np55.compute(dict(_rec55, cs=dict(_cs55, p2_nationality="SUI")))["znakovi"])
check("ploča: mlađi pick broji se samo u R128/R64 i od QF",
      "mladi_pick" not in _b55["znakovi"]
      and "mladi_pick" in _np55.compute(dict(_rec55, round="QF"))["znakovi"])
check("ploča: pick koji nije igrač meča -> greška u zapisu, bez iznimke",
      _np55.compute(dict(_rec55, pick="Netko Treci")).get("error") == "nema picka")
_flat55 = {"predicted_winner": "Juan Manuel Cerundolo", "player1": "Juan Manuel Cerundolo",
           "player2": "Daniel Altmaier", "bookmaker_odds_p1": 1.70, "bookmaker_odds_p2": 2.10,
           "surface": "Indoor Hard", "tournament": "Swiss Indoors Basel - Basel", "round": "R32",
           "n1": "ARG", "n2": "GER", "es1": "1800.0", "es2": "1790.0", "r1": "44.6", "r2": "40.0",
           "s1": "59.4", "s2": "64.0", "age1": "25", "age2": "30", "rest1": "3", "rest2": "25",
           "inj1": "0", "inj2": "1", "nose": "UZ UPOZORENJE", "ses": "night"}
check("ploča: plosni redak iz baze (JSON putanje) daje iste znakove kao pun snapshot",
      sorted(_np55.compute(_np55.rec_from_flat(_flat55))["znakovi"]) == sorted(_b55["znakovi"]))
_row55 = {"predicted_winner": "Daniel Altmaier", "player1": "Juan Manuel Cerundolo", "player2": "Daniel Altmaier",
          "bookmaker_odds_p1": 1.70, "bookmaker_odds_p2": 2.10, "surface": "Indoor Hard",
          "tournament": "Swiss Indoors Basel - Basel", "round": "R32",
          "context_snapshot": dict(_cs55, nos_ploca={"version": _np55.VERSION, "znakovi": ["nocna"]})}
check("ploča: za nogu s drugim pickom od spremljene analize računa se iznova (ponovna analiza)",
      "profil_t1_pick" in _np55.board_for_pick(_row55, "Juan Manuel Cerundolo")["znakovi"]
      and _np55.board_for_pick(_row55, "Daniel Altmaier")["znakovi"] == ["nocna"])
_t55 = _np55.tally([{"znakovi": ["novcic", "tanki_elo"], "win": 0.0, "p": 0.55},
                    {"znakovi": [], "win": 1.0, "p": 0.55}])
check("bilanca: znak koji je sam pojas cijene nema usporedbu 'u istom pojasu'",
      _t55["novcic"]["band_diff"] is None and _t55["novcic"]["n"] == 1)
check("bilanca: ostali znakovi se uspoređuju s pickovima iste cijene (−100pp u primjeru)",
      _t55["tanki_elo"]["band_diff"] is not None and round(_t55["tanki_elo"]["band_diff"]) == -100)
check("prikaz: redak nos-ploče nosi ikonu i razinu dokaza",
      "⚠️ Novčić" in _np55.opis(_b55) and "[kandidat K24]" in _np55.opis(_b55))
# --- CLV (agent/clv.py) ---
_ml55 = [{"event_id": "e1", "player1": "Daniel Altmaier", "player2": "Juan Manuel Cerundolo", "bookmaker": bk,
          "odds_p1": o2, "odds_p2": o1, "hours_to_start": 1.5, "captured_at": "2026-10-26T12:00:00",
          "commence_time": "2026-10-26T13:30:00Z"} for bk, o1, o2 in (("a", 1.80, 2.00), ("b", 1.82, 1.98))]
_c55 = _clv55.for_pick(_clv55.index_lines(_ml55, 4.0), "Juan Manuel Cerundolo", "Daniel Altmaier",
                       "Juan Manuel Cerundolo", 1.70, 2.10, "2026-10-26")
check("CLV: zamijenjeni domaćin/gost poravnat, tržište pobjeglo OD picka (negativan CLV)",
      _c55 is not None and _c55["clv_pp"] < 0 and _c55["n_books"] == 2, str(_c55))
check("CLV: snimke dalje od 4 h od početka se ne broje",
      _clv55.for_pick(_clv55.index_lines([dict(x, hours_to_start=6.0) for x in _ml55], 4.0),
                      "Juan Manuel Cerundolo", "Daniel Altmaier", "Juan Manuel Cerundolo", 1.70, 2.10,
                      "2026-10-26") is None)
# --- analiza gubitka v3 ---
import agent.feedback_analyzer as _fa55
_b55r = _fa55._LOSS_BASE_RATES
check("bazne stope: tablica razloga poraza (36/30/12%) maknuta, poruka 'većina bez izmjene' ostaje",
      "HOW OUR LOSSES ACTUALLY BREAK DOWN" not in _b55r and "No model change justified by this match" in _b55r)
check("bazne stope: izmjereno 01.11. je na popisu ALREADY MEASURED",
      "nationality, home crowd" in _b55r and "travel" in _b55r and "giant-killer" in _b55r)
check("bazne stope: CLV je opis ulazne cijene, ne uzrok", "CLOSING LINE (CLV)" in _b55r and "NOT a cause" in _b55r)
check("bazne stope i dalje u budžetu", len(_b55r) < 12000, "%d" % len(_b55r))
_o55 = (_fa55.db.find_existing_analysis, _fa55.db.get_ticket_status, _fa55.db.get_market_lines_between,
        _fa55.db.get_rows_for_nos_ploca, _fa55._NOS_ROWS[:], _fa55.db.get_tournament_draw)
try:
    _fa55._NOS_ROWS.clear()
    _fa55.db.find_existing_analysis = lambda *a, **k: dict(_row55, predicted_winner="Juan Manuel Cerundolo",
                                                           context_snapshot=dict(_cs55, market_p=0.56))
    _fa55.db.get_ticket_status = lambda *a, **k: {"status": "lost", "ticket_date": "2026-10-26"}
    _fa55.db.get_market_lines_between = lambda *a, **k: _ml55
    _fa55.db.get_rows_for_nos_ploca = lambda *a, **k: [dict(_flat55, prediction_correct=False,
                                                            match_date="2026-10-20", player2="X Y")]
    _fa55.db.get_tournament_draw = lambda *a, **k: []
    _lm55 = {"pick": "Juan Manuel Cerundolo", "player1": "Juan Manuel Cerundolo", "player2": "Daniel Altmaier",
             "odds": 1.70, "confidence": 57, "tournament": "Swiss Indoors Basel - Basel",
             "tournament_level": "ATP 500", "match_date": "2026-10-26", "ticket_id": "t55", "round": "R32",
             "actual_winner": "Daniel Altmaier", "actual_score": "6-7(5) 7-6(4) 6-4"}
    _f55 = _fa55._loss_match_facts(_lm55)
    check("činjenice: redak o zatvaranju s pomakom OD našeg picka", "moved AWAY FROM our pick" in _f55, _f55)
    _nb55 = _fa55._loss_nose_block(_lm55)
    check("nos-ploča u analizi: znakovi ovog meča + dosadašnja bilanca",
          "NOSE BOARD" in _nb55 and "Our pick: elite return + weak serve, indoors" in _nb55
          and "our record with this sign so far" in _nb55, _nb55)

    class _Resp55:
        content = [type("B", (), {"text": "ok"})()]

    class _Msgs55:
        last = None

        def create(self, **kw):
            _Msgs55.last = kw
            return _Resp55()

    class _Cli55:
        messages = _Msgs55()
    _orig_cli55 = _fa55._get_client
    _fa55._get_client = lambda: _Cli55()
    try:
        _fa55._analyze_lost_match(_lm55, {})
        _p55 = _Msgs55.last["messages"][0]["content"]
        check("prompt v3: provjera mine kroz nos-ploču, cijena jednom, CLV, pouka za nos",
              all(s in _p55 for s in ("NOSE BOARD", "MINE CHECK", "PRICE SENTENCE", "CLOSING LINE",
                                       "FOR THE NOSE", "WHAT SHOULD CHANGE"))
              and "WHAT WE GOT WRONG" not in _p55)
        check("prompt v3: korisnikov zahtjev je izričito napisan (bez tržišnog šablona)",
              "the market also backed our pick" in _p55 and "teach him nothing" in _p55)
    finally:
        _fa55._get_client = _orig_cli55
finally:
    (_fa55.db.find_existing_analysis, _fa55.db.get_ticket_status, _fa55.db.get_market_lines_between,
     _fa55.db.get_rows_for_nos_ploca) = _o55[:4]
    _fa55._NOS_ROWS[:] = _o55[4]
    _fa55.db.get_tournament_draw = _o55[5]
# --- ugradnja: run, stranica, baza ---
_rd55 = open("agent/run_daily.py", encoding="utf-8").read()
_i_nose, _i_nos = _rd55.find("_nose.shadow(pred"), _rd55.find('pred["context_snapshot"]["nos_ploca"]')
check("dnevni run: ploča se računa nakon Nosea, u sjeni, u try/except",
      0 < _i_nose < _i_nos and "Nos-ploča (sjena" in _rd55 and "nije izračunata" in _rd55)
_pg55 = open("pages/1_Dnevni_Listic.py", encoding="utf-8").read()
check("Dnevni listić: redak nos-ploče po paru i tablica znakova",
      "_nos_ploca_line" in _pg55 and "board_for_pick" in _pg55 and "| znak | vrsta | razina dokaza" in _pg55)
from database import supabase_client as _db55
check("baza: plosni upit nosi spremljenu ploču i sva polja koja treba izračun",
      all(s in _db55._NOS_PLOCA_SELECT for s in ("nos:context_snapshot->nos_ploca", "n1:", "es2:", "r1:", "s2:",
                                                 "age1:", "rest2:", "inj2:", "nose:", "ses:", "elos:")))
# --- K26 (scripts/measure_candidates.py) ---
_spec55 = _iu48.spec_from_file_location("measure_candidates55", "scripts/measure_candidates.py")
_mc55 = _iu48.module_from_spec(_spec55)
_spec55.loader.exec_module(_mc55)
check("measure_candidates: K26 postoji", "K26" in _mc55.ALL)
_syn55 = ([{"date": "2026-11-03", "created": f"2026-11-03T08:{i % 60:02d}:{i // 60:02d}", "p": 0.6, "win": 0.0,
            "nos_saved": True, "nos_signs": ["tanki_elo"], "p1": "A B", "p2": "C D", "pick": "A B",
            "o1": 1.6, "o2": 2.4} for i in range(150)]
          + [{"date": "2026-11-03", "created": f"2026-11-03T09:{i % 60:02d}:{i // 60:02d}", "p": 0.6, "win": 1.0,
              "nos_saved": True, "nos_signs": [], "p1": "E F", "p2": "G H", "pick": "E F",
              "o1": 1.6, "o2": 2.4} for i in range(150)])
_k55 = {lab.strip(): st for lab, n, e, st in _mc55.k26(_syn55, lines=[])}
check("K26: 150 gubitnih pickova sa znakom naspram pobjeda iste cijene -> POTVRĐEN (mina)",
      "POTVRDJEN (mina)" in _k55.get("Tanki ELO: razlika na podlozi < 50", ""), str(_k55))
check("K26: znak bez dovoljno pickova čeka (ishod n/150)",
      "ishod 0/150" in _k55.get("Novčić: kvota picka 1,65+", ""))
check("K26: analize bez spremljene ploče (prije 02.11.) se ne broje",
      "ishod 0/150" in {lab.strip(): st for lab, n, e, st in _mc55.k26(
          [dict(x, nos_saved=False) for x in _syn55], lines=[])}.get("Tanki ELO: razlika na podlozi < 50", ""))
check("rules_hash netaknut nakon nos-ploče", _pr._model_stamp("hard")["rules_hash"] == _ERA_RULES_HASH)

print("\n=== 56. Nos-odluka (08.11.2026) — nos dobiva pravo odluke (korisnikova odluka) ===")
from agent import nos_odluka as _no56
from agent import ticket_builder as _tb56
from agent import player_news as _pn56
import config.model_config as _mc56


def _pred56(p1="Ana Bel", p2="Cid Dor", pick=None, conf=61.0, o1=1.30, o2=3.40, extra_cs=None,
            surface="Indoor Hard", rnd="R32", date="2026-11-09"):
    cs = {"p1_nationality": "USA", "p2_nationality": "FRA", "p1_elo_surface": 1900, "p2_elo_surface": 1700,
          "p1_return_won": 40, "p2_return_won": 40, "p1_serve_pts_won": 65, "p2_serve_pts_won": 64,
          "p1_age": 25, "p2_age": 26, "p1_days_rest": 3, "p2_days_rest": 3, "session": "night",
          "local_time": "19:30", "p1_scouting_confidence": "High", "p2_scouting_confidence": "Med",
          "nose": {"version": "nose-v1", "ticket_suitability": "UKLJUČI",
                   "vs_market": {"diff_pp": -1.0, "p_market": 0.72, "opp_value": False},
                   "upset_value": {"p_own_opp": 0.30}}}
    cs.update(extra_cs or {})
    m = {"player1": p1, "player2": p2, "odds_p1": o1, "odds_p2": o2, "odds_available": True,
         "tournament": "Stockholm Open - Stockholm", "round": rnd, "surface": surface, "level": "ATP 250",
         "date": date}
    return {"pick": pick or p1, "confidence": conf, "fair_odds": round(100 / conf, 3), "match": m,
            "context_snapshot": cs, "value": False, "risk_level": "srednji", "risk_notes": "", "key_factors": []}


_T56 = {"version": _no56.VERSION, "napravljeno": "test",
        "znakovi": {"elo_jak": {"tezina_pp": 3.0}, "scout_jak": {"tezina_pp": 2.5}, "nocna": {"tezina_pp": 2.0},
                    "jutro": {"tezina_pp": -3.0}, "novcic": {"tezina_pp": -3.5}}}
_p56 = _pred56()
_z56 = _no56.znakovi(_tb56 and __import__("agent.nos_ploca", fromlist=["x"]).rec_from_pred(_p56))
check("nos: znakovi picka (jak ELO, jak scouting, noć, pojas 1,20–1,35)",
      all(s in _z56["aktivni"] for s in ("elo_jak", "scout_jak", "nocna", "pojas_120_135"))
      and "jutro" not in _z56["aktivni"], str(_z56))
_zo56 = _no56.znakovi(__import__("agent.nos_ploca", fromlist=["x"]).rec_from_pred(_p56), za_igraca="Cid Dor")
check("nos: znakovi protivnika gledaju NJEGOVU stranu (nema jakog ELO-a ni scoutinga)",
      "elo_jak" not in _zo56["aktivni"] and "scout_jak" not in _zo56["aktivni"], str(_zo56))
_s56, _d56 = _no56.ocjena(_z56["aktivni"], _T56)
check("nos: ukupna ocjena ima strop ±6 boda", _s56 == _no56.STROP_UKUPNO, str((_s56, _d56)))
_ps56 = [_pred56()]
_no56.primijeni(_ps56, _T56)
check("nos: pouzdanost ZA TIKET = model + ocjena (61 -> 67), model se čuva",
      _ps56[0]["confidence"] == 67.0 and _ps56[0]["_nos_model"]["confidence"] == 61.0
      and _ps56[0]["context_snapshot"]["nos_odluka"]["odluka"] == "POTVRDI")
_no56.vrati_model(_ps56)
check("nos: vrati_model vraća modelovu pouzdanost prije upisa u bazu",
      _ps56[0]["confidence"] == 61.0 and "_nos_model" not in _ps56[0]
      and _ps56[0]["context_snapshot"]["nos_odluka"]["conf_tiket"] == 67.0)
_ps56b = [_pred56(extra_cs={"session": "day", "local_time": "11:00"}, o1=1.75, o2=2.05)]
_ps56b[0]["context_snapshot"]["p1_elo_surface"] = 1720
_ps56b[0]["context_snapshot"]["p1_scouting_confidence"] = "Med"
_no56.primijeni(_ps56b, _T56)
check("nos: jutarnji novčić slabi pick (−3,5 −3,0 = −6,5 -> strop −6: 61 -> 55)",
      _ps56b[0]["confidence"] == 55.0 and _ps56b[0]["context_snapshot"]["nos_odluka"]["odluka"] == "OSLABI",
      str(_ps56b[0]["context_snapshot"]["nos_odluka"]))
# učenje: predznak iz definicije, strop, najmanji n
_rows56 = ([{"aktivni": ["elo_jak"], "nedostaje": [], "win": 1.0 if i % 5 else 0.0, "p": 0.6, "date": "2026-11-01"}
            for i in range(100)]
           + [{"aktivni": ["pick_domaci"], "nedostaje": [], "win": 1.0, "p": 0.6, "date": "2026-11-01"} for _ in range(50)]
           + [{"aktivni": ["prot_susjed"], "nedostaje": [], "win": 1.0, "p": 0.6, "date": "2026-11-01"} for _ in range(5)]
           + [{"aktivni": [], "nedostaje": [], "win": 1.0 if i % 2 else 0.0, "p": 0.6, "date": "2026-11-01"}
              for i in range(200)])
_l56 = _no56.nauci(_rows56, danas="2026-11-09")
check("nos uči: znak 'prilika' s pozitivnim učinkom dobiva težinu, uz strop",
      0 < _l56["znakovi"]["elo_jak"]["tezina_pp"] <= _no56.STROP_ZNAK, str(_l56["znakovi"]["elo_jak"]))
check("nos uči: 'mina' koja je slučajno pomagala NE dobiva pozitivnu težinu (predznak iz definicije)",
      _l56["znakovi"]["pick_domaci"]["tezina_pp"] == 0.0, str(_l56["znakovi"]["pick_domaci"]))
check("nos uči: znak s manje od MIN_N pickova ima težinu 0", _l56["znakovi"]["prot_susjed"]["tezina_pp"] == 0.0)
check("nos uči: stariji od prozora se ne broje",
      _no56.nauci([dict(r, date="2026-01-01") for r in _rows56], danas="2026-11-09")["n_pickova"] == 0)
# nos-autsajder
_pd56 = _pred56(conf=61.0, o1=1.55, o2=2.50,
                extra_cs={"nose": {"version": "nose-v1", "ticket_suitability": "UKLJUČI",
                                   "vs_market": {"diff_pp": -10.0, "p_market": 0.62, "opp_value": True},
                                   "upset_value": {"p_own_opp": 0.48}}})
_rec56 = __import__("agent.nos_ploca", fromlist=["x"]).rec_from_pred(_pd56)
_f56, _i56 = _no56._autsajder(_pd56, _rec56, {"version": _no56.VERSION, "znakovi": {}}, 61.0)
check("nos-autsajder: Nose +10pp na protivniku, kvota 2,50, model 61 -> kandidat",
      bool(_f56) and _f56["pick"] == "Cid Dor" and _f56["nos_autsajder"] and _f56["confidence"] == 48.0, str(_i56))
check("nos-autsajder: model uvjeren (66) -> nema kandidata",
      _no56._autsajder(_pd56, _rec56, {"version": _no56.VERSION, "znakovi": {}}, 66.0)[0] is None)
_pd56c = _cp49.deepcopy(_pd56) if "_cp49" in globals() else __import__("copy").deepcopy(_pd56)
_pd56c["match"]["odds_p2"] = 4.20
check("nos-autsajder: kvota izvan 2,00–3,50 -> nema kandidata",
      _no56._autsajder(_pd56c, __import__("agent.nos_ploca", fromlist=["x"]).rec_from_pred(_pd56c),
                       {"version": _no56.VERSION, "znakovi": {}}, 61.0)[0] is None)
_pz56 = [__import__("copy").deepcopy(_pd56)]
check("nos bez težina šuti u potpunosti: pouzdanost ista, nema autsajdera",
      _no56.primijeni(_pz56, {}) == [] and _pz56[0]["confidence"] == 61.0)
_dc56 = dict(_f56, match=dict(_f56["match"], level="Davis Cup"))
_cfg56 = dict(_mc56.TICKET_CONFIG)
check("nos-autsajder: Davis Cup nikad na tiket (isto pravilo kao ostale noge)",
      _tb56._nos_autsajder_u_tiket(None, [_pred56(p1=f"Za{i} X", p2=f"Zb{i} Y", conf=70.0, o1=1.25, o2=4.0)
                                          for i in range(3)], [_dc56], _cfg56) is None)
_fav56 = [_pred56(p1=f"Fa{i} X", p2=f"Fb{i} Y", conf=66.0 + i, o1=o, o2=2.6) for i, o in enumerate((1.70, 1.80, 1.65))]
_t56 = _tb56._nos_autsajder_u_tiket(list(_fav56), _fav56, [_f56], _cfg56)
check("nos-autsajder: zamjenjuje NAJSLABIJU nogu (broj nogu isti, autsajder na tiketu)",
      len(_t56) == 3 and any(p.get("nos_autsajder") for p in _t56) and _fav56[0] not in _t56, str([p["pick"] for p in _t56]))
_same56 = _pred56(conf=64.0, o1=1.55, o2=2.50)
_t56b = _tb56._nos_autsajder_u_tiket([_fav56[1], _fav56[2], _same56], _fav56, [_f56], _cfg56)
check("nos-autsajder: isti meč na tiketu -> noga se OKREĆE na autsajdera",
      _same56 not in _t56b and any(p.get("nos_autsajder") for p in _t56b) and len(_t56b) == 3)
_short56 = [_pred56(p1=f"Sa{i} X", p2=f"Sb{i} Y", conf=70.0, o1=o, o2=4.0) for i, o in enumerate((1.20, 1.25, 1.30))]
_t56c = _tb56._nos_autsajder_u_tiket(None, _short56, [_f56], _cfg56)
check("nos-autsajder: dan bez tiketa (favoriti 1,95) -> složi tiket s autsajderom (kvota 4+)",
      bool(_t56c) and any(p.get("nos_autsajder") for p in _t56c)
      and _tb56.combined_odds([_tb56._pick_odds(p) for p in _t56c]) >= _cfg56["min_combined_odds"])
_big56 = [_pred56(p1=f"Ba{i} X", p2=f"Bb{i} Y", conf=66.0, o1=1.9, o2=1.9) for i in range(6)]
check("nos-autsajder: ne stane u pravila (kvota > 50, max 6 nogu) -> tiket ostaje isti",
      _tb56._nos_autsajder_u_tiket(list(_big56), _big56, [_f56], _cfg56) == _big56)
# analysis-only popis, vijesti v3, ugradnja
import inspect as _in56
check("popis 'samo analiza': prvo pickovi na pragu 63+, po pouzdanosti (ne po kvoti)",
      '(p.get("confidence") or 0) >= _floor' in _in56.getsource(_tb56.build_analysis_only_ticket))
_v3cases56 = [
    ("Taylor Fritz Advances After Injury Forces Arthur Fils To Quit - NDTV Sports", "Taylor Fritz", False),
    ("Race to Turin, daily: Jodar wins, Cobolli pulls out and five contenders play to survive", "Rafael Jodar", False),
    ("Holger Rune Beats Quentin Halys After 11-Month Injury Layoff At Swiss Indoors Basel", "Quentin Halys", False),
    ("Rune withdraws from Brussels due to injury: 'Really annoying and unfortunate timing'", "Holger Rune", True),
    ("All is Fine: Arthur Fils Cleared to Play in Paris Despite Injury Scare", "Arthur Fils", True),
    ("Carlos Alcaraz's physiotherapist shares details of late-night recovery in Paris", "Carlos Alcaraz", False),
]
check("detektor ozljeda v3: 6 naslova iz revizije 08.11. (krivi igrač, fizioterapeut, Fils)",
      all(bool(_pn56.strict_injury_v3(t, n)) == e for t, n, e in _v3cases56),
      str([(n, _pn56.strict_injury_v3(t, n)) for t, n, e in _v3cases56]))
_rss56 = ("<rss><channel><item><title>Rune withdraws from Brussels due to injury</title>"
          "<pubDate>Sat, 07 Nov 2026 10:00:00 GMT</pubDate><source>X</source></item></channel></rss>").encode()
_g56 = _pn56.parse_feed(_rss56, "2026-11-08", name="Holger Rune")
check("vijesti: injury_n3 i SVI označeni naslovi (inj_items) se spremaju; v2 netaknut",
      _g56.get("injury_n3") == 1 and len(_g56.get("inj_items") or []) == 1 and _g56.get("inj_v") == 2)
_rd56 = open("agent/run_daily.py", encoding="utf-8").read()
check("dnevni run: nos-odluka PRIJE tiketa, nos-autsajder ide u build_ticket",
      _rd56.find("_no.primijeni(predictions") < _rd56.find("ticket = build_ticket(")
      and "nos_autsajderi=_nos_autsajderi" in _rd56)
check("dnevni run: modelova pouzdanost se vraća PRIJE upisa u bazu",
      _rd56.find("_no.vrati_model(predictions)") < _rd56.find("# 9. Spremi u Supabase"))
check("dnevni run: H2H i marža kvota idu u snapshot",
      '_cs["h2h"] = ' in _rd56 and '_cs["odds_margin_pct"]' in _rd56 and "Kvote bez marže" in _rd56)
check("config: prekidači NOS_ODLUKA_ON i NOS_AUTSAJDER_ON postoje",
      hasattr(_mc56, "NOS_ODLUKA_ON") and hasattr(_mc56, "NOS_AUTSAJDER_ON"))
check("rules_hash netaknut nakon nos-odluke (prompt nije diran)",
      _pr._model_stamp("hard")["rules_hash"] == _ERA_RULES_HASH)

# ==========================================================================
print("\n=== 57. Ekipna natjecanja potpuno van (13.12.2026 20:43, korisnikova odluka) ===")
from utils.helpers import is_team_event as _ite57
import agent.data_fetcher as _df57
import agent.player_context as _pc57
from config.model_config import ANALYSIS_LEVELS as _AL57
check("United Cup je ekipna razina i ne analizira se",
      _df57._get_tournament_level("United Cup", None) == "Davis Cup" and "Davis Cup" not in _AL57)
check("is_team_event: po imenu i po razini; obični turnir nije ekipni",
      _ite57("United Cup - Perth") and _ite57("", "Davis Cup")
      and not _ite57("Brisbane International", "ATP 250"))
check("TOUR_RANK_IDS više ne broji ekipna natjecanja (5)", 5 not in _pc57.TOUR_RANK_IDS)
_orig57 = _df57.get_past_matches_page


def _fake57(pid, page=1):
    return ([{"player1Id": 1, "player2Id": 2, "match_winner": 1, "date": "2026-11-20", "result": "6-4 6-4",
              "tournament": {"rankId": 5, "name": "Davis Cup Finals"}},
             {"player1Id": 1, "player2Id": 3, "match_winner": 3, "date": "2026-11-10", "result": "4-6 4-6",
              "tournament": {"rankId": 2, "name": "BNP Paribas Nordic Open - Stockholm"}}], False)


_df57.get_past_matches_page = _fake57
try:
    _f57 = _df57.get_recent_form("1", n=10)
finally:
    _df57.get_past_matches_page = _orig57
check("forma: Davis Cup meč se ne broji (ostaje samo Stockholm, poraz)",
      _f57["wins"] == 0 and _f57["losses"] == 1 and len(_f57["matches"]) == 1, str(_f57))
# 14.12.2026 10:27 (neovisni QA): odmor i opterećenje MORAJU vidjeti ekipni meč — Davis Cup umara
import agent.run_daily as _rd57
check("matches_all zadržava Davis Cup meč (2 meča, prvi 20.11.)",
      len(_f57.get("matches_all", [])) == 2 and _f57["matches_all"][0]["date"] == "2026-11-20")
check("odmor/opterećenje: zadnji meč je Davis Cup 20.11., ne Stockholm 10.11.",
      _rd57._last_match_date(_rd57._load_matches(_f57)) == "2026-11-20")
check("_load_matches: stari oblik bez matches_all pada natrag na matches",
      _rd57._load_matches({"matches": [{"date": "2026-01-01"}]}) == [{"date": "2026-01-01"}]
      and _rd57._load_matches({}) == [] and _rd57._load_matches(None) == [])
_rdsrc57 = open("agent/run_daily.py", encoding="utf-8").read()
check("run_daily: dani odmora, 7 dana i zadnji meč idu iz _load_matches (oba igrača)",
      '_rest_days(_last_match_date(_load_matches(p1_form))' in _rdsrc57
      and '_rest_days(_last_match_date(_load_matches(p2_form))' in _rdsrc57
      and '"sets_7d": _count_sets_last_n_days(_load_matches(p1_form), 7)' in _rdsrc57
      and '"sets_7d": _count_sets_last_n_days(_load_matches(p2_form), 7)' in _rdsrc57
      and '"last_match_date": _last_match_date(_load_matches(p2_form))' in _rdsrc57
      and '_count_matches_in_window(_load_matches(p1_form), 3, 9, _md)' in _rdsrc57
      and '_rest_days(_last_match_date(p1_form.get("matches"' not in _rdsrc57)
_fasrc57 = open("agent/feedback_analyzer.py", encoding="utf-8").read()
check("večernji rezultati traže meč među SVIM mečevima (matches_all)",
      'form.get("matches_all", form.get("matches", []))' in _fasrc57)
_tml57 = open("scripts/update_tml_form.py", encoding="utf-8").read()
check("TML forma 12 mj. preskače razinu D (Davis Cup)", 'tourney_level") or "") == "D"' in _tml57)
# 14.12.2026 09:32: ATP Finals je do danas tiho padao na "ATP 250" (zagadio K18b)
check("ATP Finals je vlastita razina (ne ATP 250); Next Gen ostaje kako je bio",
      _df57._get_tournament_level("Nitto ATP Finals - Turin", None) == "ATP Finals"
      and _df57._get_tournament_level("Next Gen ATP Finals - Jeddah", None) == "ATP 250"
      and "ATP Finals" in _AL57)

# ==========================================================================
print("\n=== 58. P1/P2 — zapis odigranog, povijest tiketa, dosljednost nosa (13.12.2026 20:53) ===")
from utils.helpers import (is_nos_autsajder as _isna58, is_no_selection as _ins58,
                           nos_autsajder_model_pick as _nmp58, pick_ledger as _pl58)
import database.supabase_client as _db58
import agent.nos_odluka as _no58
_kec58 = {"pick": "Miomir Kecmanovic", "player1": "Arthur Rinderknech", "player2": "Miomir Kecmanovic",
          "confidence": 40.9, "odds": 2.8,
          "risk_notes": "NOS-AUTSAJDER (nos-odluka-v1): Nose daje Miomir Kecmanovic 41%, cijena 36% (+5.2pp); "
                        "model je birao Arthur Rinderknech uz 64%."}
check("stara noga (bez pick_source) prepoznata kao nos-autsajder iz risk_notes", _isna58(_kec58))
check("nos-autsajder ispod 50% NIJE 'NO SELECTION' (Kecmanović 40,9)", not _ins58(_kec58))
check("modelov pick izvučen iz risk_notes", _nmp58(_kec58) == "Arthur Rinderknech (64%)", _nmp58(_kec58))
check("nova noga: pick_source + model_pick", _isna58({"pick": "B", "pick_source": "nos-autsajder", "model_pick": "A"})
      and _nmp58({"pick": "B", "pick_source": "nos-autsajder", "model_pick": "A"}) == "A")
check("modelov pick ispod 50% i dalje JEST 'NO SELECTION'", _ins58({"pick": "A", "confidence": 45}))
check("službeni popis pickova nosi oznaku nos-autsajdera", _pl58([_kec58])[0]["nos_autsajder"] is True)
# P2: protiv POTVRĐENOG picka nema nos-autsajdera
check("P2: ocjena +1 (POTVRDI) -> nos-autsajder NIJE dopušten", _no58.smije_autsajder(1.0)[0] is False)
check("P2: ocjena +0,5 i −2 -> dopušten (nos ostaje uključen)",
      _no58.smije_autsajder(0.5)[0] is True and _no58.smije_autsajder(-2.0)[0] is True)
_nosrc58 = open("agent/nos_odluka.py", encoding="utf-8").read()
check("P2: primijeni() provjerava smije_autsajder prije _autsajder",
      "smije_autsajder(s)" in _nosrc58 and '"pravilo_autsajdera": PRAVILO_AUTSAJDERA' in _nosrc58)
# P1: povijest nosa se ne gubi ponovnom analizom
_d58 = {"context_snapshot": {"nos_odluka": {"na_tiketu": None, "ocjena": 0.0}}}
_db58._cuvaj_povijest_nosa(_d58, {"nos_now": {"na_tiketu": "Miomir Kecmanovic", "bez_nosa_na_tiketu": False},
                                  "nos_hist": None})
check("P1: raniji zapis nosa ide u nos_odluka_povijest i čuva prvu oznaku tiketa",
      _d58["context_snapshot"].get("nos_na_tiketu_prvo") == "Miomir Kecmanovic"
      and len(_d58["context_snapshot"].get("nos_odluka_povijest") or []) == 1)
_d58b = {"context_snapshot": {"nos_odluka": {}}}
_db58._cuvaj_povijest_nosa(_d58b, {})
check("P1: bez ranijeg zapisa snimka ostaje ista", "nos_odluka_povijest" not in _d58b["context_snapshot"])
# P1: upis nogu prije migracije — prvo bez SAMO novih stupaca (player ID-evi ostaju)
_calls58 = []
_orig_ins58 = _db58._insert


def _fake_ins58(table, rows):
    _calls58.append([sorted(r.keys()) for r in rows])
    return [] if any("pick_source" in r for r in rows) else [{"ok": 1}]


_db58._insert = _fake_ins58
try:
    _ok58 = _db58.save_ticket_matches([{"ticket_id": "t", "pick": "A", "player1_id": "1",
                                        "pick_source": "model", "model_pick": "A"}])
finally:
    _db58._insert = _orig_ins58
check("P1: prije migracije noga se spremi bez pick_source/model_pick, ali S player1_id",
      _ok58 and len(_calls58) == 2 and "player1_id" in _calls58[1][0] and "pick_source" not in _calls58[1][0],
      str(_calls58))
_tbs58 = open("agent/ticket_builder.py", encoding="utf-8").read()
check("P1: noga tiketa nosi pick_source i model_pick",
      '"pick_source": "nos-autsajder" if pred.get("nos_autsajder") else "model"' in _tbs58
      and '"model_pick": pred.get("nos_model_pick") or pick' in _tbs58)
_rd58 = open("agent/run_daily.py", encoding="utf-8").read()
# B1.7 (14.12.2026 10:34, neovisni QA): ponovni run stari tiket više NE BRIŠE nego ga označi "zamijenjen"
check("B1.7: ponovni run zove supersede_ticket, a delete_ticket nigdje u dnevnom runu",
      'db.supersede_ticket(existing, "ponovni dnevni run istog dana")' in _rd58 and "delete_ticket(" not in _rd58)
_o58 = (_db58._update, _db58._insert, _db58._rest, _db58._select)
_log58 = []


def _fake_rest58(method, table, params=None, body=None, prefer=None):
    _log58.append((method, table))
    return []


_tk58 = {"id": "T1", "ticket_date": "2026-12-14", "status": "pending", "ticket_matches": [{"pick": "A"}]}
try:
    _db58._update = lambda t, d, f: [{"id": "T1", "status": "zamijenjen"}]
    _db58._insert = lambda t, rows: (_log58.append(("POST", t)) or [{"ok": 1}])
    _db58._rest = _fake_rest58
    _r1_58 = _db58.supersede_ticket(_tk58, "test")
    _del1_58 = [x for x in _log58 if x[0] == "DELETE"]
    _arh1_58 = ("POST", "tickets_povijest") in _log58
    _log58.clear()
    _db58._update = lambda t, d, f: []          # baza odbija status (migracija još nije pokrenuta)
    _r2_58 = _db58.supersede_ticket(_tk58, "test")
    _del2_58 = [x for x in _log58 if x[0] == "DELETE"]
    _sel58 = []

    def _fake_sel58(table, select="*", filters=None, order=None, limit=None):
        _sel58.append((table, dict(filters or {}), order))
        if table == "tickets" and (filters or {}).get("status") == "eq.zamijenjen":
            return [{"id": "Z"}]
        if table == "ticket_matches" and (filters or {}).get("result") == "eq.lost":
            return [{"ticket_id": "A", "pick": "x"}, {"ticket_id": "Z", "pick": "y"}]
        if table == "tickets":
            return [{"id": "T9", "ticket_date": "2026-12-14", "status": "pending"}]
        return []
    _db58._select = _fake_sel58
    _db58.get_tickets(limit=5)
    _db58.get_tickets(limit=5, status="pending")
    _db58.get_ticket_by_date("2026-12-14")
    _lost58 = _db58.get_lost_matches_needing_analysis()
finally:
    _db58._update, _db58._insert, _db58._rest, _db58._select = _o58
check("B1.7: uz migraciju stari tiket dobiva 'zamijenjen', NIŠTA se ne briše, kopija ide u povijest",
      _r1_58 == "zamijenjen" and not _del1_58 and _arh1_58, f"{_r1_58} {_del1_58} {_arh1_58}")
check("B1.7: bez migracije (baza odbija status) radi kao prije: arhiva pa brisanje",
      _r2_58 in ("arhiviran i obrisan", "obrisan") and ("DELETE", "tickets") in _del2_58, f"{_r2_58} {_del2_58}")
_tsel58 = [x for x in _sel58 if x[0] == "tickets"]
check("B1.7: get_tickets po zadanom preskače zamijenjene; izričiti status ostaje kakav jest",
      _tsel58[0][1].get("status") == "neq.zamijenjen" and _tsel58[1][1].get("status") == "eq.pending", str(_tsel58[:2]))
check("B1.7: get_ticket_by_date daje VAŽEĆI tiket (bez zamijenjenih, najnoviji)",
      _tsel58[2][1].get("status") == "neq.zamijenjen" and _tsel58[2][2] == "created_at.desc", str(_tsel58[2]))
check("B1.7: izgubljene noge zamijenjenog tiketa ne dobivaju plaćenu analizu gubitka",
      [l["ticket_id"] for l in _lost58] == ["A"], str(_lost58))
_sch58 = open("database/schema.sql", encoding="utf-8").read()
check("B1.7: migracija dodaje status 'zamijenjen' (CHECK se zamjenjuje)",
      "'analysis_only', 'zamijenjen'" in _sch58 and "DROP CONSTRAINT %I" in _sch58)
check("Listić i arhiva: službeni popis pickova nosi oznaku nos-autsajdera",
      '_tag += "  ·  🐽 NOS-AUTSAJDER (protiv modela)"' in open("pages/1_Dnevni_Listic.py", encoding="utf-8").read()
      and 'if e.get("nos_autsajder") else ""' in open("pages/2_Arhiva.py", encoding="utf-8").read())
import agent.player_context as _pc58
_sr58 = _pc58.season_record(
    [{"date": "2026-01-05", "p1": "1", "p2": "2", "w": "1", "rank": 2, "rid": 4, "team": True},   # United Cup
     {"date": "2026-01-03", "p1": "1", "p2": "4", "w": "1", "rank": 5, "rid": 4, "team": False},  # Davis Cup
     {"date": "2026-01-08", "p1": "1", "p2": "3", "w": "3", "rank": 2, "rid": 4, "team": False}], # Brisbane
    "1", "2026-01-20")
check("Sezona: United Cup (rankId 2) i Davis Cup ne ulaze ni u ATP ni u ukupni W-L",
      (_sr58["tour_w"], _sr58["tour_l"], _sr58["all_w"], _sr58["all_l"]) == (0, 1, 0, 1), str(_sr58))
_ls58 = open("pages/1_Dnevni_Listic.py", encoding="utf-8").read()
check("P1: gumb 'Delete ticket' arhivira prije brisanja",
      _ls58.find("db.archive_ticket(ticket") < _ls58.find('db.delete_ticket(str(ticket.get("id", "")))'))
check("P1: migracija u schema.sql (stupci + tickets_povijest)",
      "ADD COLUMN IF NOT EXISTS pick_source" in open("database/schema.sql", encoding="utf-8").read()
      and "CREATE TABLE IF NOT EXISTS tickets_povijest" in open("database/schema.sql", encoding="utf-8").read())

print("\n=== 59. Buđenje baze u dnevnom cronu kvota (14.12.2026 14:41, Supabase besplatni plan) ===")
import importlib.util as _ilu59
_sp59 = _ilu59.spec_from_file_location("_cmc59", "scripts/capture_market_close.py")
_cmc59 = _ilu59.module_from_spec(_sp59)
_sp59.loader.exec_module(_cmc59)
_calls59 = []
_o59 = (_cmc59.db._select, _cmc59.db._rest)
_cmc59.db._select = lambda *a, **k: _calls59.append(("select", a, k)) or [{"id": "x"}]
_cmc59.db._rest = lambda *a, **k: _calls59.append(("rest", a, k)) or []
_ok59 = _cmc59.probudi_bazu()
check("Buđenje: jedno ČITANJE jednog retka (tickets), nikakav upis",
      _ok59 is True and _calls59 == [("select", ("tickets",), {"select": "id", "limit": 1})], str(_calls59))


def _pukni59(*a, **k):
    raise RuntimeError("baza pauzirana")


_cmc59.db._select = _pukni59
check("Buđenje: greška baze ne ruši snimanje kvota (vrati False)", _cmc59.probudi_bazu() is False)
_cmc59.db._select, _cmc59.db._rest = _o59
_src59 = open("scripts/capture_market_close.py", encoding="utf-8").read()
_main59 = _src59[_src59.find("def main()"):]
check("Buđenje: zove se u main() PRIJE prvog ranog izlaza (izvan sezone nema turnira)",
      0 < _main59.find("probudi_bazu()") < _main59.find('if not os.getenv("ODDS_API_KEY")'))

print("\n" + "=" * 60)
if _fails:
    print(f"PALO: {len(_fails)}")
    for f in _fails:
        print(f"  - {f}")
    sys.exit(1)
print("SVI TESTOVI PROŠLI")
