"""Explicit, operator-only ingestion. No web endpoint can name a local file."""

import argparse
import csv
import hashlib
import io
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import semantic_pg as pg

from retrieval import MODEL, ROOT, embed

import os

DEFAULT = (
    Path(os.environ.get("GENESIS_TEST_DATA", ROOT / "private")) / "evidence.sqlite3"
)


def pages(path):
    if path.stat().st_size > 2_000_000:
        raise ValueError("2 MB maximum")
    raw = path.read_bytes()
    ext = path.suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader

        pdf = PdfReader(io.BytesIO(raw))
        if pdf.is_encrypted or len(pdf.pages) > 60:
            raise ValueError("Use unlocked PDFs up to 60 pages")
        texts = [p.extract_text() or "" for p in pdf.pages]
    elif ext == ".docx":
        from zipfile import ZipFile, BadZipFile
        from xml.etree import ElementTree

        try:
            with ZipFile(io.BytesIO(raw)) as z:
                info = z.getinfo("word/document.xml")
                if info.file_size > 4000000:
                    raise ValueError("Word body too large")
                data = z.read(info)
            if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
                raise ValueError("Unsafe XML")
            ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            root = ElementTree.fromstring(data)
            texts = [
                " ".join(
                    "".join(t.text or "" for t in para.iter(ns + "t"))
                    for para in root.iter(ns + "p")
                )
            ]
        except (KeyError, BadZipFile, ElementTree.ParseError) as exc:
            raise ValueError("Invalid Word file") from exc
    elif ext in {".csv", ".txt"}:
        text = raw.decode("utf-8-sig")
        if ext == ".csv":
            reader = csv.reader(io.StringIO(text), strict=True)
            head = next(reader, [])
            lines = []
            for row in reader:
                if len(row) != len(head):
                    raise ValueError("CSV width mismatch")
                lines.append(" | ".join(k + " = " + v for k, v in zip(head, row)))
            text = "\n".join(lines)
        texts = [text]
    else:
        raise ValueError("Expected PDF, TXT, DOCX or CSV")
    if sum(map(len, texts)) > 250000:
        raise ValueError("Text exceeds 250,000 characters")
    chunks = []
    for page, txt in enumerate(texts, 1):
        words = txt.split()
        for i in range(0, len(words), 80):
            chunk = " ".join(words[i : i + 95])
            if len(chunk) > 2000 or "\x00" in chunk:
                raise ValueError("Unexpected binary or overlong content")
            chunks.append((page, chunk))
            if i + 95 >= len(words):
                break
    if not 0 < len(chunks) <= 400:
        raise ValueError("Need 1–400 text chunks. Scans require OCR before import.")
    return hashlib.sha256(raw).hexdigest(), chunks


@contextmanager
def connect(db):
    if db == DEFAULT and pg.configured():
        with pg.connect("retail") as handle:
            yield handle
        return
    db.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    c = sqlite3.connect(db)
    try:
        c.execute("PRAGMA secure_delete=ON")
        c.execute(
            "CREATE TABLE IF NOT EXISTS chunks (name TEXT,version TEXT,encoder TEXT,store INTEGER,page INTEGER,seq INTEGER,excerpt TEXT,vector BLOB,PRIMARY KEY(name,seq))"
        )
        with c:
            yield c
    finally:
        c.close()


def history(c):
    c.execute("""CREATE TABLE IF NOT EXISTS retail_revisions(
        name TEXT NOT NULL,version TEXT NOT NULL,event TEXT NOT NULL,quantity INTEGER NOT NULL,
        changed TEXT NOT NULL)""")


def record(c, name, version, event, quantity):
    from datetime import datetime, timezone

    history(c)
    c.execute(
        "INSERT INTO retail_revisions VALUES(?,?,?,?,?)",
        (name, version, event, quantity, datetime.now(timezone.utc).isoformat()),
    )


class Conflict(ValueError):
    pass


def write_lock(c, name):
    if isinstance(c, pg.Index):
        c.execute("SELECT pg_advisory_xact_lock(hashtext(?))", ("stocklab-documents",))
    else:
        c.execute("BEGIN IMMEDIATE")


def replace(name, path, store=None, db=DEFAULT, overwrite=True):
    if not re.fullmatch("[a-zA-Z0-9_-]{1,40}", name) or (
        store is not None and not 1 <= store <= 12
    ):
        raise ValueError("Invalid source name or store")
    version, parts = pages(path)
    with connect(db) as c:
        write_lock(c, name)
        if (
            not overwrite
            and c.execute("SELECT 1 FROM chunks WHERE name=?", (name,)).fetchone()
        ):
            raise Conflict(
                "Source exists. Confirm replacement or choose another source ID."
            )
        if c.execute(
            "SELECT 1 FROM chunks WHERE name=? AND version=? AND encoder=? AND store IS ?",
            (name, version, MODEL, store),
        ).fetchone():
            return 0
        vec = embed([txt for _, txt in parts])
        c.execute("DELETE FROM chunks WHERE name=?", (name,))
        if c.execute("SELECT count(*) FROM chunks").fetchone()[0] + len(parts) > 2000:
            raise ValueError("Local index limit exceeded")
        c.executemany(
            "INSERT INTO chunks VALUES(?,?,?,?,?,?,?,?)",
            [
                (name, version, MODEL, store, page, i, t, v.astype("<f4").tobytes())
                for i, ((page, t), v) in enumerate(zip(parts, vec), 1)
            ],
        )
        record(c, name, version, "index", len(parts))
    return len(parts)


def remove(name, db=DEFAULT, version=None):
    with connect(db) as c:
        write_lock(c, name)
        current = c.execute(
            "SELECT version FROM chunks WHERE name=? LIMIT 1", (name,)
        ).fetchone()
        if not current or (version and current[0] != version):
            return 0
        count = c.execute(
            "DELETE FROM chunks WHERE name=? AND version=?", (name, current[0])
        ).rowcount
        if count:
            record(c, name, current[0], "remove", count)
        return count


def index(store=None, db=DEFAULT, question=None):
    if not db.exists() and not (db == DEFAULT and pg.configured()):
        return []
    with connect(db) as c:
        sql = "SELECT name,version,store,page,seq,excerpt,vector FROM chunks WHERE encoder=? AND (store IS NULL OR store=?)"
        params = (MODEL, store)
        matches = (
            c.candidates(sql, params, embed([question])[0])
            if isinstance(c, pg.Index) and question
            else c.execute(sql + " ORDER BY name,seq", params)
        )
        return [
            dict(
                source=f"{n}#{s}",
                version=v,
                store=scope,
                page=p,
                text=t,
                vector=pg.decode(b),
            )
            for n, v, scope, p, s, t, b in matches
        ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--file", type=Path)
    group.add_argument("--delete", action="store_true")
    parser.add_argument("--store", type=int)
    args = parser.parse_args()
    print(
        "Chunks changed",
        remove(args.name) if args.delete else replace(args.name, args.file, args.store),
    )
