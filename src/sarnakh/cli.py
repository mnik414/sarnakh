"""Command-line interface."""

from __future__ import annotations

import argparse
import os
import sys
import traceback
from pathlib import Path

from . import __version__
from .errors import SarnakhError
from .pipeline import STAGE_LABELS, STAGES, Pipeline


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sarnakh",
        description="ساخت ویدیوی فارسی با روایت صوتی و گرافیک متحرک",
    )
    parser.add_argument("--version", action="version", version=f"sarnakh {__version__}")
    parser.add_argument("--debug", action="store_true", help="نمایش جزئیات فنی خطاها")
    subparsers = parser.add_subparsers(dest="command", required=True)

    render = subparsers.add_parser("render", help="رندر یک پوشهٔ اجرا")
    render.add_argument("run", type=Path, help="پوشهٔ اجرا (شامل script.json و meta.json)")
    render.add_argument("--force", action="store_true", help="اجرای دوبارهٔ همهٔ مرحله‌ها")
    render.add_argument(
        "--only",
        choices=STAGES,
        help="فقط یک مرحله را دوباره اجرا کن",
    )
    render.add_argument(
        "--from",
        dest="from_stage",
        choices=STAGES,
        help="از این مرحله تا آخر را دوباره اجرا کن",
    )
    render.add_argument(
        "--concurrency",
        type=int,
        default=None,
        help="تعداد رندر هم‌زمان (پیش‌فرض ۲)",
    )
    return parser


def _cmd_render(args: argparse.Namespace) -> int:
    run_dir: Path = args.run
    pipeline = Pipeline(
        run_dir,
        concurrency=args.concurrency,
        force=args.force,
        only=args.only,
        from_stage=args.from_stage,
    )
    print(f"پوشهٔ اجرا: {pipeline.run_dir}")
    if args.only:
        print(f"فقط مرحلهٔ «{STAGE_LABELS[args.only]}» اجرا می‌شود.")
    elif args.from_stage:
        print(f"اجرای دوباره از مرحلهٔ «{STAGE_LABELS[args.from_stage]}» به بعد.")
    elif args.force:
        print("اجرای دوبارهٔ همهٔ مرحله‌ها.")
    print("در حال اجرای خط تولید…")
    final_path = pipeline.run()
    print(f"خروجی نهایی: {final_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    debug = bool(args.debug or os.environ.get("SARNAKH_DEBUG"))
    try:
        if args.command == "render":
            return _cmd_render(args)
        parser.error("دستور نامشخص")
        return 2
    except SarnakhError as exc:
        print(exc.format(), file=sys.stderr)
        if debug:
            traceback.print_exc()
        return 1
    except KeyboardInterrupt:
        print("خطا: عملیات توسط کاربر لغو شد.", file=sys.stderr)
        return 130
    except Exception as exc:  # noqa: BLE001 - top-level guard turns any crash into a Persian message
        print(
            "خطا: مشکلی پیش‌بینی‌نشده رخ داد. لطفاً دوباره تلاش کنید.",
            file=sys.stderr,
        )
        if debug:
            traceback.print_exc()
        else:
            print(f"جزئیات فنی: {exc}", file=sys.stderr)
        return 1
