import argparse
import csv
import json
import logging
import time
from pathlib import Path


def convert_csv_file(source: Path, destination: Path) -> int:
    """Convert a CSV with a header row to a UTF-8, indented JSON array."""
    with source.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.reader(csv_file, strict=True)
        headers = next(reader, None)

        if headers is None:
            records = []
        else:
            if len(headers) != len(set(headers)):
                raise ValueError("CSV contains duplicate column headers")

            records = []
            for row_number, row in enumerate(reader, start=2):
                if not row:
                    continue
                if len(row) != len(headers):
                    raise ValueError(
                        f"row {row_number} has {len(row)} fields; "
                        f"expected {len(headers)}"
                    )
                records.append(dict(zip(headers, row)))

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = destination.with_suffix(destination.suffix + ".tmp")
    try:
        with temporary_path.open("w", encoding="utf-8", newline="\n") as json_file:
            json.dump(records, json_file, ensure_ascii=False, indent=2)
            json_file.write("\n")
        temporary_path.replace(destination)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()

    return len(records)


def configure_logging(output_dir: Path) -> logging.Logger:
    output_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("csv_to_json_agent")
    logger.setLevel(logging.INFO)
    handler = logging.FileHandler(output_dir / "conversion.log", encoding="utf-8")
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    )
    logger.addHandler(handler)
    return logger


def watch(
    input_dir: Path,
    output_dir: Path,
    poll_interval: float,
    stability_seconds: float,
) -> None:
    input_dir.mkdir(parents=True, exist_ok=True)
    logger = configure_logging(output_dir)
    pending = {}
    attempted = {}
    logger.info("Watching %s; writing JSON to %s", input_dir, output_dir)

    try:
        while True:
            now = time.monotonic()
            for source in sorted(input_dir.iterdir()):
                if not source.is_file() or source.suffix.lower() != ".csv":
                    continue

                try:
                    stat = source.stat()
                except OSError:
                    continue

                fingerprint = (stat.st_size, stat.st_mtime_ns)
                if attempted.get(source) == fingerprint:
                    pending.pop(source, None)
                    continue

                previous = pending.get(source)
                if previous is None or previous[0] != fingerprint:
                    pending[source] = (fingerprint, now)
                    continue
                if now - previous[1] < stability_seconds:
                    continue

                destination = output_dir / (source.stem + ".json")
                try:
                    count = convert_csv_file(source, destination)
                except (OSError, UnicodeError, csv.Error, ValueError) as error:
                    logger.exception("Failed to convert %s: %s", source, error)
                else:
                    logger.info(
                        "Converted %s to %s (%d records)",
                        source,
                        destination,
                        count,
                    )

                attempted[source] = fingerprint
                pending.pop(source, None)

            time.sleep(poll_interval)
    except KeyboardInterrupt:
        logger.info("Stopped watching")
    finally:
        for handler in logger.handlers[:]:
            handler.close()
            logger.removeHandler(handler)


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(
        description="Watch a folder and convert new CSV files to formatted JSON."
    )
    parser.add_argument("--input-dir", type=Path, default=base_dir / "input_csv")
    parser.add_argument("--output-dir", type=Path, default=base_dir / "output_json")
    parser.add_argument("--poll-interval", type=float, default=1.0)
    parser.add_argument("--stability-seconds", type=float, default=1.0)
    args = parser.parse_args()

    if args.poll_interval <= 0:
        parser.error("--poll-interval must be greater than zero")
    if args.stability_seconds < 0:
        parser.error("--stability-seconds cannot be negative")

    watch(
        args.input_dir,
        args.output_dir,
        args.poll_interval,
        args.stability_seconds,
    )


if __name__ == "__main__":
    main()
