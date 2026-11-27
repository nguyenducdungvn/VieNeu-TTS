"""Bóc tách kịch bản (chỉ dùng thư viện chuẩn của Python).

Cùng quy tắc với ``apps/kich_ban.py`` của VieNeu-TTS, để ứng dụng xem trước
chương / đoạn / câu và ước lượng thời lượng mà không cần cài mô hình.
"""
from __future__ import annotations

import io
import re
import unicodedata
import zipfile
from html import unescape

CHAPTER = re.compile(r"^\s*ch(?:ư|u)(?:ơ|o)ng\s+(\d+)\s*(?:[–—:.\-]\s*)?(.*)$", re.IGNORECASE)
STAGE = re.compile(r"\[[^\]]*\]")
NOTE = re.compile(r"\(\s*(?:lưu ý|ghi chú|note)[^)]*\)", re.IGNORECASE)
SPACES = re.compile(r"[ \t ]+")
SENT_END = re.compile(r"(?<=[.!?…])[\"”’»)]*\s+")
ABBREV_TAIL = re.compile(r"(?:^|\s)(?:[A-Za-z]|TS|ThS|GS|PGS|BS|Tp|TP|Mr|Mrs|Dr|St|v\.v)\.$")

TIENG_MOI_GIAY = 4.5      # nhịp đo được ở giọng nhân bản (Chương 1 Quế & Hồi)
NGHI_CAU, NGHI_DOAN = 0.45, 0.9


EMOTION_TAGS = {"cười", "thở dài", "hắng giọng", "chuckle", "sigh", "clear throat"}


def _keep_emotion(m: re.Match) -> str:
    inner = unicodedata.normalize("NFC", m.group(0)[1:-1]).strip().lower()
    return f" [{inner}] " if inner in EMOTION_TAGS else " "


def clean_line(line: str) -> str:
    line = unicodedata.normalize("NFC", line)
    line = STAGE.sub(_keep_emotion, line)
    line = NOTE.sub(" ", line)
    line = re.sub(r"\s+([.,!?;:…])", r"\1", line)
    return SPACES.sub(" ", line).strip()


def split_sentences(text: str) -> list[str]:
    out: list[str] = []
    for p in (x.strip() for x in SENT_END.split(text)):
        if not p:
            continue
        if out and ABBREV_TAIL.search(out[-1]):
            out[-1] += " " + p
        else:
            out.append(p)
    return out


def parse(text: str) -> list[dict]:
    """[{so, ten, doan: [[câu, ...], ...]}]; không có tiêu đề chương thì so=None."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("﻿")
    chapters: list[dict] = []
    cur = None
    for raw in text.split("\n"):
        m = CHAPTER.match(raw.strip())
        if m:
            cur = {"so": int(m.group(1)), "ten": clean_line(m.group(2)), "doan": []}
            chapters.append(cur)
            continue
        line = clean_line(raw)
        if not line or not re.search(r"\w", line):
            continue
        if cur is None:
            cur = {"so": None, "ten": "", "doan": []}
            chapters.append(cur)
        cur["doan"].append(split_sentences(line))
    return [c for c in chapters if c["doan"]]


def summary(text: str, toc_do: float = 1.0, nghi_cau: float = NGHI_CAU, nghi_doan: float = NGHI_DOAN) -> list[dict]:
    out = []
    for c in parse(text):
        cau = [s for p in c["doan"] for s in p]
        tieng = sum(len(re.findall(r"\w+", re.sub(r"\[[^\]]*\]", " ", s))) for s in cau)
        giay = tieng / (TIENG_MOI_GIAY * max(0.3, toc_do)) + nghi_cau * max(0, len(cau) - len(c["doan"])) \
            + nghi_doan * max(0, len(c["doan"]) - 1) + 0.9
        out.append({"so": c["so"], "ten": c["ten"], "so_doan": len(c["doan"]), "so_cau": len(cau),
                    "so_tieng": tieng, "uoc_giay": round(giay, 1),
                    "mo_dau": (cau[0][:90] + ("…" if len(cau[0]) > 90 else "")) if cau else ""})
    return out


# ── Đọc file văn bản ──────────────────────────────────────────────────────────
def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-16", "cp1258", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def docx_text(data: bytes) -> str:
    """Lấy chữ từ file Word .docx: mỗi đoạn văn một dòng."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    paras = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        p = re.sub(r"<w:tab/>", " ", p)
        p = re.sub(r"<w:br/>", "\n", p)
        txt = "".join(re.findall(r"<w:t(?: [^>]*)?>(.*?)</w:t>", p, re.S))
        paras.append(unescape(txt))
    return "\n".join(paras)


def srt_text(text: str) -> str:
    lines = []
    for line in text.replace("\r", "").split("\n"):
        if not line.strip() or line.strip().isdigit() or "-->" in line:
            continue
        lines.append(re.sub(r"<[^>]+>", "", line).strip())
    return " ".join(lines)


def file_to_text(name: str, data: bytes) -> str:
    low = name.lower()
    if low.endswith(".docx"):
        return docx_text(data)
    text = _decode(data)
    if low.endswith(".srt"):
        return srt_text(text)
    return text


def only_chapters(text: str, wanted: set[int] | None) -> str:
    """Giữ lại các chương được chọn (văn bản gốc, kể cả tiêu đề chương)."""
    if not wanted:
        return text
    out, keep = [], False
    for raw in text.replace("\r\n", "\n").split("\n"):
        m = CHAPTER.match(raw.strip())
        if m:
            keep = int(m.group(1)) in wanted
        if keep:
            out.append(raw)
    return "\n".join(out)
