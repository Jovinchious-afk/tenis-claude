"""
Ticket Builder: od liste predikcija gradi optimalni tiket.
Kriteriji: 4-6 mečeva, kombinirana kvota 6.0-40 (jedinstveno za sve podloge, 26.07.2026).
Claude Sonnet piše finalni write-up.
"""
import os
import re
import json
import itertools
import anthropic
from typing import Optional
from dotenv import load_dotenv
from config.model_config import TICKET_CONFIG, CLAUDE_MODELS, TOURNAMENT_LEVELS, DAILY_MATCH_LIMITS
from utils.helpers import (combined_odds, potential_win, today_zagreb, tomorrow_zagreb,
                          is_no_selection, MIN_PICK_CONFIDENCE, is_nos_autsajder, nos_autsajder_model_pick)

load_dotenv()

_client = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
    return _client


# Razine turnira koje se NE stavljaju na tiket (samo analiziramo radi modela)
# ── RAZINE KOJE NE IDU NA TIKET ────────────────────────────────────────────────
# Challenger i Qualifying su POLITICKA iskljucenost — korisnik ih nikad nije igrao
# niti ih namjerava igrati. ITF Futures dodan 19.09.2026 iz istog razloga; do tada je
# tiho padao na razinu "ATP 250" pa ga `_is_main_tour` nije hvatao.
#
# Davis Cup je druga vrsta iskljucenosti: NIJE politicka nego MJERNA. Analizira se i
# prikazuje, ali ne ulazi u kombinaciju dok se ne skupi uzorak. Puno obrazlozenje uz
# `DAVIS_CUP_ON_TICKETS` u `config/model_config.py`; ukratko, nedostaju mu odjednom
# povijest turnira (nas najjaci prediktor), konsenzus kladionica (jedini nalaz koji je
# prosao kapiju) i prosjek s turnira. Prekidac je JEDNO mjesto — ne diraj ovaj skup
# rucno, nego zastavicu u configu.
# IZVEDENO, NE PREPISANO (19.09.2026 14:07). Ovaj skup je do danas bio rucno nabrojan
# i identican popisu u `run_daily`. Kad je Davis Cup ujutro postao vlastita razina,
# dopunjen je ovaj a onaj nije — i dnevni run je ostao bez ijedne predikcije. Od sada
# obje kapije citaju `NEVER_ANALYZED_LEVELS` iz konfiguracije.
from config.model_config import (DAVIS_CUP_ON_TICKETS as _DC_ON,
                                 NEVER_ANALYZED_LEVELS as _NEVER)

_NON_TICKET_LEVELS = set(_NEVER)
if not _DC_ON:
    _NON_TICKET_LEVELS.add("Davis Cup")


def _is_main_tour(p) -> bool:
    """Challengers, ITF, Qualifying se nikad ne stavljaju na tiket niti u analysis-only."""
    m = p.get("match", {})
    level = m.get("level", "")
    low = level.lower()
    if any(kw in low for kw in ["challenger", "qualifying", "itf", "future"]):
        return False
    # 13.12.2026 20:43 — ISTA POLITIKA KAO `run_daily` (pouka "dvije kapije, jedna politika"): sve što
    # se nikad ne analizira (NEVER_ANALYZED_LEVELS, od danas i ekipna natjecanja: Davis Cup, United Cup
    # ...) ne prolazi ni ovdje. Do danas je Davis Cup NAMJERNO prolazio (19.09.2026) da se vidi u
    # analysis-only prikazu; korisnik ga je 13.12.2026 potpuno isključio.
    if level in _NEVER:
        return False
    #
    # OBRISANO 26.09.2026 17:04 — zastita koja je kvalifikacije prepoznavala iz RUNDE
    # (oznaka "Q1"/"Q2", ili "R128" izvan Grand Slama). Runda je od danas rucni unos
    # korisnika (vidi `ROUND_CHOICES` u `utils/helpers.py`), a kvalifikacije nikad ne
    # ulaze u analizu: screenshot-gate (od 11.08.2026) propusta samo parove koje je
    # korisnik uploadao, a on kvalifikacije nikad ne screenshota. Zastita je od tada
    # ionako bila mrtva — svaki analizirani mec nosi `has_screenshot_odds` i izlazio je
    # prije nje. Povijest (Bastad/Gstaad/Umag 16.07., Cincinnati 11.08.) u MODEL_CHANGELOG-u.
    return True


def _has_odds(p) -> bool:
    """Meč mora imati stvarnu kvotu (Odds API ili screenshot) — bez nje se nikad ne stavlja na tiket."""
    return bool(p.get("match", {}).get("odds_available"))


def _is_grass(p) -> bool:
    """True ako se par igra na travi."""
    return "grass" in (p.get("match", {}).get("surface", "") or "").lower()


def _is_clay(p) -> bool:
    """True ako se par igra na zemlji."""
    return "clay" in (p.get("match", {}).get("surface", "") or "").lower()


def _is_hard(p) -> bool:
    """True ako se par igra na hardu — uključuje 'Hard' i 'Indoor Hard' (isti model)."""
    return "hard" in (p.get("match", {}).get("surface", "") or "").lower()


def _surface_label(p) -> str:
    """Naziv podloge za ISPIS (grass/clay/hard/'?'), nikad za odluku.

    Dodano 07.08.2026 jer su dva ispisa u selekciji imala zaostale natpise iz doba kad je
    confidence floor vrijedio samo za travu i zemlju: skupni ispis je i na hard kartici
    pisao "Grass/clay disciplina", a value-override je hard pick nazivao "grass" (jedini
    izbor bio je `"clay" if _is_clay(p) else "grass"`). Ponašanje je oba puta bilo ispravno
    — krivo se samo zvalo, što zbunjuje pri čitanju logova s GitHub Actionsa."""
    if _is_clay(p):
        return "clay"
    if _is_grass(p):
        return "grass"
    if _is_hard(p):
        return "hard"
    return "?"


def _needs_conf_floor(p) -> bool:
    """Podloge s confidence floorom u selekciji: grass (22.06.) + clay (11.07.) + hard (18.07.).
    Clay dokaz: pickovi ispod 63% nisu ni ulazili u clay korpus, ali zona 66-70% pobjeđivala
    je 38% — floor + poštena kalibracija zajedno tjeraju coinflipove ispod 63.
    Hard (revizija 18.07., prije prvog hard picka): ista disciplina od 1. dana — deklarirani
    conf 63-70 na grass+clay korpusu (n=187) vraćao je 55-60%, optimizam ~+7pp."""
    return _is_grass(p) or _is_clay(p) or _is_hard(p)


# ── Hard selekcijska pravila (v1 18.07., UBLAŽENO 26.07.2026 uz korisnikovo odobrenje) ──
# v1 je 1.43-1.60 potpuno ZABRANIO a 1.61-1.90 ograničio na max 1 — izvedeno iz korpusa
# PRIJE clay revizije 11.07. (1.43-1.60: 53% WR, ROI -19.2%; 1.61-1.90: 48% WR, -16.5%).
# Ponovno mjerenje 26.07. na post-revizijskom clayu pokazalo je da je zona bila problem
# STAROG modela, ne kvote: s v13+ pravilima (conf floor, hot-hand, Fery veto) ista zona
# daje 1.43-1.60: 10W-4L +7.8% i 1.61-1.90: 9W-4L +21.9% (n=14/13, malen uzorak!).
# Zato zabrana ukinuta → jedna OPREZNA zona 1.43-1.90, max 1 hard pick po tiketu
# (isti oblik koji je na clayu isporučio 72% WR). Prompt pravilo 3 (double-confirmation
# za marginalne favorite) ostaje kao kvalitativna kočnica. Revalidirati s prvih ~30
# stvarnih hard pickova (okidač u run_daily).
# GS je podbacivao vs ATP 250 na obje podloge → na hard GS-u (US Open) prag je 65%.
# GRANICA POMAKNUTA 1.90 -> 1.60 (08.08.2026 11:35, uz korisnikovo odobrenje).
# Zona 1.43-1.90 tretirala je kao jednu cjelinu dvije suprotne polovice. Izmjereno na SVIM
# hard analizama s kvotom i ishodom, NEFILTRIRANO tiketom (n=84):
#     1.30-1.43   62,5% pogodak, treba 73,8%  ->  ROI -15,4%  (n=16)
#     1.43-1.60   57,9% pogodak, treba 66,7%  ->  ROI -13,4%  (n=19)
#     1.60-1.90   61,5% pogodak, treba 58,4%  ->  ROI  +6,5%  (n=26)   <- JEDINI pozitivan
#     1.90-2.30   33,3% pogodak                 ->  ROI -36,7%  (n=6)
# Ograničenje "max 1 po tiketu" tako je gušilo baš raspon koji nam jedini donosi novac, i
# uzrokovalo analysis-only 04.08. (nije bilo dovoljno parova IZVAN zone da se složi listić).
#
# VAŽNA NIJANSA da se ovo kasnije ne pročita krivo: zona i ostatak imaju praktički jednak
# postotak pogotka (60,4% naspram 61,1%, Fisher p=1,000). Razlika u ROI-u ne dolazi od toga
# što ondje bolje biramo, nego od toga što su ondje CIJENE poštenije — izvan zone plaćamo
# cijenu koja pretpostavlja točnost kakvu ne isporučujemo (60,9% naspram 62,6% potrebnih).
# Zato ovo NIJE dokaz da su srednje kvote "bolji pickovi", nego da su bolje plaćeni.
#
# Korisnikova uputa uz ovu izmjenu (08.08.2026): model ne smije izbjegavati veliku kvotu
# zato što je velika — traži se intrinzična vrijednost para, uz spremnost na 2.00+ kad
# podaci i sportska argumentacija to nose.
#
# ── POJAS 1,35-1,45 I ZONA 1,43-1,60 — STANJE 01.11.2026 13:38 (revizija 01.11., točka 4; samo komentar) ──
# Naši pickovi naspram devigirane cijene: 1,35-1,45 STARO -5,0pp (n=60), NOVO -7,4pp (n=41),
# spojeno -6,0 [-15,0, +3,1] -> po pragu zapisanom unaprijed NE predlaže se (interval prelazi 0);
# noge tiketa -11,3pp (n=26). Postojeća zona 1,43-1,60 (hard): STARO -10,5pp (n=83), NOVO 0,0pp
# (n=69) — u eri bccf4742 se nije ponovila. Povijest: tržište u 1,35-1,43 +3,7pp (nema rupe);
# naspram te baze naši 1,35-1,45 su -9,0 [-18,6, +0,5], a spojeni 1,35-1,65 -6,4 [-12,1, -0,8]
# (STARO -8,8, NOVO -2,8) — prag nije ispunjen, ali to NIJE "nema problema" (skeptik).
# Simulacija od 08.09.: "najviše 1 noga 1,35-1,45" uzima ~8% dana s tiketom, "bez nogu" 33%
# (očekivani povrat po cijeni je umnožak marži, pa simulacija ne može pokazati korist pojasa).
# Odluka čeka K5 (n >= 100, DI) i korisnika (P4).
_HARD_CAUTION_ZONE = (1.43, 1.60)   # uključivo — max 1 po tiketu (vidi _find_best_combination)
_HARD_CAUTION_ZONE_MAX = 1
_HARD_GS_MIN_CONF = 65.0

# Grass dead zone (dodano 2026-07-18, kasnije istog dana): ista 1.43-1.60 mrtva zona je
# NAJJAČE dokumentirana baš na grassu (n=33, 52% WR, ROI -20.3% dedupe) — jača evidencija
# nego što je uopće postojala za hard kad je dobio potpunu zabranu. Grass dosad nije imao
# NIKAKVU determinističku zaštitu (samo opći conf floor 63%) unatoč najviše dokaza od sve
# tri podloge — ista zabrana koju već ima hard, prenesena na dosljednost.
_GRASS_DEAD_ZONE = (1.43, 1.60)     # uključivo — nikad na tiket


# NAPOMENA: per-pick zabrana hard mrtve zone (_hard_bands_ok) UKINUTA 26.07.2026 —
# vidi komentar uz _HARD_CAUTION_ZONE. Ograničenje živi na razini KOMBINACIJE
# (_hard_caution_zone_count u _find_best_combination), ne pojedinačnog picka.
# Grass zabrana (_grass_bands_ok) namjerno OSTAJE — grass evidencija (n=33, -20.3%)
# nije ponovno mjerena jer je grass sezona završila; revalidirati prije iduće trave.


def _grass_bands_ok(p) -> bool:
    """Grass pick s kvotom u mrtvoj zoni 1.43-1.60 nikad ne ulazi na tiket (isto pravilo
    kao hard, ali s jačom evidencijom — grass ima najviše dokumentiranih pickova u zoni)."""
    if not _is_grass(p):
        return True
    o = _pick_odds(p)
    return not (_GRASS_DEAD_ZONE[0] <= o <= _GRASS_DEAD_ZONE[1])


def _hard_gs_conf_ok(p) -> bool:
    """Na hard Grand Slamu (US Open, BO5) pick treba >=65%.

    POTVRDJENO 06.09.2026 10:27, prag OSTAJE. Prvotno uveden preventivno bez hard podataka;
    sada izmjeren na svim Grand Slamovima (n=133):

        conf >= 65 (prolazi danas)   n=40 | stvarno 75,0% | trziste 80,0% | edge  -5,0pp
        conf 63-65 (danas ispada)    n=32 | stvarno 56,2% | trziste 66,6% | edge -10,3pp
        conf < 63                    n=61 | stvarno 75,4% | trziste 64,1% | edge +11,3pp

    Pojas 63-65 je NAJGORA skupina na Grand Slamu, pa ga prag ispravno izbacuje. Spustanje
    praga na 63 (o cemu se raspravljalo 06.09.) bilo bi POGRESNO — pustilo bi unutra bas
    tu skupinu. Ta se preporuka povlaci prije implementacije.

    OTVORENO PITANJE koje ovaj prag NE rjesava: skupina ispod 63 nosi +11,3pp i nikad ne
    dolazi do tiketa jer je opci prag 63. Vidi kandidat K1 u DECISION_INPUTS.
    """
    if not _is_hard(p):
        return True
    level = p.get("match", {}).get("level", "")
    if "Grand Slam" not in level:
        return True
    return (p.get("confidence") or 0) >= _HARD_GS_MIN_CONF


# Clay GS prag (dodano 2026-07-18, kasnije istog dana): dokaz da GS podbacuje vs ATP 250
# je zapravo NAĐEN na clayu (Roland Garros 54% vs ne-GS 67%, revizija 2026-07-11), ne na
# grassu (Wimbledon 61% == ne-GS 61%, identično — nema efekta). Hard je ovaj prag dobio
# preventivno bez ikakvih hard podataka; ovdje se primjenjuje tamo gdje dokaz stvarno stoji.
_CLAY_GS_MIN_CONF = 65.0


def _clay_gs_conf_ok(p) -> bool:
    """Na clay Grand Slamu (Roland Garros, BO5) pick treba >=65% — GS je dokazano podbacivao."""
    if not _is_clay(p):
        return True
    level = p.get("match", {}).get("level", "")
    if "Grand Slam" not in level:
        return True
    return (p.get("confidence") or 0) >= _CLAY_GS_MIN_CONF


