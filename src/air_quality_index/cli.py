"""Command-line entry point for launching the desktop application."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from .data import default_data_file


def build_parser() -> argparse.ArgumentParser:
    """Create the public command-line parser."""
    parser = argparse.ArgumentParser(
        prog="air-quality-index",
        description="View city air-quality metrics and export chart reports.",
    )
    parser.add_argument(
        "--data-file",
        type=Path,
        default=default_data_file(),
        help="CSV file to load (default: the dataset bundled with the app)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Parse command-line options and start the Tk application."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        from .app import launch

        launch(args.data_file)
    except (FileNotFoundError, OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))
    return 0
