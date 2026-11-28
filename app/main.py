from fastapi import FastAPI, Depends, HTTPException, Response, status
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from typing import List
import os

from app.config import settings
from app.models import (
    UploadInitRequest,
    UploadInitResponse,
    FileMetadataResponse,
    DownloadResponse
)
from app.auth import UserContext, get_current_user
from app.storage import storage
from app.metrics import UPLOAD_INIT_COUNTER, DOWNLOAD_REQUEST_COUNTER

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Confidential B2B Silicon Diagnostics & Firmware Exchange API"
)

# Mount Static Portal UI
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/", include_in_schema=False)
async def serve_portal():
    return FileResponse(os.path.join(static_dir, "index.html"))

@app.get("/healthz", tags=["System"])
async def liveness_probe():
    return {"status": "healthy", "service": settings.APP_NAME, "version": settings.APP_VERSION}

@app.get("/readyz", tags=["System"])
async def readiness_probe():
    if not storage.check_connectivity():
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="AWS Backend Unreachable")
    return {"status": "ready", "region": settings.AWS_REGION}

@app.get("/metrics", tags=["System"])
async def prometheus_metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.post("/api/v1/files/upload-init", response_model=UploadInitResponse, tags=["Files"])
async def initialize_file_upload(
    payload: UploadInitRequest,
    user: UserContext = Depends(get_current_user)
):
    if user.role != "INTERNAL_ENGINEER":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Internal Engineering staff can publish new firmware/diagnostic files."
        )
    UPLOAD_INIT_COUNTER.labels(tenant_id=payload.target_tenant_id).inc()
    return storage.create_upload_session(payload, user)

@app.get("/api/v1/files", response_model=List[FileMetadataResponse], tags=["Files"])
async def list_available_files(user: UserContext = Depends(get_current_user)):
    return storage.list_files_for_user(user)

@app.get("/api/v1/files/{file_id}/download", response_model=DownloadResponse, tags=["Files"])
async def request_file_download(
    file_id: str,
    user: UserContext = Depends(get_current_user)
):
    DOWNLOAD_REQUEST_COUNTER.labels(tenant_id=user.tenant_id).inc()
    return storage.generate_download_link(file_id, user)
