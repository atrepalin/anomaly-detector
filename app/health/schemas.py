from datetime import datetime
from typing import Dict, Optional

from pydantic import BaseModel


class Check(BaseModel):
    status: str
    latency: Optional[str] = None
    message: Optional[str] = None


class ProbeResponse(BaseModel):
    status: str
    timestamp: datetime
    service: str
    version: str
    checks: Optional[Dict[str, Check]] = None
