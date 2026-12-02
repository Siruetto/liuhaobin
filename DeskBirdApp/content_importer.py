"""课程资料与 PDF 上传内容解析。"""

import base64
import io
import os
import re
import threading
import warnings
import zipfile
from defusedxml import ElementTree

from study_common import DomainError


MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_EXTRACTED_CHARS = 120000
MAX_OCR_PAGES = 60
MAX_PDF_PAGES = 300
MAX_ZIP_PART_BYTES = 20 * 1024 * 1024
MAX_ZIP_TOTAL_BYTES = 80 * 1024 * 1024
_OCR_ENGINE = None
_OCR_LOCK = threading.Lock()


def decode_upload(value, max_bytes=MAX_UPLOAD_BYTES):
    text = str(value or "").strip()
    if not text:
        raise DomainError("没有收到上传文件")
    if "," in text and text.lower().startswith("data:"):
        text = text.split(",", 1)[1]
    try:
        data = base64.b64decode(text, validate=True)
    except (ValueError, TypeError):
        raise DomainError("上传文件编码不正确")
    if not data:
        raise DomainError("上传文件为空")
    if len(data) > max_bytes:
        raise DomainError("文件超过 20 MB，暂时无法导入")
    return data


def extract_material_text(filename, data):
    name = os.path.basename(str(filename or "")).strip()
    suffix = os.path.splitext(name)[1].lower()
    if suffix == ".docx":
        text = _extract_docx(data)
    elif suffix == ".pptx":
        text = _extract_pptx(data)
    elif suffix == ".pdf":
        text = extract_pdf_text(data)["text"]
    elif suffix in (".txt", ".md"):
        text = _decode_text(data)
    elif suffix in (".doc", ".ppt"):
        raise DomainError("暂不支持旧版 .doc/.ppt，请另存为 .docx 或 .pptx")
    else:
        raise DomainError("课程资料只支持 .pdf、.docx、.pptx、.txt 和 .md")
    cleaned = _clean_text(text)
    if not cleaned:
        raise DomainError("没有从文档中提取到可读文字")
    return cleaned[:MAX_EXTRACTED_CHARS]


def extract_pdf_text(data):
    if not data.lstrip().startswith(b"%PDF-"):
        raise DomainError("上传文件不是有效的 PDF")
    try:
        from pypdf import PdfReader
    except ImportError:
        raise DomainError("PDF 解析组件未安装，请先执行 pip install pypdf")

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception:
                raise DomainError("PDF 已加密，无法提取文字")
        page_count = len(reader.pages)
        if page_count > MAX_PDF_PAGES:
            raise DomainError(
                "PDF 共 {} 页，超过 {} 页上限".format(
                    page_count, MAX_PDF_PAGES
                )
            )
        pages = []
        for page in reader.pages:
            try:
                pages.append(page.extract_text() or "")
            except Exception:
                pages.append("")
        title = ""
        try:
            title = str((reader.metadata or {}).get("/Title") or "").strip()
        except Exception:
            title = ""
        text = _join_pdf_pages(pages)
        if _pdf_text_needs_ocr(pages):
            ocr_text = _ocr_pdf(data, page_count)
            if len(ocr_text) > len(text):
                text = ocr_text
        return {
            "title": title,
            "page_count": page_count,
            "text": _clean_text(text)[:MAX_EXTRACTED_CHARS],
        }
    except DomainError:
        raise
    except Exception as error:
        raise DomainError("PDF 解析失败：{}".format(error))


