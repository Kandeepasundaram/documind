from pydantic import BaseModel, Field
from typing import Optional, List, Any


class ApiResponse(BaseModel):
    """Standard API response wrapper."""
    success: bool
    data: Optional[Any] = None
    error: Optional[str] = None
    metadata: Optional[dict] = None


class HealthResponse(BaseModel):
    status: str
    version: str = "0.1.0"
    environment: str
