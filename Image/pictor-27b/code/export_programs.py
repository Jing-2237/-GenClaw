"""Verify the 30 gallery cases against the archived run. Never execute their JS."""
import argparse
import csv
import hashlib
import re
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from zipfile import BadZipFile, ZipFile

HERE = Path(__file__).resolve().parent
MODELS = {"Base", "Reproduced-SFT", "Official-SFT", "Official-GRPO"}
LIMIT = 1024 * 1024  # 12,000 new tokens, generous per-file ceiling.


def read_index(path, wanted=None):
    result = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = csv.DictReader(handle)
        if not {"model", "case", "program_sha256"} <= set(rows.fieldnames or []):
            raise ValueError(f"Missing columns in {path.name}")
        for row in rows:
            model, case = row["model"], row["case"]
            if wanted is not None and (model, case) not in wanted:
                continue
            digest = row["program_sha256"]
            if model not in MODELS or not re.fullmatch(r"(geneval2|prism-[a-z_]+)-[0-9]{4}-00", case):
                raise ValueError(f"Invalid identifier: {model}, {case}")
            if (model, case) in result or not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError(f"Duplicate or invalid hash: {model}, {case}")
            result[model, case] = digest
    return result


def gallery():
    expected = read_index(HERE / "snapshot/gallery-hashes.csv")
    if len(expected) != 120 or len({case for _, case in expected}) != 30:
        raise ValueError("Expected exactly 30 prompts and all four models")
    attempts = read_index(HERE.parent / "data/attempts.csv", expected)
    if attempts != expected:
        raise ValueError("Archived attempt hashes do not match the gallery")
    return expected


@contextmanager
def reader(source):
    if source.is_dir():
        base = source.resolve()

        def read(relative):
            path = (base / relative).resolve(strict=True)
            if base not in path.parents or not path.is_file() or path.stat().st_size > LIMIT:
                raise ValueError(f"Invalid file: {relative}")
            return path.read_bytes()

        yield read
        return

    with ZipFile(source) as archive:
        # Support a zipped checkout with or without an enclosing directory.
        members = {}
        for info in archive.infolist():
            match = re.fullmatch(r"(?:[^/]+/)*(runs/eval/[^/]+/programs/[^/]+\.js)", info.filename)
            if match:
                key = match.group(1)
                if key in members:
                    raise ValueError(f"Ambiguous archive member: {key}")
                members[key] = info

        def read(relative):
            if relative not in members:
                raise ValueError(f"No {relative}. Pictor-Handoff.zip omits the programs. Use Pictor-Full.zip.")
            if members[relative].file_size > LIMIT:
                raise ValueError(f"Oversized program: {relative}")
            return archive.read(members[relative])

        yield read


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Pictor-Full.zip or extracted project containing runs/eval/")
    parser.add_argument("--check", action="store_true", help="Verify without writing files")
    args = parser.parse_args()
    programs = {}
    matches = gallery()
    with reader(args.source) as read:
        for (model, case), digest in sorted(matches.items()):
            relative = f"runs/eval/{model}/programs/{case}.js"
            data = read(relative)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"SHA-256 mismatch: {relative}")
            data.decode("utf-8")  # Only plain UTF-8 goes into the static site.
            programs[f"{model}-{case}.js.txt"] = data
    print(f"Verified {len(programs)} programs from 30 prompts, including 8 failed renders.")
    if args.check:
        return
    dest = HERE / "programs"
    if dest.exists() or dest.is_symlink():
        raise ValueError(f"Will not overwrite {dest}. Use --check for a read-only verification.")
    with tempfile.TemporaryDirectory(dir=HERE) as scratch:
        staging = Path(scratch) / "programs"
        staging.mkdir()
        for name, data in programs.items():
            (staging / name).write_bytes(data)
        staging.rename(dest)
    print(f"Exported inert UTF-8 text to {dest}. Review before publishing.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, BadZipFile, ValueError, KeyError) as exc:
        sys.exit(str(exc))
