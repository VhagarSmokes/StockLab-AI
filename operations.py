"""Single operator routes. Local imports never expose a caller-selected filesystem path."""

from fastapi import APIRouter, Body, HTTPException, Query
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field
from pathlib import Path
from tempfile import TemporaryDirectory
import csv, sqlite3, os, threading
import ledger, documents

router = APIRouter(prefix="/api", tags=["Local operations"])
Payload = Annotated[bytes, Body(media_type="text/csv")]


@router.post("/movements")
def movements(payload: Payload, commit: bool = False):
    try:
        return ledger.process(payload, commit)
    except (ValueError, csv.Error, sqlite3.IntegrityError) as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/movements")
def saved():
    return ledger.process()


Name = Annotated[str, Query(pattern=r"^[A-Za-z0-9_-]{1,40}$")]


@router.post("/documents")
def upload(
    name: Name,
    payload: Annotated[bytes, Body(media_type="application/octet-stream")],
    ext: Annotated[str, Query(pattern=r"^(pdf|csv|txt|docx)$")],
    store: Annotated[int | None, Query(ge=1, le=12)] = None,
    replace: bool = False,
):
    if not payload or len(payload) > 2000000:
        raise HTTPException(422, "Use a nonempty file up to 2 MB.")
    with TemporaryDirectory() as folder:
        path = Path(folder) / ("document." + ext)
        path.write_bytes(payload)
        try:
            count = documents.replace(
                name, path, store, db=documents.DEFAULT, overwrite=replace
            )
        except documents.Conflict as exc:
            raise HTTPException(409, str(exc)) from exc
        except (ValueError, csv.Error) as exc:
            raise HTTPException(422, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(
                422,
                "Cannot read the document or index. Check format, encoder and database.",
            ) from exc
    return {"source": name, "chunks_changed": count}


@router.get("/documents")
def sources():
    with documents.connect(documents.DEFAULT) as db:
        return [
            dict(name=n, store=s, version=v, chunks=c, pages=p)
            for n, s, v, c, p in db.execute(
                "SELECT name,store,version,count(*),count(DISTINCT page) FROM chunks GROUP BY name,store,version ORDER BY name"
            )
        ]


@router.get("/documents/history")
def revisions():
    with documents.connect(documents.DEFAULT) as db:
        documents.history(db)
        return [
            dict(name=n, version=v, event=e, quantity=q, changed=d)
            for n, v, e, q, d in db.execute(
                "SELECT name,version,event,quantity,changed FROM retail_revisions ORDER BY changed DESC LIMIT 100"
            )
        ]


@router.post("/documents/remove")
def remove(name: Name, version: Annotated[str, Query(pattern=r"^[a-f0-9]{64}$")]):
    count = documents.remove(name, db=documents.DEFAULT, version=version)
    if not count:
        raise HTTPException(409, "The source changed. Refresh the list.")
    return {"chunks_removed": count}
