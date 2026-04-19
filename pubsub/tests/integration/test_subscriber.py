import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from models import DeviceStatus, Image, ImageDevice

DEVICE = settings.DEVICES[0]
OTHER_DEVICE = settings.DEVICES[1]
UNKNOWN_DEVICE = "ghost-device-99"


def _make_image(
    db_session: AsyncSession,
    *,
    bytes_path: str | None = "/tmp/photosync_test_uploads/test.jpg",
    expired: bool = False,
) -> Image:
    now = datetime.now(UTC)
    delta = timedelta(days=-1) if expired else timedelta(days=7)
    image = Image(
        id=uuid.uuid4(),
        filename="test.jpg",
        sha256=hashlib.sha256(b"content").hexdigest(),
        uploaded_at=now,
        expires_at=now + delta,
        bytes_path=bytes_path,
    )
    db_session.add(image)
    return image


def _make_device_record(
    db_session: AsyncSession,
    image: Image,
    device_id: str,
    *,
    status: DeviceStatus = DeviceStatus.pending,
) -> ImageDevice:
    record = ImageDevice(image_id=image.id, device_id=device_id, status=status)
    db_session.add(record)
    return record


# ---------------------------------------------------------------------------
# GET /devices/{device_id}/pending — auth
# ---------------------------------------------------------------------------


async def test_pending_missing_auth_returns_403(client: AsyncClient) -> None:
    response = await client.get(f"/devices/{DEVICE}/pending", headers={"Authorization": ""})
    assert response.status_code == 403


# ---------------------------------------------------------------------------
# GET /devices/{device_id}/pending — business logic
# ---------------------------------------------------------------------------


async def test_pending_unknown_device_returns_404(client: AsyncClient) -> None:
    response = await client.get(f"/devices/{UNKNOWN_DEVICE}/pending")
    assert response.status_code == 404


