from fastapi import Header, HTTPException, Request, status

from app.config import settings
from app.security.models import Principal, Role


def parse_api_keys(raw: str) -> dict[str, Principal]:
    """
    Format:
      key:role
      key:role:customer_id

    Example:
      dev-anon:anonymous;dev-cust-a:customer:cust_A;dev-admin:admin
    """

    principals: dict[str, Principal] = {}

    for chunk in raw.split(";"):
        item = chunk.strip()
        if not item:
            continue

        parts = item.split(":")
        if len(parts) < 2:
            continue

        key = parts[0].strip()
        role = parts[1].strip()
        customer_id = parts[2].strip() if len(parts) > 2 else None

        if role not in {"anonymous", "customer", "support", "admin"}:
            continue

        if role == "customer" and not customer_id:
            continue

        principals[key] = Principal(
            key_id=key[:12],
            role=role,  # type: ignore[arg-type]
            customer_id=customer_id,
        )

    return principals


def get_principal_map() -> dict[str, Principal]:
    return parse_api_keys(settings.API_KEYS)


async def get_principal(
    request: Request,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> Principal:

    if not settings.SECURITY_ENABLED:
        return Principal(key_id="security-off", role="admin", customer_id=None)

    if not x_api_key:
        principal = Principal(key_id="anonymous", role="anonymous")
        request.state.principal = principal
        return principal

    principals = get_principal_map()
    principal = principals.get(x_api_key)

    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )

    request.state.principal = principal
    return principal


def ensure_role(principal: Principal, *roles: Role) -> None:

    if principal.role not in roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{principal.role}' is not permitted for this action",
        )


def resolve_customer_id(
    principal: Principal,
    requested_customer_id: str | None,
) -> str | None:
    """
    Customers may only act as themselves.
    Support/admin may act on behalf of a customer when explicitly requested.
    """

    if principal.role == "customer":
        if requested_customer_id and requested_customer_id != principal.customer_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Customers cannot access another customer's data",
            )
        return principal.customer_id

    if principal.role in {"support", "admin"}:
        return requested_customer_id

    if requested_customer_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required for customer-scoped operations",
        )

    return None


def is_authenticated(principal: Principal) -> bool:
    return principal.role in {"customer", "support", "admin"}
