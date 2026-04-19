import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from pathlib import Path

import aiofiles
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select

from auth import require_auth
from config import settings
from database import DB
from models import DeviceStatus, Image, ImageDevice
from schemas import AckResponse, PendingImageResponse

router = APIRouter(tags=["subscriber"])


class AckPayload(BaseModel):
    device_id: str
    sha256: str


@router.get("/devices/{device_id}/pending", dependencies=[Depends(require_auth)])
async def get_pending_images(device_id: str, db: DB) -> list[PendingImageResponse]:
    if device_id not in settings.DEVICES:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown device")

    result = await db.execute(
        select(ImageDevice)
        .join(Image)
        .where(
            ImageDevice.device_id == device_id,
            ImageDevice.status == DeviceStatus.pending,
            Image.bytes_path.isnot(None),
        )
    )
    rows = result.scalars().all()

    return [
        PendingImageResponse(
            image_id=row.image_id,
            download_url=f"/images/{row.image_id}/download",
        )
        for row in rows
    ]


@router.get("/images/{image_id}/download", dependencies=[Depends(require_auth)])
async def download_image(image_id: uuid.UUID, db: DB) -> StreamingResponse:
    image = await db.get(Image, image_id)

    if image is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")

    if image.bytes_path is None:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Image bytes have expired")

    path = Path(image.bytes_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Image bytes not on disk")

    async def file_iterator() -> AsyncGenerator[bytes, None]:
        async with aiofiles.open(path, "rb") as f:
            while chunk := await f.read(64 * 1024):
                yield chunk

    return StreamingResponse(
        file_iterator(),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{image.filename}"',
            "X-SHA256": image.sha256,
        },
    )


@router.post("/images/{image_id}/ack", dependencies=[Depends(require_auth)])
async def acknowledge_image(image_id: uuid.UUID, payload: AckPayload, db: DB) -> AckResponse:
    if payload.device_id not in settings.DEVICES:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown device")

    image = await db.get(Image, image_id)
    if image is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found")

    if payload.sha256 != image.sha256:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="SHA-256 mismatch — transfer corrupted",
        )

    result = await db.execute(
        select(ImageDevice).where(
            ImageDevice.image_id == image_id,
            ImageDevice.device_id == payload.device_id,
        )
    )
    record = result.scalar_one_or_none()

    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No pending record for this device",
        )

    if record.status == DeviceStatus.expired:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Delivery record has expired")

    record.status = DeviceStatus.stored
    record.acked_at = datetime.now(UTC)
    await db.commit()

    return AckResponse(status="stored", image_id=image_id, device_id=payload.device_id)