def _opponent_beat_us(p) -> bool:
    """Fery zastavica — VIŠE NIJE VETO, od 30.08.2026 12:37 samo promatračka oznaka.

    ŠTO JE BILO: od 18.07.2026 pick protiv igrača koji nas je 2+ puta srušio u ISTOM
    turniru zadnjih 14 dana nije smio na tiket. Povod je bio Arthur Fery, koji je u tri
    tjedna srušio šest naših pickova jer je model svaki dan iznova fade-ao istog vrućeg
    igrača. Prag 2 (umjesto 1) odabran je rasuđivanjem isti dan: "1 poraz je normalna
    varijanca, 2 poraza je obrazac". PRAVILO NIKAD NIJE BILO IZMJERENO.

    ŠTO KAŽE MJERENJE (30.08.2026, 310 riješenih analiza, sve podloge, naspram DEVIGIRANE
    cijene; skupine su tiket-kandidati s conf >= 63, n=246):

        protivnik nas nije rušio       n=187 | stvarno 60,4% | tržište 63,3% | edge  -2,9pp
        srušio nas TOČNO 1x            n= 44 | stvarno 56,8% | tržište 66,9% | edge -10,1pp
        srušio nas 2+ puta             n= 15 | stvarno 93,3% | tržište 70,2% | edge +23,1pp
                                                                              P=0,050

    Skupina koju je veto blokirao je NAJBOLJA skupina u cijelom korpusu — 14 od 15.
    Skupina koju veto nije dirao ("srušio nas jednom") je među najgorima.

    PREŽIVLJAVA KONTROLE:
      - cijena: unutar istog raspona devigirane cijene (53-85%) kontrola bez povijesti
        poraza daje -2,8pp (n=153) naspram +23,1pp; svi kratki favoriti (devig >= 68%)
        daju -8,8pp (n=60)
      - runda: rane runde +24,5pp (n=5), kasne +22,4pp (n=10) — dakle NIJE efekt runde,
        a usporedba je posebno jaka jer kasne runde bez povijesti poraza idu -14,7pp (n=36)
      - split-half po datumu: 100% (n=7) pa 87,5% (n=8)
      - definicija pravila: predznak je isti u sve četiri varijante koje sam probao
            isti turnir 14 dana:  "1 poraz" -10,1pp (n=44) | "2+" +23,1pp (n=15)
            bilo gdje 14 dana:              -10,9pp (n=54) |     +6,6pp (n=29)
            bilo gdje 30 dana:               -7,9pp (n=56) |     +7,3pp (n=36)
            bilo gdje cijela sezona:         -5,5pp (n=59) |     +6,4pp (n=39)

    MEHANIZAM: igrač koji je na jednom turniru srušio dva naša picka duboko je u naletu
    iznad vlastite razine. Naš sljedeći pick protiv njega tada je stvarno jak igrač
    (kvote 1,11-1,75, tržište mu daje 70%) i nalet završi. To je hot-hand fade koji radi
    ZA nas — a pravilo ga je zabranjivalo. Isti obrazac kao nalaz od 26.08.2026: naša
    pravila opreza sustavno uklanjaju naše najbolje pickove, ne najgore.

    ZAŠTO UKIDANJE, A NE PRAG 3: na pragu 3 bi od 246 kandidata bila blokirana svega 2.
    To je ukidanje pravila pod drugim imenom; iskrenije je reći da pravilo ne valja.

    ŠTO NIJE UČINJENO: podaci sugeriraju OBRNUTO pravilo (vetirati kad nas je protivnik
    srušio TOČNO jednom, -10,1pp), ali P=0,10-0,16 i rezalo bi 18% kandidata. Premalo
    dokaza za novo pravilo — zapisano kao hipoteza u DECISION_INPUTS, nije u kodu.

    ZA PONOVNU PROVJERU nakon US Opena: n=15 je malen, P je točno na granici, a 12 od 15
    slučajeva dolazi iz Cincinnatija i Montreala. Verzije preko turnira (n=29-39) daju
    manji efekt (+6,4 do +7,3pp), pa je prava veličina vjerojatno bliža tome nego +23pp.
    Ako se na 30+ slučajeva skupina "2+ poraza" spusti ispod tržišta, veto se vraća.

    Funkcija OSTAJE jer se zastavice i dalje računaju u run_daily i korisne su za
    mjerenje — samo se više ne koristi u `_selection_ok`.

    PREMJERENO 26.09.2026 20:28 (revizija) — obje strane:
      * "2+ poraza" i dalje ide ZA nas: isti turnir 14 dana +18,2pp (n=26), izvan uzorka
        od 30.08. +28,3pp (n=5). Ukidanje veta je bilo ispravno.
      * OBRNUTO pravilo ("srusio nas TOCNO jednom", stavka 4e u BACKLOG-u) SE NE
        POTVRDJUJE: izvan uzorka od 30.08. -1,9 / +3,2 / -8,7 / -0,2pp u cetiri definicije
        (n=23-40), predznak nedosljedan; prag je bio -8pp uz n>=80. ZATVORENO.
      * Korisnikova ideja 2 ("tablica promasaja po igracu": -2pp za igraca koji nas je
        cesto izdao kao pick) izmjerena na tri nacina i PALA — vidi
        `utils.helpers.player_dossier`, koji tu povijest samo PRIKAZUJE na Dnevnom listicu.
    """
    m = p.get("match", {})
    pick = (p.get("pick") or "").lower()
    if not pick:
        return False
    p1 = (m.get("player1") or "").lower()
    # protivnik = igrač kojeg NISMO pickali
    if pick in p1 or p1 in pick:
        return bool(m.get("p2_beat_us"))
    return bool(m.get("p1_beat_us"))


# NAPOMENA: deterministički hot-hand veto po BROJU pobjeda u turniru je UKINUT na
# korisnikov zahtjev 2026-07-18. Razlog (korisnik ispravno uočio): do četvrtfinala SVI
# igrači imaju 2+ pobjede (R32→R16→QF), do finala 4 — prag "2+ pobjede" bi okinuo veto na
# svaki meč završnice i onemogućio tiket. Broj pobjeda mjeri krivu stvar (napredovanje ≠
# iznenađenje). Hot-hand oprez sada živi CILJANO u promptu (HARD RULES v1 pravilo 1: samo
# pravi UPSET nalet niže rangiranog igrača).
# DOPUNA 30.08.2026 12:37: time je ukinut i posljednji deterministički hot-hand veto —
# Fery-veto (`_opponent_beat_us`) izmjeren je i pokazao se okrenutim naopako, pa je i on
# izbačen iz selekcije. Deterministički hot-hand zaštite više NEMA nigdje u kodu; oprez
# u potpunosti živi u promptu (HARD RULES v1 pravilo 1). To je namjerno: obje mjere koje
# smo isprobali (broj pobjeda 18.07., broj poraza koje nam je nanio 30.08.) mjerile su
# krivu stvar, svaka na svoj način.


def _both_declining_ok(p) -> bool:
    """BOTH-PLAYERS-DECLINING CAP otvrdnuto u kod (18.07., korisnikova preporuka C).
    Pravilo je postojalo samo u promptu (grass rule 7, clay rule 3: 'cap confidence at 60%
    regardless of ELO, surface record, or other factors') — deterministički backstop je
    stroži i pouzdaniji: ako su OBA igrača izgubila SVA 3 zadnja meča (0/3 — vidi
    run_daily._is_declining za prag-korekciju 20.07.2026), pick se isključuje iz selekcije
    u potpunosti (60% < 63% tiketni prag, pa svejedno ne bi prošao — ovo samo jamči da ne
    prođe zbog eventualno preoptimistične procjene). PRAG NIJE isti kao u promptu — kod
    traži strogo 0/3 (dokazan slučaj, Butvilas-Huesler), prompt i dalje savjetuje oprez i
    kod 1/3-vs-1/3 (Claudeova vlastita procjena, ne tvrdi izbačaj). Univerzalno, sve podloge
    — logika je surface-neutralna (dva neizvjesna igrača = neizvjestan meč, bez obzira na
    podlogu), i hard pravila to već eksplicitno traže ('surface-independent, MUST be enforced
    from day one'), samo tekst pravila dosad nije bio napisan za hard."""
    m = p.get("match", {})
    return not (m.get("p1_declining") and m.get("p2_declining"))


def _clay_fatigue_ok(p) -> bool:
    """Clay REST & FATIGUE DIFFERENTIAL (rule 4) otvrdnuto u kod (18.07., korisnikova
    preporuka C). CLAY-ONLY — obrazloženje pravila je izričito vezano uz clay ('rallies are
    the longest in tennis'), nema dokumentiranog dokaza za grass/hard, pa se NE prenosi
    (za razliku od both-declining pravila gore, koje je surface-neutralno). Ako je NAŠ pick
    odigrao 2+ meča zadnjih 7 dana I ima 2+ manje dana odmora od protivnika
    (p1/p2_fatigue_disadvantage, postavlja run_daily): efektivni confidence pada 4pp (6pp u
    Bo5) — ako tako umanjen confidence padne ispod 63% tiketnog praga, pick se isključuje."""
    if not _is_clay(p):
        return True
    m = p.get("match", {})
    pick = (p.get("pick") or "").lower()
    if not pick:
        return True
    p1 = (m.get("player1") or "").lower()
    is_p1_pick = pick in p1 or p1 in pick
    fatigued = m.get("p1_fatigue_disadvantage") if is_p1_pick else m.get("p2_fatigue_disadvantage")
    if not fatigued:
        return True
    conf = p.get("confidence") or 0
    penalty = 6.0 if "Grand Slam" in (m.get("level") or "") else 4.0
    # 08.09.2026 12:07: bilo hardkodirano 63.0, a docstring je govorio "tiketni prag".
    # Prag je tog dana spusten na 60, pa je konstanta postala tiha nedosljednost — sada
    # se cita iz konfiguracije i prati je automatski. Clay-only, hard se ovim ne dira.
    return (conf - penalty) >= TICKET_CONFIG["min_confidence"]


def _conf_floor_ok(p) -> bool:
    """Pick ispod 50% pouzdanosti ne ulazi ni u jednu kandidatsku listu (29.08.2026 13:05).

    Model tvrdi da igrac na kojeg se kladimo VJEROJATNIJE GUBI — to nije oprezan pick,
    nego proturjecje. Za PRAVI tiket ovo nista ne mijenja (prag je ionako 63%, na Grand
    Slamu 65%); jedini stvarni ucinak je hipotetski "kad bih bas morao" tiket, koji je
    bez ovoga smio posegnuti ispod 50 jer se ondje conf floor namjerno ne primjenjuje.
    Puno obrazlozenje i mjerenja: utils/helpers.py, blok iznad MIN_PICK_CONFIDENCE.
    """
    return not is_no_selection({"confidence": (p.get("confidence")
                                               if isinstance(p, dict) else None)})


def _scouting_ok(p) -> bool:
    """VETO UKINUT 06.09.2026 10:27 — funkcija sada UVIJEK propusta. Kazna -4pp ostaje.

    Veto je uveden 30.08.2026 na 18 Med-Low pickova (-38,7pp, P=0,001). US Open je bio
    prva nezavisna provjera i okrenuo predznak:

        stari uzorak (do 29.08.)  n=18  -38,7pp | ostali +0,6pp | REL  -39,3pp
        NOVI (US Open)            n=11  +10,7pp | ostali +4,1pp | REL   +6,6pp
        sve zajedno               n=29  -19,9pp | ostali +1,6pp | REL  -21,5pp

    ZASTO VETO PADA, A KAZNA OSTAJE: zbirni ucinak je i dalje jasno negativan (-21,5pp),
    ali ga u cijelosti nosi jedan uzorak od 18 meceva, a drugi ga uzorak opovrgava. Veto
    je najjaci moguci zahvat — potpuno brisanje picka — i za njega n=29 s okrenutim
    predznakom nije dovoljno. Kazna od -4pp je razmjerna: spusta tipican pick sa 64 na 60
    i pusta stvarno jak pick (68+) da prezivi. Ako se pokaze da ni ona ne stoji, pada i ona.

    PRAG ZA PONOVNO UVODJENJE VETA: 50+ Med-Low pickova i zbirni ucinak ispod -20pp
    U OBA razdoblja odvojeno. Prije toga se ne dira.

    Funkcija se NE brise jer je zove `_selection_ok` i pokrivena je testovima; vraca
    True bezuvjetno, sto je namjerno i dokumentirano.
    """
    return True


def _scouting_ok_LEGACY(p) -> bool:
    """Stara logika, zadrzana samo kao zapis onoga sto je veto radio (06.09.2026)."""
    pen = (p.get("measured_penalties") or {}).get("applied") or []
    return not any(a.get("rule") == "scouting_med_low" for a in pen)


def _leg_time(m: dict) -> str:
    """Sat meca za `ticket_matches.match_time` — 'HH:MM' po zagrebackom vremenu, ili prazno.

    HITNI POPRAVAK 26.09.2026 20:50. Stupac je VARCHAR(20). Do 25.09. API-jev `timeGame`
    bio je UVIJEK prazan (0 od 570 nogu ikad je imalo sat), pa se ovdje upisivao prazan
    string. Od 26.09. API u isto polje vraca puni ISO trenutak ("2026-09-26T08:30:00.000Z",
    24 znaka). PostgREST takav upis odbije, `save_ticket_matches` padne i u fallbacku — i
    jutrosnji PRAVI tiket (Hurkacz, Vacherot, Marozsan @4,56) spremljen je BEZ IJEDNE NOGE,
    pa se nikad ne bi razrijesio. Bez popravka bi se to ponavljalo svaki dan.
    Prednost ima sat sa screenshota (`start_utc`, izvor istine od 04.08.), pa API-jev.
    Nikad ne vraca vise od 20 znakova."""
    import datetime as _dt
    from utils.helpers import ZAGREB_TZ
    for key in ("start_utc", "time"):
        v = str(m.get(key) or "").strip()
        if not v:
            continue
        try:
            d = _dt.datetime.fromisoformat(v.replace("Z", "+00:00"))
            if d.tzinfo is None:
                d = d.replace(tzinfo=_dt.timezone.utc)
            return d.astimezone(ZAGREB_TZ).strftime("%H:%M")
        except ValueError:
            if len(v) <= 20:
                return v
    return ""


def _selection_ok(p) -> bool:
    """Zajednički mandatory filter za sve kandidatske liste tiketa."""
    return (_is_main_tour(p) and _has_odds(p) and _conf_floor_ok(p) and _scouting_ok(p)
            and _grass_bands_ok(p)
            and _hard_gs_conf_ok(p) and _clay_gs_conf_ok(p)
            # `not _opponent_beat_us(p)` MAKNUT 30.08.2026 12:37 — izmjereno da je veto
            # rezao našu najbolju skupinu (93,3%, n=15, +23,1pp). Vidi `_opponent_beat_us`.
            and _both_declining_ok(p) and _clay_fatigue_ok(p))


