"""
Model configuration: default weights, tournament hierarchy, constants.
Weights are stored in Supabase (model_weights table) and can be adjusted
automatically by the feedback loop. These are the initial defaults.
"""

# DVIJE OGRADE ZA REVIZIJU (izmjereno 07.08.2026 na Montrealu — vidi MODEL_CHANGELOG).
# Ovo su samo POCETNE vrijednosti; aktivne tezine po podlozi zive u Supabase `model_weights`
# (hard v18, clay v17, grass v12), pa izmjena ovdje ne mijenja nista dok se ne upise nova
# verzija. Biljezi se ovdje jer je ovo mjesto na koje se prvo gleda.
#
# `serve_return` (najveca tezina): mjeri se proxyjima koji su ili napuhani, ili pristrani,
#   ili do 07.08. nisu ni stizali. `hold_pct` je linearni proxy s mnoziteljem 1,9 (API ne daje
#   gem-ove na servisu); `return_points_won` precjenjuje za +2,33pp; break lopte su zbog krivih
#   naziva API polja UVIJEK bile None u promptu. Prije diranja same tezine treba srediti sto
#   ona uopce mjeri — vidi komentare u data_fetcher.get_player_stats i predictor._BP_TO_PROMPT.
#
# `fatigue_injuries`: u Montrealu nema nikakvog signala. Nas pick na 1. mecu turnira 62,0%
#   (n=50), na 2. mecu 70,0% (n=10); tko je odmorniji — mi svjeziji 58,3%, jednako 63,6%,
#   protivnik svjeziji 60,0%. Istovremeno 7 od 11 analiza gubitaka krivi umor, ali u SUPROTNIM
#   smjerovima (jednom "underweighted", drugi put "over-weighted", treci put "misfired in the
#   wrong direction"). Kad se ista korekcija optuzi u oba smjera, to je sum, a ne losa
#   kalibracija. Kandidat za smanjenje — ali tek kad bude cime izmjeriti.
#   >>> IZMJERENO (zapisano 18.10.2026 09:37): povijest (12.324 meca) manje setova na turniru
#   -0,3pp, umorniji u QF+ -0,2pp; dob x umor (stariji uz 6+ setova) -0,2pp; nasi hard pickovi
#   od 04.08. r(setovi 7 dana, ostatak) = -0,04 u obje polovice. Umor dakle ne nosi nista ni u
#   jednom smjeru — kriterij za smanjenje tezine (r <= -0,10 u obje polovice) nije ispunjen,
#   a nije ni za povecanje. Revizija 18.10., tocka 10.
# =============================================================================================
# MJERENJE 26.08.2026 14:01 — hard, tezine v18, n=178 rijesenih analiza (04.-26.08.2026).
# Referentna vrijednost je DEVIGIRANA SuperSport cijena (obje strane; marza 5,13%).
#
# `serve_return` (22-23%, najveca tezina): sezonske servisne/povratne brojke NE razdvajaju
#   nase pogotke od promasaja. Dohvaceno za svih 105 igraca iz uzorka; drift naspram onoga
#   sto je model tada vidio je 0,02pp, dakle to su tocno te brojke. r(jaz nas-protivnik,
#   pogodak), n=139:
#       ukupni servis +0,006 | 1. servis -0,006 | 2. servis +0,024 | 1. servis IN +0,019
#       asovi +0,010 | dvostruke greske +0,002 | hold +0,006 | povrat -0,059 (pond.)
#       BP spasene +0,009 | BP iskoristene -0,031 | break% -0,052 | hold iz BP +0,020
#   Sve P > 0,49. Srednji jazovi su isti do druge decimale (servis +1,77 u dobitcima naspram
#   +1,74 u gubitcima). Nije rijec o kolinearnosti s cijenom (r=+0,177) ni s ELO-om (+0,181) —
#   brojka je slabo povezana sa svime. KANDIDAT ZA SMANJENJE, ali tek kad se zna cime se
#   oslobodjena tezina popunjava (vidi nalaze 5A i 3 u MODEL_CHANGELOG 26.08.2026).
#
# `fatigue_injuries` (12%): iz `player_match_history` (uz zastitu od curenja) sirovo izgleda
#   OBRNUTO od ocekivanja — nas pick s 2+ meca u zadnjih 3-9 dana 65,3%, odmorniji 47,4%
#   (r=+0,172 P=0,049). Pod kontrolom cijene efekt pada na -0,9 naspram -8,7pp i predznak se
#   okrece u pojasu 62%+. Sam po sebi preslab. ALI kao INTERAKCIJA s rundom je najjaci
#   mehanizam koji smo nasli: u R16/QF, kad je PROTIVNIK odigrao 2+ meca u 3-9 dana,
#   prolazimo 35,0% (n=20) naspram 59,7% ocekivano — -24,7pp, z=-2,30, ROI -47%; ista
#   situacija u ostalim rundama +10,2pp. Nije rijec o tezini nego o pravilu 1 u promptu.
#
# NOVO, JOS NIJE U MODELU (3 signala koja prezivljavaju kontrolu cijene, runde i split-half):
#   1. prosjecni hard-ELO zadnjih 5 protivnika naseg picka < 1700 -> 41,0% (n=39), -19,0pp,
#      z=-2,48, ROI -37,1%; >= 1700 -> +2,5pp. r=+0,252 P=0,0028.
#   2. nas pick stariji od protivnika 4+ godine -> 42,9% (n=42), -15,4pp, z=-2,08, ROI -31,6%;
#      monotono kroz 5 razreda, r=-0,228 P=0,0069. Dob je od 15.08. NAMJERNO izvan prompta.
#   3. runda R16/QF -> -13,3pp (z=-2,31) naspram +3,7pp u ostalim rundama; bootstrap
#      95% [-31,4, -2,5]; drzi se u 3/3 turnira i sva tri pojasa cijene.
#   OGRADA OD 28.08.2026 19:58: oznake rundi jos uvijek plutaju. Isti mec je isti dan
#   dobio SF pa QF kad je run pokrenut dvaput (`_verify_late_rounds` dvostruko broji
#   danasnje meceve). U bazi Winston-Salema stajalo je 10 "QF" (turnir smije 4) i 3 "SF"
#   (smije 2). Nalaz nije pao — drzi se u 3/3 turnira i prezivljava kontrolu cijene — ali
#   dio "QF" redaka su vjerojatno polufinala i obrnuto. Premjeriti nakon popravka.
# =============================================================================================
DEFAULT_WEIGHTS = {
    "elo_ranking":          22.0,  # ELO (surface-specific weighted higher than ATP ranking) + opponent quality
    "surface_style":        20.0,  # Surface win rate + style matchup + playing hand
    "serve_return":         22.0,  # Hold%, break%, serve points won%, return dominance
    "recent_form":          17.0,  # Form last 5-10 matches (opponent-quality adjusted)
    "fatigue_injuries":     11.0,  # Fatigue, injuries, days rest, age, match load
    "h2h_context":           4.0,  # H2H (min 3 recent matches), tournament context, round, weather
    "tournament_trajectory": 4.0,  # In-tournament W/L momentum, current run quality, hot-hand signal
}

