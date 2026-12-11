import asyncio
import cloudinary
import cloudinary.uploader
from fastapi import UploadFile

from app.core.config import get_settings


def configure_cloudinary() -> None:
    """Configure Cloudinary SDK from application settings."""
    settings = get_settings()
    cloudinary.config(
        cloud_name=settings.cloudinary_cloud_name,
        api_key=settings.cloudinary_api_key,
        api_secret=settings.cloudinary_api_secret,
        secure=True,
    )


async def upload_images(files: list[UploadFile]) -> list[str]:
    """Upload multiple UploadFile objects to Cloudinary concurrently and return secure URLs."""

    async def _upload_one(file: UploadFile) -> str:
        content = await file.read()
        result = await asyncio.to_thread(cloudinary.uploader.upload, content)
        return result["secure_url"]

    return await asyncio.gather(*(_upload_one(f) for f in files))
