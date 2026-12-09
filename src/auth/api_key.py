
import logging
import os
import secrets

from dotenv import load_dotenv
from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

load_dotenv(override=True)

logger = logging.getLogger(__name__)

API_KEY = os.getenv("OPENAI_API_KEY")

api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False,
)


async def verify_api_key(api_key: str | None = Security(api_key_header)):
    if not API_KEY:
        logger.error("OPENAI_API_KEY is not configured")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="API authentication is not configured",
        )

    if not api_key or not secrets.compare_digest(api_key, API_KEY):
        logger.warning("Invalid or missing API key")

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )

    return True