# Prioritet pri sortiranju i pri bodovanju kombinacija. NIJE mjera kvalitete picka.
# "Davis Cup" dodan 19.09.2026 11:20 — vidi DAVIS_CUP_ON_TICKETS ispod za puno
# obrazlozenje. Postavljen je IZMEDJU 500 i 250: igraju ga vrhunski igraci (Zverev,
# Auger-Aliassime, Shelton, Mensik), ali o njemu nemamo nijedan razrijesen redak.
# "ITF Futures" dodan istog dana — prije je tiho padao na "ATP 250".
TOURNAMENT_LEVELS = {
    "Grand Slam": 100,
    "ATP Masters 1000": 85,
    "ATP Finals": 85,        # 14.12.2026 09:32: vlastita razina (do danas tiho "ATP 250"); prioritet kao Masters
    "ATP 500": 65,
    "Davis Cup": 60,
    "ATP 250": 45,
    "ATP Challenger": 25,
    "ATP Qualifying": 10,
    "ITF Futures": 5,
}

# ── KOJE SE RAZINE UOPCE DOHVACAJU I ANALIZIRAJU (19.09.2026 14:07) ─────────────
#
# POVOD — KVAR: 19.09.2026 u 11:57 dnevni run je zavrsio u 20 sekundi bez ijedne
# predikcije. `run_daily` je imao VLASTITI, rucno prepisan popis razina:
#
#     _MAIN_TOUR_LEVELS = {"Grand Slam", "ATP Masters 1000", "ATP 500", "ATP 250"}
#
# Davis Cup je istoga jutra postao vlastita razina, ali taj popis nitko nije dopunio,
# pa je svih 14 Davis Cup meceva ispalo PRIJE dohvata podataka ("Filtered out 27
# non-main-tour matches" -> "0 main-tour scheduled"). Sve nizvodno — screenshot gate,
# runde, Davis Cup blok u promptu, stanje susreta — bilo je ispravno i nije se ni
# izvrsilo. Testovi su promasili jer su provjeravali `ticket_builder._is_main_tour`,
# DRUGU kapiju, koja Davis Cup uredno propusta.
#
# POUKA I ZASTO JE SADA OVAKO: ista politika bila je prepisana na dva mjesta, pa se
# jedno azuriralo a drugo ne. Zato postoji SAMO `NEVER_ANALYZED_LEVELS`, a oba popisa
# se iz njega izvode. Izvodi se ODUZIMANJEM, ne nabrajanjem, namjerno: nova razina
# tako sama od sebe UDJE u analizu umjesto da tiho ispadne. Isto nacelo kao kod
# `tier=None` — kvar koji se vidi bolji je od kvara koji se ne vidi.
#
# Tri kapije, namjerno razlicite, ali sve iz ovog jednog popisa:
#   ANALYSIS_LEVELS         `run_daily`      dohvacamo li podatke i zovemo li Claude
#   _NON_TICKET_LEVELS      `ticket_builder` smije li pick u kombinaciju
#   DAILY_MATCH_LIMITS      `ticket_builder` koliko kandidata po turniru i danu
# EKIPNA NATJECANJA VAN (13.12.2026 20:43, korisnikova odluka u zimskoj reviziji): razina "Davis Cup"
# (po imenu hvata Davis Cup, United Cup, BJK Cup, ATP Cup i Laver Cup — `utils.helpers.TEAM_EVENT_KEYWORDS`)
# više se NE analizira: nema plaćenih poziva, nema prikaza, nema tiketa. K14 se ne provodi (5 riješenih
# od potrebnih 20). Povijesni retci ostaju u bazi. Prije: Davis Cup se analizirao, ali nije išao na
# tiket (`DAVIS_CUP_ON_TICKETS`, 19.09.2026). Revizija 13.12.2026, DESIGN_DOC P3.
NEVER_ANALYZED_LEVELS = {"ATP Challenger", "ATP Qualifying", "ITF Futures", "Davis Cup"}

