from __future__ import annotations

from io import BytesIO
from uuid import uuid4

from PIL import Image, ImageOps, UnidentifiedImageError

from campus_market_backend.core.config import settings
from campus_market_backend.core.exceptions import AppError
from campus_market_backend.schemas.upload import UploadResult

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_PIXELS = 25_000_000


def save_image(data: bytes) -> UploadResult:
    if not data:
        raise AppError(400, "UPLOAD_EMPTY_FILE", "请选择图片文件")
    if len(data) > settings.max_upload_size_bytes:
        raise AppError(
            413,
            "UPLOAD_TOO_LARGE",
            f"图片大小不能超过 {settings.max_upload_size_mb} MB",
        )

    try:
        with Image.open(BytesIO(data)) as probe:
            probe.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise AppError(400, "UPLOAD_NOT_IMAGE", "文件不是有效的图片") from exc

    try:
        with Image.open(BytesIO(data)) as image:
            image_format = (image.format or "").upper()
            if image_format not in ALLOWED_FORMATS:
                raise AppError(
                    400,
                    "UPLOAD_UNSUPPORTED_TYPE",
                    "仅支持 JPG、PNG、WEBP 格式的图片",
                )
            width, height = image.size
            if width <= 0 or height <= 0:
                raise AppError(400, "UPLOAD_NOT_IMAGE", "图片尺寸不合法")
            if width * height > MAX_PIXELS:
                raise AppError(400, "UPLOAD_IMAGE_TOO_LARGE", "图片分辨率过大")

            image = ImageOps.exif_transpose(image)
            output = BytesIO()
            if image_format == "JPEG":
                if image.mode not in ("RGB", "L"):
                    image = image.convert("RGB")
                image.save(output, format="JPEG", quality=90, optimize=True)
                extension = ".jpg"
            elif image_format == "PNG":
                image.save(output, format="PNG", optimize=True)
                extension = ".png"
            else:
                if image.mode not in ("RGB", "RGBA"):
                    image = image.convert("RGBA")
                image.save(output, format="WEBP", quality=90, method=4)
                extension = ".webp"
    except AppError:
        raise
    except (UnidentifiedImageError, OSError) as exc:
        raise AppError(400, "UPLOAD_PROCESS_FAILED", "图片处理失败，请更换图片后重试") from exc

    filename = f"{uuid4().hex}{extension}"
    image_dir = settings.upload_path / "images"
    image_dir.mkdir(parents=True, exist_ok=True)
    (image_dir / filename).write_bytes(output.getvalue())

    return UploadResult(
        url=f"/uploads/images/{filename}",
        width=width,
        height=height,
    )
