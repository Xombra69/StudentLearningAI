"""Create the private bucket for uploaded files, and prove that it is private.

Needs SUPABASE_SECRET_KEY in backend/.env. Safe to run again."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402

from app import storage  # noqa: E402
from app.rag.library import MAX_FILE  # noqa: E402

SETTINGS = {"public": False, "file_size_limit": MAX_FILE}


def main():
    if not storage.in_supabase():
        sys.exit("SUPABASE_SECRET_KEY is not set in backend/.env")
    buckets = {b["id"]: b for b in storage.request("GET", "bucket").json()}
    if storage.BUCKET not in buckets:
        storage.request("POST", "bucket", json={
            "id": storage.BUCKET, "name": storage.BUCKET, **SETTINGS})
        print("Created the private bucket.")
    elif any(buckets[storage.BUCKET].get(k) != v for k, v in SETTINGS.items()):
        storage.request("PUT", f"bucket/{storage.BUCKET}", json=SETTINGS)
        print("Corrected the bucket's settings.")

    path = storage.new_path(0)
    storage.save(path, b"private test")
    try:
        if storage.read(path) != b"private test":
            sys.exit("The test file came back changed.")
        base = storage.project_url() + "/storage/v1/object"
        for kind in ("public/", "authenticated/", ""):
            if httpx.get(f"{base}/{kind}{storage.BUCKET}/{path}", timeout=30).is_success:
                sys.exit("DANGER: a file can be opened without the key. Do not upload anything.")
    finally:
        storage.delete(path)
    try:
        storage.read(path)
    except storage.StorageError:
        print("Checked: files can be saved, read and deleted, and nobody can open them "
              "without the key.")
    else:
        sys.exit("The test file was not deleted.")


if __name__ == "__main__":
    try:
        main()
    except storage.StorageError as error:
        sys.exit(str(error))
