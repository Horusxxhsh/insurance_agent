from __future__ import annotations

from functools import lru_cache


class IdentityService:
    def __init__(self) -> None:
        self._user_to_customer = {
            "user_001": "CUST001",
            "user_002": "CUST002",
            "user_003": "CUST003",
            "user_004": "CUST004",
            "user_005": "CUST005",
            "user_006": "CUST006",
            "user_007": "CUST007",
        }

    def resolve_customer_id(self, user_id: str | None) -> str | None:
        normalized = (user_id or "").strip()
        if not normalized:
            return None
        return self._user_to_customer.get(normalized)


@lru_cache(maxsize=1)
def get_identity_service() -> IdentityService:
    return IdentityService()
