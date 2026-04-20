from __future__ import annotations

import base64
from pathlib import Path

import pandas as pd
from docx import Document
from pypdf import PdfReader


def extract_file_text(file_path: str) -> str:
    path = Path(file_path)
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md"}:
        return path.read_text(encoding="utf-8")
    if suffix == ".pdf":
        reader = PdfReader(str(path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if suffix == ".docx":
        document = Document(str(path))
        return "\n".join(paragraph.text for paragraph in document.paragraphs)
    if suffix == ".csv":
        return pd.read_csv(path).to_csv(index=False)
    if suffix in {".xlsx", ".xls"}:
        excel = pd.read_excel(path, sheet_name=None)
        return "\n\n".join(
            f"[sheet:{name}]\n{frame.to_csv(index=False)}" for name, frame in excel.items()
        )
    raise ValueError(f"暂不支持的文件格式: {suffix}")


def image_to_base64(file_path: str) -> str:
    data = Path(file_path).read_bytes()
    return base64.b64encode(data).decode("utf-8")
