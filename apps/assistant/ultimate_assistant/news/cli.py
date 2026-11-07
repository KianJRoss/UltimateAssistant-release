"""Command-line interface for Ultimate Assistant News Intelligence.
Modeled after FlowFuse CLI patterns.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .crawler import crawl_all, crawl_source
from .newspaper import build_newspaper_edition
from .sources import AI_SOURCES
from .store import NewsStore
from .triage import triage_news_items


def main(argv=None):
    parser = argparse.ArgumentParser(description="Ultimate Assistant AI News Intelligence")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # crawl
    crawl_p = subparsers.add_parser("crawl", help="Crawl news sources")
    crawl_p.add_argument("--source", "-s", help="Specific source to crawl (default: all)")
    crawl_p.add_argument("--db", help="Custom SQLite database path")

    # triage
    triage_p = subparsers.add_parser("triage", help="Triage and tag untriaged items")
    triage_p.add_argument("--limit", "-l", type=int, default=500, help="Max items to triage")
    triage_p.add_argument("--db", help="Custom SQLite database path")

    # edition
    edition_p = subparsers.add_parser("edition", help="Synthesize latest newspaper edition")
    edition_p.add_argument("--title", help="Edition title")
    edition_p.add_argument("--out", "-o", help="File to write edition (e.g. newspaper.html or .md)")
    edition_p.add_argument("--db", help="Custom SQLite database path")

    # status
    status_p = subparsers.add_parser("status", help="Show news store statistics")
    status_p.add_argument("--db", help="Custom SQLite database path")

    # print
    print_p = subparsers.add_parser("print", help="Print latest newspaper edition")
    print_p.add_argument("--format", choices=["markdown", "html"], default="markdown")
    print_p.add_argument("--db", help="Custom SQLite database path")

    # inbox
    inbox_p = subparsers.add_parser("inbox", help="Serve the AI Morning Docket to Canvas")
    inbox_p.add_argument("--show", action="store_true", help="Push to live Canvas overlay")
    inbox_p.add_argument("--db", help="Custom SQLite database path")

    # serve
    serve_p = subparsers.add_parser("serve", help="Run the Web Reader & API server")
    serve_p.add_argument("--port", "-p", type=int, default=8795, help="Port to bind (default 8795)")
    serve_p.add_argument("--host", default="127.0.0.1", help="Host interface (default 127.0.0.1)")
    serve_p.add_argument("--db", help="Custom SQLite database path")

    args = parser.parse_args(argv or sys.argv[1:])
    if not args.command:
        parser.print_help()
        return 0

    store = NewsStore(db_path=getattr(args, "db", None))

    if args.command == "crawl":
        if args.source:
            if args.source not in AI_SOURCES:
                print(f"Unknown source '{args.source}'. Available: {list(AI_SOURCES.keys())}")
                return 1
            print(f"Crawling source '{args.source}'...")
            items = crawl_source(args.source, AI_SOURCES[args.source])
            new_count = 0
            for item in items:
                if store.insert_item(item):
                    new_count += 1
            print(f"Crawled {len(items)} items ({new_count} new).")
        else:
            print(f"Crawling all {len(AI_SOURCES)} sources...")
            stats = crawl_all(store)
            print(f"Polled {stats['sources_polled']} sources, retrieved {stats['total_items']} items ({stats['new_items']} new).")
            if stats["errors"]:
                print(f"Encountered {len(stats['errors'])} errors: {stats['errors']}")

        # Auto-triage newly inserted items
        triaged = triage_news_items(store)
        print(f"Triaged {triaged} news items.")

    elif args.command == "triage":
        triaged = triage_news_items(store, limit=args.limit)
        print(f"Triaged {triaged} items.")

    elif args.command == "edition":
        # Ensure fresh triage
        triage_news_items(store)
        edition = build_newspaper_edition(store, edition_title=args.title)
        if "error" in edition:
            print(f"Error: {edition['error']}")
            return 1
        print(f"Generated edition: {edition['edition_id']} ('{edition['title']}')")
        if args.out:
            out_path = Path(args.out)
            content = edition["html_content"] if out_path.suffix == ".html" else edition["markdown_content"]
            out_path.write_text(content, encoding="utf-8")
            print(f"Wrote edition to {out_path.resolve()}")

    elif args.command == "print":
        edition = store.get_latest_edition()
        if not edition:
            print("No edition generated yet. Run 'edition' command first.")
            return 1
        if args.format == "html":
            sys.stdout.write(edition["html_content"])
        else:
            sys.stdout.write(edition["markdown_content"])

    elif args.command == "inbox":
        from .inbox import get_inbox_canvas_spec, show_inbox_on_canvas
        if args.show:
            ok = show_inbox_on_canvas(store)
            print(f"Sent to canvas: {'Success' if ok else 'Canvas unavailable'}")
        else:
            spec = get_inbox_canvas_spec(store)
            print(f"Ready: '{spec['title']}' with {len(spec['data']['tasks'])} task(s) and {len(spec['data']['news'])} news item(s).")
            print(f"Position: {spec['position']}, Draggable: {spec['draggable']}, TTL: {spec['ttl_seconds']}")

    elif args.command == "serve":
        from .reader_server import run_server
        run_server(host=args.host, port=args.port, store=store)

    elif args.command == "status":
        items = store.get_recent_items(limit=1000)
        latest = store.get_latest_edition()
        print(f"Database: {store.db_path}")
        print(f"Total indexed items: {len(items)}")
        sources = set(it['source_id'] for it in items)
        print(f"Active sources in store: {len(sources)} ({', '.join(sorted(sources))})")
        if latest:
            print(f"Latest edition: {latest['edition_id']} ({latest['date']})")
        else:
            print("Latest edition: None")

    return 0


if __name__ == "__main__":
    sys.exit(main())
