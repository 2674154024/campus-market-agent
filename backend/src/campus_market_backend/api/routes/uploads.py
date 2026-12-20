from fastapi import APIRouter, Depends, File, UploadFile

from campus_market_backend.api.deps import get_current_user
from campus_market_backend.core.config import settings
from campus_market_backend.core.exceptions import AppError
from campus_market_backend.models import User
from campus_market_backend.schemas.common import ApiResponse
from campus_market_backend.schemas.upload import UploadResult
from campus_market_backend.services import upload_service

router = APIRouter()


@router.post("/images", status_code=201, response_model=ApiResponse[UploadResult])
async def upload_image(
    file: UploadFile = File(...),
    _current_user: User = Depends(get_current_user),
) -> ApiResponse[UploadResult]:
    data = await file.read(settings.max_upload_size_bytes + 1)
    if len(data) > settings.max_upload_size_bytes:
        raise AppError(
            413,
            "UPLOAD_TOO_LARGE",
            f"图片大小不能超过 {settings.max_upload_size_mb} MB",
        )
    result = upload_service.save_image(data)
    return ApiResponse(data=result)
