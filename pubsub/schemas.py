import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from models import DeviceStatus, Image


class DeviceDeliveryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    device_id: str
    status: DeviceStatus
    acked_at: datetime | None


class ImageUploadResponse(BaseModel):
    id: uuid.UUID
    filename: str
    sha256: str
    expires_at: datetime
    pending_devices: list[str]


class ImageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    sha256: str
    uploaded_at: datetime
    expires_at: datetime
    bytes_available: bool
    devices: list[DeviceDeliveryResponse]

    @classmethod
    def from_image(cls, image: Image) -> "ImageResponse":
        return cls.model_validate(
            {
                "id": image.id,
                "filename": image.filename,
                "sha256": image.sha256,
                "uploaded_at": image.uploaded_at,
                "expires_at": image.expires_at,
                "bytes_available": image.bytes_path is not None,
                "devices": image.devices,
            }
        )


class PendingImageResponse(BaseModel):
    image_id: uuid.UUID
    download_url: str


class AckResponse(BaseModel):
    status: Literal["stored"]
    image_id: uuid.UUID
    device_id: str


class HealthResponse(BaseModel):
    status: Literal["ok"]