def _select_combo(predictions: list, cfg: dict, nos_autsajderi: list = None):
    """Izbor kombinacije BEZ Claudeova pregleda i sažetka -> (best_combo ili None, candidates).

    IZDVOJENO iz `build_ticket` 08.11.2026 12:37 (nos-odluka, korisnikova odluka 08.11.2026) da se ista
    logika može pozvati i za usporedbu "što bi tiket bio bez nosa" (`run_daily`, bez plaćenih poziva).
    Tijelo je premješteno bez izmjene; novo je samo `nos_autsajderi` na kraju (`_nos_autsajder_u_tiket`).
    """
    # ── Selekcijska disciplina (SVE podloge) + value-override ───────────────
    # Naslov je do 07.08.2026 glasio "Grass + clay" — zaostatak iz doba prije 18.07., kad je
    # floor prosiren i na hard. `_needs_conf_floor` pokriva sve tri podloge.
    # Osnovno: pick prolazi samo ako je modelov VLASTITI confidence >= 63%.
    # Grass: filtrira coinflipove (n=73, lipanj 2026: grass <63% pobjeđivali ~40%).
    # Clay (revizija 2026-07-11): prošireno s grassa — ista strukturna bolest, gora
    # kalibracija (66-70% zona pobjeđivala 38%, prosjek conf 69% vs stvarnih 53%).
    #
    # IZNIMKA (value-override, dodano 2026-07-05): naša filozofija je VALUE, ne lov na
    # niske kvote. Standout value oklada (model se JAKO ne slaže s tržištem) smije proći
    # i ispod floora: confidence >= 58% I edge >= 12pp, ali najviše 2 takve (top po edge-u).
    # Value = usporedba s tržištem, pa je edge legitimna upotreba kvote — različito od
    # "biranja niske kvote". Ovo omogućuje povremeni opravdani 15-25 listić.
    # Od 11.07. edge se računa iz fair_odds = 100/confidence (predictor normalizacija),
    # pa je override konzistentan: prolaze samo kvote 2.0+ uz pošten confidence 58-62.
    # OTVORENO PITANJE ZA REVIZIJU (izmjereno 07.08.2026 na Montrealu, n=62 razriješeno,
    # bazna stopa 61,3%): sve tri neovisne provjere pokazuju da ovaj prag bira LOŠIJI kraj
    # vlastite raspodjele.
    #   - pickovi koje je cap spustio ISPOD praga:      11W-1L   (Fisher p=0,020)
    #   - sve ispod praga, bez obzira na cap:           13W-4L  = 76,5%  (n=17)
    #   - na tiketu 56,0%  naspram  izvan tiketa 64,9%  (p=0,597, nije značajno)
    #   - korelacija pouzdanost <-> ishod:              r = -0,207 (p=0,101)
    # Po razredima: 60-62% -> 75,0% (n=16), 63-64% -> 59,3%, 65-69% -> 50,0% (n=18, ROI -34,7%).
    # Samo prvi red prolazi prag značajnosti, ali sva četiri reza gledaju u isti smjer.
    # NIJE MIJENJANO: n=62 je premalo za pomicanje praga na kojem stoji cijela selekcija, a
    # promjena bi istovremeno poništila pripisivanje za sve ostale izmjene u tijeku.
    # Ponoviti izračun na Cincinnatiju prije bilo kakve odluke.
    #
    # PONOVLJENO 26.08.2026 14:01 na traženom uzorku (hard, težine v18, n=178) — i to na
    # DEVIGIRANOJ SuperSport cijeni (imamo obje strane; prosječna marža 5,13%), pa se broj
    # više ne miješa s razinom kvote:
    #     conf >= 63 (ide na tiket)   77/127 = 60,6%   naspram cijene  -4,7pp   ROI -12,6%
    #     conf <  63 (bacamo)         31/ 51 = 60,8%   naspram cijene  +2,3pp   ROI  -0,9%
    #     conf >= 65                  28/ 48 = 58,3%   naspram cijene -12,0pp  (z=-1,86)
    # parcijalni r(pouzdanost, pogodak | devigirana cijena) = -0,074 (n=178).
    # Dakle: prag ne odvaja bolje od lošijeg — sustavno propušta pickove koji su LOŠIJI od
    # onoga što odbacuje. To je treće neovisno mjerenje istog (17.08. Brier gori od
    # konstante; 22.08. hrpa na jednoj vrijednosti; sada parcijalna korelacija).
    # I DALJE NIJE MIJENJANO — prag je nosiva greda selekcije, a zamjena (filtri po kvaliteti
    # nedavnih protivnika / dobi / rundi) mjerena je IN-SAMPLE i tek treba potvrdu na US Openu.
    # Vidi MODEL_CHANGELOG 26.08.2026 14:01, točke 4 i 10.
    # PROVJERENO 08.11.2026 17:27 (revizija 08.11., Dodatak 2): pickovi 60–62,9 naspram 63+ u istom pojasu
    # kvote −9,0pp od 05.10. do 07.11. (n=105) i −2,6pp od 30.08. -> prag 63 OSTAJE. Od 09.11. prag čita
    # pouzdanost NAKON nosa (`agent/nos_odluka.py`, ±6).
    conf_floor = cfg["min_confidence"]            # 63 od 04.10.2026 19:22 (60 od 08.09. do 04.10.)
    VALUE_MIN_CONF = 58.0
    VALUE_MIN_EDGE = 12.0
    VALUE_MAX_PICKS = 2

    floor_below = [p for p in predictions
                   if _needs_conf_floor(p) and (p.get("confidence") or 0) < conf_floor]
    value_candidates = [p for p in floor_below
                        if (p.get("confidence") or 0) >= VALUE_MIN_CONF
                        and _pick_edge(p) >= VALUE_MIN_EDGE
                        and _selection_ok(p)]
    value_candidates.sort(key=lambda p: _pick_edge(p), reverse=True)
    value_keep = {id(p) for p in value_candidates[:VALUE_MAX_PICKS]}

    def _passes_floor(p) -> bool:
        return (not _needs_conf_floor(p)
                or (p.get("confidence") or 0) >= conf_floor
                or id(p) in value_keep)

    dropped_by_floor = [p for p in predictions if not _passes_floor(p)]
    predictions = [p for p in predictions if _passes_floor(p)]
    n_dropped = len(dropped_by_floor)
    if n_dropped:
        from collections import Counter
        _by_surf = Counter(_surface_label(p) for p in dropped_by_floor)
        _detail = ", ".join(f"{k} {v}" for k, v in sorted(_by_surf.items()))
        print(f"  Selekcijska disciplina: izbačeno {n_dropped} pickova ispod {conf_floor}% "
              f"(modelov confidence, ne kvota) — {_detail}.")
    for p in value_candidates[:VALUE_MAX_PICKS]:
        surf = _surface_label(p)
        print(f"  Value-override ({surf}): {p.get('pick','')} conf={p.get('confidence',0):.0f}% "
              f"edge={_pick_edge(p):.1f}pp — zadržan ispod floora zbog izraženog value-a.")

    def _eligible(p, conf_threshold, allow_challengers=False):
        level = p.get("match", {}).get("level", "")
        if not allow_challengers and level in _NON_TICKET_LEVELS:
            return False
        return not p.get("skip_reason") and (p.get("confidence") or 0) >= conf_threshold

    # Kaskadni fallback: 63% → 58% → 55% — Challengeri nikad
    thresholds = [
        cfg["min_confidence"],         # faza 1: 63%
        cfg["fallback_confidence"],    # faza 2: 58%
        cfg["last_resort_confidence"], # faza 3: 55%
    ]

    candidates = []
    for conf_threshold in thresholds:
        candidates = [p for p in predictions
                      if not p.get("skip_reason")
                      and (p.get("confidence") or 0) >= conf_threshold
                      and _selection_ok(p)]
        if len(candidates) >= cfg["min_matches"]:
            if conf_threshold < cfg["min_confidence"]:
                print(f"Fallback: using conf >= {conf_threshold}% (no Challengers)")
            break

    # Zadnji resort: svi main-tour bez obzira na conf, ali NIKAD Challenger
    if len(candidates) < cfg["min_matches"]:
        candidates = [p for p in predictions
                      if not p.get("skip_reason") and _selection_ok(p)]
        candidates.sort(key=lambda p: (p.get("confidence") or 0), reverse=True)
        candidates = candidates[:cfg["max_matches"]]
        print(f"Last resort: top {len(candidates)} main-tour picks by confidence")

    # Edge override: picks with confidence 55-62% but edge >= 8pp enter the pool
    # These are the "intuition/underdog" picks the market is undervaluing
    edge_overrides = []
    for p in predictions:
        if p.get("skip_reason"):
            continue
        conf = p.get("confidence") or 0
        if 55 <= conf < 63:
            fair = p.get("fair_odds") or 0
            bookmaker = _pick_odds(p)
            if fair > 0 and bookmaker > 0:
                edge = (1.0 / fair - 1.0 / bookmaker) * 100
                if edge >= 8.0:
                    if _selection_ok(p):
                        edge_overrides.append(p)
                        print(f"  Edge override: {p.get('pick','')} conf={conf}% edge={edge:.1f}pp")

    # Merge: add overrides not already in candidates
    candidate_ids = {id(p) for p in candidates}
    for p in edge_overrides:
        if id(p) not in candidate_ids:
            candidates.append(p)

    # Sort by score potential: value pick > high confidence > tournament level
    #
    # OVO SORTIRANJE JE INERTNO (utvrdjeno 13.09.2026 10:44) — ne bira nista:
    #   1. `_apply_daily_limits` odmah ispod ponovno sortira svaku grupu po pouzdanosti
    #      i rezanje radi po TOM poretku, ne po ovom.
    #   2. `_find_best_combination` prolazi `itertools.combinations` preko SVIH kandidata,
    #      pa redoslijed ulaza ne mijenja pobjednicku kombinaciju — samo koja se od dvije
    #      JEDNAKO bodovane nadje prva.
    # Ostavljeno jer je bezopasno i ispis je citljiviji, ali nitko ne smije zakljucivati
    # da "tiket preferira value pickove" na temelju ove linije. Jedini zivi mehanizam je
    # `edge_bonus` u `_score_combo` — vidi opsezan komentar ondje.
    candidates.sort(key=lambda p: (
        _is_value_pick(p),
        (p.get("confidence") or 0),
        TOURNAMENT_LEVELS.get(p.get("match", {}).get("level", "ATP 250"), 45)
    ), reverse=True)

    candidates = _apply_daily_limits(candidates)
    cfg = _apply_surface_overrides(cfg, candidates)
    best_combo = _find_best_combination(candidates, cfg)

    if not best_combo:
        # Kaskadni fallback za odds: smanji min_conf i traži par s višom kvotom
        # koji će gurnuti kombiniranu kvotu u raspon 6-20
        print("Standardni raspon nije dostignut — tražim riskantnije pickove s višom kvotom.")
        all_valid = [p for p in predictions
                     if not p.get("skip_reason") and _selection_ok(p)]
        all_valid.sort(key=lambda p: _pick_odds(p), reverse=True)  # najviše kvote prvo
        combined_pool = candidates + [p for p in all_valid if p not in candidates]
        best_combo = _find_best_combination(combined_pool, cfg)
        if best_combo:
            print("Tiket složen s riskantijim pickovima — prihvaćamo veći rizik.")

    # NOS-AUTSAJDER (08.11.2026 12:37, korisnikova odluka 08.11.2026): najviše JEDNA noga na autsajdera kad
    # ga nos predloži (`agent/nos_odluka._autsajder`). Ide i na dane kad favoriti sami ne slože kvotu 4+.
    if nos_autsajderi:
        best_combo = _nos_autsajder_u_tiket(best_combo, candidates, nos_autsajderi, cfg)
    return best_combo, candidates


def _match_key(p) -> frozenset:
    m = p.get("match", {}) or {}
    return frozenset([str(m.get("player1") or "").lower(), str(m.get("player2") or "").lower()])


def _combo_rules_ok(combo, cfg: dict) -> bool:
    """Ista tvrda pravila kao u `_find_best_combination` (broj nogu, raspon kvote, zone)."""
    if not (cfg["min_matches"] <= len(combo) <= cfg["max_matches"]):
        return False
    if any(_pick_odds(p) < 1.06 for p in combo):
        return False
    odds = combined_odds([_pick_odds(p) for p in combo])
    if odds < cfg["min_combined_odds"] or odds > cfg["max_combined_odds"]:
        return False
    if len({_match_key(p) for p in combo}) < len(combo):
        return False
    return (_clay_dead_zone_count(combo) <= _CLAY_DEAD_ZONE_MAX
            and _hard_caution_zone_count(combo) <= _HARD_CAUTION_ZONE_MAX)


def _nos_autsajder_u_tiket(best_combo, candidates: list, dogs: list, cfg: dict):
    """Ubaci NAJVIŠE JEDNOG nos-autsajdera (08.11.2026 12:37, korisnikova odluka 08.11.2026).

    Bira kandidata s najvećom Noseovom prednošću naspram cijene. Pravila:
      - meč tog autsajdera je već na tiketu (naš pick) -> nos preuzima odluku: noga se OKREĆE;
      - inače autsajder zamjenjuje NAJSLABIJU nogu (broj nogu ostaje isti);
      - ako to ne stane u raspon kvote / broj nogu, dodaje se kao nova noga;
      - nema tiketa (favoriti sami ne slože 4+) -> najbolja kombinacija favorita + taj autsajder.
    Sve kombinacije moraju proći ista tvrda pravila (`_combo_rules_ok`). Ništa ne stane -> tiket ostaje."""
    dogs = [d for d in (dogs or []) if _is_main_tour(d) and _has_odds(d)
            and (d.get("match", {}) or {}).get("level", "") not in _NON_TICKET_LEVELS]   # npr. Davis Cup
    if not dogs:
        return best_combo
    dog = max(dogs, key=lambda d: d.get("nos_prednost_pp") or 0)
    key = _match_key(dog)
    if best_combo:
        base = [p for p in best_combo if _match_key(p) != key]
        if len(base) < len(best_combo):
            trials = [base + [dog]]
        else:
            weakest = min(base, key=lambda p: (p.get("confidence") or 0))
            trials = [[p for p in base if p is not weakest] + [dog], base + [dog]]
        for t in trials:
            if _combo_rules_ok(t, cfg):
                print(f"  NOS-AUTSAJDER na tiketu: {dog.get('pick')} @ {_pick_odds(dog):.2f} "
                      f"(Nose +{dog.get('nos_prednost_pp', 0):.1f}pp; model je birao {dog.get('nos_model_pick')})")
                return t
        print(f"  NOS-AUTSAJDER {dog.get('pick')} @ {_pick_odds(dog):.2f} nije stao u pravila tiketa — tiket ostaje.")
        return best_combo
    pool = [p for p in candidates if _match_key(p) != key and not p.get("nos_autsajder")]
    best, best_score = None, None
    for n in range(cfg["max_matches"] - 1, cfg["min_matches"] - 2, -1):
        if n < 1 or n > len(pool):
            continue
        for c in itertools.combinations(pool, n):
            t = list(c) + [dog]
            if not _combo_rules_ok(t, cfg):
                continue
            s = _score_combo(tuple(t))
            if best_score is None or s > best_score:
                best, best_score = t, s
    if best:
        print(f"  NOS-AUTSAJDER složio tiket koji favoriti sami nisu mogli: {dog.get('pick')} @ {_pick_odds(dog):.2f} "
              f"+ {len(best) - 1} favorita")
    return best


def predlozi_bez_pregleda(predictions: list):
    """Kombinacija koju bi pravila izabrala (bez Claudeova pregleda, bez sažetka, bez ispisa) —
    za usporedbu "tiket bez nosa" u `run_daily`. Ne mijenja predikcije."""
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        combo, _ = _select_combo(list(predictions), dict(TICKET_CONFIG))
    return combo


def build_ticket(predictions: list, weights: dict, min_odds_override: float = None,
                 nos_autsajderi: list = None) -> Optional[dict]:
    """
    Ulaz: lista predikcija iz predictor.analyze_match()
    Izlaz: optimalni tiket dict s matches, odds, summary

    Strategija (quality-first):
    - Primarni kriterij: statistička kvaliteta (confidence + value)
    - Sekundarni: combined odds mora biti 6-20 (nije cilj, samo filter)
    - Challengeri se ne stavljaju na tiket
    - Kaskadni fallback — uvijek generiraj tiket, nikad ne odustaj
    - od 08.11.2026: `nos_autsajderi` (najviše jedna noga, `_nos_autsajder_u_tiket`)
    """
    cfg = dict(TICKET_CONFIG)
    if min_odds_override is not None:
        cfg["min_combined_odds"] = min_odds_override
    best_combo, candidates = _select_combo(predictions, cfg, nos_autsajderi)

    if not best_combo:
        print("Nema dovoljno mečeva sa stvarnim kvotama za valjan tiket.")
        return None

    # Final holistic review by Claude Sonnet before ticket is confirmed
    rejected_candidates = [p for p in candidates if p not in best_combo]
    _proposed = list(best_combo)
    best_combo = _review_ticket(best_combo, rejected_candidates, cfg)
    # 08.11.2026 (nos-odluka, korisnikova odluka "nos mora dobiti moć odluke"): recenzent ne smije maknuti
    # nogu koju je nos odlučio igrati na autsajdera — ako je makne, ostaje predloženi tiket.
    if any(p.get("nos_autsajder") for p in _proposed) and not any(p.get("nos_autsajder") for p in best_combo):
        print("  Recenzent je maknuo NOS-AUTSAJDERA — nos ima pravo odluke (08.11.2026), ostaje predloženi tiket.")
        best_combo = _proposed

    total_odds = combined_odds([_pick_odds(p) for p in best_combo])
    pot_win = potential_win(cfg["stake"], total_odds)

    ticket_matches = []
    for pred in best_combo:
        m = pred.get("match", {})
        pick = pred.get("pick", "")
        ticket_matches.append({
            "player1": m.get("player1", ""),
            "player2": m.get("player2", ""),
            "pick": pick,
            "odds": _pick_odds(pred),
            "match_date": m.get("date", ""),
            "match_time": _leg_time(m),
            "tournament": m.get("tournament", ""),
            "tournament_level": m.get("level", ""),
            "surface": m.get("surface", ""),
            "round": m.get("round", ""),
            "confidence": pred.get("confidence", 0),
            "fair_odds": pred.get("fair_odds"),
            "value_bet": pred.get("value", False),
            "risk_level": pred.get("risk_level", "srednji"),
            "risk_notes": pred.get("risk_notes", ""),
            "handicap_option": pred.get("handicap_option"),
            "key_factors": pred.get("key_factors", []),
            "external_match_id": m.get("external_id", ""),
            # API player ID-evi (A1, 26.07.2026): evening update ih koristi za razrješavanje
            # rezultata i kad turnir nestane iz fixtures feeda (slučaj Bublik-Halys 25.07.).
            "player1_id": str(m.get("player1_id") or "") or None,
            "player2_id": str(m.get("player2_id") or "") or None,
            # Trziste U TRENUTKU OKLADE (15.08.2026 10:12). Namjerno se sprema OVDJE, a ne
            # samo u analyzed_matches: ondje se redak istog meca prepisuje kad se par
            # analizira i sutradan, pa bi se izgubila cijena po kojoj je oklada STVARNO
            # odigrana. `ticket_matches` se nikad ne prepisuje. Bez ovoga bi se mjerilo
            # predvidja li EV od sutra ishod jucerasnje oklade — sto nije isto pitanje.
            # Stupac je OPCIONALAN (vidi _OPTIONAL_TM_COLS): ako ne postoji, upis prolazi
            # bez njega i sve ostalo radi normalno.
            "market_snapshot": ({"p": m.get("market_p"), "p_sharp": m.get("market_p_sharp"),
                                 "ev_p1": m.get("market_ev_p1"), "ev_p2": m.get("market_ev_p2"),
                                 "gap_pp": m.get("market_gap_pp"),
                                 "n_books": m.get("market_n_books"),
                                 "overround": m.get("market_overround")}
                                if m.get("market_p") is not None else None),
            # P1 — ŠTO SMO STVARNO IGRALI I ZAŠTO (13.12.2026 20:48, korisnikov najveći prioritet u zimskoj
            # reviziji): noga sama kaže čija je. "model" = modelov pick; "nos-autsajder" = nos je igrao
            # PROTIVNIKA modelova picka (analyzed_matches.predicted_winner i dalje čuva modelov pick, jer se
            # tako mjeri model). Bez ovoga su Kecmanović i Jodar u bazi izgledali kao "predicted winner
            # Rinderknech/Shelton" uz okladu na protivnika. Stupci su opcionalni do migracije
            # (`_NEW_TM_COLS_2026_12` u supabase_client).
            "pick_source": "nos-autsajder" if pred.get("nos_autsajder") else "model",
            "model_pick": pred.get("nos_model_pick") or pick,
            "result": "pending",
        })

    summary = _generate_ticket_summary(ticket_matches, total_odds, pot_win, weights)

    return {
        "total_odds": round(total_odds, 4),
        "potential_win": pot_win,
        "stake": cfg["stake"],
        "matches_count": len(ticket_matches),
        "ticket_summary": summary,
        "reviewer_decision": _last_reviewer_notes.get("decision", ""),
        "reviewer_changes": _last_reviewer_notes.get("changes", ""),
        "reviewer_warning": _last_reviewer_notes.get("warning", ""),
        "status": "pending",
        "matches": ticket_matches,
    }


