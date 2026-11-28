import time
import uuid
from typing import List, Dict, Any
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from fastapi import HTTPException
from app.config import settings
from app.logger import logger
from app.metrics import AWS_OPERATION_LATENCY
from app.models import UploadInitRequest
from app.auth import UserContext

class StorageEngine:
    def __init__(self):
        boto_config = Config(
            region_name=settings.AWS_REGION,
            signature_version="s3v4",
            retries={"max_attempts": 3, "mode": "standard"}
        )
        self.s3 = boto3.client(
            "s3",
            endpoint_url=settings.AWS_ENDPOINT_URL,
            config=boto_config
        )
        self.dynamodb = boto3.resource(
            "dynamodb",
            region_name=settings.AWS_REGION,
            endpoint_url=settings.AWS_ENDPOINT_URL,
            config=boto_config
        )
        self.files_table = self.dynamodb.Table(settings.DYNAMODB_FILES_TABLE)
        self.audit_table = self.dynamodb.Table(settings.DYNAMODB_AUDIT_TABLE)

    def check_connectivity(self) -> bool:
        try:
            self.files_table.table_status
            return True
        except Exception as e:
            logger.error("AWS connectivity check failed", extra={"error": str(e)})
            return False

    def _write_audit_log(self, action: str, file_id: str, user: UserContext, details: str = ""):
        try:
            now = int(time.time())
            self.audit_table.put_item(
                Item={
                    "audit_id": str(uuid.uuid4()),
                    "timestamp": now,
                    "action": action,
                    "file_id": file_id,
                    "user_id": user.user_id,
                    "tenant_id": user.tenant_id,
                    "role": user.role,
                    "details": details,
                    "ttl": now + (90 * 86400)
                }
            )
        except Exception as e:
            logger.warning("Failed to write audit log", extra={"error": str(e), "file_id": file_id})

    def create_upload_session(self, req: UploadInitRequest, user: UserContext) -> dict:
        file_id = str(uuid.uuid4())
        s3_key = f"tenants/{req.target_tenant_id}/{file_id}/{req.filename}"
        now = int(time.time())
        expires_at = now + (req.retention_days * 86400)

        try:
            with AWS_OPERATION_LATENCY.labels(service="s3", operation="presign_put").time():
                s3_params = {
                    "Bucket": settings.S3_BUCKET_NAME,
                    "Key": s3_key,
                    "ContentType": req.content_type,
                }
                upload_url = self.s3.generate_presigned_url(
                    ClientMethod="put_object",
                    Params=s3_params,
                    ExpiresIn=settings.PRESIGNED_URL_EXPIRY_SECONDS
                )

            item = {
                "file_id": file_id,
                "filename": req.filename,
                "s3_key": s3_key,
                "target_tenant_id": req.target_tenant_id,
                "uploaded_by": user.user_id,
                "file_size_bytes": req.file_size_bytes,
                "sha256_checksum": req.sha256_checksum,
                "status": "AVAILABLE",
                "created_at": now,
                "expires_at": expires_at,
                "download_count": 0,
                "release_notes": req.release_notes
            }

            with AWS_OPERATION_LATENCY.labels(service="dynamodb", operation="put_item").time():
                self.files_table.put_item(Item=item)

            self._write_audit_log("UPLOAD_INITIATED", file_id, user, f"Target tenant: {req.target_tenant_id}")
            logger.info("Upload session created", extra={"file_id": file_id, "tenant": req.target_tenant_id})

            return {
                "file_id": file_id,
                "upload_url": upload_url,
                "expires_in_seconds": settings.PRESIGNED_URL_EXPIRY_SECONDS,
                "status": "AVAILABLE"
            }

        except ClientError as e:
            logger.error("AWS error during upload init", extra={"error": str(e)})
            raise HTTPException(status_code=500, detail="Storage backend error")

    def list_files_for_user(self, user: UserContext) -> List[Dict[str, Any]]:
        try:
            with AWS_OPERATION_LATENCY.labels(service="dynamodb", operation="scan").time():
                response = self.files_table.scan()
                items = response.get("Items", [])

            if user.role == "B2B_CUSTOMER":
                items = [i for i in items if i.get("target_tenant_id") == user.tenant_id]

            items.sort(key=lambda x: x.get("created_at", 0), reverse=True)
            return items
        except ClientError as e:
            logger.error("Failed to list files from DynamoDB", extra={"error": str(e)})
            raise HTTPException(status_code=500, detail="Database read error")

    def generate_download_link(self, file_id: str, user: UserContext) -> dict:
        try:
            with AWS_OPERATION_LATENCY.labels(service="dynamodb", operation="get_item").time():
                res = self.files_table.get_item(Key={"file_id": file_id})
                item = res.get("Item")

            if not item:
                raise HTTPException(status_code=404, detail="File record not found or expired")

            if user.role == "B2B_CUSTOMER" and item["target_tenant_id"] != user.tenant_id:
                self._write_audit_log("UNAUTHORIZED_ACCESS_ATTEMPT", file_id, user)
                logger.warning("Unauthorized tenant access blocked", extra={"user": user.user_id, "file_id": file_id})
                raise HTTPException(status_code=403, detail="Access denied for your corporate tenant")

            with AWS_OPERATION_LATENCY.labels(service="s3", operation="presign_get").time():
                download_url = self.s3.generate_presigned_url(
                    ClientMethod="get_object",
                    Params={
                        "Bucket": settings.S3_BUCKET_NAME,
                        "Key": item["s3_key"],
                        "ResponseContentDisposition": f'attachment; filename="{item["filename"]}"'
                    },
                    ExpiresIn=settings.PRESIGNED_URL_EXPIRY_SECONDS
                )

            self.files_table.update_item(
                Key={"file_id": file_id},
                UpdateExpression="SET download_count = if_not_exists(download_count, :start) + :inc",
                ExpressionAttributeValues={":inc": 1, ":start": 0}
            )

            self._write_audit_log("FILE_DOWNLOADED", file_id, user)
            return {
                "file_id": file_id,
                "filename": item["filename"],
                "download_url": download_url,
                "sha256_checksum": item["sha256_checksum"],
                "expires_in_seconds": settings.PRESIGNED_URL_EXPIRY_SECONDS
            }

        except ClientError as e:
            logger.error("Error generating download URL", extra={"error": str(e), "file_id": file_id})
            raise HTTPException(status_code=500, detail="Could not generate secure download link")

storage = StorageEngine()
