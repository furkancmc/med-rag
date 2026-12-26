"""Yönetici uç noktalarının koruması (metrikler, geri bildirim özeti)."""

import hmac
from typing import Annotated

from fastapi import Depends, Header, HTTPException

from medrag import deps
from medrag.config import Settings


def require_admin(
    settings: Annotated[Settings, Depends(deps.get_settings)],
    x_admin_code: Annotated[str, Header()] = "",
) -> None:
    """MEDRAG_ADMIN_CODE ile eşleşen X-Admin-Code ister; kod tanımlı değilse uç nokta kapalıdır."""
    code = settings.admin_code
    if not code or not hmac.compare_digest(x_admin_code.encode("utf-8"), code.encode("utf-8")):
        raise HTTPException(403, "Yönetici kodu gerekli.")