ANALYSIS_LEVELS = set(TOURNAMENT_LEVELS) - NEVER_ANALYZED_LEVELS

# ── DAVIS CUP NA TIKETU: PREKIDAC (19.09.2026 11:20) ────────────────────────────
#
# False = Davis Cup se ANALIZIRA i prikazuje, ali NE ulazi u kombinaciju tiketa.
# True  = ulazi kao i svaki drugi meč.
#
# ZASTO JE ZADANO False, a ne iz opreza nacelno:
# Davis Cupu nedostaju TRI od cetiri stvari koje su se kod nas ikad pokazale korisnima,
# i to sve odjednom (izmjereno 19.09.2026):
#
#   povijest na turniru   nas NAJJACI prediktor (r=+0,167 P=0,0036 n=275)
#                         -> 0 redaka od 799 u `tournament_history`. Uvijek "no trace".
#   konsenzus kladionica  jedini nalaz koji je PROSAO kapiju (edge +10,5pp)
#                         -> The Odds API NEMA Davis Cup. Provjereno: jedini aktivni
#                            tenis kljuc bio je `tennis_wta_guadalajara_open`.
#                            Bonus u `_score_combo` se dakle nikad ne pali.
#   prosjek s turnira     K12, uveden 13.09.2026
#                         -> susret ima najvise 2 singla po igracu, prag je 2 -> N/A.
#
# Ostaje ELO (pokrivenost 28/28 igraca, provjereno), sezonske serve/return brojke,
# forma, H2H, gradja i podloga. To je solidno, ali osjetno tanji citac nego inace.
#
# Uz to model NEMA POJMA o dvije stvari koje u Davis Cupu odlucuju:
#   - domaci teren i zemlja (domacin bira podlogu da odgovara svojima);
#   - MRTVI RUBBERI — susret ide na 5 meceva kroz dva dana, pa ako je vec 3:0,
#     zadnja dva cesto igraju zamjene i nikome nista ne znace.
#
# Korpus: 0 Davis Cup redaka od 627. Nulta kalibracija.
#
# KAKO OVO PROMIJENITI: postavi na True. Nista drugo ne treba dirati — `_NON_TICKET_LEVELS`
# u `ticket_builder` se izvodi iz ove zastavice. Razuman trenutak za to je kad skupimo
# dvadesetak razrijesenih Davis Cup redaka, pa se stopa pogodaka moze usporediti s
# nasom baznom (64,8%).
DAVIS_CUP_ON_TICKETS = False