def _apply_surface_overrides(cfg: dict, candidates: list) -> dict:
    """Primijeni surface-specifične ticket limite kad su SVI kandidati na istoj podlozi.
    OD 26.07.2026 je SURFACE_TICKET_OVERRIDES prazan (sve podloge dijele istu strukturu:
    4-6 parova, kombinirana 6.0-40), pa ova funkcija efektivno vraća cfg nepromijenjen.
    Zadržana je namjerno kao mehanizam za slučaj da se surface-specifični limiti vrate."""
    from config.model_config import SURFACE_TICKET_OVERRIDES
    if not candidates:
        return cfg
    for surface, overrides in SURFACE_TICKET_OVERRIDES.items():
        if all(surface in (p.get("match", {}).get("surface", "") or "").lower()
               for p in candidates):
            cfg = {**cfg, **overrides}
            print(f"  Surface override ({surface}): kombinirana kvota "
                  f"{cfg['min_combined_odds']}-{cfg['max_combined_odds']}, "
                  f"max {cfg['max_matches']} parova.")
            break
    return cfg


# Mrtva zona kvota na clayu: 1.50-1.90 pobjeđivala 3/11 (27%) u clay korpusu
# (na grassu ista zona 20%). Marginalni favoriti bez informacijskog edga.
# Gornja granica edga koji se boduje. Razdvojena po cijeni picka 02.08.2026 — vidi
# obrazloženje u _score_combo. Favoriti zadržavaju stari, strogi prag.
_EDGE_CAP = 20.0            # pickovi ispod _UNDERDOG_MIN_ODDS (favoriti)
_UNDERDOG_EDGE_CAP = 28.0   # pickovi na _UNDERDOG_MIN_ODDS i više (pravi underdogovi)
# 28, NE 30 (korigirano 02.08.2026 na korisnikovu primjedbu). Prvo je bilo 30 kako bi
# prošao Collignon @2.79 (28.2pp, dobio) — ali provjera je pokazala da razlika 28 vs 30
# dira TOČNO DVA picka u cijeloj sezoni: taj Collignon (W) i Vacherot @2.78 (void).
# Pomicanje praga zbog jednog povoljnog slučaja je upravo obrazac koji ovim paketom
# ispravljamo kod modela — ne smijemo ga sami raditi. Asimetrija je bitna: granica
# postoji jer smo POVIJESNO PRECJENJIVALI value, pa je popuštanje rizičan smjer i traži
# pozitivan dokaz, kojeg za 30 nema.
# Isti igrač ilustrira zašto strože stoji: Collignon @2.82 uz conf 71 (35.5pp) IZGUBIO,
# a @2.79 uz conf 64 (28.2pp) dobio — dva dana razmaka. Problem nije bio igrač nego
# razina uvjerenja, pa granica treba držati uvjerenje na uzdi.
# OGRADA (zapisana ranije): od 36 pickova >=2.00 u sezoni, 23 su GRASS, 12 clay i samo
# 1 HARD (Tabilo @2.00). Za visoke kvote na hardu nemamo dokaza — revalidirati.
# ZATVORENO 06.09.2026 11:20 — PREMJERENO, ISHOD NEUTRALAN. Hard pickova >=2,00 sada ima
# 25 (bilo 1):
#     hard >= 2,00      n=25 | stvarno 44,0% | trziste 43,7% | edge  +0,3pp | P=0,980
#     hard 1,75-2,00    n=45 | stvarno 55,6% | trziste 52,5% | edge  +3,1pp
#     clay >= 2,00      n= 7 | edge +14,2pp    |   grass >= 2,00   n=3 | edge -5,5pp
# Split-half je bucan (-17,7pp pa +16,9pp) ali se ponistava. Dakle: visoke kvote na hardu
# nisu ni katastrofa koje smo se bojali ni prilika — tocno su na cijeni. Granica 2.00
# ostaje gdje jest jer nema dokaza ni za pomicanje gore ni dolje.
_UNDERDOG_MIN_ODDS = 2.00

_CLAY_DEAD_ZONE = (1.50, 1.90)
_CLAY_DEAD_ZONE_MAX = 1  # max toliko clay pickova iz mrtve zone po tiketu


def _clay_dead_zone_count(combo) -> int:
    return sum(1 for p in combo
               if _is_clay(p) and _CLAY_DEAD_ZONE[0] <= _pick_odds(p) < _CLAY_DEAD_ZONE[1])


def _hard_caution_zone_count(combo) -> int:
    """Hard oprezna zona **1,43-1,60** — max 1 po tiketu.

    ISPRAVAK OPISA 31.08.2026 18:31: ovaj docstring je od 26.07.2026 tvrdio "1.43-1.90",
    a funkcija je oduvijek racunala po `_HARD_CAUTION_ZONE = (1.43, 1.60)`. Ponasanje je
    bilo ispravno, opis nije. Nista se u logici NE mijenja ovom izmjenom.

    Povijest: do 26.07.2026 je zona 1,43-1,60 bila potpuno zabranjena na hardu; tada je
    ublazena na "najvise jedan takav pick po tiketu" (vidi komentar uz `_HARD_CAUTION_ZONE`).

    OTVORENA NEDOSLJEDNOST — prompt i kod ne pokrivaju isti raspon (31.08.2026 18:31):
    hard pravilo 3 u promptu govori o zoni **1,43-1,90** i izricito tvrdi da "the ticket
    builder allows at most ONE hard pick from the 1.43-1.90 zone per ticket". To NIJE tocno:
    kod pokriva 1,43-1,60, pa pickovi u 1,60-1,90 dobivaju oprez iz prompta ali nemaju
    nikakav deterministicki backstop. Mjerenje od 30.08.2026 sugerira da je uzi raspon
    ispravniji (1,60-1,80 daje +1,5pp, dakle uredan pojas), pa se usklađuje TEKST PROMPTA,
    ne kod. Odgodjeno jer izmjena prompta mijenja `rules_hash` usred Grand Slama —
    korisnikova odluka 31.08.2026: raditi poslije US Opena.
    """
    return sum(1 for p in combo
               if _is_hard(p) and _HARD_CAUTION_ZONE[0] <= _pick_odds(p) <= _HARD_CAUTION_ZONE[1])


def _find_best_combination(candidates: list, cfg: dict) -> Optional[list]:
    """
    Quality-first scoring using joint probability as primary metric.
    Formula:
      score = joint_probability × 100
            + edge_bonus × 1.5        (edge >= 3pp, proportional, cap 10/pick)
            + high_conf_count × 2     (confidence >= 72%)
            + consensus_bonus         (0 od 18.10.2026; od 08.09. bilo +4 po picku uz gap >= +1pp)
            - weakest_pick_penalty    (max(0, 63 - min_conf) × 0.6, oslabljeno 08.09.2026)
            - extra_pick_penalty      ((n_picks - min_matches) × 3)
    Combined odds range is a hard filter, not a target.
    Clay disciplina: max 1 clay pick u mrtvoj zoni kvota 1.50-1.90 po kombinaciji.
    """
    min_n = cfg["min_matches"]
    max_n = cfg["max_matches"]
    min_odds = cfg["min_combined_odds"]
    max_odds = cfg["max_combined_odds"]

    best = None
    best_score = -1

    for n in range(max_n, min_n - 1, -1):
        if n > len(candidates):
            continue
        for combo in itertools.combinations(candidates, n):
            if any(_pick_odds(p) < 1.06 for p in combo):
                continue

            odds = combined_odds([_pick_odds(p) for p in combo])
            if odds < min_odds or odds > max_odds:
                continue

            if _clay_dead_zone_count(combo) > _CLAY_DEAD_ZONE_MAX:
                continue

            if _hard_caution_zone_count(combo) > _HARD_CAUTION_ZONE_MAX:
                continue

            score = _score_combo(combo)
            if score > best_score:
                best_score = score
                best = list(combo)

    return best


