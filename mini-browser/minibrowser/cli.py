"""Command-line entry points for MiniBrowser core operations."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from . import __version__
from .bookmarks import BookmarkTree, load_json, save_json, import_netscape
from .history import HistoryStore
from .urltools import URLSecurityError, normalize_input

def build_parser() -> argparse.ArgumentParser:
    parser=argparse.ArgumentParser(prog='minibrowser', description='Minimalist MiniBrowser core tools')
    parser.add_argument('--version', action='version', version=f'%(prog)s {__version__}')
    parser.add_argument('--open', metavar='ADDRESS', help='validate and print a URL or search destination')
    parser.add_argument('--export-bookmarks', metavar='PATH', help='export bookmarks as JSON or Netscape HTML')
    parser.add_argument('--import-bookmarks', metavar='PATH', help='import JSON or Netscape HTML bookmarks')
    parser.add_argument('--bookmarks', metavar='PATH', default='bookmarks.json', help='bookmark JSON storage')
    parser.add_argument('--history-search', metavar='QUERY', help='search stored history')
    parser.add_argument('--history', metavar='PATH', default='history.sqlite', help='history SQLite database')
    return parser

def main(argv=None) -> int:
    args=build_parser().parse_args(argv); acted=False
    if args.open is not None:
        acted=True
        try: print(normalize_input(args.open).value)
        except (URLSecurityError, ValueError, TypeError) as exc: print(f'error: {exc}', file=sys.stderr); return 2
    if args.import_bookmarks:
        acted=True; path=Path(args.import_bookmarks); text=path.read_text(encoding='utf-8'); tree=BookmarkTree.from_json(text) if path.suffix.lower()=='.json' else import_netscape(text); save_json(tree,args.bookmarks); print(f'imported {len(list(tree.walk()))} bookmarks')
    if args.export_bookmarks:
        acted=True; path=Path(args.bookmarks); tree=load_json(path) if path.exists() else BookmarkTree(); out=tree.to_json() if Path(args.export_bookmarks).suffix.lower()=='.json' else tree.export_netscape(); Path(args.export_bookmarks).write_text(out,encoding='utf-8'); print(args.export_bookmarks)
    if args.history_search is not None:
        acted=True; db=HistoryStore(args.history); print(json.dumps(db.search(args.history_search), ensure_ascii=False)); db.close()
    if not acted: build_parser().print_help()
    return 0