SURFACE_MAP = {
    "clay": "Clay",
    "hard": "Hard",
    "grass": "Grass",
    "indoor_hard": "Indoor Hard",
    "carpet": "Carpet",
}

# Struktura tiketa — UJEDNAČENA za sve podloge (korisnikova odluka, 26.07.2026;
# raspon revidiran 08.09.2026 12:07, vidi blok neposredno iznad TICKET_CONFIG-a). Prije: 4-7 parova / 6.5-40 uz surface override
# za clay (6.5-30, max 6) i hard (max 6). Razlog ujednačavanja: manje parova = manja
# izloženost akumulator-matematici, a jedinstvena pravila su lakša za praćenje.
# Kad ima premalo mečeva za minimalan broj parova, sustav i dalje ide u analysis-only.
# ── REVIZIJA 08.09.2026 12:07 (korisnikova odluka + mjerenje) ─────────────────
# Struktura: 3-6 parova, kombinirana kvota 4,0-50,0. Prije: 4-6 parova / 6,0-40,0.
# Prag pouzdanosti: 63 -> 60.
#
# ZASTO RASPON: simulacija na 36 stvarnih dana od 04.08.2026 (302 razrijesene analize,
# ulog 50 po tiketu). VAZNO: brojke ispod su iz simulacije koja poziva STVARNI
# `_find_best_combination` i `_score_combo`, ne skicu. Prva skica je imala `break` nakon
# prvog broja nogu koji da valjanu kombinaciju — kod ga NEMA (prolazi sve od max do min i
# bira po bodovima) — pa je precijenila i broj nogu i gubitak. Ako se ovo ikad ponovno
# mjeri, mora ici kroz pravi kod.
#     4-6 para, 6-40, conf 63 (staro)    9 dana   0W- 9L   ROI -100,0%   noge 4x7, 5x2
#     3-6 para, 4-50, conf 60 (novo)    20 dana   3W-17L   ROI  -34,6%   noge 3x14, 4x5, 6x1
#     isti raspon uz stari prag 63      14 dana   2W-12L   ROI  -37,5%
#     3-6 para, 3-50, conf 60           24 dana   5W-19L   ROI  -29,1%
#     2-6 para, 2,5-50, conf 60         28 dana   7W-21L   ROI  -30,7%
#     1 par (najbolji dnevni)           35 dana  23W-12L   ROI   -6,9%
# Novi raspon je bitno bolji od starog (-100% -> -34,6%) ali NIJE pozitivan. Bodovanje
# stvarno preferira manje nogu: trojac je izabran 14 od 20 dana, sto je i bila namjera.
# NIJEDNA struktura tiketa sama po sebi nije pozitivna — ni jedan par (-6,9%). Jedina
# pozitivna skupina u cijelom paketu je trzisni konsenzus (vidi _CONSENSUS_GAP_MIN u
# agent/ticket_builder.py): gap>=+1pp daje +11,3% ROI ravnim ulogom.
# Korisnik je odabrao 3-6 uz punu svijest o tome (poruka 08.09.2026).
#
# ZASTO PRAG 60: pojedinacne oklade ravnim ulogom, isto razdoblje:
#     conf >= 63 (stari prag)  n=185  63,2%  ROI -12,5%  bootstrap CI [-22,8%, -2,4%]
#     conf >= 60 (novi prag)   n=269  65,4%  ROI  -7,1%
#     conf 60-63               n= 84  70,2%  ROI  +4,7%
#     conf 63-65               n= 97         ROI  -8,4%
#     conf 65-68               n= 45         ROI -35,4%
# Interval za conf>=63 NE prelazi nulu — to je jedini statisticki cvrst nalaz u paketu,
# i negativan je. Prag 63 je aktivno birao skupinu koja gubi. Spusten na 60, NE nize:
# 58-60 je bucan i split-half mu okrece predznak (-5 / +11).
# Vidi i memoriju "confidence-je-mrtva-varijabla" — ovo joj je treca neovisna potvrda.
#
# VRACENO NA 63 — 04.10.2026 19:22, korisnikova odluka (revizija 04.10.2026, kandidat K1).
# Pravilo zapisano 08.09. ("ako skupina 60-63 na sljedecem dovrsenom turniru padne ispod
# nule uz n>=25, prag se vraca na 63") okinulo je na prvim turnirima cijelima u eri
# bccf4742 (Peking + Tokio):
#     conf 60-63   n=26  -17,9pp naspram devigirane cijene   (cijeli novi uzorak n=30, -13,8pp)
#     conf >= 63   n=17  +12,2pp
#     od 08.09.: 60-63 n=54 -7,5pp | >=63 n=34 +5,0pp
# OGRADA (skeptik): ista skupina bila je +3,1pp (30.08.) i +9,3pp (US Open) — okretanje
# predznaka izmedju razdoblja je obrazac suma; pouzdanost i dalje ne nosi informaciju
# (r(odmak od cijene, ishod) = -0,044, n=466). Prag dakle mijenja KOLIKO CESTO igramo,
# ne edge. Uz 3-6 parova i kvotu >= 4,0 prag 63 daje tiket u ~4 od 17 dana (prag 60: 11).
# Drugi razlog: kazna za pojas 65-68 (`predictor._apply_measured_penalties`) spusta te
# pickove za 5pp — uz prag 60 su opet prolazili na tiket (od 08.09. 7 nogu, -8,3pp); uz
# 63 kazna opet radi ono za sto je uvedena. Vidi revizije/2026-10-04/REVIZIJA_2026-10-04.md.
TICKET_CONFIG = {
    "stake": 50.0,
    "min_matches": 3,
    "max_matches": 6,
    "min_combined_odds": 4.0,
    "max_combined_odds": 50.0,
    "min_confidence": 63.0,
    "fallback_confidence": 58.0,
    "last_resort_confidence": 55.0,
}

