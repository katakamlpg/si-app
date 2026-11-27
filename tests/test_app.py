from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_liveness_probe():
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_customer_cannot_initiate_upload():
    headers = {
        "X-User-ID": "ext_user@cisco.com",
        "X-User-Role": "B2B_CUSTOMER",
        "X-Tenant-ID": "client-cisco-hw"
    }
    payload = {
        "filename": "fw_test.bin",
        "target_tenant_id": "client-cisco-hw",
        "file_size_bytes": 1024,
        "sha256_checksum": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    }
    response = client.post("/api/v1/files/upload-init",
                           json=payload, headers=headers)
    assert response.status_code == 403


@patch("app.storage.storage.create_upload_session")
def test_internal_engineer_can_initiate_upload(mock_create):
    mock_create.return_value = {
        "file_id": "1234-5678",
        "upload_url": "https://s3.amazonaws.com/presigned-put-url",
        "expires_in_seconds": 900,
        "status": "AVAILABLE"
    }
    headers = {
        "X-User-ID": "release_eng@company.com",
        "X-User-Role": "INTERNAL_ENGINEER",
        "X-Tenant-ID": "internal"
    }
    payload = {
        "filename": "fw_cortex_v2.bin",
        "target_tenant_id": "client-cisco-hw",
        "file_size_bytes": 204800,
        "sha256_checksum": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    }
    response = client.post("/api/v1/files/upload-init",
                           json=payload, headers=headers)
    assert response.status_code == 200
    assert response.json()["file_id"] == "1234-5678"