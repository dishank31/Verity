"""BusinessID generation.

Generates a unique, non-sequential public identifier for a Business.
Format: VRT-<CITY>-<RANDOM>  e.g. VRT-MUM-7F4K92

The internal database `id` is never exposed; `business_uid` is the
public login identifier.
"""
import secrets
import string

# Unambiguous uppercase alphanumeric (no 0/O, 1/I/L) for the random segment.
_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"

# Map a city name to a short uppercase code.
def _city_code(city: str | None) -> str:
    if not city:
        return "GEN"
    code = "".join(ch for ch in city.upper() if ch in string.ascii_uppercase)
    return (code[:3] or "GEN").ljust(3, "X")


def generate_business_uid(city: str | None = None) -> str:
    """Return a new unique BusinessID like VRT-MUM-7F4K92."""
    rand = "".join(secrets.choice(_ALPHABET) for _ in range(6))
    return f"VRT-{_city_code(city)}-{rand}"
