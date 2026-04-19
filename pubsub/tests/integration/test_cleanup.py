"""
Integration tests for tasks/cleanup.py — delete_expired_bytes().

These tests call delete_expired_bytes() directly (no HTTP client).  The
function opens its own session via database.AsyncSessionLocal, so we use
the same session factory for setup and verification — no cross-engine
interaction that could trigger SQLAlchemy's MissingGreenlet error.
"""

import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select

from database import AsyncSessionLocal
from models import DeviceStatus, Image, ImageDevice
from tasks.cleanup import delete_expired_bytes


def _expired_image(bytes_path: str | None = None) -> Image:
    now = datetime.now(UTC)
    return Image(
        id=uuid.uuid4(),
        filename="old.jpg",
        sha256=hashlib.sha256(b"old").hexdigest(),
        uploaded_at=now - timedelta(days=10),
        expires_at=now - timedelta(days=1),
        bytes_path=bytes_path,
    )


def _fresh_image(bytes_path: str | None = "/some/path.jpg") -> Image:
    now = datetime.now(UTC)
    return Image(
        id=uuid.uuid4(),
        filename="new.jpg",
        sha256=hashlib.sha256(b"new").hexdigest(),
        uploaded_at=now,
        expires_at=now + timedelta(days=7),
        bytes_path=bytes_path,
    )


async def test_delete_expired_bytes_nulls_bytes_path(tmp_path: Path) -> None:
    file_path = tmp_path / "old.jpg"
    file_path.write_bytes(b"old-data")

    image = _expired_image(bytes_path=str(file_path))
    async with AsyncSessionLocal() as db:
        db.add(image)
        await db.commit()
        image_id = image.id

    await delete_expired_bytes()

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Image).where(Image.id == image_id))
        updated = result.scalar_one()

    assert updated.bytes_path is None
    assert not file_path.exists(), "Physical file should have been deleted"


async def test_delete_expired_bytes_marks_pending_devices_expired(
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "to_delete.jpg"
    file_path.write_bytes(b"data")

    image = _expired_image(bytes_path=str(file_path))
    record = ImageDevice(image_id=image.id, device_id="laptop-1", status=DeviceStatus.pending)
    async with AsyncSessionLocal() as db:
        db.add(image)
        db.add(record)
        await db.commit()
        image_id = image.id

    await delete_expired_bytes()

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(ImageDevice).where(ImageDevice.image_id == image_id))
        updated_record = result.scalar_one()

    assert updated_record.status == DeviceStatus.expired


async def test_delete_expired_bytes_does_not_touch_stored_device_records(
    tmp_path: Path,
) -> None:
    """A device that already acked should stay stored, not be re-marked expired."""
    file_path = tmp_path / "acked.jpg"
    file_path.write_bytes(b"data")

    image = _expired_image(bytes_path=str(file_path))
    record = ImageDevice(
        image_id=image.id,
        device_id="raspi-1",
        status=DeviceStatus.stored,
        acked_at=datetime.now(UTC),
    )
    async with AsyncSessionLocal() as db:
        db.add(image)
        db.add(record)
        await db.commit()
        image_id = image.id

    await delete_expired_bytes()

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(ImageDevice).where(ImageDevice.image_id == image_id))
        updated_record = result.scalar_one()

    assert updated_record.status == DeviceStatus.stored


async def test_delete_expired_bytes_skips_non_expired_images(tmp_path: Path) -> None:
    file_path = tmp_path / "fresh.jpg"
    file_path.write_bytes(b"fresh-data")

    image = _fresh_image(bytes_path=str(file_path))
    async with AsyncSessionLocal() as db:
        db.add(image)
        await db.commit()
        image_id = image.id

    await delete_expired_bytes()

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Image).where(Image.id == image_id))
        unchanged = result.scalar_one()

    assert unchanged.bytes_path == str(file_path)
    assert file_path.exists()


async def test_delete_expired_bytes_skips_already_nulled_path() -> None:
    """If bytes_path is already None, the function is a no-op for that row."""
    image = _expired_image(bytes_path=None)
    async with AsyncSessionLocal() as db:
        db.add(image)
        await db.commit()
        image_id = image.id

    await delete_expired_bytes()

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Image).where(Image.id == image_id))
        unchanged = result.scalar_one()

    assert unchanged.bytes_path is None
