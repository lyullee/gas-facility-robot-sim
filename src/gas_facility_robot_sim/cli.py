"""Installed command for artifact inspection; never silently starts physics."""
import argparse
import json
import sys
from . import __version__
from .analysis import summarize_trials
from .archive import archive_root, facility_catalog, load_trials, verify_archive
from .report import write_report


def main(argv=None):
    p = argparse.ArgumentParser(description='Inspect the synthetic robot/gas study archive; physical runtimes are external.')
    p.add_argument('--version', action='version', version=__version__)
    p.add_argument('--project', help='Explicit public archive root; otherwise discover installed/checkout data')
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('info', help='Version, data and external-runtime scope')
    sub.add_parser('facilities', help='List five facility definitions and source coordinates')
    summary = sub.add_parser('summarize', help='Recalculate archived counts and matched position errors')
    summary.add_argument('--input', help='Alternate v6 paired-record JSON, including a unique subset')
    sub.add_parser('verify', help='Check the reviewed public payload hashes')
    report = sub.add_parser('report', help='Write a standalone HTML overview from archived captures and results')
    report.add_argument('--output', required=True)
    args = p.parse_args(argv)
    try:
        if args.command == 'info':
            result = {'version': __version__, 'archive': str(archive_root(args.project)), 'new_physics': False, 'runtime_dependencies': [], 'external_runtime': 'GADEN/DDA, Unitree models and ONNX policies are installed separately; no auto-download.'}
        elif args.command == 'facilities':
            result = facility_catalog(root=args.project)
        elif args.command == 'summarize':
            result = summarize_trials(load_trials(args.input, root=args.project))
        elif args.command == 'verify':
            result = verify_archive(root=args.project)
        else:
            result = {'report': str(write_report(args.output, root=args.project)), 'new_physics': False}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if isinstance(result, dict) and result.get('ok') is False else 0
    except (OSError, ValueError, KeyError) as error:
        print(f'gas-facility-sim: {error}', file=sys.stderr)
        return 2
