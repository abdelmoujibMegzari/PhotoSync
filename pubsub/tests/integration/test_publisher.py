import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from models import DeviceStatus, Image, ImageDevice


async def _upload(  # type: ignore[type-arg]
    client: AsyncClient, content: bytes = b"fake-image-data"
) -> dict:
    return (
        await client.post(
            "/images",
            files={"file": ("photo.jpg", content, "image/jpeg")},
        )
    ).json()


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


async def test_upload_missing_auth_returns_403(client: AsyncClient) -> None:
    # HTTPBearer returns 403 when the Authorization header is absent/malformed;
    # 401 is only raised by our require_auth when a token is present but wrong.
    response = await client.post(
        "/images",
        files={"file": ("photo.jpg", b"data", "image/jpeg")},
        headers={"Authorization": ""},
    )
    assert response.status_code == 403


async def test_upload_wrong_token_returns_401(client: AsyncClient) -> None:
    response = await client.post(
        "/images",
        files={"file": ("photo.jpg", b"data", "image/jpeg")},
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert response.status_code == 401


async def test_list_missing_auth_returns_403(client: AsyncClient) -> None:
    response = await client.get("/images", headers={"Authorization": ""})
    assert response.status_code == 403


# ---------------------------------------------------------------------------
# Upload
# ---------------------------------------------------------------------------


async def test_upload_returns_201_with_correct_fields(client: AsyncClient) -> None:
    response = await client.post(
        "/images",
        files={"file": ("shot.jpg", b"pixels", "image/jpeg")},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["filename"] == "shot.jpg"
    assert len(body["sha256"]) == 64
    assert set(body["pending_devices"]) == set(settings.DEVICES)
    uuid.UUID(body["id"])  # must be a valid UUID


async def test_upload_creates_image_record_in_db(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    content = b"raw-bytes"
    await client.post("/images", files={"file": ("x.jpg", content, "image/jpeg")})

    result = await db_session.execute(select(Image))
    images = result.scalars().all()
    assert len(images) == 1
    assert images[0].filename == "x.jpg"
    assert images[0].bytes_path is not None


async def test_upload_creates_pending_device_records_for_all_devices(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await client.post("/images", files={"file": ("img.jpg", b"data", "image/jpeg")})

    result = await db_session.execute(select(ImageDevice))
    records = result.scalars().all()

    device_ids = {r.device_id for r in records}
    assert device_ids == set(settings.DEVICES)
    assert all(r.status == DeviceStatus.pending for r in records)


async def test_upload_sha256_matches_content(client: AsyncClient) -> None:
    import hashlib

    content = b"deterministic-content"
    expected = hashlib.sha256(content).hexdigest()

    body = (await client.post("/images", files={"file": ("f.jpg", content, "image/jpeg")})).json()

    assert body["sha256"] == expected


# ---------------------------------------------------------------------------
# List images
# ---------------------------------------------------------------------------


async def test_list_images_empty_returns_empty_list(client: AsyncClient) -> None:
    response = await client.get("/images")
    assert response.status_code == 200
    assert response.json() == []


async def test_list_images_shows_uploaded_image(client: AsyncClient) -> None:
    await _upload(client)
    response = await client.get("/images")

    assert response.status_code == 200
    images = response.json()
    assert len(images) == 1
    assert images[0]["filename"] == "photo.jpg"


@pytest.mark.parametrize("bytes_path,expected", [("/some/path.jpg", True), (None, False)])
async def test_list_images_bytes_available_reflects_bytes_path(
    client: AsyncClient,
    db_session: AsyncSession,
    bytes_path: str | None,
    expected: bool,
) -> None:
    now = datetime.now(UTC)
    image = Image(
        id=uuid.uuid4(),
        filename="img.jpg",
        sha256="a" * 64,
        uploaded_at=now,
        expires_at=now + timedelta(days=7),
        bytes_path=bytes_path,
    )
    db_session.add(image)
    await db_session.commit()

    response = await client.get("/images")
    assert response.json()[0]["bytes_available"] is expected


async def test_list_images_ordered_newest_first(client: AsyncClient) -> None:
    await _upload(client, b"first")
    await _upload(client, b"second")

    images = (await client.get("/images")).json()
    assert len(images) == 2
    # Newer upload should be first; both have distinct sha256 so we can check order by position
    first_upload_at = images[0]["uploaded_at"]
    second_upload_at = images[1]["uploaded_at"]
    assert first_upload_at >= second_upload_at
