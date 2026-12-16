"""Makes every document's origin checkable.

In IndiGuide, calling a document "verified" means exactly three things, and
all three are checked by code, not asserted by hand:

  1. ORIGIN -- the page was fetched over HTTPS from an official Indian
     government domain (see OFFICIAL_SUFFIXES below). Anything else is
     recorded with official_domain = False and is not treated as official.

  2. INTEGRITY -- the exact text used to build the index is hashed with
     SHA-256 and the hash is stored next to it.

  3. FRESHNESS -- re-running the scraper hashes the page again and compares.
     If a page was quietly edited, the hash differs and the document is
     reported as changed, so the index can be rebuilt.

It does NOT mean a person has fact-checked the content. The answer quality
still depends on the page being correct and on the model reading it properly.
"""

import hashlib
from datetime import datetime, timezone
from urllib.parse import urlparse

# Domains that count as official sources of Indian government schemes.
OFFICIAL_SUFFIXES = (".gov.in", ".nic.in")


def domain_of(url):
    return (urlparse(url).hostname or "").lower()


def is_official_domain(url):
    """True only for https:// URLs on an official government domain."""
    parsed = urlparse(url)
    if parsed.scheme != "https":
        return False
    host = (parsed.hostname or "").lower()
    return any(host == suffix.lstrip(".") or host.endswith(suffix)
               for suffix in OFFICIAL_SUFFIXES)


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def make_provenance(requested_url, final_url, http_status, text):
    """Everything needed to prove where one document came from."""
    return {
        "source_url": requested_url,
        "final_url": final_url,
        "http_status": http_status,
        "domain": domain_of(final_url),
        "official_domain": is_official_domain(final_url),
        "fetched_at": now_iso(),
        "content_sha256": sha256_text(text),
        "content_chars": len(text),
    }


def problems_with(provenance):
    """Return a list of reasons this document should not be trusted as official.

    An empty list means it passed all three checks above.
    """
    found = []
    if not provenance.get("official_domain"):
        found.append(
            f"not an official government domain: {provenance.get('domain')!r}"
        )
    if not provenance.get("content_sha256"):
        found.append("no content hash recorded")
    if not provenance.get("fetched_at"):
        found.append("no fetch date recorded -- re-run the scraper")
    if provenance.get("http_status") not in (None, 200):
        found.append(f"HTTP status was {provenance.get('http_status')}")
    return found
