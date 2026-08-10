"""Business verification provider abstraction.

IMPORTANT DESIGN CONSTRAINTS (per spec):
- NO SCRAPING of government or third-party portals.
- NO collection of user credentials for external sites.
- Only official, documented APIs may be used.
- Where no official API is available/implemented, the provider stays
  disabled and businesses remain UNVERIFIED (never auto-VERIFIED).

Verification statuses: UNVERIFIED, PENDING, VERIFIED, REJECTED.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Optional
import re


class VerificationStatus(str, Enum):
    UNVERIFIED = "UNVERIFIED"
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"


@dataclass
class VerificationResult:
    status: VerificationStatus
    message: str
    # Provider-supplied reference / metadata (never credentials).
    reference: Optional[str] = None


class BusinessVerificationProvider(ABC):
    """Abstract base class for business verification providers."""

    #: Whether this provider is backed by a live official API.
    enabled: bool = False

    @abstractmethod
    def verify(self, *, gstin: Optional[str] = None,
               udyam_number: Optional[str] = None,
               business_name: Optional[str] = None) -> VerificationResult:
        """Attempt verification. Must never raise; return a result."""
        raise NotImplementedError


# ---------- GST ----------

_GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$")


class GSTVerificationProvider(BusinessVerificationProvider):
    """GST verification via the official GSTN API.

    There is no public unauthenticated GSTN verification API; production use
    requires a licensed GSP (GST Suvidha Provider). Until credentials for an
    official GSP are configured, this provider only performs local format
    validation and never marks a business VERIFIED.
    """

    enabled = False  # No official API configured.

    def verify(self, *, gstin: Optional[str] = None, **kwargs) -> VerificationResult:
        if not gstin:
            return VerificationResult(VerificationStatus.UNVERIFIED, "No GSTIN provided.")
        if not _GSTIN_RE.match(gstin.upper()):
            return VerificationResult(VerificationStatus.REJECTED, "GSTIN format is invalid.")
        return VerificationResult(
            VerificationStatus.PENDING,
            "GSTIN format is valid. Live verification requires an official GSP integration (not configured).",
        )


# ---------- Udyam ----------

_UDYAM_RE = re.compile(r"^UDYAM-[A-Z]{2}-\d{2}-\d{7}$", re.IGNORECASE)


class UdyamVerificationProvider(BusinessVerificationProvider):
    """Udyam (MSME) verification.

    No public official verification API is currently available. Performs local
    format validation only; never marks VERIFIED.
    """

    enabled = False

    def verify(self, *, udyam_number: Optional[str] = None, **kwargs) -> VerificationResult:
        if not udyam_number:
            return VerificationResult(VerificationStatus.UNVERIFIED, "No Udyam number provided.")
        if not _UDYAM_RE.match(udyam_number):
            return VerificationResult(VerificationStatus.REJECTED, "Udyam number format is invalid.")
        return VerificationResult(
            VerificationStatus.PENDING,
            "Udyam format is valid. Live verification requires an official API (not available).",
        )


# ---------- Razorpay (example of an official-API provider) ----------

class RazorpayVerificationProvider(BusinessVerificationProvider):
    """Verification via Razorpay's official APIs (e.g. account/KYC).

    Disabled unless Razorpay credentials are configured. Placeholder for a
    real official-API integration.
    """

    enabled = False

    def verify(self, **kwargs) -> VerificationResult:
        return VerificationResult(
            VerificationStatus.PENDING,
            "Razorpay verification is not configured.",
        )


# ---------- Manual ----------

class ManualVerificationProvider(BusinessVerificationProvider):
    """Manual review by an operator. Always available as a fallback."""

    enabled = True

    def verify(self, **kwargs) -> VerificationResult:
        return VerificationResult(
            VerificationStatus.PENDING,
            "Submitted for manual review.",
        )


# ---------- Registry ----------

_PROVIDERS = {
    "gst": GSTVerificationProvider(),
    "udyam": UdyamVerificationProvider(),
    "razorpay": RazorpayVerificationProvider(),
    "manual": ManualVerificationProvider(),
}


def get_provider(name: str) -> BusinessVerificationProvider:
    return _PROVIDERS.get(name, _PROVIDERS["manual"])
