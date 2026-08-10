"""Google OAuth via ID-token verification (authorization code / GIS flow).

Security notes:
- We verify the Google ID token's signature, issuer, audience and expiry by
  fetching Google's public keys (via google-auth). No client secret is ever
  sent to the frontend.
- OAuth proves control of a Google account — it does NOT prove ownership of a
  business. A first-time Google sign-in must therefore either link to an
  existing BusinessID (with that business's credentials) or go through
  onboarding to create a new business.

This module is optional: it is only usable when GOOGLE_CLIENT_ID is set.
"""
from typing import Optional, Tuple

try:
    from config import settings
except ImportError:
    from ..config import settings


def is_configured() -> bool:
    return bool(settings.GOOGLE_CLIENT_ID)


def verify_google_id_token(id_token: str) -> Tuple[Optional[dict], Optional[str]]:
    """Verify a Google ID token. Returns (claims, error).

    claims contains at least: sub (provider subject), email, email_verified,
    name. On any failure returns (None, generic_error).
    """
    if not is_configured():
        return None, "Google sign-in is not configured."

    try:
        from google.oauth2 import id_token as google_id_token
        from google.auth.transport import requests as google_requests
    except ImportError:
        return None, "Google sign-in is not available on this server."

    try:
        claims = google_id_token.verify_oauth2_token(
            id_token,
            google_requests.Request(),
            settings.GOOGLE_CLIENT_ID,
        )
    except Exception:
        return None, "Invalid Google credential."

    # Issuer check (verify_oauth2_token already validates aud/exp/signature).
    if claims.get("iss") not in ("https://accounts.google.com", "accounts.google.com"):
        return None, "Invalid Google credential."

    if not claims.get("sub"):
        return None, "Invalid Google credential."

    return claims, None