# NOS-ODLUKA (08.11.2026 12:37, korisnikova odluka nakon revizije Pariza: "moramo dati nosu moć da donosi
# odluke ... ne zanima me ako je rezultat slučajan na malom uzorku"). Uvedeno BEZ kapije, na izričit
# korisnikov zahtjev. Prekidači za povratak na stari izbor bez diranja koda:
#   NOS_ODLUKA_ON     — nos (Nose + nos-ploča + scouting, težine `config/nos_tezine.json`) pomiče
#                       pouzdanost ZA TIKET najviše ±6 boda (`agent/nos_odluka.py`);
#   NOS_AUTSAJDER_ON  — najviše jedna noga na autsajdera kad Nose vidi vrijednost na protivniku a model
#                       nije uvjeren (`ticket_builder._nos_autsajder_u_tiket`).
# Modelova pouzdanost i dalje ide u bazu; nos-odluka i "tiket bez nosa" bilježe se u snapshotu.
NOS_ODLUKA_ON = True
NOS_AUTSAJDER_ON = True
# P2 (13.12.2026 20:55, korisnikova odluka "opcija (a)" u zimskoj reviziji): nos-autsajder NE igra protiv
# picka kojeg je nos sam POTVRDIO (ocjena >= +1), osim uz evidentirani override (danas ga nema).
# False = P2 aktivan (zadano). True = staro ponašanje (nos-autsajder smije i protiv potvrđenog picka).
# ISKRENO (simulacija hodom naprijed 27.09.–22.11.2026, `revizije/2026-12-13/skripte/r_p6_sim.py --p2`):
#   s P2  : 28 tiketa, 7 dobitnih, ROI +23%, edge nogu +10,7pp
#   bez P2: 33 tiketa, 8 dobitnih, ROI +40%, edge nogu +11,1pp
# Razlika je JEDAN dobitni tiket (unutar slučajnosti), ali smjer nije u korist P2. P2 je uveden zbog
# dosljednosti (u 4 od 5 stvarnih slučajeva nos je pick potvrdio pa igrao protivnika). Mjeri se kao K27c.
NOS_AUTSAJDER_PROTIV_POTVRDI = False

