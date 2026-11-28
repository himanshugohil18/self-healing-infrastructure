import hmac
import hashlib
import logging
from fastapi import Request, HTTPException
from config import settings

logger = logging.getLogger(__name__)

def verify_webhook_secret(request: Request) -> bool:
    """Verify the webhook secret from the Authorization header."""
    auth_header = request.headers.get("Authorization", "")
    
    if not auth_header:
        logger.warning("Webhook request missing Authorization header from %s", 
                       request.client.host if request.client else "unknown")
        return False
    
    # Support both 'Bearer <token>' and raw token
    if auth_header.startswith("Bearer "):
        provided_token = auth_header[7:]
    else:
        provided_token = auth_header
    
    # Use constant-time comparison to prevent timing attacks
    expected = settings.WEBHOOK_SECRET
    if not hmac.compare_digest(
        provided_token.encode("utf-8"),
        expected.encode("utf-8")
    ):
        logger.warning("Invalid webhook secret from %s",
                       request.client.host if request.client else "unknown")
        return False
    
    return True

async def require_webhook_auth(request: Request):
    """FastAPI dependency: raises 403 if auth fails."""
    if not verify_webhook_secret(request):
        raise HTTPException(status_code=403, detail="Forbidden: invalid or missing webhook secret")