async def test_pending_returns_pending_images_for_device(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    image = _make_image(db_session)
    _make_device_record(db_session, image, DEVICE)
    await db_session.commit()

    response = await client.get(f"/devices/{DEVICE}/pending")

    assert response.status_code == 200
    items = response.json()
    assert len(items) == 1
    assert items[0]["image_id"] == str(image.id)
    assert items[0]["download_url"] == f"/images/{image.id}/download"


async def test_pending_excludes_stored_images(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    image = _make_image(db_session)
    _make_device_record(db_session, image, DEVICE, status=DeviceStatus.stored)
    await db_session.commit()

    items = (await client.get(f"/devices/{DEVICE}/pending")).json()
    assert items == []


async def test_pending_excludes_images_with_null_bytes_path(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """bytes_path=None means the file has been cleaned up — must not appear in pending."""
    image = _make_image(db_session, bytes_path=None)
    _make_device_record(db_session, image, DEVICE)
    await db_session.commit()

    items = (await client.get(f"/devices/{DEVICE}/pending")).json()
    assert items == []


async def test_pending_only_returns_images_for_requesting_device(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Device A's pending list must not include images only pending for Device B."""
    image = _make_image(db_session)
    _make_device_record(db_session, image, OTHER_DEVICE)  # pending for other device only
    await db_session.commit()

    items = (await client.get(f"/devices/{DEVICE}/pending")).json()
    assert items == []


async def test_pending_empty_when_no_images(client: AsyncClient) -> None:
    items = (await client.get(f"/devices/{DEVICE}/pending")).json()
    assert items == []


# ---------------------------------------------------------------------------
# GET /images/{image_id}/download — auth
# ---------------------------------------------------------------------------


async def test_download_missing_auth_returns_403(client: AsyncClient) -> None:
    response = await client.get(f"/images/{uuid.uuid4()}/download", headers={"Authorization": ""})
    assert response.status_code == 403


# ---------------------------------------------------------------------------
# GET /images/{image_id}/download — business logic
# ---------------------------------------------------------------------------


async def test_download_unknown_image_returns_404(client: AsyncClient) -> None:
    response = await client.get(f"/images/{uuid.uuid4()}/download")
    assert response.status_code == 404


async def test_download_expired_image_returns_410(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """bytes_path=None means expiry cleanup has already run."""
    image = _make_image(db_session, bytes_path=None)
    await db_session.commit()

    response = await client.get(f"/images/{image.id}/download")
    assert response.status_code == 410


async def test_download_file_not_on_disk_returns_410(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    image = _make_image(db_session, bytes_path="/nonexistent/path/file.jpg")
    await db_session.commit()

    response = await client.get(f"/images/{image.id}/download")
    assert response.status_code == 410


async def test_download_returns_file_content_with_correct_headers(
    client: AsyncClient, db_session: AsyncSession, tmp_path: Path
) -> None:
    content = b"real-image-bytes"
    file_path = tmp_path / "img.jpg"
    file_path.write_bytes(content)

    image = _make_image(db_session, bytes_path=str(file_path))
    await db_session.commit()

    response = await client.get(f"/images/{image.id}/download")

    assert response.status_code == 200
    assert response.content == content
    assert response.headers["x-sha256"] == image.sha256
    # Content-Disposition uses the filename stored in the DB record, not the file on disk
    assert "test.jpg" in response.headers["content-disposition"]


# ---------------------------------------------------------------------------
# POST /images/{image_id}/ack — auth
# ---------------------------------------------------------------------------


async def test_ack_missing_auth_returns_403(client: AsyncClient) -> None:
    payload = {"device_id": DEVICE, "sha256": "a" * 64}
    response = await client.post(
        f"/images/{uuid.uuid4()}/ack",
        json=payload,
        headers={"Authorization": ""},
    )
    assert response.status_code == 403


# ---------------------------------------------------------------------------
# POST /images/{image_id}/ack — business logic
# ---------------------------------------------------------------------------


async def test_ack_unknown_device_returns_404(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    image = _make_image(db_session)
    await db_session.commit()

    response = await client.post(
        f"/images/{image.id}/ack",
        json={"device_id": UNKNOWN_DEVICE, "sha256": image.sha256},
    )
    assert response.status_code == 404


async def test_ack_unknown_image_returns_404(client: AsyncClient) -> None:
    response = await client.post(
        f"/images/{uuid.uuid4()}/ack",
        json={"device_id": DEVICE, "sha256": "a" * 64},
    )
    assert response.status_code == 404


async def test_ack_sha256_mismatch_returns_400(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    image = _make_image(db_session)
    _make_device_record(db_session, image, DEVICE)
    await db_session.commit()

    response = await client.post(
        f"/images/{image.id}/ack",
        json={"device_id": DEVICE, "sha256": "b" * 64},
    )
    assert response.status_code == 400
    assert "SHA-256" in response.json()["detail"]


async def test_ack_no_device_record_returns_404(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Image exists and sha256 matches, but this device has no delivery record."""
    image = _make_image(db_session)
    # No ImageDevice record for DEVICE
    await db_session.commit()

    response = await client.post(
        f"/images/{image.id}/ack",
        json={"device_id": DEVICE, "sha256": image.sha256},
    )
    assert response.status_code == 404


async def test_ack_expired_record_returns_410(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    image = _make_image(db_session)
    _make_device_record(db_session, image, DEVICE, status=DeviceStatus.expired)
    await db_session.commit()

    response = await client.post(
        f"/images/{image.id}/ack",
        json={"device_id": DEVICE, "sha256": image.sha256},
    )
    assert response.status_code == 410


async def test_ack_success_transitions_status_to_stored(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    image = _make_image(db_session)
    _make_device_record(db_session, image, DEVICE)
    await db_session.commit()

    response = await client.post(
        f"/images/{image.id}/ack",
        json={"device_id": DEVICE, "sha256": image.sha256},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "stored"
    assert body["device_id"] == DEVICE

    # Verify the DB record was updated
    await db_session.refresh(
        await db_session.get(ImageDevice, (image.id, DEVICE))  # type: ignore[arg-type]
    )
    record = await db_session.get(ImageDevice, (image.id, DEVICE))  # type: ignore[arg-type]
    assert record is not None
    assert record.status == DeviceStatus.stored
    assert record.acked_at is not None


async def test_ack_already_stored_is_idempotent(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """A second ack on an already-stored record should succeed (status stays stored)."""
    image = _make_image(db_session)
    _make_device_record(db_session, image, DEVICE, status=DeviceStatus.stored)
    await db_session.commit()

    response = await client.post(
        f"/images/{image.id}/ack",
        json={"device_id": DEVICE, "sha256": image.sha256},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "stored"


async def test_ack_device_a_does_not_affect_device_b_record(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Acking for device A must not change device B's pending status."""
    image = _make_image(db_session)
    _make_device_record(db_session, image, DEVICE)
    _make_device_record(db_session, image, OTHER_DEVICE)
    await db_session.commit()

    await client.post(
        f"/images/{image.id}/ack",
        json={"device_id": DEVICE, "sha256": image.sha256},
    )

    other_record = await db_session.get(  # type: ignore[arg-type]
        ImageDevice, (image.id, OTHER_DEVICE)
    )
    assert other_record is not None
    assert other_record.status == DeviceStatus.pending
