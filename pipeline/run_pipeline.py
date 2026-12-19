"""Run a multi-step EasyFiles pipeline defined in a JSON specification file."""

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _folder in ("main", "pdf", "word", "powerpoint", "convert", "pipeline"):
    sys.path.insert(0, str(_ROOT / _folder))

from downloads import output_name  # noqa: E402
from file_picker import select_files  # noqa: E402
from pipeline_engine import execute_pipeline  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path, help="arquivo JSON com a lista de etapas do pipeline")
    parser.add_argument("--output", type=output_name, default="", help="nome do arquivo/pasta final em Downloads")
    parser.add_argument("inputs", nargs="*", type=Path, help="arquivo(s) de entrada (opcional)")
    args = parser.parse_args()

    raw = json.loads(args.spec.read_text(encoding="utf-8"))
    steps = raw["steps"] if isinstance(raw, dict) else raw
    inputs = args.inputs or select_files(parser, multiple=True)
    result = execute_pipeline(
        [str(p) for p in inputs],
        steps,
        output_name=args.output,
        progress_callback=lambda msg, pct=None: print(f"[{pct if pct is not None else '...'}%] {msg}"),
    )
    print(f"Arquivo salvo em: {result}")


if __name__ == "__main__":
    main()
