from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


class PlatformAPIError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status_code: int = 400,
        error_code: Optional[str] = None,
        retryable: bool = False,
        raw_response: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.retryable = retryable
        self.raw_response = raw_response or {}


@dataclass
class PublishResult:
    success: bool
    platform_post_id: Optional[str] = None
    platform_post_url: Optional[str] = None
    raw_response: Dict[str, Any] = field(default_factory=dict)
    is_mock: bool = False
    error_message: Optional[str] = None


@dataclass
class ValidationOutcome:
    valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

