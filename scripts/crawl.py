from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings
from app.crawler.pipeline import crawl
from app.db import configure_session, SessionLocal


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-pages", type=int)
    args = parser.parse_args()
    configure_session()
    with SessionLocal() as session:
        stats = crawl(get_settings(), session, args.max_pages)
    print(stats)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
