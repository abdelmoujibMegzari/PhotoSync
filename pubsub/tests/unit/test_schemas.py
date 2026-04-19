import uuid
from datetime import UTC, datetime, timedelta

from models import DeviceStatus, Image, ImageDevice
from schemas import ImageResponse


def _make_image(*, bytes_path: str | None = "/some/path") -> Image:
    now = datetime.now(UTC)
    image = Image(
        id=uuid.uuid4(),
        filename="photo.jpg",
        sha256="a" * 64,
        uploaded_at=now,
        expires_at=now + timedelta(days=7),
        bytes_path=bytes_path,
    )
    image.devices = []
    return image


def test_image_response_bytes_available_true_when_bytes_path_set() -> None:
    image = _make_image(bytes_path="/uploads/photo.jpg")
    response = ImageResponse.from_image(image)
    assert response.bytes_available is True


def test_image_response_bytes_available_false_when_bytes_path_null() -> None:
    image = _make_image(bytes_path=None)
    response = ImageResponse.from_image(image)
    assert response.bytes_available is False


def test_image_response_includes_device_deliveries() -> None:
    image = _make_image()
    record = ImageDevice(
        image_id=image.id,
        device_id="laptop-1",
        status=DeviceStatus.stored,
        acked_at=datetime.now(UTC),
    )
    image.devices = [record]

    response = ImageResponse.from_image(image)

    assert len(response.devices) == 1
    assert response.devices[0].device_id == "laptop-1"
    assert response.devices[0].status == DeviceStatus.stored


def test_image_response_fields_match_orm_object() -> None:
    image = _make_image(bytes_path="/uploads/x.jpg")
    response = ImageResponse.from_image(image)

    assert response.id == image.id
    assert response.filename == image.filename
    assert response.sha256 == image.sha256
    assert response.uploaded_at == image.uploaded_at
    assert response.expires_at == image.expires_at