# ── ZASTO KONSENZUS NE IDE U PROMPT (odluka 08.09.2026 12:07) ───────────────────
# Korisnik je predlozio dodati odjeljak "market research" u dnevnu analizu, koji bi modelu
# pokazao kvote drugih kladionica. ODBIJENO, i to iz MJERENOG razloga, ne nacelnog:
#
#     konsenzus podupire pick, BEZ naseg praga    n=61  ROI +11,3%
#     isto, ali uz conf >= 63                     n=37  ROI  -2,2%
#     isto, ali uz conf >= 65                     n=30  ROI  -7,7%
#
# Signal radi SAMO dok je odvojen od nase procjene. Ako model u promptu vidi konsenzus,
# njegov confidence postaje djelomicno odjek trzista — a onda bonus ispod zbraja ISTU
# informaciju dvaput i unistavamo jedinu stvar koja danas radi.
#
# Trziste vec JEST u promptu, ali kao `Market check (NOT an input)` — provjera razilazenja,
# ne ulaz u procjenu. To je korisnikovo pravilo od pocetka i ima mjereno pokrice (kad smo
# bili 10pp+ iznad trzista: 2W-6L, ROI -52,5%). Vidi `predictor._market_line`.
#
# AKO SE OVO IKAD PONOVNO OTVORI: uvjet je da se prvo izmjeri predvidja li modelov
# confidence ista NAKON sto vidi konsenzus. Ako postane odjek cijene, oba mehanizma
# (i bonus i njegova procjena) mjere isto i selekcija se urusava u pracenje trzista.
# ── KRETANJE KVOTA: ISKOPANO DO KRAJA I ODBACENO (13.09.2026 12:50) ─────────────
#
# Korisnik je zatrazio da se provjeri nosi li informaciju NACIN na koji se kvota mijenja
# kroz sate — ne samo neto pomak nego i broj pomaka, kolebljivost, i obrazac "spusti se pa
# se digne", i to po SVAKOJ kladionici posebno. Provjereno je sve navedeno.
#
# STO IMAMO: 30.350 redaka, 50 kladionica, 192 dogadjaja, 15.08.-11.09.2026.
# 6.028 serija po (dogadjaj, kladionica) s 3+ snimke; 90% ih se barem jednom pomakne.
# Podaci su dakle bogati — nalaz nije posljedica manjka podataka.
#
# NASPRAM OSTATKA NAKON POCETNE CIJENE (n=108 dogadjaja s ishodom):
#     neto pomak         r = -0,092  P = 0,371
#     broj pomaka        r = -0,029  P = 0,757
#     kolebljivost       r = -0,051  P = 0,625
#     najveci izlet      r = -0,101  P = 0,321
#     udio preokreta     r = +0,169  P = 0,081   <- najblizi, i dalje nista
#
# PO KLADIONICI (predvidja li BAS NJEZIN pomak ishod, min 25 meceva):
#     48 kladionica s dovoljnim uzorkom
#     s P < 0,05:  NULA        (slucajno bi se ocekivalo 2,4)
# Dobili smo MANJE naizgled znacajnih rezultata nego sto bi cisti sum dao. Ukljucujuci
# sharp kladionice — smarkets je najbolji s r=+0,127 P=0,230.
#
# PO POJASU NASE KVOTE: sest testova, jedan je ispao P=0,03 (nasa strana 68%+, r=-0,382,
# n=33). NIJE nalaz: uz sest testova jedan ispod 0,05 ocekivan je u ~26% slucajeva, a
# predznak je naopak — tvrdio bi da prolazimo LOSIJE kad se cijena pomakne prema nasem
# igracu. Nema mehanizma koji to objasnjava.
#
# RANIJE ISTOG DANA vec je odbaceno i jednostavnije citanje: zavrsna cijena nije bolja od
# pocetne ni na podskupu gdje snimka doista dosegne zatvaranje (n=67, <2,5h prije pocetka,
# Brier 0,2021 -> 0,2044).
#
# ZAKLJUCAK: jedino sto iz trzista koristimo — i jedino sto radi — je JEDNOKRATNI
# konsenzus u trenutku slaganja tiketa, dakle bonus ispod. Kretanje NE ulazi nikamo.
# `capture_market_close.py` ostaje jer podaci kostaju malo i sluze mjerenju
# zatvarajuce cijene, koje zivi u zasebnoj skripti — NE ovdje.
# NAPOMENA ZA BUDUCE UREDJIVANJE: postoji test koji trazi da se kratica za tu mjeru
# (tri slova, pocinje na C) NIKAD ne pojavi u ovoj datoteci, jer je to bio nacin da se
# selekcija drzi odvojenom od mjerenja zatvarajuce cijene. Ako taj test pukne zbog
# komentara, popravlja se KOMENTAR, ne test.
#
# NE PONAVLJATI bez novog razloga. Ovo je treci put da se trziste kopa i treci put da
# ostane samo konsenzus.
#
# ── DRUGI IZVOR KVOTA: ODGODJENO, i to uz priznanje da je prijedlog bio prejak ──
# Predlozeno je dodati drugi izvor kvota uz The Odds API, jer konsenzusni bonus (jedini
# nalaz koji je prosao kapiju) visi o jednom izvoru. Argument je bio OTPORNOST NA KVAR,
# ne novi signal — i to je nakon gornjeg mjerenja jos slabiji nego sto je zvucao: ako 50
# kladionica kroz mjesec dana ne nose nista osim jednokratnog konsenzusa, pedeset prva iz
# drugog izvora vjerojatno nece ni ona.
# Korisnik je 13.09.2026 odlucio da se ZASAD NE RADI. Otvoriti samo ako Odds API stvarno
# zaigra (pad pokrivenosti, kvota, ili gasenje) — tada je to hitan popravak, ne poboljsanje.
# ── KONSENZUS 40+ KLADIONICA naspram SuperSporta (uvedeno 08.09.2026 12:07) ──────
# NAJJACI SIGNAL PRONADJEN U PROJEKTU DOSAD i prvi koji je prosao dvostupanjsku kapiju
# iz DECISION_INPUTS (nadjen na Cincinnatiju, potvrdjen na US Openu, oba neovisno).
#
# Sto se mjeri: `market_p` je vjerojatnost NASEG player1 po konsenzusu ~47 kladionica
# (agent/market.py `find_for_pair` ju vec poravnava na naseg player1 — provjereno
# 08.09.2026, poravnanje je ispravno). Devigirana SuperSport cijena je nasa `p_mkt`.
# Razlika `gap = konsenzus(pick) - SuperSport(pick)`, u postotnim bodovima, pozitivna
# kad ostatak trzista drzi nas pick JACIM nego kladionica kod koje igramo.
#
# MJERENJE (n=169 analiza s konsenzusom, 15.08.-08.09.2026, ravan ulog 50):
#     gap >= +1pp   n= 61 | pogodak 83,6% | edge naspram cijene +10,5pp | ROI +11,3%
#     gap <  +1pp   n=108 | pogodak 62,0% | edge                 -2,0pp | ROI  -9,2%
#   bootstrap 95% CI za edge skupine gap>=+1: [+0,93pp, +19,20pp] — NE prelazi nulu
#   permutacijski test na razliku edgea: P = 0,036
#   kontrola cijene (isti pojas kvote, gap>=+1 naspram ostalih):
#       1,00-1,25  +8,3pp | 1,25-1,45 +10,6pp | 1,45-1,75 +15,3pp | 1,75+ +44,9pp
#     -> zbirno +21,6pp UZ kontrolu, dakle nije "gap znaci favorit"
#   podjela po datumu: +11,5% (do 31.08.) i +11,1% (od 31.08.) — stabilno
#   po turniru: US Open +11,8% (n=47), Cincinnati +9,5% (n=14) — replicira se
#   pokrivenost: 100% analiza od 30.08.2026 (prije toga 38%, ranije 0%)
#
# OGRADE, zapisane namjerno:
#   1. MONOTONOST NIJE CISTA. Pojas gap <= -1pp ide +6,8pp (n=21), a -1..-0,3 ide
#      -10,9pp. Da je mehanizam cist, ocekivali bismo ravnomjeran uspon. Nije ga.
#   2. n=61 u pozitivnoj skupini je malo, a prag +1pp sam sam odabrao gledajuci
#      podatke. Osjetljivost na prag: +0,5pp -> +6,1% | +1,0 -> +11,3% | +1,25 ->
#      +17,4% | +1,5 -> +8,7% | +2,0 -> +7,8%. Svi pozitivni, ali vrh je bucan.
#   3. NA TIKETU JOS NIJE DOKAZAN. Simulacija 3-6 parova uz uvjet gap>=+1 daje samo
#      3-4 dana s dovoljno kandidata (0W). To NIJE dokaz da ne radi — uzorak je
#      premalen za bilo kakav zakljucak u bilo kojem smjeru.
# Zato ovo NIJE tvrdi filtar nego BONUS U BODOVANJU: medju kombinacijama koje ionako
# prolaze sva pravila, prednost imaju one koje trziste podupire. Ako se do kraja
# listopada 2026 skupi 60+ pickova uz gap>=+1 i skupina ostane iznad +5pp edgea,
# razmotriti podizanje u tvrdi uvjet. Ako padne ispod nule — maknuti bonus.
# ── STANJE 26.09.2026 20:28 (revizija, revizije/2026-09-26/) ─────────────────────
# POKRIVENOST: The Odds API nema kljuceve za ATP 250 (provjereno besplatnim `/sports`
# pozivom: pokriveni su samo GS, Masters i odabrani 500-ci — Peking, Washington, Hamburg,
# Halle, Queen's, Barcelona, Munchen, Dubai, Doha). Zato od 13.09.2026 NIJEDAN mec nije
# imao konsenzus i ovaj bonus nije okinuo nijednom (od uvodjenja 08.09. samo 2 picka s
# konsenzusom). Signal i dalje stoji: gap >= +1pp -> 82,5% naspram 73,3% (+9,2pp, n=63).
# Prag za odluku (60+ pickova do kraja listopada) se ovim tempom NECE doseci — iducih
# prilika ima samo na Pekingu, Shanghaiu i Parizu. `run_daily` od danas GLASNO ispisuje
# svaki turnir bez konsenzusa. Drugi izvor konsenzusa za ATP 250 je u BACKLOG-u (L4).
#
# KANDIDATI IZ REVIZIJE 26.09. — U REGISTRU, NISU U KODU (kapija od 06.09.2026):
#   K17  pick s High scouting profilom       -12,4pp (n=52), isti predznak u oba razdoblja
#   K18  hard ATP 250 (+ Davis Cup)           -11,2pp (n=63), nije samo R16/QF (-11,3 bez njih)
#   K19  povratak nakon pauze >= 21/42 dana   trziste -1,9 / -3,3pp, 4/4 godine negativno
# Mjeri ih `scripts/measure_candidates.py` s pragovima iz DECISION_INPUTS.
#
# ODBACENO 26.09. (ne ugradjivati u bodovanje bez novih podataka):
#   - "Historical Match-Up Context" (slicni povijesni slucajevi), CETVRTI backtest po
#     korisnikovoj specifikaciji: walk-forward r izmedju -0,07 i +0,05; oracle r~0; na
#     5.143 ATP meceva slicnost dodaje r=+0,04 povrh samog pojasa cijene. Uz 12 slicnih
#     slucajeva 95% interval je +-27pp — prikaz bi izgledao kao signal, a bio bi sum.
#   - tablica promasaja po igracu (ideja 2), povijest poraza na turniru (ideja 3),
#     kretanje kvota (cetvrti put), vrijeme, 276 interakcija (0 prezivi korekciju).
_CONSENSUS_GAP_MIN = 1.0     # postotnih bodova
_CONSENSUS_GAP_BONUS = 0.0   # UGASEN 18.10.2026 12:37 (korisnik, opcija 3a); do tada 4.0 — vidi ispod
_CONSENSUS_GAP_BONUS_DO_18_10 = 4.0   # stara vrijednost, cuva se za ponovni test (ne citati u kodu)
# Komentar ispod je namjerno ISPOD konstanti (18.10.2026 09:40): test trazi da prag "do kraja
# listopada 2026" stoji neposredno iznad `_CONSENSUS_GAP_MIN`, pa se novi zapisi dodaju ovdje.
# ── STANJE 18.10.2026 (09:37, ispravljeno 10:08 po skeptiku; revizija 18.10., tocka 8) ──
# NIJE POTVRDJEN, ALI NI OBOREN: od 08.09. gap >= +1pp n=40, edge -0,4pp ±13,9 (prije
# +10,5 naspram -2,1; sada -0,4 naspram +0,1). measure_candidates kaze PAO (n>=30 i <0), ali
# tekst iznad veze odluku uz kraj listopada i 60 pickova -> kriterij NIJE nedvosmislen, pa
# bonus NIJE maknut. Izbor je korisnikov: maknuti odmah (ne kosta nista — bonus ionako ne
# okida) ili odluciti 31.10. (n=16 / -5,9pp iz r_kvote.py je druga mjera i podskup — ne broji
# se kao druga provjera.) Provedba (_CONSENSUS_GAP_BONUS 4 -> 0) ceka "provedi".
# UZ TO: Odds API kljuc je od ~15.10. DEAKTIVIRAN (401 DEACTIVATED_KEY nakon otkazivanja
# placenog plana) — od 16.10. analize idu s `market_source = screenshot`. Novi kljuc
# besplatnog plana -> GitHub Secrets ODDS_API_KEY i .env (korisnikov korak).
# 18.10.2026 09:37: K17 PAO (od 27.09. +13,7pp, n=43; prije -11,7pp — razine scoutinga
# okrecu predznak) -> kazna -3pp se NE uvodi; nikad nije bila u kodu. K18 se puni od 19.10.
# (Bruxelles, Lyon, Almaty), K19 ceka (4 + 11).
# 18.10.2026 10:08 (skeptik): spojeno STARO+NOVO High -0,3pp (n=96); +13,7 nose Peking
# (+24,5, n=16) i Hangzhou (+28,8, n=5). Svih 5 razina okrece predznak — i postojeca kazna
# Med-Low (-4pp, predictor) je ista nestabilna obitelj (NOVO n=6, +11,2), ni potvrdjena ni oborena.
# ── BONUS UGASEN 18.10.2026 12:37 (korisnikova odluka 3a, revizija 18.10. drugi dio) ──────
# STO: `_CONSENSUS_GAP_BONUS` 4.0 -> 0.0. Kod (`_consensus_gap_pp`, zbrajanje u `_score_combo`)
# ostaje netaknut, pa je povratak JEDNA konstanta (`_CONSENSUS_GAP_BONUS_DO_18_10`).
# ZASTO: nalaz s Cincinnatija/US Opena (+10,5pp, n=61) se na novim podacima nije ponovio — od
# 08.09. gap >= +1pp n=40, edge -0,4pp ±13,9 (ostali +0,1pp). Teret dokaza je na pravilu koje
# mijenja izbor, a ono ga vise nema. Zapisani kriterij od 08.09. ("ako padne ispod nule — maknuti
# bonus") ispunjen je po slovu `measure_candidates.py` (n>=30 i edge < 0).
# UCINAK: nula na danasnjem rasporedu — Odds API ne pokriva ATP 250 (Bruxelles, Lyon, Almaty). U
# simulaciji od 08.09. (b_tiketi_sim.py, priblizan bazen; ispravak 18.10.2026 15:06 — prag po
# datumu, 60 do 04.10.) bonus je promijenio kombinaciju u 3 od 9 dana (29.09., 01.10., 06.10. —
# Masters/500 s konsenzusom) i gurao je prema DULJIM tiketima (prosjek 3,8 noge s bonusom, 3,4 bez);
# ocekivani povrat -18,4% s bonusom naspram -17,1% bez. Anegdota i mehanika, ne dokaz.
# STO OSTAJE: konsenzus se i dalje dohvaca, biljezi (`market_p`, `market_gap_pp`, snapshot) i mjeri
# (`measure_candidates.py`, KONS). Ponovni test samo s pragom zapisanim UNAPRIJED: npr. 60+ novih
# pickova s gap >= +1pp ili drugi izvor konsenzusa za ATP 250 (BACKLOG). Zapis: MODEL_CHANGELOG
# 18.10.2026.
# ── K18 I K10 OKINUTI, NISU UVEDENI (25.10.2026 11:21, revizija 25.10., tocka 6) ────────────
# K18 (najvise jedna hard ATP 250 noga po tiketu): prvih 30 od 27.09. po (datum, vrijeme analize)
# -5,3pp -> po slovu praga OKINUT (uz druge poretke -5,9 / -8,4; svih 88 -6,8). ALI 74 od 88 su
# Lyon/Bruxelles/Almaty (19.-25.10.); bez njih +14,5pp (n=14); noge tiketa iz 250-ica +8,6pp
# (n=21); povijest: trziste na hard 250 nema rupu (+0,1pp, n=2.311); pravilo bi od 27.09.
# blokiralo 4 od 13 tiketa, medju njima jedini dobitni (skeptik). K10 (bonus po pojasu) formalno
# ispunjen vec 18.10., oblik se nije ponovio (dulje kvote losije). Preporuka: NE uvoditi; odluka
# korisnika (kao KONS 18.10.). Ovdje se NISTA ne mijenja dok korisnik ne kaze "provedi".
# ── KONS: ROK 31.10. PROSAO; ODDS API POKRIVA I BASEL I BEC (01.11.2026 13:38, revizija 01.11.) ──
# Rok iz zapisa od 08.09. ("do kraja listopada 60+ pickova uz gap >= +1pp i edge > +5pp") je
# prosao: n=57, edge -0,4pp -> bonus ostaje 0 (ugasen 18.10.). Ispravak tvrdnje iz 26.09. da Odds
# API pokriva samo GS, Masters i odabrane 500-ice: pokriva i Basel (`tennis_atp_swiss_indoors`) i
# Bec (`tennis_atp_vienna_open`) — svih 60 pickova 26.10.-01.11. imalo je konsenzus (~42 kuce).


def _consensus_gap_pp(pred: dict):
    """Koliko je konsenzus trzista naklonjeniji NASEM PICKU od SuperSporta, u pp.

    Vraca None kad konsenzus ili obje kvote nedostaju (prije 15.08.2026, ili kad
    `find_for_pair` nije nasao par). Nikad ne baca — bodovanje mora raditi i bez trzista.
    """
    m = pred.get("match") or {}
    mp = m.get("market_p")
    o1, o2 = m.get("odds_p1"), m.get("odds_p2")
    try:
        mp = float(mp)
        o1, o2 = float(o1), float(o2)
    except (TypeError, ValueError):
        return None
    if not (o1 > 1 and o2 > 1) or not (0.0 < mp < 1.0):
        return None
    pick = (pred.get("pick") or "").lower()
    p1 = (m.get("player1") or "").lower()
    if not pick or not p1:
        return None
    is_p1 = pick in p1 or p1 in pick
    # devigirana SuperSport vjerojatnost za NAS PICK
    s = 1.0 / o1 + 1.0 / o2
    ss_pick = (1.0 / (o1 if is_p1 else o2)) / s
    cons_pick = mp if is_p1 else (1.0 - mp)
    return 100.0 * (cons_pick - ss_pick)


def _score_combo(combo: tuple) -> float:
    """Score a combination using joint probability as primary signal."""
    confs = [max(1, p.get("confidence", 50)) for p in combo]

    # Joint probability (primary) — product of all confidences
    joint_prob = 1.0
    for c in confs:
        joint_prob *= c / 100.0

    # Edge bonus: proportional, only if edge >= 3pp, cap 10 per pick.
    # Edge-sanity (clay revizija 2026-07-11): prevelik edge je povijesno bio signal NAŠE
    # greške, ne value-a (Collignon @2.82 uz umišljenih 18pp izgubio), pa iznad gornje
    # granice pick ne dobiva bonus.
    #
    # GRANICA SADA OVISI O CIJENI PICKA (02.08.2026). Ista brojka znači različite tvrdnje:
    #   - favorit @1.50: "ja 70%, tržište 50%" = "ovo je siguran meč"  -> tu smo griješili
    #   - underdog @2.50: "ja 63%, tržište 40%" = "ovo je bliže izjednačenom nego cijena"
    #     -> bitno skromnija i obranjivija tvrdnja
    # Jedinstvenih 20pp je tiho gasilo SVE underdoge: pick @2.50 uz conf 63 ima 23pp edga,
    # pa je dobivao NULA bonusa i optimizator ga nikad nije birao. Izmjereno na sezoni:
    # raspon 2.30-2.60 nam je NAJBOLJI (6W-2L, ROI +79.4%), dok 1.30-1.60 gubi (-10.2%, n=93).
# NAPOMENA: taj nalaz je grass/clay — od 36 pickova >=2.00 samo je JEDAN bio na hardu.
    # Kontrola: Collignon @2.82 uz conf 71 (35.5pp) i dalje ostaje bez bonusa.
    # ── STO `edge_bonus` STVARNO JEST (izmjereno 13.09.2026 10:44) ──────────────
    # Rastavljeno na papiru: `fair_odds = 100/confidence`, pa je `model_prob == confidence`
    # i cijeli izraz se svede na
    #
    #       edge = confidence - 100/kvota
    #
    # Confidence je prakticki konstanta (medijan 63, SD 3,72 na n=469). Uz konstantu je
    # `edge` MONOTONA FUNKCIJA KVOTE i nista drugo. Provjereno brojanjem: zastavica
    # `value` (edge >= 3) reproducira se PUKIM pragom `kvota >= 1,66` s 84,6% tocnosti.
    #
    # Dakle ovaj clan NIJE mjera neslaganja s trzistem — to je prerusena sklonost duzim
    # kvotama, tezine do +10 po picku. Za trojac je to do +30 boda, dok `joint_prob*100`
    # daje oko 25. Najveci clan u cijelom bodovanju nosi informaciju koju sam sebi
    # skriva.
    #
    # NOSI LI ISTA? Ne, kad se kontrolira cijena (n=427 razrijesenih s kvotom):
    #     sirovo        value=TRUE 58,0% (n=162)   value=FALSE 68,6% (n=293)   -10,6pp
    #     US Open       value=TRUE 55,0% (n=20)    value=FALSE 76,3% (n=97)    -21,3pp
    #     stratificirano po uskim pojasima kvote:   -1,2pp, 95% CI [-16,9 , +13,0]
    # Sirova razlika je Simpsonov paradoks: medijan kvote je 1,80 kod TRUE i 1,40 kod
    # FALSE, pa se usporedjuju dvije razlicite cjenovne populacije, ne dvije kvalitete.
    #
    # ZASTO SE IPAK NE VADI (odluka 13.09.2026 10:44): po ROI-ju je strana koja izgleda
    # losije zapravo bolja — value=TRUE -1,1% naspram value=FALSE -7,0% — jer sjedi u
    # pojasu 1,65-1,85, a to je nas najbolji pojas (+17,4% n=57 / +14,2% n=25). Clan
    # dakle SLUCAJNO radi nesto razumno: gura izbor prema pojasu koji zaradjuje. Izvaditi
    # ga znacilo bi zamijeniti sretan mehanizam nicim, na temelju nalaza koji kaze samo
    # da nema NEOVISNU informaciju — ne da steti.
    #
    # PRAVO PITANJE je zato drugo i upisano je kao kandidat K10 u DECISION_INPUTS:
    # zelimo li IZRICITU sklonost pojasu cijene umjesto ove prerusene? To je izmjena
    # selekcije i ide kroz kapiju kao i sve ostalo, s pragom zapisanim prije podataka.
    #
    # NE PONAVLJATI MJERENJE bez kontrole cijene. Sirova usporedba value=TRUE/FALSE tri
    # puta je dosad izgledala kao dramatican nalaz i tri puta je bila cijena.
    #
    # 18.10.2026 (09:37, ispravljeno 10:08 po skeptiku) — K10 FORMALNO ZADOVOLJEN, OBLIK SE
    # NIJE PONOVIO: od 14.09. 1,20-1,35 +10,4pp (n=33) | 1,35-1,65 -3,3pp (67) | 1,65-1,85
    # -6,9pp (33) — uvjet prolazi samo granom "ILI". Pojas 1,65-1,85 koji ovaj clan nagradjuje
    # (value = kvota >= ~1,66) bio je +12,3pp prije 14.09. (n=81), a sada je -6,9pp; fini
    # pojasevi daju liniju koja pada s kvotom, ne "dolinu". Dakle i "sretan mehanizam" gore je
    # nestabilan. Izricit bonus po pojasu je nova heuristika -> NE uvodi se bez korisnika;
    # kandidat K10b za zasebno testiranje (oprez: LAB favoriti 1,35-1,43 +3,7pp, pa bi takav
    # bonus mogao rezati pojas koji trziste ne kaznjava). Do tada clan ostaje kakav jest.
    #
    # PROVJERENO 08.11.2026 17:27 (revizija 08.11., Dodatak 2; `r_bodovanje_sim.py`): simulacija hodom
    # naprijed 27.09.–07.11. S NOSOM, 7 inačica bodovanja. Sadašnje: 7 od 26 tiketa dobitno, ROI +62%,
    # edge nogu +14,3pp. Bez value bonusa, bez bonusa 72+, bez kazne za najslabiju nogu ili s dvostrukom
    # kaznom za višak nogu: isto 7 od 26 i ROI +62 do +63% — sitni članovi mijenjaju 1–2 noge u 41 dan.
    # Zajednička vjerojatnost iz TRŽIŠNE cijene bila je lošija (6 od 26, +50%). -> BODOVANJE OSTAJE.
    # Value bonus je i dalje prerušena sklonost kvotama ~1,85–1,90, a ondje od 17.08. gubimo (1,65–1,85
    # −6,0pp, 1,85+ −8,1pp; 1,20–1,35 +4,7pp); u praksi ga nadjača nos. PLAN ZA PROSINAC (korisnik
    # 08.11.2026): maknuti ga ili zamijeniti naučenim znakom nosa po pojasu, uz simulaciju prije uvođenja.
    edge_total = 0.0
    for p in combo:
        fair = p.get("fair_odds") or 0
        bookmaker = _pick_odds(p)
        if fair > 0 and bookmaker > 0:
            model_prob = 1.0 / fair * 100
            implied_prob = 1.0 / bookmaker * 100
            edge = model_prob - implied_prob
            edge_cap = _UNDERDOG_EDGE_CAP if bookmaker >= _UNDERDOG_MIN_ODDS else _EDGE_CAP
            if 3.0 <= edge <= edge_cap:
                edge_total += min(10.0, edge)

    # High confidence bonus
    high_conf_count = sum(1 for c in confs if c >= 72)

    # Weakest pick penalty
    # OSLABLJENO 08.09.2026 12:07 s faktora 1,5 na 0,6, i sidro s 68 na 63.
    # Razlog: kazna je gurala izbor prema visokoj pouzdanosti, a izmjereno je da je
    # to upravo skupina koja gubi (conf 65-68 ROI -35,4% n=45; conf 63-65 -8,4% n=97;
    # conf 60-63 +4,7% n=84). Sidro 68 je znacilo da je SVAKI pick ispod 68 kaznjen,
    # ukljucujuci najbolji pojas. Nije uklonjena u cijelosti jer i dalje ima smisla
    # da najslabija noga povlaci kombinaciju dolje — samo ne ovako grubo.
    weakest = min(confs)
    weakest_penalty = max(0.0, (63 - weakest) * 0.6)

    # Extra pick penalty
    # Sidro pomaknuto s 4 na _MIN_LEGS_ANCHOR 08.09.2026 12:07 uz promjenu strukture na
    # 3-6 parova. Prije je trojac dobivao SKRIVENI BONUS od +3 boda ((3-4)*3 = -3), sto
    # nije bila namjera nego posljedica fiksne cetvorke. Kazna sada pocinje od nule na
    # minimalnom broju nogu i raste s njim, sto se poklapa s mjerenjem (svaka dodatna
    # noga odnosi vrijednost: 1 par +4,3%, 2-3 para -26,4%, 3-6 para -67,9%).
    extra_penalty = (len(combo) - TICKET_CONFIG["min_matches"]) * 3

    # Konsenzus trzista (08.09.2026 12:07) — obrazlozenje uz _CONSENSUS_GAP_MIN gore.
    # Namjerno je bonus, ne filtar, i namjerno je manji od edge bonusa: signal je
    # izmjeren i znacajan (P=0,036), ali s necistom monotonoscu i n=61.
    consensus_bonus = 0.0
    for pr in combo:
        g = _consensus_gap_pp(pr)
        if g is not None and g >= _CONSENSUS_GAP_MIN:
            consensus_bonus += _CONSENSUS_GAP_BONUS

    return (joint_prob * 100
            + edge_total * 1.5
            + high_conf_count * 2
            + consensus_bonus
            - weakest_penalty
            - extra_penalty)


