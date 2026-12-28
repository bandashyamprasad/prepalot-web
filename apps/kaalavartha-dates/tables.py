# What dates.py looks for. FESTIVALS is in order of size: when two clash, the one further down gives way.
# ids are the ones in the game (site/js/rewards/events.js and js/events/more/). window = (days before, days after) the main day.
def fest(season, window=(3, 3), lib=(), google=(), **more):
    return {"season": season, "window": window, "lib": list(lib), "google": list(google), **more}

def small(season, window, fixed=None, **more):
    return fest(season, window, more.pop("lib", ()), more.pop("google", ()), small=True, **({"fixed": fixed} if fixed else {}), **{"most": 7, **more})


IN = "indian"
FESTIVALS = {
    "diwali": fest(("10-10", "11-20"), (3, 3), [("IN", r"^Diwali")], [(IN, r"^(Diwali|Deepavali)\b(?!.*holiday)")]),
    "newyear": fest(("01-01", "01-01"), (1, 5), fixed="01-01", from_fixed="Y-1-12-31"),
    "christmas": fest(("12-25", "12-25"), (4, 2), fixed="12-25"),
    "eid": fest(("01-01", "12-31"), (1, 5), [("IN", r"^Eid al-Fitr"), ("SG", r"^Eid al-Fitr")],
                [(IN, r"Eid[- ]ul[- ]Fit|Eid al-Fitr|Ramzan Id|Id-ul-Fitr")], moon=True),
    "lunar": fest(("01-20", "02-21"), (1, 5), [("CN", r"^Chinese New Year \(Spring Festival\)$")],
                  [("china", r"^(Chinese New Year|Spring Festival)(?!.*(Eve|holiday))")]),
    "holi": fest(("02-25", "03-31"), (3, 2), [("IN", r"^Holi$")], [(IN, r"^Holi$")]),
    "dasara": fest(("09-20", "10-31"), (5, 2), [("IN", r"^Dussehra$")], [(IN, r"^Dussehra$")]),
    "pongal": fest(("01-12", "01-17"), (2, 4), [("IN", r"^Pongal$")], [(IN, r"Pongal")]),
    "onam": fest(("08-15", "09-25"), (5, 1), [("IN", r"^Onam$")], [(IN, r"^Onam$")]),
    "ganesh": fest(("08-19", "09-22"), (3, 3), [("IN", r"Ganesh Chaturthi")], [(IN, r"Ganesh Chaturthi")]),
    "eidadha": fest(("01-01", "12-31"), (2, 4), [("IN", r"^Eid al-Adha"), ("SG", r"^Eid al-Adha")],
                    [(IN, r"Bakrid|Eid al-Adha|Id-ul-Zuha")], moon=True),
    "ugadi": fest(("03-18", "04-18"), (3, 3), [("IN", r"Ugadi")], [(IN, r"Ugadi|Gudi Padwa|Chaitra Sukhladi")]),
    "vaisakhi": fest(("04-12", "04-16"), (2, 4), [("IN", r"^Vaisakhi$")], [(IN, r"^(Vaisakhi|Baisakhi)$")]),
    "rakhi": fest(("08-01", "09-03"), (4, 1), [("IN", r"^Raksha Bandhan")], [(IN, r"Raksha Bandhan")]),
    "easter": fest(("03-22", "04-25"), (4, 2), [("IN", r"^Easter Sunday")], [("christian", r"^Easter (Sunday|Day)$")]),
    "gurunanak": fest(("11-01", "11-30"), (3, 3), [("IN", r"Guru Nanak")], [(IN, r"Guru Nanak")]),
    "buddha": fest(("04-25", "06-05"), (3, 3), [("IN", r"Buddha Purnima")], [(IN, r"Buddha Purnima|Vesak")]),
    # eight evenings; may open late when a bigger festival has its first days
    "hanukkah": fest(("11-25", "12-31"), (0, 7), [("IL", r"^Hanukkah")], [("jewish", r"^(Chanukah|Hanukkah)")], core=8),
    # Smaller ones (28 December 2026). small: they only get days that are left when all those above have theirs, and at most `most` of them.
    # beside: it may run next to another festival, so it keeps its own days and takes none away. core: so many days on which it may begin.
    # easter: days from Easter Sunday. nth: (month, weekday with Monday 0, which one).
    "nowruz": small(("03-21", "03-21"), (3, 13), "03-21", beside=True, most=17),
    "carnival": small(("02-03", "03-09"), (4, 14), easter=-47, core=10),
    "roshhashanah": small(("09-05", "10-05"), (4, 3), lib=[("IL", r"^Rosh Hashanah")], google=[("jewish", r"^Rosh Hashana")], core=2),
    "dragonboat": small(("05-28", "06-25"), (2, 4), lib=[("CN", r"^Dragon Boat Festival")], google=[("china", r"^Dragon Boat Festival(?!.*holiday)")], core=5),
    "midautumn": small(("09-08", "10-08"), (3, 5), lib=[("CN", r"^Mid-Autumn Festival")], google=[("china", r"^Mid-?Autumn Festival(?!.*holiday)")], core=5),
    "janmashtami": small(("08-10", "09-12"), (3, 3), lib=[("IN", r"^Janmashtami")], google=[(IN, r"^Janmashtami(?!.*Smart)")], core=3),
    "thanks": small(("11-22", "11-28"), (5, 1), nth=(11, 3, 4), beside=True),
    "halloween": small(("10-31", "10-31"), (6, 1), "10-31", beside=True),
    "muertos": small(("11-02", "11-02"), (1, 5), "11-02", beside=True),
    "lucia": small(("12-13", "12-13"), (3, 2), "12-13", beside=True),
    "mayday": small(("05-01", "05-01"), (2, 3), "05-01", core=3),
    "children": small(("05-05", "05-05"), (0, 9), "05-05", core=8),
    "midsummer": small(("06-24", "06-24"), (3, 3), "06-24"),
    "earthday": small(("04-22", "04-22"), (2, 4), "04-22", core=4),
    "tanabata": small(("07-07", "07-07"), (3, 3), "07-07"),
    "chessday": small(("07-20", "07-20"), (3, 3), "07-20"),
    "friendship": small(("07-30", "07-30"), (1, 7), "07-30", core=5),
    "harvest": small(("10-16", "10-16"), (8, 8), "10-16", core=8),
    "tongues": small(("02-21", "02-21"), (3, 8), "02-21", core=9),
    "wildlife": small(("03-03", "03-03"), (2, 14), "03-03", core=13),
    "janxmas": small(("01-07", "01-07"), (0, 5), "01-07"),
    "snowweek": small(("01-22", "01-22"), (2, 3), "01-22"),
    "firstrain": small(("06-01", "06-01"), (2, 6), "06-01", core=6),
}

