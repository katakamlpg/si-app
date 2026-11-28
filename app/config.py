from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    APP_NAME: str = "SiliconVault Enterprise File Exchange"
    APP_VERSION: str = "1.4.2"
    ENVIRONMENT: str = "production"
    LOG_LEVEL: str = "INFO"

    # AWS Configuration
    AWS_REGION: str = "us-east-1"
    AWS_ENDPOINT_URL: Optional[str] = None
    S3_BUCKET_NAME: str = "corp-siliconvault-exchange-prod"
    DYNAMODB_FILES_TABLE: str = "siliconvault-file-metadata"
    DYNAMODB_AUDIT_TABLE: str = "siliconvault-audit-logs"
    KMS_KEY_ALIAS: Optional[str] = None

    # Security & Presigned URL Settings
    PRESIGNED_URL_EXPIRY_SECONDS: int = 900
    DEFAULT_RETENTION_DAYS: int = 7

    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
