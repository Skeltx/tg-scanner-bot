from __future__ import annotations

from io import BytesIO

import cv2
import numpy as np
from PIL import Image, ImageOps

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
except ImportError:  # pragma: no cover - optional at import time
    pass

_DETECT_MAX_WIDTH = 1600
_WORK_MAX_WIDTH = 1600
_MIN_QUAD_AREA_RATIO = 0.30


def decode_image(data: bytes) -> np.ndarray:
    """Decode image bytes to a BGR uint8 array, applying EXIF orientation."""
    try:
        img = Image.open(BytesIO(data))
        img.load()
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            rgba = img.convert("RGBA")
            background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            img = Image.alpha_composite(background, rgba).convert("RGB")
        else:
            img = img.convert("RGB")
        rgb = np.asarray(img)
    except Exception as exc:  # PIL raises a variety of exception types
        raise ValueError("cannot decode image") from exc
    return np.ascontiguousarray(rgb[:, :, ::-1])


def _order_points(pts: np.ndarray) -> np.ndarray:
    pts = pts.reshape(4, 2).astype(np.float32)
    ordered = np.zeros((4, 2), dtype=np.float32)
    s = pts.sum(axis=1)
    ordered[0] = pts[np.argmin(s)]  # top-left
    ordered[2] = pts[np.argmax(s)]  # bottom-right
    d = pts[:, 0] - pts[:, 1]
    ordered[1] = pts[np.argmax(d)]  # top-right
    ordered[3] = pts[np.argmin(d)]  # bottom-left
    return ordered


def _find_document_corners(image_bgr: np.ndarray) -> np.ndarray | None:
    h, w = image_bgr.shape[:2]
    scale = min(1.0, _DETECT_MAX_WIDTH / float(w))
    if scale < 1.0:
        small = cv2.resize(image_bgr, (int(w * scale), int(h * scale)))
    else:
        small = image_bgr

    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(gray, 50, 150)
    kernel = np.ones((5, 5), np.uint8)
    edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel, iterations=2)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    image_area = float(small.shape[0] * small.shape[1])
    best: np.ndarray | None = None
    best_area = 0.0
    for cnt in contours:
        peri = cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, 0.02 * peri, True)
        if len(approx) != 4 or not cv2.isContourConvex(approx):
            continue
        area = cv2.contourArea(approx)
        if area > _MIN_QUAD_AREA_RATIO * image_area and area > best_area:
            best = approx.reshape(4, 2).astype(np.float32) / scale
            best_area = area
    return best


def _warp_perspective(image_bgr: np.ndarray, corners: np.ndarray) -> np.ndarray:
    tl, tr, br, bl = _order_points(corners)
    width = int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl)))
    height = int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl)))
    if width < 10 or height < 10:
        return image_bgr
    dst = np.float32([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]])
    matrix = cv2.getPerspectiveTransform(np.float32([tl, tr, br, bl]), dst)
    return cv2.warpPerspective(image_bgr, matrix, (width, height))


def _enhance(page: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(page, cv2.COLOR_BGR2GRAY) if page.ndim == 3 else page
    bg = cv2.GaussianBlur(gray, (0, 0), sigmaX=25)
    norm = cv2.divide(gray, bg, scale=255)
    lo, hi = np.percentile(norm, (2, 98))
    if hi > lo:
        norm = np.clip((norm.astype(np.float32) - lo) * (255.0 / (hi - lo)), 0, 255).astype(np.uint8)
    norm[norm > 235] = 255
    return norm


def _resize_to_work_width(image_bgr: np.ndarray) -> np.ndarray:
    h, w = image_bgr.shape[:2]
    if w <= _WORK_MAX_WIDTH:
        return image_bgr
    scale = _WORK_MAX_WIDTH / float(w)
    new_size = (_WORK_MAX_WIDTH, max(1, int(round(h * scale))))
    return cv2.resize(image_bgr, new_size, interpolation=cv2.INTER_AREA)


def scan_page(image_bgr: np.ndarray) -> np.ndarray:
    """Crop a document from a photo, flatten perspective and whiten the background."""
    image_bgr = _resize_to_work_width(image_bgr)
    corners = _find_document_corners(image_bgr)
    page = _warp_perspective(image_bgr, corners) if corners is not None else image_bgr
    return _enhance(page)


def encode_jpeg(image: np.ndarray, quality: int = 90) -> bytes:
    ok, buf = cv2.imencode(".jpg", image, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
    if not ok:  # pragma: no cover - cv2 always encodes valid arrays
        raise ValueError("cannot encode JPEG")
    return buf.tobytes()