# One day a country: its independence day, or its national day where that is the big one. "MM-DD", or None when it moves
# (then the source's date is used). The pattern is matched against the source's name for that day; a country whose
# date no source backs is left out and named in the log.
ANY = r"."   # fixed date: any holiday the source has on that day backs it
_FIXED = """
01-01:HT,SD 01-04:MM 01-26:IN,AU 02-04:LK 02-06:NZ 02-16:LT 02-17:XK 02-23:BN,GY 02-24:EE 02-27:DO 03-03:BG 03-06:GH
03-12:MU 03-17:IE 03-20:TN 03-21:NA 03-23:PK 03-25:GR 03-26:BD 04-04:SN 04-18:ZW 04-27:ZA,SL,TG 05-17:NO 05-20:CM,TL
05-24:ER 05-25:JO,AR 05-26:GE 05-28:AZ,AM 06-05:DK 06-06:SE 06-10:PT 06-12:PH,RU 06-17:IS 06-25:MZ,SI 05-30:HR 06-26:MG
06-30:CD 07-01:CA,RW,BI,SO 07-03:BY 07-04:US 07-05:VE,DZ,CV 07-06:MW,KM 07-09:SS 07-10:BS 07-11:MN 07-14:FR
07-20:CO 07-21:BE 07-26:LR,MV 07-28:PE 07-30:VU 08-01:CH,BJ 08-03:NE 08-05:BF 08-06:BO,JM 08-07:CI 08-09:SG
08-10:EC 08-11:TD 08-15:KR,CG 08-17:ID,GA 08-20:HU 08-24:UA 08-25:UY 08-27:MD 08-31:MY,TT,KG 09-01:UZ,SK
09-02:VN 09-07:BR 09-08:MK,AD 09-09:TJ,KP 09-15:CR,SV,GT,HN,NI 09-16:MX,PG 09-18:CL 09-19:KN 09-21:BZ,MT
09-22:ML 09-23:SA 09-24:GW 09-30:BW 10-01:CN,NG,CY 10-02:GN 10-03:DE 10-04:LS 10-09:UG 10-10:TW,FJ
10-12:ES,GQ 10-24:ZM 10-26:AT 10-28:CZ 10-29:TR 11-01:AG 11-03:PA,DM 11-09:KH 11-11:PL,AO 11-18:LV,MA
11-22:LB 11-25:SR 11-28:AL,MR 11-30:BB 12-01:RO,CF 12-02:AE,LA 12-05:TH 12-06:FI 12-09:TZ 12-11:BF
12-12:KE,TM 12-16:BH,KZ 12-17:BT 12-18:NE,QA 02-11:JP 12-24:LY 12-29:MN
"""
NATIONAL = {}
for part in _FIXED.split():
    mmdd, ccs = part.split(":")
    for cc in ccs.split(","):
        NATIONAL.setdefault(cc, (mmdd, ANY))
# moving days
NATIONAL["IL"] = (None, r"^Independence Day")
NATIONAL["OM"] = (None, r"^National Day")     # the government moves it
NATIONAL["NP"] = (None, r"^Republic Day")     # by the Nepali calendar

# second or third source for the biggest ones
GOOGLE_NATIONAL = {"IN": "indian", "US": "usa", "GB": "uk", "AU": "australian", "CA": "canadian", "CN": "china", "FR": "french",
                   "DE": "german", "BR": "brazilian", "ID": "indonesian", "JP": "japanese", "MX": "mexican", "PH": "philippines",
                   "MY": "malaysia", "SG": "singapore", "ZA": "sa", "NZ": "new_zealand", "IE": "irish", "KR": "south_korea"}
