import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import aiofiles
from fastapi import APIRouter, Depends, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from auth import require_auth
from config import settings
from database import DB
from models import DeviceStatus, Image, ImageDevice
from schemas import ImageResponse, ImageUploadResponse

router = APIRouter(prefix="/images", tags=["publisher"])


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_auth)])
async def upload_image(file: UploadFile, db: DB) -> ImageUploadResponse:
    contents = await file.read()

    sha256 = hashlib.sha256(contents).hexdigest()
    image_id = uuid.uuid4()
    filename = file.filename or f"{image_id}"

    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    bytes_path = upload_dir / f"{image_id}_{filename}"

    async with aiofiles.open(bytes_path, "wb") as f:
        await f.write(contents)

    now = datetime.now(UTC)
    image = Image(
        id=image_id,
        filename=filename,
        sha256=sha256,
        uploaded_at=now,
        expires_at=now + timedelta(days=settings.BYTES_TTL_DAYS),
        bytes_path=str(bytes_path),
    )
    db.add(image)

    for device_id in settings.DEVICES:
        db.add(ImageDevice(image_id=image_id, device_id=device_id, status=DeviceStatus.pending))

    await db.commit()

    return ImageUploadResponse(
        id=image_id,
        filename=filename,
        sha256=sha256,
        expires_at=image.expires_at,
        pending_devices=settings.DEVICES,
    )


@router.get("", dependencies=[Depends(require_auth)])
async def list_images(db: DB) -> list[ImageResponse]:
    result = await db.execute(
        select(Image).options(selectinload(Image.devices)).order_by(Image.uploaded_at.desc())
    )
    images = result.scalars().all()
    return [ImageResponse.from_image(img) for img in images]
