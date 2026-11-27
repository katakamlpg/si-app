from typing import Literal, Optional

from pydantic import BaseModel, Field


class UploadInitRequest(BaseModel):
    filename: str = Field(..., example="fw_cortex_v2.4.1_signed.bin")
    target_tenant_id: str = Field(..., example="client-cisco-hw")
    content_type: str = Field(default="application/octet-stream")
    file_size_bytes: int = Field(..., gt=0, le=5368709120)  # Max 5GB
    sha256_checksum: str = Field(..., min_length=64, max_length=64,
                                 example="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
    retention_days: int = Field(default=7, ge=1, le=90)
    release_notes: Optional[str] = Field(
        default="Confidential Firmware Release")


class UploadInitResponse(BaseModel):
    file_id: str
    upload_url: str
    expires_in_seconds: int
    status: str


class FileMetadataResponse(BaseModel):
    file_id: str
    filename: str
    target_tenant_id: str
    uploaded_by: str
    file_size_bytes: int
    sha256_checksum: str
    status: Literal["PENDING_UPLOAD", "AVAILABLE", "EXPIRED"]
    created_at: int
    expires_at: int
    download_count: int
    release_notes: Optional[str] = None


class DownloadResponse(BaseModel):
    file_id: str
    filename: str
    download_url: str
    sha256_checksum: str
    expires_in_seconds: int