def _extract_docx(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = [
                name
                for name in archive.namelist()
                if name == "word/document.xml"
                or re.fullmatch(
                    r"word/(header|footer|footnotes|endnotes)\d*\.xml", name
                )
            ]
            state = [0]
            parts = [
                _paragraph_text(_bounded_archive_read(archive, name, state), "p", "t")
                for name in names
            ]
    except (zipfile.BadZipFile, KeyError):
        raise DomainError("无法读取 Word 文档，请确认文件是有效的 .docx")
    return "\n".join(part for part in parts if part.strip())


def _extract_pptx(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            slides = sorted(
                (
                    name
                    for name in archive.namelist()
                    if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)
                ),
                key=lambda name: int(re.search(r"(\d+)", name).group(1)),
            )
            parts = []
            state = [0]
            for index, name in enumerate(slides, start=1):
                text = _paragraph_text(
                    _bounded_archive_read(archive, name, state), "p", "t"
                )
                if text.strip():
                    parts.append("第{}页\n{}".format(index, text))
    except (zipfile.BadZipFile, KeyError):
        raise DomainError("无法读取 PowerPoint，请确认文件是有效的 .pptx")
    return "\n".join(parts)


def _bounded_archive_read(archive, name, state):
    info = archive.getinfo(name)
    if info.file_size > MAX_ZIP_PART_BYTES:
        raise DomainError("文档内部单个文件过大，已停止解析")
    state[0] += info.file_size
    if state[0] > MAX_ZIP_TOTAL_BYTES:
        raise DomainError("文档解压后体积过大，已停止解析")
    return archive.read(name)


def _paragraph_text(data, paragraph_tag, text_tag):
    try:
        root = ElementTree.fromstring(data)
    except ElementTree.ParseError:
        return ""
    paragraphs = []
    for element in root.iter():
        if _local_name(element.tag) != paragraph_tag:
            continue
        texts = [
            child.text or ""
            for child in element.iter()
            if _local_name(child.tag) == text_tag
        ]
        line = "".join(texts).strip()
        if line:
            paragraphs.append(line)
    return "\n".join(paragraphs)


def _local_name(tag):
    return str(tag).rsplit("}", 1)[-1]


def _decode_text(data):
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise DomainError("文本文件编码无法识别，请另存为 UTF-8")


def _join_pdf_pages(pages):
    return "\n\n".join(
        "--- page {} ---\n{}".format(index, page.strip())
        for index, page in enumerate(pages, start=1)
        if page.strip()
    )


def _pdf_text_needs_ocr(pages):
    if not pages:
        return True
    page_count = len(pages)
    total = sum(len(page.strip()) for page in pages)
    if total < max(120, page_count * 35):
        return True
    line_pages = {}
    for page in pages:
        for line in {
            _normalize_pdf_line(item)
            for item in page.splitlines()
            if _normalize_pdf_line(item)
        }:
            line_pages[line] = line_pages.get(line, 0) + 1
    repeated = {
        line
        for line, count in line_pages.items()
        if count >= max(3, page_count * 0.6) and len(line) <= 100
    }
    informative = 0
    for page in pages:
        for line in page.splitlines():
            normalized = _normalize_pdf_line(line)
            if (
                normalized
                and normalized not in repeated
                and not _is_pdf_noise(normalized)
            ):
                informative += len(normalized)
    return informative < max(100, page_count * 25)


def _ocr_pdf(data, page_count):
    if page_count > MAX_OCR_PAGES:
        raise DomainError(
            "PDF 共 {} 页且缺少可用文字层，超过本地 OCR 的 {} 页上限".format(
                page_count, MAX_OCR_PAGES
            )
        )
    try:
        with warnings.catch_warnings():
            warnings.filterwarnings(
                "ignore",
                message="builtin type Swig.*",
                category=DeprecationWarning,
            )
            import fitz
            from rapidocr_onnxruntime import RapidOCR
    except ImportError:
        raise DomainError(
            "图片型 PDF 需要本地 OCR，请先执行 pip install -r requirements.txt"
        )

    global _OCR_ENGINE
    with _OCR_LOCK:
        if _OCR_ENGINE is None:
            _OCR_ENGINE = RapidOCR()
        document = fitz.open(stream=data, filetype="pdf")
        pages = []
        try:
            for page in document:
                pixmap = page.get_pixmap(
                    matrix=fitz.Matrix(1.35, 1.35),
                    colorspace=fitz.csRGB,
                    alpha=False,
                )
                result, _elapsed = _OCR_ENGINE(pixmap.tobytes("png"))
                lines = [
                    str(item[1]).strip()
                    for item in (result or [])
                    if len(item) > 1 and str(item[1]).strip()
                ]
                pages.append("\n".join(lines))
        finally:
            document.close()
    return _join_pdf_pages(_remove_repeated_pdf_lines(pages))


def _remove_repeated_pdf_lines(pages):
    page_count = max(1, len(pages))
    line_pages = {}
    for page in pages:
        for line in {
            _normalize_pdf_line(item)
            for item in page.splitlines()
            if _normalize_pdf_line(item)
        }:
            line_pages[line] = line_pages.get(line, 0) + 1
    repeated = {
        line
        for line, count in line_pages.items()
        if count >= max(3, page_count * 0.6) and len(line) <= 100
    }
    cleaned = []
    for page in pages:
        lines = []
        for line in page.splitlines():
            normalized = _normalize_pdf_line(line)
            if not normalized or normalized in repeated or _is_pdf_noise(normalized):
                continue
            if not lines or lines[-1] != normalized:
                lines.append(normalized)
        cleaned.append("\n".join(lines))
    return cleaned


def _normalize_pdf_line(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _is_pdf_noise(line):
    if line in ("雨课堂", "i", "1i1"):
        return True
    return bool(
        re.fullmatch(r"[-—－ ]*\d+\s*/\s*\d+\s*页?[-—－ ]*", line)
    )


def _clean_text(text):
    value = str(text or "").replace("\x00", "").replace("\r\n", "\n")
    value = re.sub(r"[ \t\u3000]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()