def _pick_edge(pred: dict) -> float:
    """Edge u postotnim bodovima (pp): modelova vjerojatnost (iz fair_odds) minus
    tržišna vjerojatnost (iz bookmaker kvote). Pozitivno = value u našu korist."""
    fair = pred.get("fair_odds") or 0
    bookmaker = _pick_odds(pred)
    if fair <= 0 or bookmaker <= 0:
        return 0.0
    return (1.0 / fair - 1.0 / bookmaker) * 100


def _is_value_pick(pred: dict) -> bool:
    """Value pick: edge >= 3pp between our fair probability and bookmaker implied probability."""
    return _pick_edge(pred) >= 3.0


def _pick_odds(pred: dict) -> float:
    m = pred.get("match", {})
    pick = pred.get("pick", "")
    p1 = m.get("player1", "")
    # Matchanje picka s igračem
    if pick.lower() in p1.lower() or p1.lower() in pick.lower():
        return float(m.get("odds_p1", 1.5) or 1.5)
    return float(m.get("odds_p2", 1.5) or 1.5)


_last_reviewer_notes: dict = {}  # module-level cache for reviewer output


def _review_ticket(proposed: list, rejected: list, cfg: dict) -> list:
    """
    Claude Sonnet reviews the mathematically selected ticket holistically.
    Can confirm, modify (max 2 swaps), reduce, or force a valid ticket.
    Falls back to proposed ticket if review fails or produces invalid result.

    27.09.2026 12:13: iz clay provjera maknut "FLAG: ... OPPONENT plays in his own country
    (home crowd)" — ista politika kao pravilo o domacem terenu u promptu analize, maknuto
    istim danom (domaci igraci −1,4pp naspram cijene na 2.775 meceva). Ostavljena bi znacila
    da ista kazna zivi dalje na drugom mjestu (memorija "dvije kapije, jedna politika").

    18.10.2026 (09:37, ispravljeno 10:08 po skeptiku) — OPIS, NIJE KANDIDAT (revizija 18.10.,
    tocka 13): noga koju ovaj recenzent u `reviewer_warning` imenuje "carries the most risk"
    na 25 noga s dvostranom cijenom -13,8pp, ali na svih 49 oznacenih noga (priblizna cijena)
    samo -6,0pp [-19, +7]; unutar tiketa oznacena je losija u 25 od 49 (novcic). Ideja je
    nastala nakon pogleda na 10 tiketa (post hoc). Prag L4 nije ispunjen -> samo PRACENJE:
    kad se skupi 30 novih oznacenih noga (od 19.10.), pogledati ponovno. Oznaka se NE koristi
    za izbor. Ne mijenjati tekst upozorenja dok traje pracenje.
    """
    def _pick_summary(p: dict) -> str:
        m = p.get("match", {})
        conf = p.get("confidence", 0)
        fair = p.get("fair_odds") or 0
        bm = _pick_odds(p)
        edge = round((1.0/fair - 1.0/bm) * 100, 1) if fair > 0 and bm > 0 else 0
        fmt = "BoF5" if "Grand Slam" in m.get("level", "") else "BoF3"
        return (
            f"  Pick: {p.get('pick','')} | {m.get('player1','')} vs {m.get('player2','')} "
            f"| {m.get('tournament','')} {m.get('round','')} {fmt} | {m.get('surface','')}\n"
            f"  Confidence: {conf}% | Fair odds: {fair:.2f} | Bookmaker: {bm:.2f} | Edge: {edge:+.1f}pp\n"
            f"  Risk: {p.get('risk_level','')} — {p.get('risk_notes','')}\n"
            f"  Key factors: {'; '.join(p.get('key_factors',[]))}\n"
            f"  Analysis: {p.get('analysis','')}"
        )

    proposed_section = "\n\n".join(_pick_summary(p) for p in proposed)
    rejected_section = "\n\n".join(_pick_summary(p) for p in rejected[:5]) if rejected else "None"

    from utils.helpers import combined_odds as _co
    joint_prob = 1.0
    for p in proposed:
        joint_prob *= (p.get("confidence", 50) / 100)
    c_odds = _co([_pick_odds(p) for p in proposed])

    prompt = f"""You are the final holistic reviewer of a tennis betting ticket.

The mathematical optimizer has already applied: joint probability scoring, edge bonuses, weakest-pick penalty, extra-pick penalty, surface ELO, avg opponent ELO, fatigue, H2H reliability, and round context.

PROPOSED TICKET ({len(proposed)} picks | Combined odds: {c_odds:.2f} | Joint probability: {joint_prob*100:.1f}%):
{proposed_section}

REJECTED CANDIDATES (closest to selection):
{rejected_section}

YOUR ROLE:
Review the ticket holistically as an experienced tennis analyst. You may:
A. CONFIRM — keep as-is
B. MODIFY — replace 1-2 picks if tennis reasoning clearly overrules the math
C. REDUCE — remove the weakest link if it makes the ticket fragile (never below 4 picks)
D. FORCE — if ticket is weak, build the best possible ticket from all available (respect the pick-count limits below)

CHECK FOR: hidden fatigue, false recent form (weak opponents), surface/style mismatch, overlapping risk (too many picks with same vulnerability), data gaps (ELO 1500), BoF5 stamina implications, H2H small sample overweighting.

GRASS-SPECIFIC CHECKS (apply when any pick is on Grass surface):
- FLAG and consider removing: any grass pick at confidence ≥65% — this season's data shows systematic overconfidence at that level; confidence 65%+ on grass has lost repeatedly.
- FLAG: grass picks where the player has 4+ matches in 7 days with only 1-2 days rest — fatigue on grass is decisive and cannot be offset by form.
- FLAG: grass picks driven primarily by ELO when opponent has equal or better recent in-tournament results (tournament trajectory). ELO alone on grass has failed in 5+ documented cases.
- FLAG: grass picks where the favoured player entered via bye and opponent has 2+ in-tournament wins this week — the bye is a disadvantage on grass, not neutral.
- If 2+ grass picks share the same vulnerability (both relying on ELO edge, both with fatigued favourites), treat this as overlapping risk and consider REDUCING to 1 grass pick.

CLAY-SPECIFIC CHECKS (apply when any pick is on Clay surface — derived from 15 documented clay losses, 7/7 lost clay tickets):
- FLAG and consider removing: any clay pick whose opponent has 3+ wins in this tournament or 2+ wins over seeded players, unless our pick is an elite clay player (clay ELO ≥1850 or hold ≥85%). Fading in-form players caused 8 of 15 clay losses (Mensik beat 3 of our picks, Arnaldi 2, Fonseca 2). NEVER keep a pick against a player who already eliminated one of our picks earlier in the same tournament.
- FLAG: clay picks where the opponent has BOTH the better clay W-L record AND the better hold% — our pick's ranking/ELO edge lost all such documented matches (Khachanov, FAA, Brancaccio).
- FLAG: clay picks at odds 1.50-1.90 (dead zone: 27% win rate this season) that lack edges in at least two of: clay record, serve-hold, quality-adjusted form.
- FLAG: clay picks where our player has 2+ matches in last 7 days and 2+ fewer rest days than the opponent — clay rallies punish tired legs hardest.
- If 2+ clay picks share the same vulnerability, treat as overlapping risk and consider REDUCING.

HARD CONSTRAINTS:
- Final ticket: {cfg["min_matches"]}-{cfg["max_matches"]} picks, combined odds {cfg["min_combined_odds"]:g}-{cfg["max_combined_odds"]:g}
- Max 2 replacements
- Never remove a strong pick just because odds are low
- A pick whose risk notes start with "NOS-AUTSAJDER" is the owner's deliberate underdog leg (max one per ticket). Keep it; do not remove or replace it.
- Never add a pick just to increase odds
- Prefer stability over excitement

Respond ONLY in this JSON format:
{{
  "decision": "CONFIRM|MODIFY|REDUCE|FORCE",
  "final_picks": ["exact player name as given above", ...],
  "changes": "No changes made. / Removed X, added Y because: ... (1-2 clean sentences, final answer only — no reasoning steps, hesitations, or self-corrections like 'wait, ...')",
  "warning": "One sentence naming the SINGLE pick (by player name) that carries the most risk on the PROPOSED ticket above, and why. Avoid referring to counts of picks (e.g. 'all four picks') since your proposed changes may be reverted and the original ticket shown instead — focus on the specific pick/risk, not the ticket size."
}}"""

    try:
        client = _get_client()
        response = client.messages.create(
            model=CLAUDE_MODELS["ticket_writer"],
            max_tokens=400,
            messages=[{"role": "user", "content": prompt}]
        )
        import re as _re
        raw = response.content[0].text.strip()
        raw = _re.sub(r'```(?:json)?\s*', '', raw).strip().strip('`')
        # Robust JSON parse — handles unterminated strings and literal newlines
        start = raw.find('{')
        end = raw.rfind('}')
        if start != -1 and end > start:
            raw = raw[start:end + 1]
        result = json.loads(raw)

        decision = result.get("decision", "CONFIRM")
        final_names = result.get("final_picks", [])
        changes = result.get("changes", "")
        warning = result.get("warning", "")

        # Store reviewer notes for inclusion in ticket
        _last_reviewer_notes.clear()
        _last_reviewer_notes.update({
            "decision": decision,
            "changes": changes,
            "warning": warning,
        })

        if changes and changes != "No changes made.":
            print(f"  Reviewer [{decision}]: {changes}")
        if warning:
            print(f"  Reviewer warning: {warning}")

        if decision == "CONFIRM" or not final_names:
            return proposed

        # Match returned names back to prediction objects
        all_pool = proposed + rejected
        final_combo = []
        for name in final_names:
            name_lower = name.lower().strip()
            for p in all_pool:
                pick = (p.get("pick") or "").lower().strip()
                if pick == name_lower or pick.split()[-1] == name_lower.split()[-1]:
                    if p not in final_combo:
                        final_combo.append(p)
                        break

        # Validate result — must satisfy cfg pick-count limits and odds range
        if len(final_combo) >= cfg["min_matches"]:
            rev_odds = combined_odds([_pick_odds(p) for p in final_combo])
            if cfg["min_combined_odds"] <= rev_odds <= cfg["max_combined_odds"]:
                return final_combo
            print(f"  Reviewer result invalid odds ({rev_odds:.2f}) — keeping original.")
        else:
            print(f"  Reviewer returned {len(final_combo)} picks — keeping original.")

        # Reviewer's change was rejected by validation — original ticket kept as-is.
        # Update notes so the displayed decision matches reality (avoid showing a
        # "removed X" claim for a pick that is still in the final ticket), and avoid
        # echoing the reviewer's raw "changes" text which can contain messy
        # mid-reasoning artifacts (e.g. "wait, ...").
        if final_combo and len(final_combo) < len(proposed):
            removed_names = [p.get("pick", "") for p in proposed if p not in final_combo]
            detail = f"remove {', '.join(removed_names)}"
        else:
            detail = f"reduce to {len(final_combo)} pick(s)"

        _last_reviewer_notes["decision"] = "CONFIRM"
        _last_reviewer_notes["changes"] = (
            f"Reviewer proposed to {detail}, but this was reverted to keep combined odds "
            f"within the required range ({cfg['min_combined_odds']}-{cfg['max_combined_odds']}). "
            f"Original ticket retained — see warning below for the highest-risk pick."
        )
        return proposed

    except Exception as e:
        print(f"  Reviewer error: {e} — keeping original ticket.")
        return proposed


def _generate_ticket_summary(matches: list, total_odds: float, pot_win: float, weights: dict) -> str:
    """Claude Sonnet writes the ticket write-up in English."""
    picks_text = "\n".join([
        f"{i+1}. {m['pick']} to win — {m['player1']} vs {m['player2']} "
        f"({m['tournament']}, {m['surface']}, {m.get('round','')}) — odds: {m['odds']:.2f}, "
        f"confidence: {m['confidence']:.0f}%"
        f"{', VALUE ✓' if m.get('value_bet') else ''}\n"
        f"   Risk: {m.get('risk_notes','')}\n"
        f"   Key factors: {', '.join(m.get('key_factors',[]))}"
        for i, m in enumerate(matches)
    ])

    prompt = f"""You are an expert tennis analyst. Write a concise ticket write-up in English, in the style of a sports analyst. Maximum 200 words.

TICKET:
{picks_text}

Combined odds: {total_odds:.2f}
Potential return: €{pot_win:.2f} on €50 stake

Write:
1. One sentence on the overall ticket quality
2. For each pick: one sentence explaining why it is a good selection (focus on key factors)
3. One closing sentence with overall assessment

Be specific — mention surface, form, H2H, fatigue where relevant.

Refer to players by name (or surname) only — do not use nationality/demonyms (e.g. "the Croatian", "the Czech") as a stand-in for a player's name, since this is a frequent source of mix-ups when a ticket contains multiple players."""

    try:
        client = _get_client()
        response = client.messages.create(
            model=CLAUDE_MODELS["ticket_writer"],
            max_tokens=700,
            messages=[{"role": "user", "content": prompt}]
        )
        return response.content[0].text.strip()
    except Exception as e:
        print(f"Greška generiranja write-upa: {e}")
        return f"Tiket s {len(matches)} parova. Ukupna kvota: {total_odds:.2f}, potencijalni dobitak: €{pot_win:.2f}."


