from pathlib import Path
from uuid import uuid4


ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
MAX_IMAGE_BYTES = 2 * 1024 * 1024


class ProductImageError(ValueError):
    pass


def validate_product_image(upload):
    if not upload or not upload.filename:
        return None
    content_type = (upload.mimetype or "").lower()
    extension = Path(upload.filename).suffix.lower()
    expected = ALLOWED_IMAGE_TYPES.get(content_type)
    if not expected or extension not in ({".jpg", ".jpeg"} if content_type == "image/jpeg" else {expected}):
        raise ProductImageError("La imagen debe ser JPEG, PNG o WebP.")
    content = upload.read(MAX_IMAGE_BYTES + 1)
    upload.stream.seek(0)
    if len(content) > MAX_IMAGE_BYTES:
        raise ProductImageError("La imagen no debe superar 2 MB.")
    if not content:
        raise ProductImageError("El archivo de imagen está vacío.")
    return content, content_type, expected


def replace_product_image(repo, product_id, upload, old_path=None):
    validated = validate_product_image(upload)
    if not validated:
        return old_path
    content, content_type, extension = validated
    new_path = f"{product_id}/{uuid4().hex}{extension}"
    repo.upload_product_image(new_path, content, content_type)
    try:
        repo.update_product(product_id, {"imagen_path": new_path})
    except Exception:
        try:
            repo.remove_product_image(new_path)
        finally:
            raise
    if old_path and old_path != new_path:
        try:
            repo.remove_product_image(old_path)
        except Exception:
            pass
    return new_path
