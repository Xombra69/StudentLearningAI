"""Copy the Streamlit app's data into backend/data for testing.

The original is only read. Use --replace to throw away the current test copy."""
import shutil
import sqlite3
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
SOURCE = BACKEND.parent / "data"
TARGET = BACKEND / "data"
DATABASE = "student_learning.db"


def main(source=SOURCE, target=TARGET, replace=False):
    if not (source / DATABASE).exists():
        sys.exit(f"Nothing to copy: {source / DATABASE} does not exist")
    if (target / DATABASE).exists() and not replace:
        sys.exit("There is already a test copy. Add --replace to start again from your "
                 "real data.")
    target.mkdir(parents=True, exist_ok=True)
    original = sqlite3.connect(f"{(source / DATABASE).resolve().as_uri()}?mode=ro", uri=True)
    copy = sqlite3.connect(target / DATABASE)
    try:
        original.backup(copy)
    finally:
        copy.close()
        original.close()
    for folder in ("libraries", "indexes"):
        if (target / folder).exists():
            shutil.rmtree(target / folder)
        if (source / folder).exists():
            shutil.copytree(source / folder, target / folder)
    print(f"Copied your data to {target}")


if __name__ == "__main__":
    main(replace="--replace" in sys.argv[1:])