# Surface-specifični overridi UKINUTI 26.07.2026 (korisnikova odluka): sve podloge sada
# dijele istu strukturu iz TICKET_CONFIG-a. Prazan dict znači "nema override-a" i
# _apply_surface_overrides tiho prolazi bez ikakve izmjene.
# NAPOMENA za buduće revizije: EV pri našem stvarnom pogotku (~63% po picku) traži
# kombiniranu kvotu ~6.0 za 4 para, ~9.3 za 5 i ~14.6 za 6 parova da bi tiket bio na nuli.
# Fiksni donji prag 6.0 znači da su tiketi s 5-6 parova pri dnu raspona matematički
# nepovoljni — kandidat za sljedeću reviziju (min_combined_odds koji skalira s brojem nogu).
#
# POTVRĐENO MJERENJEM 08.08.2026 11:35: stvarni pogodak je 60,9% po nozi (198/325), dakle
# NIŽI od 63% na kojem je gornji račun rađen — prag za nulu je time još viši. Ishodi po
# broju parova: 4 para 2W-19L, 5 parova 1W-14L, 6 parova 1W-7L (ukupno 4W-41L, ROI -43%),
# dok su same noge tek 1,7pp od nule. Gubitak dolazi iz množenja, ne iz loših pickova.
#
# KORISNIKOVA UPUTA UZ TO (08.08.2026): granice 4-6 parova i 6-40 kvote OSTAJU nepromijenjene,
# i cilj NIJE uvijek slagati četiri para pri dnu raspona. Naprotiv — pet ili šest parova je
# poželjno kad ih prati odgovarajuća kvota (20, 32), a odluku o riziku i graničnoj korisnosti
# donosi model. Ono što ovaj račun kaže nije "manje parova", nego "ako uzimaš više parova,
# moraš biti plaćen za njih": šesterac na kvoti 6,5 je matematički osuđen, šesterac na 32 nije.
# Zato je kandidat za reviziju SKALIRAJUĆI donji prag, ne pomicanje broja parova.
SURFACE_TICKET_OVERRIDES = {}

