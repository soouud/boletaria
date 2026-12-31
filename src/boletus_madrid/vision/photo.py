"""Opening a photo that somebody sent. A file of a few KB can hold an image that fills the memory of the server."""

import io

from PIL import Image, ImageOps

MAX_PIXELS = 52_000_000  # room for the 50-megapixel photos of today's phones
NOT_A_PHOTO = "El archivo no es una imagen válida o está dañado."
TOO_LARGE = "La foto es demasiado grande. Envíala con menos resolución."
_FORMATS = ("JPEG", "MPO", "PNG", "WEBP", "AVIF", "HEIF", "GIF", "TIFF", "BMP")


def open_photo(data: bytes) -> Image.Image:
    """The photo with only its header read, or a ValueError with words for whoever sent it."""
    Image.init()
    try:
        img = Image.open(io.BytesIO(data), formats=[f for f in _FORMATS if f in Image.OPEN])
    except Image.DecompressionBombError:
        raise ValueError(TOO_LARGE) from None
    except Exception:
        raise ValueError(NOT_A_PHOTO) from None
    if img.width * img.height > MAX_PIXELS:
        img.close()
        raise ValueError(TOO_LARGE)
    return img


def upright_rgb(data: bytes) -> Image.Image:
    """The photo as a person sees it, ready for the network."""
    with open_photo(data) as img:
        try:
            return ImageOps.exif_transpose(img).convert("RGB")
        except Exception:
            raise ValueError(NOT_A_PHOTO) from None
