"""The government schemes IndiGuide covers.

To add a scheme, add an entry below and then run:

    python scripts/scraper.py --check      # do the URLs resolve?
    python scripts/scraper.py --all        # download them
    python scripts/clean.py
    python scripts/embed.py

`confirmed` records whether the URL has actually been opened and checked to
serve that scheme's page. Entries marked False have NOT been checked yet --
run `--check`, fix any URL that fails, and flip the flag yourself.
"""

SCHEMES = [
    {
        "id": "sire",
        "name": "SERB International Research Experience (SIRE)",
        "url": "https://serb.gov.in/page/sire",
        "confirmed": True,
    },
    {
        "id": "crg",
        "name": "Core Research Grant (CRG)",
        "url": "https://serb.gov.in/page/core_research_grant",
        "confirmed": False,
    },
    {
        "id": "tare",
        "name": "Teachers Associateship for Research Excellence (TARE)",
        "url": "https://serb.gov.in/page/tare",
        "confirmed": False,
    },
    {
        "id": "power",
        "name": "Promoting Opportunities for Women in Exploratory Research (POWER)",
        "url": "https://serb.gov.in/page/power",
        "confirmed": False,
    },
]


def by_id(scheme_id):
    """Return one scheme entry, or None."""
    for scheme in SCHEMES:
        if scheme["id"] == scheme_id:
            return scheme
    return None


def ids():
    return [scheme["id"] for scheme in SCHEMES]
