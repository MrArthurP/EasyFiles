"""Entry point for `python -m easyfiles` and the `easyfiles` GUI script."""

from __future__ import annotations

from easyfiles import ensure_legacy_paths


def main() -> None:
    ensure_legacy_paths()
    import tray_app

    tray_app.main()


if __name__ == "__main__":
    main()
