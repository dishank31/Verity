"""BusinessID generation.

Generates a unique, human-memorable public identifier for a Business.
Format: VRT-<NAME>-<CITY>-<NN>  e.g. VRT-SHARM-MUM-01

- NAME : first letters of the business name (relatable to the owner)
- CITY : 3-letter city code
- NN   : a short numeric suffix that makes the ID unique

The internal database `id` is never exposed; `business_uid` is the
public login identifier.
"""
import re
import string


def _slug(text: str | None, length: int, fallback: str) -> str:
    """Uppercase ASCII letters only, truncated/padded to `length`."""
    if not text:
        return fallback
    code = "".join(ch for ch in text.upper() if ch in string.ascii_uppercase)
    return (code[:length] or fallback).ljust(length, "X")


def name_code(business_name: str | None) -> str:
    """Short code from the business name, e.g. 'Sharma Traders' -> 'SHARM'."""
    if not business_name:
        return "BIZ"
    words = re.findall(r"[A-Za-z]+", business_name)
    if not words:
        return "BIZ"
    code = words[0][:5].upper()
    if len(code) < 3 and len(words) > 1:
        code = (code + words[1].upper())[:5]
    return code


def city_code(city: str | None) -> str:
    """3-letter city code, e.g. 'Mumbai' -> 'MUM'."""
    return _slug(city, 3, "GEN")


def business_uid_base(business_name: str | None, city: str | None) -> str:
    """The memorable prefix without the numeric suffix, e.g. VRT-SHARM-MUM."""
    return f"VRT-{name_code(business_name)}-{city_code(city)}"


def format_uid(base: str, seq: int) -> str:
    """Attach a zero-padded sequence number: VRT-SHARM-MUM-01."""
    return f"{base}-{seq:02d}"