_ANALYSIS_ONLY_MAX_PICKS = 12     # max mečeva u analysis-only prikazu
_ANALYSIS_ONLY_MIN_ODDS = 1.06    # ispod ove kvote nema smisla pratiti pick


def build_analysis_only_ticket(predictions: list, reason: str = None) -> dict:
    """
    Builds an analysis-only entry when there aren't enough matches for a full ticket.
    Max 12 picks, sorted by odds descending (higher-odds matches make the cut),
    picks below 1.06 excluded. Tracks results, never marks won/lost.
    Also computes a HYPOTHETICAL "forced risk" ticket (limits from TICKET_CONFIG) for the
    EMAIL ONLY — what we'd play if we absolutely had to bet today. Not saved to DB.

    `reason` (18.10.2026 12:40): "too_few" (premalo mečeva) ili "no_combo" (nijedna kombinacija
    nije prosla pravila tiketa) — samo za tekst sazetka, vidi `_analysis_only_prompt`.
    """
    valid = [p for p in predictions
             if not p.get("skip_reason") and _is_main_tour(p)
             and _pick_odds(p) >= _ANALYSIS_ONLY_MIN_ODDS]
    # Sortiraj po kvoti silazno pa ograniči na 12 — veće kvote uđu unutar tih 12.
    # PROMIJENJENO 08.11.2026 12:37 (revizija 08.11.2026, ideja 3 / P2, korisnikov "napravi predloženo"):
    # najprije pickovi na pragu tiketa (63+), po pouzdanosti, pa ostali po pouzdanosti; kvota je tek
    # treći ključ. Do danas su na popis ulazile samo najveće kvote, pa jaki favoriti (Fritz @1,21 uz
    # 70, 03.11.) nisu bili vidljivi iako su analizirani — korisnik je to čitao kao da su izbačeni.
    _floor = TICKET_CONFIG["min_confidence"]
    valid.sort(key=lambda p: ((p.get("confidence") or 0) >= _floor, p.get("confidence") or 0,
                              _pick_odds(p)), reverse=True)
    valid = valid[:_ANALYSIS_ONLY_MAX_PICKS]

    ticket_matches = []
    for pred in valid:
        m = pred.get("match", {})
        ticket_matches.append({
            "player1": m.get("player1", ""),
            "player2": m.get("player2", ""),
            "pick": pred.get("pick", ""),
            "odds": _pick_odds(pred),
            "match_date": m.get("date", ""),
            "match_time": _leg_time(m),
            "tournament": m.get("tournament", ""),
            "tournament_level": m.get("level", ""),
            "surface": m.get("surface", ""),
            "round": m.get("round", ""),
            "confidence": pred.get("confidence", 0),
            "fair_odds": pred.get("fair_odds"),
            "value_bet": pred.get("value", False),
            "risk_level": pred.get("risk_level", "srednji"),
            "risk_notes": pred.get("risk_notes", ""),
            "handicap_option": pred.get("handicap_option"),
            "key_factors": pred.get("key_factors", []),
            "external_match_id": m.get("external_id", ""),
            # API player ID-evi (A1, 26.07.2026): evening update ih koristi za razrješavanje
            # rezultata i kad turnir nestane iz fixtures feeda (slučaj Bublik-Halys 25.07.).
            "player1_id": str(m.get("player1_id") or "") or None,
            "player2_id": str(m.get("player2_id") or "") or None,
            # Trziste U TRENUTKU OKLADE (15.08.2026 10:12). Namjerno se sprema OVDJE, a ne
            # samo u analyzed_matches: ondje se redak istog meca prepisuje kad se par
            # analizira i sutradan, pa bi se izgubila cijena po kojoj je oklada STVARNO
            # odigrana. `ticket_matches` se nikad ne prepisuje. Bez ovoga bi se mjerilo
            # predvidja li EV od sutra ishod jucerasnje oklade — sto nije isto pitanje.
            # Stupac je OPCIONALAN (vidi _OPTIONAL_TM_COLS): ako ne postoji, upis prolazi
            # bez njega i sve ostalo radi normalno.
            "market_snapshot": ({"p": m.get("market_p"), "p_sharp": m.get("market_p_sharp"),
                                 "ev_p1": m.get("market_ev_p1"), "ev_p2": m.get("market_ev_p2"),
                                 "gap_pp": m.get("market_gap_pp"),
                                 "n_books": m.get("market_n_books"),
                                 "overround": m.get("market_overround")}
                                if m.get("market_p") is not None else None),
            # P1 (13.12.2026 20:48): popis "samo analiza" su uvijek modelovi pickovi.
            "pick_source": "model",
            "model_pick": pred.get("pick", ""),
            "result": "pending",
        })

    summary = _generate_analysis_only_summary(ticket_matches, reason)

    # Hipotetski "kad bih baš morao riskirati" tiket: najbolja kombinacija iz gornje liste,
    # bez conf floora (forsirani scenarij). _find_best_combination boduje po KVALITETI, ne
    # po najvišoj kvoti. Samo za email, NE sprema se u bazu (app ostaje čist).
    #
    # B (26.07.2026): hipotetski tiket sada prolazi kroz _selection_ok — isti deterministički
    # filteri kao pravi tiket (Fery-veto, mrtve zone, GS pragovi, both-declining, clay fatigue).
    # Povod: 23.-25.07. su bili analysis-only dana, a Halys nas je u istom turniru srušio TRI
    # puta zaredom jer se ovdje veto nikad nije primjenjivao. Široka lista analiziranih mečeva
    # (gore) namjerno OSTAJE bez tih filtera — ona je informativna; hipotetski tiket je
    # preporuka koju korisnik stvarno čita, pa mora poštovati ista pravila kao pravi tiket.
    hypo_pool = [p for p in valid if _selection_ok(p)]
    n_filtered = len(valid) - len(hypo_pool)
    if n_filtered:
        print(f"  Hipotetski tiket: izbačeno {n_filtered} pickova determinističkim filterima "
              f"(Fery-veto / mrtve zone / GS prag / declining / fatigue).")
    cfg = _apply_surface_overrides(dict(TICKET_CONFIG), hypo_pool or valid)
    hypo_combo = _find_best_combination(hypo_pool, cfg)
    hypothetical_summary = _generate_hypothetical_summary(hypo_combo, cfg)

    return {
        "total_odds": 0.0,
        "potential_win": 0.0,
        "stake": 0,
        "matches_count": len(ticket_matches),
        "ticket_summary": summary,
        "hypothetical_summary": hypothetical_summary,
        "reviewer_decision": "",
        "reviewer_changes": "",
        "reviewer_warning": "",
        "status": "analysis_only",
        "matches": ticket_matches,
    }


def _generate_hypothetical_summary(combo: Optional[list], cfg: dict) -> str:
    """Email-only: par rečenica u glasu 'lovca na rizik' o tiketu koji bismo odigrali KAD
    bismo baš morali (granice iz TICKET_CONFIG). Pošten 'preskočio bih' ako nije moguće."""
    if not combo:
        return (
            "Even forcing it, today's slate can't reach the minimum combined odds of "
            f"{cfg['min_combined_odds']:.0f} with a {cfg['min_matches']}-{cfg['max_matches']} pick "
            "ticket — the confident picks are too short-priced. If I truly had to, I'd sit this one out."
        )

    total_odds = combined_odds([_pick_odds(p) for p in combo])
    pot = potential_win(cfg["stake"], total_odds)
    picks_text = "\n".join(
        f"- {p.get('pick','')} to win ({p.get('match',{}).get('player1','')} vs "
        f"{p.get('match',{}).get('player2','')}, {p.get('match',{}).get('tournament','')}, "
        f"{p.get('match',{}).get('round','')}) — odds {_pick_odds(p):.2f}, conf {p.get('confidence',0):.0f}%"
        for p in combo
    )
    prompt = f"""You are a sharp, opportunistic tennis bettor — a hunter of value and calculated risk.
No real ticket was placed today (discipline says the slate is too thin or too short-priced), but the reader
wants to know: IF you absolutely HAD to play a {cfg['min_matches']}-{cfg['max_matches']} pick accumulator at
combined odds {cfg['min_combined_odds']:.0f}-{cfg['max_combined_odds']:.0f}, what would you risk?

YOUR FORCED TICKET ({len(combo)} picks | combined odds {total_odds:.2f} | €{pot:.0f} return on €{cfg['stake']:.0f} stake):
{picks_text}

Write 2-4 punchy sentences, first person, in the voice of a risk hunter: name the picks you'd back and the
outcomes you predict, and one honest line on the biggest risk. Be concise and specific. Open with something
like "If I had to risk it today...". Refer to players by surname only."""
    try:
        client = _get_client()
        response = client.messages.create(
            model=CLAUDE_MODELS["analysis"],   # Haiku — jeftino
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}]
        )
        return response.content[0].text.strip()
    except Exception as e:
        print(f"Greška hipotetskog write-upa: {e}")
        names = ", ".join(p.get("pick", "") for p in combo)
        return (
            f"If I had to risk it today: {len(combo)} picks at combined odds {total_odds:.2f} "
            f"(€{pot:.0f} on €{cfg['stake']:.0f}) — {names}."
        )


# ---------------------------------------------------------------------------
# ANALYSIS-ONLY WRITE-UP — popravak kontradikcije "sazetak imenuje protivnika"
# (29.08.2026 11:54)
#
# POVOD. Korisnik je na tiketu 29.08.2026 uocio da write-up tvrdi "Sakamoto over
# Vukic" i "Walton over Wu", dok kartice ispod (i baza) nose pick Vukic odnosno Wu.
# Kartice su bile TOCNE — write-up je bio kriv.
#
# MEHANIZAM. Write-up nastaje ZASEBNIM pozivom modela nad vec donesenim odlukama.
# Stari prompt ga je stavljao u nacin ODLUCIVANJA, ne izvjestavanja:
#     "AVAILABLE MATCHES: ..."  +  "For EACH match: YOUR PICK and the single
#      strongest reason"  +  "Frame it as: if I had to bet on these matches..."
# Pick jest bio naveden u prvom retku svakog unosa, ali odmah iza njega islo je
# ~4.800 znakova dvostranog obrazlozenja. Model je radio tocno ono sto je trazeno —
# ponovno je odlucivao — i kad su dokazi u tekstu vukli na drugu stranu, imenovao je
# protivnika. Usporedi _generate_ticket_summary (pravi tiket): ondje prompt kaze
# "TICKET" i "explain why it IS a good selection" — nacin izvjestavanja — i ondje
# se okretanje nikad nije dogodilo.
#
# MJERENJE (svih 88 tiketa, 415 meceva u kojima sazetak spominje oba igraca):
#     stvarna okretanja: 4 / 415 (1,0%) — SVA CETIRI na analysis-only tiketima,
#     na pravim tiketima 0.
#       29.06.2026  pick Rinderknech -> "Tarvet ..."
#       22.08.2026  pick Safiullin   -> "Fucsovics to win ..."
#       29.08.2026  pick Vukic       -> "Sakamoto over Vukic ..."
#       29.08.2026  pick Wu          -> "Walton over Wu ..."
#     Oba danasnja su bila DVA PICKA S NAJNIZOM POUZDANOSCU u danu (49% i 53%,
#     ostalih deset 53-67%). Gdje su dokazi najravnomjernije podijeljeni, sazimatelj
#     padne na drugu stranu.
#     Ulaz u poziv 29.08.: 57.045 znakova key_factors (~16.000 tokena) uz strop
#     odgovora od 1.250 tokena za 12 recenica — oznaka picka je jedan redak,
#     obrazlozenje protiv njega stotinu redaka.
#
# POPRAVAK (tri sloja, redom):
#   1) PROMPT -> nacin izvjestavanja. "AVAILABLE MATCHES"/"your pick"/"if I had to
#      bet" zamijenjeno s "TODAY'S SELECTIONS (already decided)" + izricita zabrana
#      imenovanja protivnika kao pobjednika. Ako su dokazi dvostrani, model to smije
#      RECI, ali imenovani igrac ostaje.
#   2) DETERMINISTICKA PROVJERA nakon generiranja (_writeup_flips). Za svaki mec
#      trazi prvu recenicu koja spominje oba igraca i provjerava je li nas pick
#      imenovan PRVI. Ako nije -> jedan retry s izricitim ispravkom; ako i to padne
#      -> zahvacena recenica se kirurski zamijeni determinstickim tekstom iz baze.
#      Time kontradikcija postaje NEMOGUCA, ne samo manje vjerojatna.
#   3) ULAZ SE REZE. Sazimatelju ne treba cijeli key_factors. Salje se pick, kvota,
#      pouzdanost, value-oznaka, risk_notes i JEDAN faktor (model-ov "Own read",
#      skracen). ~16.000 -> ~2.500 tokena, dakle i bitno jeftiniji poziv, i nestaje
#      sam izvor napasti.
#
# STATUS OVIH DVIJU STAVKI (provjereno 06.09.2026 11:20): OBJE SU NAPRAVLJENE isti dan
# kad su zapisane kao odgodjene (29.08.2026), a ovaj ih je komentar do danas i dalje vodio
# kao otvorene. Izvorni tekst ostaje radi traga, uz oznaku ucinjenog.
#   4) Prikaz: ime picka crtati iz baze umjesto iz teksta (Streamlit + mail).
#      >>> UCINJENO 29.08.2026: `utils.helpers.pick_ledger` sluzbeno crta pickove iz baze;
#      koristi se u `pages/1_Dnevni_Listic.py`, `pages/2_Arhiva.py`, `utils/email_sender.py`.
#   5) `confidence < 50` je logicka kontradikcija — pick za koji model sam kaze da
#      gubi (29.08. Wu 49%, kvota 1,85 uz fair 2,04). U cijeloj razrijesenoj
#      povijesti NEMA nijednog picka ispod 50%, a u pojasu 50-54% ih je dva i OBA
#      su izgubila (55-59%: 7/11, 60-64%: 137/222, 65+: 66/102). Kandidat za
#      pravilo: ispod 50% se mec ne prikazuje kao pick nego kao "no selection".
#      >>> UCINJENO 29.08.2026 13:05: `utils.helpers.MIN_PICK_CONFIDENCE = 50.0` i
#      `is_no_selection()`, provodi se kroz `_conf_floor_ok` unutar `_selection_ok`.
#
# Ova izmjena NE dira ANALYSIS_PROMPT_TEMPLATE ni _HARD_RULES_V1 -> rules_hash
# ostaje a0424315, nijedna predikcija se ne mijenja. Ovo je iskljucivo sloj prikaza.
# ---------------------------------------------------------------------------

_NAME_PARTICLES = {"van", "von", "de", "del", "della", "di", "da", "dos", "den", "der", "la", "le"}


def _name_tokens(name: str) -> list:
    """Tokeni po kojima igraca prepoznajemo u slobodnom tekstu.

    Namjerno se PRESKACE prvo ime: 29.08. su na istoj listi bili Arthur Fery i
    Arthur Fils, pa bi "arthur" spajao dva razlicita meca. Cestice (van, de, ...)
    ispadaju iz istog razloga. Kod jednorjecnog prezimena ("Wu") zadrzava se token
    duljine 2 — usporedba ide preko granica rijeci pa nema laznih podnizova.
    Rub: "Jaume Antoni Munar Clar" daje [antoni, munar, clar] — sazetak koji kaze
    samo "Munar" i dalje biva prepoznat, sto je cijela poanta.
    """
    parts = [p.strip(".,;:()").lower() for p in (name or "").split()]
    parts = [p for p in parts if p]
    if len(parts) > 1:
        parts = parts[1:]
    out = []
    for p in parts:
        # Crtica se cijepa: baza nosi "Felix Auger Aliassime", a write-up pise
        # "Auger-Aliassime" — bez ovoga se ime ne prepozna i provjera propusti mec
        # (izmjereno 01.06.2026).
        out.extend(x for x in p.split("-") if x)
    return [p for p in out if len(p) >= 2 and p not in _NAME_PARTICLES]


def _name_pos(text_low: str, name: str) -> int:
    """Najraniji polozaj bilo kojeg tokena imena u tekstu, ili -1."""
    best = -1
    for tok in _name_tokens(name):
        m = re.search(r"\b%s\b" % re.escape(tok), text_low)
        if m and (best < 0 or m.start() < best):
            best = m.start()
    return best


_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
_MD = str.maketrans("*_`", "   ")          # markdown van, DULJINA ostaje ista (polozaji!)

