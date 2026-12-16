"""Downloads each scheme's official page and records where it came from.

    python scripts/scraper.py --check          # just test the URLs
    python scripts/scraper.py --all            # download every scheme
    python scripts/scraper.py --scheme sire    # download one
    python scripts/scraper.py --verify         # re-check what is on disk

Each page is saved to data/raw/<scheme_id>.json together with a provenance
block (see scripts/provenance.py for what "verified" means here).
"""

import argparse
import json
import sys
from pathlib import Path

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
import provenance as prov
from schemes import SCHEMES, by_id

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"

HEADERS = {"User-Agent": "IndiGuide/1.0 (student project; contact via GitHub)"}
TIMEOUT = 30


def extract_text(html):
    """Turn the page HTML into plain text, preferring the main content block."""
    soup = BeautifulSoup(html, "html.parser")
    container = soup.find("div", class_="content") or soup.find("main")
    target = container if container else soup
    return target.get_text(separator="\n", strip=True)


def fetch(scheme):
    """Download one scheme page. Returns (record, error_message)."""
    url = scheme["url"]
    if not prov.is_official_domain(url):
        return None, f"{url} is not an https:// official government domain"

    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    except requests.RequestException as exc:
        return None, f"could not reach {url}: {exc}"

    if response.status_code != 200:
        return None, f"{url} returned HTTP {response.status_code}"

    text = extract_text(response.text)
    if len(text) < 500:
        return None, f"{url} gave only {len(text)} characters -- page layout may have changed"

    record = {
        "scheme_id": scheme["id"],
        "scheme_name": scheme["name"],
        "text": text,
        "provenance": prov.make_provenance(
            requested_url=url,
            final_url=str(response.url),
            http_status=response.status_code,
            text=text,
        ),
    }
    return record, None


def save(record):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = RAW_DIR / f"{record['scheme_id']}.json"
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def cmd_check():
    """Only test whether each configured URL serves a usable page."""
    print("Checking scheme URLs:\n")
    unconfirmed = []
    for scheme in SCHEMES:
        record, error = fetch(scheme)
        if error:
            print(f"  FAIL  {scheme['id']:<6} {error}")
            unconfirmed.append(scheme["id"])
        else:
            chars = record["provenance"]["content_chars"]
            flag = "" if scheme["confirmed"] else "   (set confirmed=True in scripts/schemes.py)"
            print(f"  OK    {scheme['id']:<6} {chars} characters{flag}")
    if unconfirmed:
        print(
            "\nFix the URLs above in scripts/schemes.py, or remove those entries. "
            "Nothing was saved."
        )
    return 1 if unconfirmed else 0


def cmd_download(scheme_ids):
    changed, failed = [], []
    for scheme_id in scheme_ids:
        scheme = by_id(scheme_id)
        if scheme is None:
            print(f"  FAIL  {scheme_id}: not in scripts/schemes.py")
            failed.append(scheme_id)
            continue

        record, error = fetch(scheme)
        if error:
            print(f"  FAIL  {scheme_id}: {error}")
            failed.append(scheme_id)
            continue

        existing_path = RAW_DIR / f"{scheme_id}.json"
        old_hash = None
        if existing_path.exists():
            old = json.loads(existing_path.read_text(encoding="utf-8"))
            old_hash = old.get("provenance", {}).get("content_sha256")

        new_hash = record["provenance"]["content_sha256"]
        save(record)

        if old_hash is None:
            print(f"  NEW   {scheme_id}: saved ({record['provenance']['content_chars']} chars)")
            changed.append(scheme_id)
        elif old_hash != new_hash:
            print(f"  CHANGED {scheme_id}: the page differs from the saved copy")
            changed.append(scheme_id)
        else:
            print(f"  SAME  {scheme_id}: unchanged since last fetch")

    if changed:
        print("\nContent changed. Rebuild the index:")
        print("  python scripts/clean.py && python scripts/embed.py")
    return 1 if failed else 0


def cmd_verify():
    """Re-check the provenance of everything already on disk."""
    files = sorted(RAW_DIR.glob("*.json")) if RAW_DIR.exists() else []
    if not files:
        print("No documents in data/raw/. Run: python scripts/scraper.py --all")
        return 1

    bad = 0
    for path in files:
        record = json.loads(path.read_text(encoding="utf-8"))
        found = prov.problems_with(record.get("provenance", {}))
        stored = record["provenance"].get("content_sha256")
        if stored and prov.sha256_text(record["text"]) != stored:
            found.append("stored text does not match its own hash (file was edited)")
        if found:
            bad += 1
            print(f"  FAIL  {record['scheme_id']}")
            for problem in found:
                print(f"          - {problem}")
        else:
            print(f"  OK    {record['scheme_id']}  {record['provenance']['domain']}"
                  f"  fetched {record['provenance']['fetched_at']}")
    print(f"\n{len(files) - bad} of {len(files)} documents passed all checks.")
    return 1 if bad else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="test the URLs, save nothing")
    group.add_argument("--all", action="store_true", help="download every scheme")
    group.add_argument("--scheme", metavar="ID", help="download one scheme")
    group.add_argument("--verify", action="store_true", help="re-check saved documents")
    args = parser.parse_args()

    if args.check:
        return cmd_check()
    if args.verify:
        return cmd_verify()
    if args.all:
        return cmd_download([scheme["id"] for scheme in SCHEMES])
    return cmd_download([args.scheme])


if __name__ == "__main__":
    raise SystemExit(main())
