from prometheus_client import Counter, Histogram

UPLOAD_INIT_COUNTER = Counter(
    "siliconvault_uploads_initiated_total",
    "Total number of secure file uploads initiated",
    ["tenant_id"]
)

DOWNLOAD_REQUEST_COUNTER = Counter(
    "siliconvault_downloads_requested_total",
    "Total number of B2B customer file downloads requested",
    ["tenant_id"]
)

AWS_OPERATION_LATENCY = Histogram(
    "siliconvault_aws_operation_duration_seconds",
    "Latency of AWS S3 and DynamoDB operations",
    ["service", "operation"]
)