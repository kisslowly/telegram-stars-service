"""
Pydantic-схемы для эндпоинтов мониторинга (/health/live, /health/ready).
"""
from pydantic import BaseModel


class HealthCheckResponse(BaseModel):
    status: str


class ReadinessCheck(BaseModel):
    status: str
    checks: dict[str, str]


class ReadinessCheckDetails(BaseModel):
    status: str
    checks: dict[str, str]