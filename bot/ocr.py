from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
import pytesseract
from pytesseract import Output


@dataclass(frozen=True)
class OcrResult:
    text: str
    mean_confidence: float
    char_count: int


def detect_rotation(image: np.ndarray) -> int:
    """Return clockwise degrees (0/90/180/270) needed to make the text upright."""
    try:
        osd = pytesseract.image_to_osd(image)
    except Exception:
        return 0
    rotate_match = re.search(r"Rotate:\s*(\d+)", osd)
    conf_match = re.search(r"Orientation confidence:\s*([0-9.]+)", osd)
    if not rotate_match:
        return 0
    confidence = float(conf_match.group(1)) if conf_match else 0.0
    if confidence < 1.0:
        return 0
    rotate = int(rotate_match.group(1)) % 360
    return rotate if rotate in (0, 90, 180, 270) else 0


_ROT90_K = {0: 0, 90: -1, 180: 2, 270: 1}


def apply_rotation(image: np.ndarray, degrees_clockwise: int) -> np.ndarray:
    if degrees_clockwise not in _ROT90_K:
        raise ValueError(f"unsupported rotation: {degrees_clockwise}")
    k = _ROT90_K[degrees_clockwise]
    if k == 0:
        return image
    return np.ascontiguousarray(np.rot90(image, k=k))


def recognize(image: np.ndarray, lang: str = "rus+eng") -> OcrResult:
    data = pytesseract.image_to_data(
        image, lang=lang, config="--psm 3 --oem 1", output_type=Output.DICT
    )
    lines: dict[tuple[int, int, int], list[str]] = {}
    confidences: list[float] = []
    for i in range(len(data["text"])):
        word = (data["text"][i] or "").strip()
        if not word:
            continue
        try:
            conf = float(data["conf"][i])
        except (TypeError, ValueError):
            conf = -1.0
        if conf < 0:
            continue
        key = (int(data["block_num"][i]), int(data["par_num"][i]), int(data["line_num"][i]))
        lines.setdefault(key, []).append(word)
        confidences.append(conf)
    text = "\n".join(" ".join(words) for _, words in sorted(lines.items())).strip()
    mean_conf = float(np.mean(confidences)) if confidences else 0.0
    char_count = sum(1 for ch in text if not ch.isspace())
    return OcrResult(text=text, mean_confidence=mean_conf, char_count=char_count)


def is_recognized(result: OcrResult, min_confidence: float, min_chars: int) -> bool:
    return result.char_count >= min_chars and result.mean_confidence >= min_confidence
