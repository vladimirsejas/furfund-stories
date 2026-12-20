"""SQLite database and uploaded-photo backup/restore commands."""
import argparse
import os
import sqlite3
import tempfile
import zipfile
from sqlalchemy.engine import make_url
from pathlib import Path
from app.config import BASE_DIR, settings


def _database_path() -> Path:
    url = make_url(settings.database_url)
    if url.get_backend_name() != "sqlite" or not url.database:
        raise ValueError("Backup currently supports a local SQLite database only.")
    return Path(url.database).resolve()


def export_backup(destination: str | Path) -> Path:
    database = _database_path()
    if not database.is_file():
        raise FileNotFoundError(database)
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        snapshot = Path(temp) / "database.sqlite3"
        source = sqlite3.connect(database)
        output = sqlite3.connect(snapshot)
        try:
            source.backup(output)
        finally:
            output.close()
            source.close()
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(snapshot, "database.sqlite3")
            if settings.upload_dir.exists():
                for file in settings.upload_dir.rglob("*"):
                    if file.is_file():
                        archive.write(file, "uploads/" + file.relative_to(settings.upload_dir).as_posix())
    return target


def import_backup(source: str | Path) -> None:
    database = _database_path()
    archive_path = Path(source)
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        if "database.sqlite3" not in names or any(
            name.startswith("/") or ".." in Path(name).parts for name in names
        ):
            raise ValueError("Invalid backup archive.")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive.extractall(root)
            candidate = root / "database.sqlite3"
            check = sqlite3.connect(candidate)
            try:
                integrity = check.execute("PRAGMA integrity_check").fetchone()[0]
                if integrity != "ok":
                    raise ValueError("Backup database failed integrity check.")
            finally:
                check.close()
            database.parent.mkdir(parents=True, exist_ok=True)
            staged = database.with_suffix(database.suffix + ".restore")
            staged.write_bytes(candidate.read_bytes())
            os.replace(staged, database)
            uploads = root / "uploads"
            if uploads.exists():
                settings.upload_dir.mkdir(parents=True, exist_ok=True)
                for file in uploads.rglob("*"):
                    if file.is_file():
                        target = settings.upload_dir / file.relative_to(uploads)
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(file.read_bytes())


def main() -> None:
    parser = argparse.ArgumentParser(description="Export or import a FurFund SQLite backup.")
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export")
    export.add_argument("archive")
    restore = commands.add_parser("import")
    restore.add_argument("archive")
    args = parser.parse_args()
    if args.command == "export":
        print(export_backup(args.archive))
    else:
        import_backup(args.archive)
        print("Backup restored.")


if __name__ == "__main__":
    main()
