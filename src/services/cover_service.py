"""三态封面资产管理：支持本地高质量海报、用户安全上传与远程官方海报同源缓存。"""

from __future__ import annotations

import hashlib
import io
import ipaddress
import re
import secrets
import socket
import urllib.parse
import urllib.request
from pathlib import Path
from PIL import Image, UnidentifiedImageError

from flask import current_app
from src.config import BASE_DIR, DATA_DIR
from src.services.drama_service import ServiceValidationError

STATIC_COVERS_DIR = BASE_DIR / "src" / "static" / "covers"
DEFAULT_RUNTIME_COVERS_DIR = DATA_DIR / "covers"

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
MAX_REMOTE_BYTES = 4 * 1024 * 1024
MAX_IMAGE_PIXELS = 25_000_000
POSTER_SIZE = (360, 640)

ALLOWED_REMOTE_HOST_SUFFIXES = (
    ".byteimg.com",
    ".doubanio.com",
    ".bcebos.com",
    ".baidu.com",
    ".fqnovelpic.com",
    ".fqnovelstatic.com",
)
ALLOWED_SUBDIRS = ("seed", "catalog", "cache", "uploads")
SAFE_REL_RE = re.compile(r"^(seed|catalog|cache|uploads)/[A-Za-z0-9._-]{1,120}\.(jpg|jpeg|png|webp)$")
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def runtime_covers_dir() -> Path:
    """测试环境可重定向封面缓存/上传目录至临时目录，避免污染源码树。"""
    try:
        configured = current_app.config.get("COVER_STORAGE_DIR")
        if configured:
            return Path(configured)
    except RuntimeError:
        pass
    return DEFAULT_RUNTIME_COVERS_DIR


def normalize_cover_path(raw: str | None) -> str:
    """校验并规范化相对封面路径，阻断路径穿越与非法扩展名。"""
    if not raw:
        return ""
    text = str(raw).strip().replace("\\", "/").lstrip("/")
    if text.startswith("media/covers/"):
        text = text[len("media/covers/"):]
    if text.startswith("covers/"):
        text = text[len("covers/"):]
    if not SAFE_REL_RE.fullmatch(text) or ".." in text:
        return ""
    return text


def resolve_cover_file(rel_path: str) -> Path | None:
    """仅从受控封面目录解析真实文件路径，不存在或越界返回 None。"""
    clean = normalize_cover_path(rel_path)
    if not clean:
        return None
    bucket, filename = clean.split("/", 1)
    roots = (
        (STATIC_COVERS_DIR,)
        if bucket in ("seed", "catalog")
        else (runtime_covers_dir(), STATIC_COVERS_DIR)
    )
    for root in roots:
        base = (root / bucket).resolve()
        candidate = (base / filename).resolve()
        if candidate.parent == base and candidate.is_file():
            return candidate
    return None


def _has_valid_image_magic(raw: bytes) -> bool:
    if len(raw) < 12:
        return False
    if raw[:3] == b"\xff\xd8\xff":
        return True
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return True
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return True
    return False