# Uzorci tvrdnje "tko pobjedjuje". Namjerno se NE gleda redoslijed imena u recenici:
# prvo izmjereno rjesenje (tko je imenovan prvi) dalo je 8 laznih uzbuna na 88 tiketa,
# sve na potpuno ispravnim recenicama s ustupnom uvodnom recenicom — npr.
#   "Despite Bellucci's superior hold percentage ..., Baez's tiebreak record ... decisive"
# Ondje je protivnik imenovan prvi, a tekst je tocan. Zato se trazi TVRDNJA, ne poredak.
_CLAIM_PATTERNS = [
    # "Sakamoto over Vukic"  ->  pobjednik je lijeva strana
    (re.compile(r"([\w'\-]+(?:\s+[\w'\-]+){0,2})\s+over\s+[\w'\-]+"), 1),
    # "Fucsovics to win" / "Zverev to beat X"
    (re.compile(r"([\w'\-]+)\s+to\s+(?:win|beat|take|edge|handle)\b"), 1),
    # "I'd take Fils" / "back Norrie" / "siding with Atmane"
    (re.compile(r"\b(?:back|backing|take|taking|siding with)\s+([\w'\-]+)"), 1),
    # "Norrie should win" / "Fery will beat X"
    (re.compile(r"([\w'\-]+)\s+(?:should|will)\s+(?:win|beat|handle|edge|overcome)\b"), 1),
]
# Vodeci podebljani naziv na pocetku stavke ("**Tarvet** — 69.2% grass record ...") je
# sam po sebi tvrdnja o pobjedniku. Iskljucuje se ako sadrzi "vs" — to je zaglavlje meca
# ("**Zhang vs Brooksby:**"), ne pick.
_LEAD_BOLD = re.compile(r"^\s*(?:\d+[.)]\s*)?\*\*([^*]{2,60})\*\*")


def _norm_word(w: str) -> str:
    """Cisti jednu rijec iz teksta u usporedivi token.

    OPREZ: `rstrip("\'s")` NIJE isto sto i skidanje nastavka — skida SVAKI zavrsni
    znak iz skupa, pa je "Fils" pretvarao u "fil" i "Borges" u "borge". To je 07.-09.08.
    davalo lazne prijave okretanja. Posvojni nastavak se skida izricito."""
    w = w.lower().strip(".,;:()[]{}\u2014\u2013-")
    for suf in ("'s", "\u2019s"):
        if w.endswith(suf):
            return w[:-len(suf)]
    return w.rstrip("'\u2019")


def _side_of(phrase: str, pick: str, opp: str):
    """Je li imenovana fraza nas pick, protivnik, ili nijedno."""
    pt, ot = set(_name_tokens(pick)), set(_name_tokens(opp))
    hit_p = hit_o = False
    for w in re.split(r"[^\w'\u2019]+", phrase):
        w = _norm_word(w)
        if not w:
            continue
        if w in pt:
            hit_p = True
        if w in ot:
            hit_o = True
    if hit_p and not hit_o:
        return "pick"
    if hit_o and not hit_p:
        return "opp"
    return None


def _claimed_winner(sentence_raw: str, sentence_low: str, pick: str, opp: str):
    """Vraca 'pick' / 'opp' / None za prvu jasnu tvrdnju o pobjedniku u recenici."""
    lead = _LEAD_BOLD.match(sentence_raw)
    if lead:
        head = lead.group(1)
        if not re.search(r"\bv(?:s\.?|\.)?\b", head, re.I):
            # Ako podebljani uvod SAM nosi tvrdnju ("Fils to beat Norrie",
            # "Borges over Darderi"), mora se citati POLOZAJNO — inace se u njemu
            # vide oba imena, sto bi ili ponistilo signal ili ga okrenulo.
            side = None
            for rx, grp in _CLAIM_PATTERNS:
                mm = rx.search(head.lower())
                if mm:
                    side = _side_of(mm.group(grp), pick, opp)
                    if side:
                        break
            if side is None:
                side = _side_of(head, pick, opp)
            if side:
                return side
    for rx, grp in _CLAIM_PATTERNS:
        for m in rx.finditer(sentence_low):
            side = _side_of(m.group(grp), pick, opp)
            if side:
                return side
    return None


def _sentence_spans(text: str) -> list:
    """(start, end) parovi recenica — treba nam polozaj, ne samo tekst, da bismo
    kasnije mogli zamijeniti tocno onu recenicu koja je pogrijesila."""
    spans, start = [], 0
    for m in _SENT_SPLIT.finditer(text):
        if m.start() > start:
            spans.append((start, m.start()))
        start = m.end()
    if start < len(text):
        spans.append((start, len(text)))
    return spans


def _opponent_of(m: dict) -> str:
    """Protivnik naseg picka. Usporedba ide preko tokena imena, ne doslovnog niza —
    pick u bazi zna imati drukcije razmake/interpunkciju od player1/player2."""
    pick = m.get("pick") or ""
    p1, p2 = m.get("player1") or "", m.get("player2") or ""
    return p2 if _name_tokens(pick) == _name_tokens(p1) else p1


def _writeup_flips(text: str, matches: list) -> list:
    """Vraca [(indeks_meca, (start, end) recenice)] za svaki mec gdje sazetak tvrdi
    da pobjedjuje PROTIVNIK naseg picka.

    Konzervativno na tri nacina: (a) gleda samo recenice koje spominju oba igraca,
    (b) trazi izricitu tvrdnju o pobjedniku, ne puki redoslijed imena, (c) ako
    tvrdnje nema, mec se preskace. Radije propusteno nego lazno prijavljeno — lazna
    uzbuna bi determinstickim tekstom prepisala ispravnu recenicu.

    Provjereno na svih 88 tiketa / 415 usporedivih meceva: lovi sva 4 stvarna
    okretanja (29.06., 22.08., 2x 29.08.) uz 0 laznih.
    """
    out = []
    if not text:
        return out
    low = text.lower()
    for idx, m in enumerate(matches):
        pick = m.get("pick") or ""
        opp = _opponent_of(m)
        if not pick or not opp or _name_tokens(opp) == _name_tokens(pick):
            continue
        for (a, b) in _sentence_spans(low):
            raw, sn = text[a:b], low[a:b].translate(_MD)
            if _name_pos(sn, pick) < 0 or _name_pos(sn, opp) < 0:
                continue
            if _claimed_winner(raw, sn, pick, opp) == "opp":
                out.append((idx, (a, b)))
            break
    return out


def _own_read(m: dict, limit: int = 620) -> str:
    """Jedan faktor umjesto svih sest. Bira model-ov vlastiti zakljucak ("Own read"),
    inace zadnji faktor. Rez ide na granici recenice da se ne odsijece pola tvrdnje."""
    kf = [str(x) for x in (m.get("key_factors") or []) if x]
    if not kf:
        return ""
    chosen = next((x for x in reversed(kf) if "own read" in x.lower()), kf[-1])
    chosen = re.sub(r"^\s*\d+\.\s*", "", chosen).strip()
    if len(chosen) <= limit:
        return chosen
    cut = chosen[:limit]
    dot = max(cut.rfind(". "), cut.rfind("; "))
    return (cut[:dot + 1] if dot > limit * 0.4 else cut.rstrip()) + " ..."


def _deterministic_line(m: dict) -> str:
    """Rezervna recenica sastavljena iskljucivo iz baze — ne moze pogrijesiti ime."""
    reason = (m.get("risk_notes") or "").strip().rstrip(".")
    tail = " — risk: %s" % reason if reason else ""
    # P1 (13.12.2026 20:48): noga nos-autsajdera opisuje se kao ono što jest — nos igra protiv modela.
    if is_nos_autsajder(m):
        _mp = nos_autsajder_model_pick(m)
        return ("**%s** over %s at %.2f — NOS-AUTSAJDER: the nose backs this side against the analyst's pick%s."
                % (m.get("pick", ""), _opponent_of(m), m.get("odds", 0) or 0,
                   (" (%s)" % _mp) if _mp else ""))
    if is_no_selection(m):
        return ("**%s** is the lean over %s at %.2f, but at %.0f%% this is below our "
                "%.0f%% floor — not backed%s."
                % (m.get("pick", ""), _opponent_of(m), m.get("odds", 0) or 0,
                   m.get("confidence", 0) or 0, MIN_PICK_CONFIDENCE, tail))
    return ("**%s** over %s at %.2f (%.0f%% confidence)%s."
            % (m.get("pick", ""), _opponent_of(m), m.get("odds", 0) or 0,
               m.get("confidence", 0) or 0, tail))


def _repair_flips(text: str, matches: list, flips: list) -> str:
    """Kirurski zamjenjuje SAMO zahvacene recenice, ostatak proze ostaje.
    Ide od kraja prema pocetku da polozaji ranijih recenica ostanu valjani.
    Vodeci broj nabrajanja ("7. ") se cuva da se numeracija ne raspadne."""
    out = text
    for idx, (a, b) in sorted(flips, key=lambda x: x[1][0], reverse=True):
        original = out[a:b]
        lead = re.match(r"^\s*\d+[.)]\s*", original)
        prefix = lead.group(0) if lead else ""
        out = out[:a] + prefix + _deterministic_line(matches[idx]) + out[b:]
    return out


def _analysis_only_prompt(matches: list, reason: str = None) -> str:
    """Prompt u nacinu IZVJESTAVANJA. Izdvojen iz poziva da ga test moze citati.

    `reason` (18.10.2026 12:40, revizija 18.10. tocka B4): "no_combo" kad je mečeva bilo
    dovoljno, ali nijedna kombinacija nije prosla pravila tiketa (prag pouzdanosti, 3-6 noga,
    ukupna kvota). Do danas je sazetak tada pisao "only N main-tour matches were available",
    a stvarni razlog je bio prag 63 (od 04.10. tiket je bio u 4 od 10 dana). Bez razloga, ili
    uz "too_few", tekst je kao prije. Ovo je samo PRIKAZ — pick, tiket i `rules_hash` se ne diraju.
    """
    picks_text = "\n".join([
        "%d. SELECTION: %s to win  (%s vs %s — %s, %s, %s) — odds %.2f, confidence %.0f%%%s%s\n"
        "   Risk: %s\n"
        "   Analyst's own read: %s"
        % (i + 1, m["pick"], m["player1"], m["player2"], m["tournament"], m["surface"],
           m.get("round", ""), m["odds"], m["confidence"],
           ", VALUE" if m.get("value_bet") and not is_no_selection(m) else "",
           ("  [NOT BACKED — below the 50% floor]" if is_no_selection(m)
            else ("  [NOS-AUTSAJDER — the nose backs this side against the analyst's pick]"
                  if is_nos_autsajder(m) else "")),
           m.get("risk_notes", "") or "none noted", _own_read(m))
        for i, m in enumerate(matches)
    ])
    n = len(matches)
    if reason == "no_combo":
        opening = ("Today %d main-tour selection%s analysed, but no combination of them passed the "
                   "ticket rules (confidence floor %.0f%%, %d-%d legs, total odds %.0f-%.0f), so no ticket "
                   "was placed. This was NOT a shortage of matches."
                   % (n, " was" if n == 1 else "s were", TICKET_CONFIG["min_confidence"],
                      TICKET_CONFIG["min_matches"], TICKET_CONFIG["max_matches"],
                      TICKET_CONFIG["min_combined_odds"], TICKET_CONFIG["max_combined_odds"]))
        why = ("why no ticket was formed (no combination passed the ticket rules — do not blame "
               "the number of matches)")
    else:
        count_phrase = ("is only 1 main-tour match" if n == 1
                        else "are only %d main-tour matches" % n)
        opening = ("Today there %s available — not enough to build a full accumulator ticket, so "
                   "no ticket was placed." % count_phrase)
        why = "why no ticket was formed (too few matches for a valid accumulator)"
    return """You are an expert tennis analyst writing up decisions that have ALREADY been made.

%s The selections below are final and are already recorded in the database. Your job is to REPORT them, not to re-decide them.

TODAY'S SELECTIONS (already decided — %d in total):
%s

Write the analysis as:
1. One sentence: %s
2. For EACH of the %d selections, in the same order: exactly one concise sentence naming the SELECTED player as the winner and giving the single strongest reason for that selection. Cover ALL %d, do not stop early.
3. One closing sentence on overall confidence

HARD RULE — the selected player is fixed:
- Never name the opponent as the winner. The player after "SELECTION:" is the one who is backed, even where the evidence looks two-sided or the market disagrees.
- If a selection looks like a coin-flip, say so plainly ("a near coin-flip, taken on X") — but the named player still stands.
- Refer to players by surname only. Do not use nationality/demonyms ("the Croatian", "the Czech") as a stand-in for a name — a frequent source of mix-ups when several players appear.
- A selection marked [NOS-AUTSAJDER] is a deliberate bet by the nose layer on the OPPONENT of the analyst's pick (added 13.12.2026). Present it as the nose's call against the analysis, not as the analyst's lean.
- A selection marked [NOT BACKED] is one the model itself scored below 50%%, i.e. it reads the match as a coin-flip against its own lean. Still name that player as the side the model leaned to, but say plainly that this one is not backed (e.g. "Wu is the lean, but below our floor — not a bet"). Do not present it as a recommendation.

Keep each sentence short. Be direct and specific. This entry is tracked for model learning.""" % (
        opening, n, picks_text, why, n, n)


def _generate_analysis_only_summary(matches: list, reason: str = None) -> str:
    """Write-up za analysis-only dane — late runde s premalo meceva za tiket.

    Sazetak IZVJESTAVA o vec donesenim odlukama; ne odlucuje nista i ne upisuje se
    nigdje kao pick. Vidi veliki blok komentara iznad za povijest kvara od
    29.08.2026 i tri sloja zastite.
    """
    if not matches:
        return "No main-tour matches available for analysis today."

    prompt = _analysis_only_prompt(matches, reason)

    # Strop skalira s brojem meceva (1 recenica po picku); analysis-only je ogranicen
    # na 12 meceva, pa je strop ~13 — dovoljno da nista ne reze.
    max_tok = min(1300, 350 + len(matches) * 75)

    def _ask(extra=""):
        client = _get_client()
        response = client.messages.create(
            model=CLAUDE_MODELS["analysis"],
            max_tokens=max_tok,
            messages=[{"role": "user", "content": prompt + extra}]
        )
        return response.content[0].text.strip()

    try:
        text = _ask()
        # (2) deterministicka provjera + jedan retry + kirurski popravak.
        flips = _writeup_flips(text, matches)
        if flips:
            wrong = "; ".join(
                "match %d the selection is %s — NOT %s"
                % (idx + 1, matches[idx].get("pick", ""), _opponent_of(matches[idx]))
                for idx, _ in flips)
            print("  [WRITE-UP] sazetak imenovao protivnika u %d meca — retry (%s)"
                  % (len(flips), wrong))
            text = _ask("\n\nCORRECTION — your previous draft named the wrong winner. "
                        "Fix these and keep everything else: %s." % wrong)
            flips = _writeup_flips(text, matches)
            if flips:
                print("  [WRITE-UP] i drugi pokusaj promasio u %d meca — "
                      "zamjena determinstickim tekstom" % len(flips))
                text = _repair_flips(text, matches, flips)
        return text
    except Exception as e:
        print("Greška analysis-only write-upa: %s" % e)
        picks_str = ", ".join("%s (%.0f%%)" % (m["pick"], m["confidence"]) for m in matches)
        return ("Analysis only — %d match(es) available today, insufficient for a full "
                "ticket. Predictions: %s." % (len(matches), picks_str))


def _apply_daily_limits(candidates: list) -> list:
    """
    Pre-filtrira kandidate: max N po (turniru, datum) prema DAILY_MATCH_LIMITS.
    Unutar svake grupe zadržava top N po confidence-u.
    Ovo se poziva PRIJE kombinatorike tako da motoru uvijek ostaje čist pool.
    """
    today_str = today_zagreb().isoformat()
    tomorrow_str = tomorrow_zagreb().isoformat()

    groups: dict = {}
    for p in candidates:
        m = p.get("match", {})
        tournament = m.get("tournament", "unknown")
        date = (m.get("date", "") or "")[:10]
        groups.setdefault((tournament, date), []).append(p)

    result = []
    for (tournament, date), group in groups.items():
        level = group[0].get("match", {}).get("level", "ATP 250")
        limits = DAILY_MATCH_LIMITS.get(level, {"today": 2, "tomorrow": 2})

        if date == today_str:
            limit = limits["today"]
        else:
            limit = limits["tomorrow"]  # sutra ili dalje — konzervativniji limit

        if limit == 0:
            continue  # Challenger/Qualifying — preskačemo

        group_sorted = sorted(group, key=lambda p: (p.get("confidence") or 0), reverse=True)
        result.extend(group_sorted[:limit])
        if len(group_sorted) > limit:
            print(f"  Daily limit: {tournament} ({date}) — uzeto {limit}/{len(group_sorted)} kandidata")

    return result
