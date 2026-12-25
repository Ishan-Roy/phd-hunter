"""Job boards. One small module per board, or per family of sites that share a system.

A board is a function `search(query, pages, spec)` that returns `base.Found`,
a list of postings. `BOARDS` says how to call each one. Universities that run
on a shared system (Varbi, SuccessFactors) are one line each in
reference/universities.json. See docs/ADDING_A_BOARD.md.
"""
import json
from collections import namedtuple
from functools import partial
from pathlib import Path

import web
from . import (aalto, academics, academictransfer, ellis, ethz, euraxess, inria, jobbnorge, jobsacuk, kth,
               successfactors, tum, varbi)

UNIVERSITIES = Path(__file__).resolve().parent.parent.parent / "reference" / "universities.json"

# search    the function
# feed      True: lists everything, walked once. False: a search page, called once per query.
# doctoral  True: every result is a doctoral post, whatever its title says.
# home      a page of the site, for the robots.txt check in doctor.py
Board = namedtuple("Board", "search feed doctoral home")

BOARDS = {
    "euraxess": Board(euraxess.search, True, False, "https://euraxess.ec.europa.eu/jobs/search"),
    "academictransfer": Board(academictransfer.search, False, False, "https://www.academictransfer.com/en/jobs/"),
    "jobsacuk": Board(jobsacuk.search, False, True, "https://www.jobs.ac.uk/search/"),
    "jobbnorge": Board(jobbnorge.search, True, True, "https://publicapi.jobbnorge.no/v3/Jobs"),
    "academics": Board(academics.search, False, False, "https://www.academics.com/jobs"),
    "ethz": Board(ethz.search, True, True, "https://jobs.ethz.ch/site/index"),
    "kth": Board(kth.search, True, True, "https://www.kth.se/lediga-jobb"),
    "tum": Board(tum.search, True, True, "https://jobs.tum.de/stellen"),
    "aalto": Board(aalto.search, True, True, "https://www.aalto.fi/en/open-positions"),
    "inria": Board(inria.search, True, True, "https://jobs.inria.fr/public/classic/en/offres"),
    "ellis": Board(ellis.search, True, True, "https://ellis.eu/research/jobs"),
}
ADVERTS = {"www.jobbnorge.no": jobbnorge.advert}  # sites whose advert pages need their own way of reading
FAMILIES = {"varbi": varbi, "successfactors": successfactors}


def advert_html(url):
    """The HTML of one advert, wherever it comes from."""
    host = url.split("/")[2].lower() if url.count("/") >= 2 else ""
    return ADVERTS[host](url) if host in ADVERTS else web.fetch(url, timeout=35)


def universities():
    """name -> entry, for the sites listed in reference/universities.json."""
    listed = json.loads(UNIVERSITIES.read_text(encoding="utf-8"))
    return {name: spec for name, spec in listed.items() if not name.startswith("_")}


for _name, _uni in universities().items():
    _family = FAMILIES[_uni["system"]]
    BOARDS[_name] = Board(partial(_family.search, _name, _uni), True, True, _family.home(_uni))


def enabled(name, sources):
    """Is this board switched on in config/search.json? Boards a config does not mention are on."""
    if name in universities() and not sources.get("universities", {}).get("enabled", True):
        return False
    return sources.get(name, {}).get("enabled", True)
