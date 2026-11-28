from fastapi import Header, HTTPException, status
from dataclasses import dataclass

@dataclass
class UserContext:
    user_id: str
    role: str        # "INTERNAL_ENGINEER" or "B2B_CUSTOMER"
    tenant_id: str   # "internal" or e.g. "client-cisco-hw", "client-apple-si"

async def get_current_user(
    x_user_id: str = Header(..., description="Authenticated User ID or Email"),
    x_user_role: str = Header(..., description="INTERNAL_ENGINEER or B2B_CUSTOMER"),
    x_tenant_id: str = Header(..., description="Corporate Tenant Identifier")
) -> UserContext:
    if x_user_role not in ("INTERNAL_ENGINEER", "B2B_CUSTOMER"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid role. Must be INTERNAL_ENGINEER or B2B_CUSTOMER."
        )
    return UserContext(user_id=x_user_id, role=x_user_role, tenant_id=x_tenant_id)
