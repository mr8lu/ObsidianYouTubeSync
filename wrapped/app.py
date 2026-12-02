"""FastAPI backend for YouTube Wrapped with per-user isolation and in-memory Takeout parsing."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, Optional

import uvicorn
from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    File,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from pydantic import BaseModel, Field

from wrapped import auth, db, takeout

logger = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB request cap

app = FastAPI(title="YouTube Wrapped API", version="0.2.0")


class SignupRequest(BaseModel):
    invite_code: str = Field(..., min_length=1)
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1)
    display_name: Optional[str] = None
    share_display_name: bool = False


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1)


class ShareCreateRequest(BaseModel):
    year: Optional[int] = None


def run_enrichment_background_job(user_id: int, upload_id: int, job_id: int) -> None:
    """Placeholder background enrichment job for M2 (M3 fills in real metadata + Gemini tagging)."""
    try:
        with db.db_session() as conn:
            job = db.get_job_for_user(user_id, conn, job_id)
            total = int(job["total"]) if job else 0
            db.update_upload_status_for_user(user_id, conn, upload_id, status="ready")
            db.update_job_for_user(
                user_id,
                conn,
                job_id,
                status="ready",
                progress=total,
                total=total,
                message="Parsed and ready",
            )
    except Exception as exc:
        logger.exception("Background enrichment job failed for upload %s", upload_id)
        with db.db_session() as conn:
            db.update_upload_status_for_user(user_id, conn, upload_id, status="error", error=str(exc))
            db.update_job_for_user(user_id, conn, job_id, status="error", message=str(exc))


def _client_ip(request: Request) -> str:
    if request.client and request.client.host:
        return request.client.host
    return "127.0.0.1"


@app.post("/api/auth/signup")
def api_signup(payload: SignupRequest, request: Request, response: Response) -> Dict[str, Any]:
    ua = request.headers.get("User-Agent")
    try:
        with db.db_session() as conn:
            user, raw_token = auth.signup_with_invite(
                conn,
                invite_code=payload.invite_code,
                email=payload.email,
                password=payload.password,
                display_name=payload.display_name,
                share_display_name=payload.share_display_name,
                user_agent=ua,
            )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    auth.set_session_cookie(response, raw_token)
    return {"user": user}


@app.post("/api/auth/login")
def api_login(payload: LoginRequest, request: Request, response: Response) -> Dict[str, Any]:
    ua = request.headers.get("User-Agent")
    ip = _client_ip(request)
    try:
        with db.db_session() as conn:
            user, raw_token = auth.authenticate_user(
                conn,
                email=payload.email,
                password=payload.password,
                ip=ip,
                user_agent=ua,
            )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    auth.set_session_cookie(response, raw_token)
    return {"user": user}


@app.post("/api/auth/logout")
def api_logout(request: Request, response: Response) -> Dict[str, Any]:
    raw_token = request.cookies.get(auth.SESSION_COOKIE_NAME)
    with db.db_session() as conn:
        auth.delete_session(conn, raw_token)
    auth.clear_session_cookie(response)
    return {"ok": True}


@app.get("/api/me")
def api_me(current_user: Dict[str, Any] = Depends(auth.get_current_user)) -> Dict[str, Any]:
    return {"user": current_user}


@app.post("/api/uploads")
async def api_upload_takeout(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: Dict[str, Any] = Depends(auth.get_current_user),
) -> Dict[str, Any]:
    """
    Parse uploaded Takeout watch-history (.json, .html, or .zip) strictly in memory.
    Raw upload bytes are never written to disk and are discarded immediately after parsing.
    """
    user_id = int(current_user["id"])
    filename = (file.filename or "watch-history").strip()

    chunks = []
    total_bytes = 0
    while True:
        chunk = await file.read(65536)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Upload exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB size limit",
            )
        chunks.append(chunk)

    raw_bytes = b"".join(chunks)
    del chunks
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")

    try:
        parsed = takeout.parse_takeout(raw_bytes)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Failed to parse Takeout file: {exc}") from exc
    finally:
        # Discard raw upload bytes immediately
        raw_bytes = b""

    stats_dict = parsed.stats.model_dump()
    with db.db_session() as conn:
        upload_rec = db.create_upload_for_user(
            user_id,
            conn,
            filename=filename,
            status="enriching",
            stats=stats_dict,
        )
        inserted = db.insert_watch_events_for_user(
            user_id,
            conn,
            upload_id=upload_rec["id"],
            events=parsed.events,
        )
        stats_dict["inserted"] = inserted
        conn.execute(
            "UPDATE uploads SET stats_json = ? WHERE id = ? AND user_id = ?",
            (db.json.dumps(stats_dict), upload_rec["id"], user_id),
        )
        job_rec = db.create_job_for_user(
            user_id,
            conn,
            kind="enrich_upload",
            status="running",
            progress=0,
            total=len(parsed.events),
            message=f"Enriching upload {upload_rec['id']}",
        )

    background_tasks.add_task(
        run_enrichment_background_job,
        user_id=user_id,
        upload_id=int(upload_rec["id"]),
        job_id=int(job_rec["id"]),
    )

    return {
        "upload_id": int(upload_rec["id"]),
        "job_id": int(job_rec["id"]),
        "filename": filename,
        "status": "enriching",
        "stats": stats_dict,
    }


@app.get("/api/uploads")
def api_list_uploads(
    current_user: Dict[str, Any] = Depends(auth.get_current_user),
) -> Dict[str, Any]:
    user_id = int(current_user["id"])
    with db.db_session() as conn:
        uploads = db.list_uploads_for_user(user_id, conn)
    return {"uploads": uploads}


@app.get("/api/jobs/{job_id}")
def api_get_job(
    job_id: int,
    current_user: Dict[str, Any] = Depends(auth.get_current_user),
) -> Dict[str, Any]:
    user_id = int(current_user["id"])
    with db.db_session() as conn:
        job = db.get_job_for_user(user_id, conn, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return {"job": job}


@app.get("/api/recap")
def api_get_recap(
    year: Optional[int] = Query(default=None),
    current_user: Dict[str, Any] = Depends(auth.get_current_user),
) -> Dict[str, Any]:
    user_id = int(current_user["id"])
    with db.db_session() as conn:
        recap_rec = db.get_or_create_recap_for_user(user_id, conn, year=year)
    return recap_rec["data"]


@app.post("/api/share")
def api_create_share(
    payload: Optional[ShareCreateRequest] = None,
    current_user: Dict[str, Any] = Depends(auth.get_current_user),
) -> Dict[str, Any]:
    user_id = int(current_user["id"])
    req_year = payload.year if payload else None
    with db.db_session() as conn:
        share = db.create_share_link_for_user(user_id, conn, year=req_year)
    return share


@app.get("/api/share")
def api_list_shares(
    current_user: Dict[str, Any] = Depends(auth.get_current_user),
) -> Dict[str, Any]:
    user_id = int(current_user["id"])
    with db.db_session() as conn:
        shares = db.list_share_links_for_user(user_id, conn)
    return {"shares": shares}


@app.delete("/api/share/{share_id}")
def api_revoke_share(
    share_id: str,
    current_user: Dict[str, Any] = Depends(auth.get_current_user),
) -> Dict[str, Any]:
    user_id = int(current_user["id"])
    with db.db_session() as conn:
        revoked = db.revoke_share_link_for_user(user_id, conn, share_id)
    if not revoked:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Share link not found")
    return {"ok": True}


@app.get("/api/public/share/{token}")
def api_get_public_share(token: str) -> Dict[str, Any]:
    with db.db_session() as conn:
        data = db.get_public_share_by_token(conn, token)
    if data is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Share link not found or revoked")
    return data


@app.delete("/api/me/data")
def api_delete_my_data(
    current_user: Dict[str, Any] = Depends(auth.get_current_user),
) -> Dict[str, Any]:
    user_id = int(current_user["id"])
    with db.db_session() as conn:
        deleted = db.delete_all_data_for_user(user_id, conn)
    return {"ok": True, "deleted": deleted}


def resolve_bind_host() -> str:
    """Resolve bind host from WRAPPED_HOST, defaulting to 127.0.0.1 and rejecting 0.0.0.0 unless explicitly overridden."""
    raw = os.environ.get("WRAPPED_HOST", "").strip()
    if not raw:
        return "127.0.0.1"
    if raw == "0.0.0.0" and os.environ.get("WRAPPED_ALLOW_PUBLIC_BIND", "").strip() != "1":
        raise RuntimeError("Refusing to bind to 0.0.0.0; set WRAPPED_HOST=127.0.0.1")
    return raw


def main() -> None:
    host = resolve_bind_host()
    port = int(os.environ.get("WRAPPED_PORT", "8765"))
    db.init_db()
    uvicorn.run("wrapped.app:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
