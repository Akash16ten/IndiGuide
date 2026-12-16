"""Show which chunks a question retrieves, without calling the LLM.

    python scripts/query.py

Useful for checking retrieval on its own: if the right section does not show
up here, no amount of prompting will fix the answer.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rag


def main():
    count = rag.load()
    print(f"{count} chunks indexed across {len(rag.schemes_available())} scheme(s).\n")

    query = input("Ask a question about an Indian government scheme: ")
    for position, chunk in enumerate(rag.retrieve(query), start=1):
        print(f"\n{position}. {chunk['scheme_name']} -- {chunk['section']}")
        print(f"   {chunk['source_url']}")
        print(f"   {chunk['text'][:300]}...")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
