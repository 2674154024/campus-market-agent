from fastapi import APIRouter
from pydantic import BaseModel

from campus_market_backend.schemas.common import ApiResponse

router = APIRouter()


class HealthData(BaseModel):
    status: str


@router.get("/health", response_model=ApiResponse[HealthData])
def health() -> ApiResponse[HealthData]:
    return ApiResponse(data=HealthData(status="ok"))