def _transcode_vertical_poster(raw: bytes) -> bytes:
    """校验图片完整性、防止解压炸弹、智能裁切为 9:16 竖屏海报并剥离 EXIF。"""
    if not _has_valid_image_magic(raw):
        raise ServiceValidationError("仅支持上传有效的 JPG、PNG 或 WebP 图片文件", field="cover_file")
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    try:
        with Image.open(io.BytesIO(raw)) as src:
            src.verify()
        with Image.open(io.BytesIO(raw)) as img:
            rgb = img.convert("RGB")
            w, h = rgb.size
            if w < 60 or h < 60:
                raise ServiceValidationError("海报图片分辨率过低，请上传至少 60×60 像素的图片", field="cover_file")
            tw, th = POSTER_SIZE
            target_ratio = tw / th
            cur_ratio = w / h
            if cur_ratio > target_ratio:
                crop_w = max(1, int(h * target_ratio))
                left = (w - crop_w) // 2
                rgb = rgb.crop((left, 0, left + crop_w, h))
            else:
                crop_h = max(1, int(w / target_ratio))
                top = max(0, int((h - crop_h) * 0.22))
                rgb = rgb.crop((0, top, w, min(h, top + crop_h)))
            rgb = rgb.resize((tw, th), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            rgb.save(out, format="JPEG", quality=87, optimize=True)
            return out.getvalue()
    except ServiceValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ServiceValidationError("无法解析该海报图片，请更换标准 JPG/PNG/WebP 文件", field="cover_file") from exc


def save_uploaded_cover(file_storage) -> str:
    """校验并保存制片人上传的剧目海报，返回相对路径 `uploads/<id>.jpg`。"""
    if file_storage is None or not getattr(file_storage, "filename", ""):
        return ""
    filename = Path(file_storage.filename).name
    suffix = Path(filename).suffix.lower()
    if suffix not in (".jpg", ".jpeg", ".png", ".webp"):
        raise ServiceValidationError("海报仅支持 JPG、PNG、WebP 格式", field="cover_file")
    raw = file_storage.read(MAX_UPLOAD_BYTES + 1)
    if not raw:
        raise ServiceValidationError("上传的海报文件为空", field="cover_file")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ServiceValidationError("单张海报图片不能超过 2 MB", field="cover_file")
    normalized = _transcode_vertical_poster(raw)
    target_dir = runtime_covers_dir() / "uploads"
    target_dir.mkdir(parents=True, exist_ok=True)
    out_name = f"up_{secrets.token_hex(8)}.jpg"
    (target_dir / out_name).write_bytes(normalized)
    return f"uploads/{out_name}"


BLOCKED_NETS = (
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
)


def _is_safe_remote_image_url(url: str) -> bool:
    """SSRF 防护：仅允许白名单公开图床 HTTPS，并阻断回环、云元数据与局域网私网地址。"""
    try:
        parsed = urllib.parse.urlparse(url)
    except ValueError:
        return False
    if parsed.scheme != "https" or not parsed.hostname:
        return False
    if parsed.port not in (None, 443):
        return False
    host = parsed.hostname.lower().rstrip(".")
    # 拒绝直接输入 IP 字面量
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    if not any(host.endswith(suffix) for suffix in ALLOWED_REMOTE_HOST_SUFFIXES):
        return False
    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError:
        return False
    for info in infos:
        ip_str = info[4][0]
        try:
            ip_obj = ipaddress.ip_address(ip_str)
        except ValueError:
            return False
        if any(ip_obj in net for net in BLOCKED_NETS) or ip_obj.is_multicast:
            return False
    return True


def cache_remote_cover(url: str, *, key: str = "", referer: str | None = None, allow_network: bool = True) -> str:
    """将公开短剧官方海报安全拉取并转存为本地同源 JPEG，保持 CSP 严格同源。"""
    if not url:
        return ""
    digest = hashlib.sha1((key or url).encode("utf-8")).hexdigest()[:14]
    rel = f"cache/hg_{digest}.jpg"
    existing = resolve_cover_file(rel)
    if existing:
        return rel
    if not allow_network:
        return ""
    if not _is_safe_remote_image_url(url):
        return ""
    headers = {"User-Agent": USER_AGENT}
    if referer:
        headers["Referer"] = referer
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=6) as resp:
            if not _is_safe_remote_image_url(resp.geturl()):
                return ""
            raw = resp.read(MAX_REMOTE_BYTES + 1)
        if not raw or len(raw) > MAX_REMOTE_BYTES:
            return ""
        normalized = _transcode_vertical_poster(raw)
        target_dir = runtime_covers_dir() / "cache"
        target_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / f"hg_{digest}.jpg").write_bytes(normalized)
        return rel
    except Exception:
        return ""


def cover_public_url(cover_path: str | None) -> str:
    clean = normalize_cover_path(cover_path)
    return f"/media/covers/{clean}" if clean else ""