# Max kandidata po turniru po danu (danas vs sutra)
# Ovo je pre-filter PRIJE kombinatorike — ne limit na tiketu
# Max kandidata po TURNIRU po DANU koji ulaze u kombinatoriku tiketa (ne u analizu —
# analysis-only ostaje na 12, vidi _ANALYSIS_ONLY_MAX_PICKS). Ograničava izloženost
# jednom turniru. Podignuto na 6 posvuda 01.08.2026 (bilo 5 za "tomorrow"): otkad
# prozor pokriva i prekosutra, jedan turnir zna dati 13+ screenshotanih parova, a
# stari limit od 5 je bespotrebno rezao izbor. Challenger/Qualifying ostaju 0 —
# to je politička isključenost, ne kapacitet.
DAILY_MATCH_LIMITS = {
    "Grand Slam":       {"today": 7, "tomorrow": 6},
    "ATP Masters 1000": {"today": 6, "tomorrow": 6},
    "ATP Finals":       {"today": 6, "tomorrow": 6},   # 14.12.2026 09:32 (nova razina)
    "ATP 500":          {"today": 6, "tomorrow": 6},
    # Davis Cup (19.09.2026): 6 kao i ostali.
    # ISPRAVAK 19.09.2026 14:07: ovdje je pisalo "ovo je limit ANALIZE, ne tiketa".
    # Netocno. `DAILY_MATCH_LIMITS` se cita na JEDNOM mjestu — `_apply_daily_limits` u
    # `ticket_builder`, koji reze KANDIDATE ZA TIKET, dakle vec nakon analize. Broj
    # analiza ogranicava iskljucivo screenshot gate. Dok je `DAVIS_CUP_ON_TICKETS=False`
    # ovaj redak nema nikakav ucinak i stoji spreman za dan kad se prekidac upali.
    # 13.12.2026 20:43: ekipna natjecanja potpuno van (NEVER_ANALYZED_LEVELS) -> limit 0, kao Challenger.
    "Davis Cup":        {"today": 0, "tomorrow": 0},
    "ATP 250":          {"today": 6, "tomorrow": 6},
    "ATP Challenger":   {"today": 0, "tomorrow": 0},
    "ATP Qualifying":   {"today": 0, "tomorrow": 0},
    "ITF Futures":      {"today": 0, "tomorrow": 0},
}

WEIGHT_ADJUSTMENT = {
    "step": 3.0,        # max % per correction (Claude decides 0.5-3 based on pattern strength)
    "max_shift": 8.0,   # max total shift from starting point
    "min_weight": 1.0,  # no factor can drop below 1%
    "max_weight": 35.0, # no factor can exceed 35%
}

# "analysis" (18.07.2026, korisnikova odluka): Haiku -> Sonnet, uz output_config effort="high"
# na samom analyze_match pozivu (vidi predictor.py; "xhigh" NIJE podržan za ovaj model — API
# 400 "Supported levels: high, low, max, medium"). Razlog: jezgra predikcije (pick/confidence/
# fair_odds) je najvažnija odluka u cijelom pipelineu — sve nizvodno (filteri, kombinatorika)
# samo radi s brojkama koje ovaj poziv već odluči. Povod: precjenjivanje pouzdanosti (~7-16pp)
# otkriveno NEOVISNO na sve tri podloge — sumnja da je riječ o svojstvu modela, ne podloge.
#
# "feedback" (18.07.2026, isti dan): Haiku -> Sonnet, isti output_config effort="high" na oba
# poziva u feedback_analyzer.py (analiza gubitka + prijedlog korekcije težina). Drugi od ta dva
# poziva izravno mijenja žive težine za sve buduće predikcije — najveći utjecaj po pozivu u
# cijelom večernjem jobu. Volumen je nizak (max 5 loss-analiza + povremeni weight-prijedlog tek
# nakon 5+ novih analiza), pa je dodatni trošak trivijalan; očekivana dobit manja nego kod
# "analysis" jer je ovo slobodno pisanje objašnjenja, ne kalibrirana brojčana procjena.
CLAUDE_MODELS = {
    "analysis": "claude-sonnet-4-6",
    "ticket_writer": "claude-sonnet-4-6",
    "feedback": "claude-sonnet-4-6",
    "odds_extraction": "claude-sonnet-4-6",
}
