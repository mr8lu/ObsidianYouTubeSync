"""FastAPI backend for YouTube Wrapped with per-user isolation and in-memory Takeout parsing."""

from __future__ import annotations

import logging
import os
import threading
from pathlib import Path
from typing import Any, Callable, Dict, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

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
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from wrapped import aggregates, auth, db, enrich, tagger, takeout

logger = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB request cap
APP_VERSION = "0.4.0"
WEB_DIST_DIR = Path(__file__).resolve().parent.parent / "web" / "dist"
_BACKGROUND_WORKER_LOCK = threading.Lock()

app = FastAPI(title="YouTube Wrapped API", version=APP_VERSION)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next: Callable[[Request], Any]) -> Response:
    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; connect-src 'self' data: blob:; font-src 'self' data:; frame-ancestors 'none'"
    )
    return response


@app.get("/api/health")
def api_health() -> Dict[str, str]:
    return {"status": "ok", "version": APP_VERSION}


class SignupRequest(BaseModel):
    invite_code: str = Field(..., min_length=1)
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1)
    display_name: Optional[str] = None
    share_display_name: bool = False
    share_display_name_opt_in: Optional[bool] = None
    timezone: Optional[str] = None


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1)


class UpdateMeRequest(BaseModel):
    display_name: Optional[str] = None
    timezone: Optional[str] = None
    share_display_name: Optional[bool] = None
    share_display_name_opt_in: Optional[bool] = None


class ShareCreateRequest(BaseModel):
    year: Optional[int] = None


def run_enrichment_background_job(user_id: int, upload_id: int, job_id: int) -> None:
    """
    Single-worker background job:
    1) Metadata enrichment (`enrich.enrich_videos_for_user`)
    2) Gemini topic tagging (`tagger.tag_videos_for_user`)
    3) Recap snapshot computation (`db.get_or_create_recap_for_user`)
    Updates `jobs.progress`, `jobs.status`, and `jobs.message` throughout.
    """
    with _BACKGROUND_WORKER_LOCK:
        try:
            # Phase 1: Metadata enrichment (0..45%)
            with db.db_session() as conn:
                if db.get_user_by_id(conn, user_id) is None:
                    return
                db.update_job_for_user(
                    user_id,
                    conn,
                    job_id,
                    status="running",
                    progress=5,
                    total=100,
                    message="Enriching video durations and channel metadata...",
                )

                def _enrich_progress(done: int, total: int) -> None:
                    pct = 5 + int((done / max(1, total)) * 40)
                    db.update_job_for_user(
                        user_id,
                        conn,
                        job_id,
                        status="running",
                        progress=pct,
                        total=100,
                        message=f"Enriched metadata for {done}/{total} videos",
                    )

                enrich_stats = enrich.enrich_videos_for_user(
                    conn,
                    user_id=user_id,
                    upload_id=upload_id,
                    progress_cb=_enrich_progress,
                )

            # Phase 2: Gemini topic tagging (45..85%)
            with db.db_session() as conn:
                if db.get_user_by_id(conn, user_id) is None:
                    return
                db.update_job_for_user(
                    user_id,
                    conn,
                    job_id,
                    status="running",
                    progress=45,
                    total=100,
                    message="Tagging topics with Gemini...",
                )

                def _tag_progress(done: int, total: int) -> None:
                    pct = 45 + int((done / max(1, total)) * 40)
                    db.update_job_for_user(
                        user_id,
                        conn,
                        job_id,
                        status="running",
                        progress=pct,
                        total=100,
                        message=f"Tagged {done}/{total} videos with Gemini",
                    )

                tag_stats = tagger.tag_videos_for_user(
                    conn,
                    user_id=user_id,
                    upload_id=upload_id,
                    progress_cb=_tag_progress,
                )

            # Phase 3: Compute and save year-in-review recap snapshot (85..100%)
            with db.db_session() as conn:
                if db.get_user_by_id(conn, user_id) is None:
                    return
                db.update_job_for_user(
                    user_id,
                    conn,
                    job_id,
                    status="running",
                    progress=90,
                    total=100,
                    message="Computing year-in-review recap...",
                )
                db.get_or_create_recap_for_user(
                    user_id,
                    conn,
                    year=None,
                    topics_status_message=tag_stats.get("message"),
                )

                final_job_status = "partial" if tag_stats.get("status") == "partial_daily_cap" else "ready"
                final_msg = (
                    f"Ready (enriched {enrich_stats.get('total', 0)} videos; {tag_stats.get('message', '')})"
                )
                db.update_upload_status_for_user(user_id, conn, upload_id, status="ready")
                db.update_job_for_user(
                    user_id,
                    conn,
                    job_id,
                    status=final_job_status,
                    progress=100,
                    total=100,
                    message=final_msg,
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


@app.patch("/api/me")
def api_update_me(
    payload: UpdateMeRequest,
    current_user: Dict[str, Any] = Depends(auth.get_current_user),
) -> Dict[str, Any]:
    user_id = int(current_user["id"])
    tz_val: Optional[str] = None
    if payload.timezone is not None:
        tz_clean = payload.timezone.strip()
        try:
            ZoneInfo(tz_clean)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid IANA timezone: {tz_clean}",
            ) from exc
        tz_val = tz_clean

    share_opt: Optional[bool] = None
    if payload.share_display_name_opt_in is not None:
        share_opt = bool(payload.share_display_name_opt_in)
    elif payload.share_display_name is not None:
        share_opt = bool(payload.share_display_name)

    with db.db_session() as conn:
        updated = db.update_user_settings_for_user(
            user_id,
            conn,
            display_name=payload.display_name,
            timezone_name=tz_val,
            share_display_name=share_opt,
        )
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return {"user": auth._public_user(updated)}


@app.delete("/api/me")
def api_delete_me(
    response: Response,
    current_user: Dict[str, Any] = Depends(auth.get_current_user),
) -> Dict[str, Any]:
    user_id = int(current_user["id"])
    with db.db_session() as conn:
        db.delete_user_by_id(conn, user_id)
    auth.clear_session_cookie(response)
    return {"ok": True}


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
    refresh: bool = Query(default=False),
    current_user: Dict[str, Any] = Depends(auth.get_current_user),
) -> Dict[str, Any]:
    user_id = int(current_user["id"])
    with db.db_session() as conn:
        if not refresh:
            latest = db.get_latest_recap_for_user(user_id, conn, year=year)
            if latest is not None:
                return latest["data"]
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


def _serve_spa_or_static(full_path: str) -> Response:
    """Serve static assets from web/dist with cache headers, or fall back to index.html for SPA routes."""
    norm = full_path.lstrip("/")
    if norm == "api" or norm.startswith("api/"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")

    dist_root = WEB_DIST_DIR.resolve()
    if norm and dist_root.is_dir():
        candidate = (dist_root / norm).resolve()
        if dist_root in candidate.parents and candidate.is_file():
            headers: Dict[str, str] = {}
            if norm.startswith("assets/"):
                headers["Cache-Control"] = "public, max-age=31536000, immutable"
            else:
                headers["Cache-Control"] = "public, max-age=3600"
            return FileResponse(candidate, headers=headers)

    index_file = dist_root / "index.html"
    if index_file.is_file():
        return FileResponse(
            index_file,
            media_type="text/html",
            headers={"Cache-Control": "no-cache"},
        )
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Frontend build not found (run npm run build in web/)",
    )


@app.get("/", include_in_schema=False)
def spa_root() -> Response:
    return _serve_spa_or_static("")


@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str) -> Response:
    return _serve_spa_or_static(full_path)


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
