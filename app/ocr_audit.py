import hashlib
import json
import re
from pathlib import Path
from typing import Dict, List, Tuple
from io import BytesIO

from PIL import Image
import pytesseract

BANNED_WORDS_PATH = Path("banned_words.txt")

# ---- 文本归一化：对抗"插空格/符号/换行/全角" ----
def normalize_text(s: str) -> str:
    if not s:
        return ""
    s = s.lower()
    # 常见空白与全角空格
    s = s.replace(" ", "").replace("\n", "").replace("\t", "").replace("\r", "")
    s = s.replace("　", "")
    # 去掉常见分隔符（对抗：某-词、某·词、某_词）
    s = re.sub(r"[\W_]+", "", s, flags=re.UNICODE)
    return s

def load_banned_words() -> List[str]:
    if not BANNED_WORDS_PATH.exists():
        return []
    words = []
    for line in BANNED_WORDS_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        words.append(line)
    return words

# ---- 轻量图像预处理：只为 OCR 提升可读性 ----
def preprocess_for_ocr(img: Image.Image) -> Image.Image:
    # 转换为灰度
    img = img.convert("L")
    return img

def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def gen_ok_code(image_bytes: bytes) -> str:
    h = sha256_hex(image_bytes)[:8]
    return f"{h[:4]}-{h[4:8]}"

def ocr_extract(img: Image.Image) -> Tuple[str, float]:
    """
    返回: (拼接全文, 平均置信度)
    注意：pytesseract 不直接返回置信度，这里使用一个固定值 0.8
    """
    try:
        # 使用 pytesseract 进行 OCR，不指定语言，使用默认语言
        full_text = pytesseract.image_to_string(img)
        # 由于 pytesseract 不直接返回置信度，这里使用一个固定值
        # 在实际应用中，可以考虑使用更复杂的方法来估算置信度
        avg_conf = 0.8
        return full_text, avg_conf
    except Exception as e:
        print(f"OCR error: {e}")
        return "", 0.0

def match_banned(full_text: str, banned_words: List[str]) -> List[str]:
    hits = []
    norm_all = normalize_text(full_text)

    for w in banned_words:
        nw = normalize_text(w)
        if not nw:
            continue
        if nw in norm_all:
            hits.append(w)

    return hits

def audit_thumbnail(image_bytes: bytes, conf_threshold_no: float = 0.75, title: str = "", description: str = "", tags: str = "", subtitles: str = "") -> Dict:
    """
    规则：
    - 命中禁词 -> NO
      - OCR置信度 >= conf_threshold_no: review=false
      - OCR置信度 <  conf_threshold_no: review=true（建议复核）
    - 不命中 -> OK + code
    """
    banned = load_banned_words()

    # 检查文本数据
    text_hits = []
    text_fields = [title, description, tags, subtitles]
    for field in text_fields:
        if field:
            field_hits = match_banned(field, banned)
            text_hits.extend(field_hits)

    # 读取图片
    try:
        img = Image.open(BytesIO(image_bytes)).convert("RGB")
    except Exception as e:
        print(f"Image decode error: {e}")
        # 图片解析失败：保守处理，走复核
        if text_hits:
            return {
                "result": "NO",
                "review": False,
                "reasons": ["TEXT_BANNED_WORD"],
                "hits": text_hits,
                "ocr_conf": 0.0,
                "ocr_text": ""
            }
        else:
            return {
                "result": "NO",
                "review": True,
                "reasons": ["IMG_DECODE_FAIL"],
                "ocr_conf": 0.0,
                "ocr_text": ""
            }

    # 控制最大边长，避免超大图拖慢（仍保比例）
    max_size = 1400
    w, h = img.size
    if max(w, h) > max_size:
        scale = max_size / max(w, h)
        new_w = int(w * scale)
        new_h = int(h * scale)
        img = img.resize((new_w, new_h), Image.LANCZOS)

    img_pp = preprocess_for_ocr(img)
    full_text, avg_conf = ocr_extract(img_pp)
    ocr_hits = match_banned(full_text, banned)

    # 合并所有命中的禁词
    all_hits = list(set(text_hits + ocr_hits))

    if all_hits:
        return {
            "result": "NO",
            "review": bool(avg_conf < conf_threshold_no),
            "reasons": ["BANNED_WORD"],
            "hits": all_hits,
            "ocr_conf": round(avg_conf, 3),
            "ocr_text": full_text[:500]
        }

    return {
        "result": "OK",
        "code": gen_ok_code(image_bytes),
        "ocr_conf": round(avg_conf, 3)
    }