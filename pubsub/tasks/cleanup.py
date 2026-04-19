import asyncio
import logging
import os
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from database import AsyncSessionLocal
from models import DeviceStatus, Image

logger = logging.getLogger(__name__)

CLEANUP_INTERVAL_SECONDS = 3600  # run every hour


async def delete_expired_bytes() -> None:
    """
    Find images past their expiry date that still have bytes on disk.
    Delete the file, null out bytes_path, and mark any pending device
    records as expired.
    """
    now = datetime.now(UTC)

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Image)
            .options(selectinload(Image.devices))
            .where(Image.expires_at <= now, Image.bytes_path.isnot(None))
        )
        expired_images = result.scalars().all()

        for image in expired_images:
            if image.bytes_path is None:
                continue

            # Delete bytes from disk
            path = Path(image.bytes_path)
            if path.exists():
                try:
                    os.remove(path)
                    logger.info("Deleted bytes for image %s (%s)", image.id, image.filename)
                except OSError as exc:
                    logger.error("Failed to delete %s: %s", path, exc)
                    continue

            image.bytes_path = None

            # Mark pending deliveries as expired
            for record in image.devices:
                if record.status == DeviceStatus.pending:
                    record.status = DeviceStatus.expired
                    logger.info(
                        "Marked image %s as expired for device %s", image.id, record.device_id
                    )

        await db.commit()


async def run_cleanup_loop() -> None:
    while True:
        try:
            await delete_expired_bytes()
        except Exception:
            logger.exception("Cleanup task encountered an error")
        await asyncio.sleep(CLEANUP_INTERVAL_SECONDS)
