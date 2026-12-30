# app/core/security.py
# Security dependencies for Jarvis API

import time
import logging
from typing import Dict, Tuple
from collections import defaultdict
import asyncio

from fastapi import Security, HTTPException, status, Request, Depends
from fastapi.security import APIKeyHeader, APIKeyQuery, HTTPBearer, HTTPAuthorizationCredentials

from app.core.config import JARVIS_API_KEY, RATE_LIMIT_PER_MINUTE
from app.core.auth_db import get_session_user

logger = logging.getLogger(__name__)

# =========================================================
# API KEY & BEARER TOKEN AUTHENTICATION
# =========================================================

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
api_key_query = APIKeyQuery(name="api_key", auto_error=False)
bearer_scheme = HTTPBearer(auto_error=False)

async def verify_api_key(
    request: Request,
    header_key: str = Security(api_key_header),
    query_key: str = Security(api_key_query),
    bearer: HTTPAuthorizationCredentials = Security(bearer_scheme)
):
    """
    Verify the client provided either the Master Admin Key or a User Bearer Token.
    """
    if not JARVIS_API_KEY:
        request.state.username = "admin"
        return "admin"  # No auth required

    # 1. Check for Admin Master Key (X-API-Key)
    client_key = header_key or query_key
    if client_key and client_key == JARVIS_API_KEY:
        request.state.username = "admin"
        return "admin"
        
    # 2. Check for User Bearer Token
    if bearer and bearer.credentials:
        username = get_session_user(bearer.credentials)
        if username:
            request.state.username = username
            return username
            
    # Neither matched
    logger.warning("Rejected request: Invalid or missing API Key / Token.")
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid credentials. Provide Master X-API-Key or User Bearer Token.",
    )


# =========================================================
# IN-MEMORY RATE LIMITING
# =========================================================

# Dictionary mapping IP to (request_count, window_start_time)
_rate_limits: Dict[str, Tuple[int, float]] = defaultdict(lambda: (0, 0.0))
# Lock for thread safety on the rate limit dictionary
_rate_limit_lock = asyncio.Lock()


async def check_rate_limit(request: Request):
    """
    Basic in-memory sliding window rate limiter.
    Limits requests per IP address per minute.
    """
    if RATE_LIMIT_PER_MINUTE <= 0:
        return True  # Rate limiting disabled

    client_ip = getattr(request.client, 'host', "unknown_ip")
    if not client_ip:
        client_ip = "unknown_ip"

    now = time.time()
    
    async with _rate_limit_lock:
        count, window_start = _rate_limits[client_ip]

        # If a minute has passed, reset the window
        if now - window_start > 60:
            _rate_limits[client_ip] = (1, now)
            return True

        # Within the minute window, check count
        if count >= RATE_LIMIT_PER_MINUTE:
            logger.warning(f"Rate limit exceeded for IP: {client_ip}")
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded. Maximum {RATE_LIMIT_PER_MINUTE} requests per minute.",
            )

        # Increment count
        _rate_limits[client_ip] = (count + 1, window_start)
    
    return True

