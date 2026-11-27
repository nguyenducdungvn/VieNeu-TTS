"""Kịch bản → giọng đọc (công cụ cho kênh Bếp Cô Kỹ).

Đọc một file kịch bản tiếng Việt (nhiều chương), bỏ phần chỉ dẫn hình ảnh
``[...]`` và ghi chú cho người làm ``(Lưu ý ...)``, sửa cách đọc tên riêng /
thuật ngữ nước ngoài bằng một từ điển phát âm, rồi đọc từng câu bằng một giọng
VieNeu (giọng có sẵn, hoặc giọng nhân bản từ một file ghi âm mẫu của bạn).

Kết quả cho mỗi chương, trong thư mục ra:

    chuong-01.wav            cả chương, 48 kHz (và .mp3 nếu máy hỗ trợ)
    chuong-01-doan-01.wav    từng đoạn (= từng cảnh trong kịch bản)
    chuong-01.srt            phụ đề theo câu, khớp đúng file .wav
    chuong-01-moc.csv        mốc giờ từng câu / đoạn (để khớp hình)
    chuong-01-loi-doc.txt    câu chữ thật sự đem đọc (sau từ điển) để soát

Câu đã đọc được lưu nháp theo nội dung, nên sửa một câu rồi chạy lại chỉ đọc
lại đúng câu đó.

    vieneu-kichban kichban.txt --chuong 1 --giong-mau giong_toi.wav --ten-giong "Giọng Dũng"
    vieneu-kichban kichban.txt --chuong 1 --giong "Giọng Dũng"
    vieneu-kichban kichban.txt --chi-kiem-tra        # không cần tải mô hình
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Optional

import numpy as np

SAMPLE_RATE = 48_000
SYLLABLES_PER_SECOND = 3.3   # nhịp đọc phim tài liệu, để ước lượng khi chưa đọc thật

# ── Từ điển phát âm mặc định ───────────────────────────────────────────────────
# Tên riêng / thuật ngữ nước ngoài viết lại theo cách người Việt đọc. Người dùng
# có thể thêm hoặc ghi đè bằng file từ điển riêng (xem load_dictionary).
DEFAULT_DICTIONARY: dict[str, str] = {
    "Herodotus": "Hê rô đốt",
    "Pliny Già": "Pli ni Già",
    "Pliny": "Pli ni",
    "Phoenicia": "Phê ni xi a",
    "cinnamaldehyde": "xin na man đê hít",
    "cinnamon": "xi na mơn",
    "qinnamon": "kin na mơn",
    "cassia": "ca xi a",
    "Deir el-Bahari": "Đây en Ba ha ri",
    "Hatshepsut": "Hát sép sút",
    "Punt": "Pun",
    "Poppaea": "Pốp pê a",
    "Nero": "Nê rông",
    "Rome": "Rô ma",
    "Ceylon": "Xây lan",
    "Sri Lanka": "Xri Lan ca",
    "Kandy": "Can đi",
    "Colombo": "Cô lôm bô",
    "Sinhala": "Xinh ha la",
    "VOC": "vê ô xê",
    "Cinnamomum verum": "Xi na mô mum vê rum",
    "Cinnamomum loureiroi": "Xi na mô mum lu rây roi",
    "Cinnamomum": "Xi na mô mum",
    "verum": "vê rum",
    "coumarin": "cu ma rin",
    "anethole": "a nê thôn",
    "Pernod": "Péc nô",
    "Anisette": "A ni dét",
    "Tamiflu": "Ta mi phlu",
    "Roche": "Rốt",
    "shikimic": "si ki mích",
    "shikimi": "si ki mi",
    "Illicium verum": "I li xi um vê rum",
    "Illicium anisatum": "I li xi um a ni xa tum",
    "Illicium": "I li xi um",
    "E. coli": "e cô li",
    "Israel": "I xra en",
    "H'Mông": "Mông",
    "virus": "vi rút",
    "hecta": "héc ta",
    "Indonesia": "In đô nê xi a",
}

# ── Bóc tách kịch bản ──────────────────────────────────────────────────────────
_CHAPTER = re.compile(r"^\s*ch(?:ư|u)(?:ơ|o)ng\s+(\d+)\s*(?:[–—:.\-]\s*)?(.*)$", re.IGNORECASE)
_STAGE = re.compile(r"\[[^\]]*\]")
# Thẻ cảm xúc mà VieNeu v3 Turbo hiểu: giữ lại, không coi là chỉ dẫn hình ảnh.
EMOTION_TAGS = {"cười", "thở dài", "hắng giọng", "chuckle", "sigh", "clear throat"}
_TAG_ONLY = re.compile(r"\s*\[(?:cười|thở dài|hắng giọng|chuckle|sigh|clear throat)\]\s*", re.IGNORECASE)


def _keep_emotion(m: re.Match) -> str:
    inner = unicodedata.normalize("NFC", m.group(0)[1:-1]).strip().lower()
    return f" [{inner}] " if inner in EMOTION_TAGS else " "


def strip_tags(text: str) -> str:
    """Bỏ thẻ cảm xúc khỏi chữ hiển thị (phụ đề, mốc giờ)."""
    t = _TAG_ONLY.sub(" ", text)
    return _SPACES.sub(" ", re.sub(r"\s+([.,!?;:…])", r"\1", t)).strip()
_NOTE = re.compile(r"\(\s*(?:lưu ý|ghi chú|note)[^)]*\)", re.IGNORECASE)
_SPACES = re.compile(r"[ \t ]+")
# Ranh giới câu: dấu kết câu (có thể kèm ngoặc kép đóng) + khoảng trắng.
_SENT_END = re.compile(r"(?<=[.!?…])[\"”’»)]*\s+")
# Một chữ cái + dấu chấm ("E.") hay chữ viết tắt thường gặp: không phải hết câu.
_ABBREV_TAIL = re.compile(r"(?:^|\s)(?:[A-Za-z]|TS|ThS|GS|PGS|BS|Tp|TP|Mr|Mrs|Dr|St|v\.v)\.$")


@dataclass
class Sentence:
    text: str               # như trong kịch bản (đã bỏ chỉ dẫn)
    spoken: str = ""        # sau từ điển phát âm — đây là thứ đem đọc


@dataclass
class Paragraph:
    sentences: list[Sentence] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(s.text for s in self.sentences)


@dataclass
class Chapter:
    number: Optional[int]
    title: str
    paragraphs: list[Paragraph] = field(default_factory=list)

    @property
    def slug(self) -> str:
        return f"chuong-{self.number:02d}" if self.number is not None else "kich-ban"


def clean_line(line: str) -> str:
    """Bỏ chỉ dẫn hình ảnh [..] và ghi chú (Lưu ý ...), gộp khoảng trắng."""
    line = unicodedata.normalize("NFC", line)
    line = _STAGE.sub(_keep_emotion, line)
    line = _NOTE.sub(" ", line)
    line = re.sub(r"\s+([.,!?;:…])", r"\1", line)     # không để dấu câu đứng lẻ sau thẻ đã bỏ
    return _SPACES.sub(" ", line).strip()


def split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in _SENT_END.split(text) if p and p.strip()]
    out: list[str] = []
    for p in parts:
        if out and _ABBREV_TAIL.search(out[-1]):
            out[-1] = out[-1] + " " + p      # "E. coli": chữ viết tắt, nối lại
        else:
            out.append(p)
    return out


def parse_script(text: str) -> list[Chapter]:
    """Chia kịch bản thành chương → đoạn → câu. Mỗi dòng không rỗng là một đoạn.
    Dòng tiêu đề ``Chương N – Tên`` mở chương mới. Không có tiêu đề nào thì cả
    file là một chương."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("﻿")
    chapters: list[Chapter] = []
    current: Optional[Chapter] = None
    for raw in text.split("\n"):
        m = _CHAPTER.match(raw.strip())
        if m:
            current = Chapter(int(m.group(1)), clean_line(m.group(2)))
            chapters.append(current)
            continue
        line = clean_line(raw)
        if not line or not re.search(r"\w", line):
            continue
        if current is None:
            current = Chapter(None, "")
            chapters.append(current)
        current.paragraphs.append(Paragraph([Sentence(s) for s in split_sentences(line)]))
    return [c for c in chapters if c.paragraphs]


# ── Từ điển phát âm ────────────────────────────────────────────────────────────
def load_dictionary(path: Optional[Path], base: Optional[dict] = None) -> dict[str, str]:
    """File từ điển: mỗi dòng ``từ gốc = cách đọc``; dòng bắt đầu bằng # là chú thích.
    Mục trong file ghi đè mục mặc định cùng tên."""
    d = dict(DEFAULT_DICTIONARY if base is None else base)
    if path:
        for raw in Path(path).read_text(encoding="utf-8-sig").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = (s.strip() for s in line.split("=", 1))
            if k:
                d[unicodedata.normalize("NFC", k)] = unicodedata.normalize("NFC", v)
    return d


def apply_dictionary(text: str, dictionary: dict[str, str]) -> str:
    """Thay từng mục (không phân biệt hoa thường, đúng nguyên từ), mục dài trước."""
    if not dictionary:
        return text
    keys = sorted(dictionary, key=len, reverse=True)
    pattern = re.compile(
        r"(?<!\w)(" + "|".join(re.escape(k) for k in keys) + r")(?!\w)", re.IGNORECASE)
    lower = {k.lower(): v for k, v in dictionary.items()}
    return pattern.sub(lambda m: lower.get(m.group(1).lower(), m.group(1)), text)


def prepare(chapter: Chapter, dictionary: dict[str, str]) -> Chapter:
    for p in chapter.paragraphs:
        for s in p.sentences:
            spoken = apply_dictionary(s.text, dictionary)
            spoken = re.sub(r"[\"“”«»]", "", spoken)   # ngoặc kép không đọc
            s.spoken = _SPACES.sub(" ", spoken).strip()
    return chapter


def count_syllables(text: str) -> int:
    return len(re.findall(r"\w+", text))


def estimate_seconds(chapter: Chapter, pause_sentence: float, pause_paragraph: float) -> float:
    n_sent = sum(len(p.sentences) for p in chapter.paragraphs)
    syl = sum(count_syllables(s.spoken or s.text) for p in chapter.paragraphs for s in p.sentences)
    return syl / SYLLABLES_PER_SECOND + pause_sentence * max(0, n_sent - len(chapter.paragraphs)) \
        + pause_paragraph * max(0, len(chapter.paragraphs) - 1)


# ── Ghép âm thanh, mốc giờ, phụ đề ─────────────────────────────────────────────
@dataclass
class Mark:
    paragraph: int
    sentence: int
    start: float
    end: float
    text: str


def _silence(seconds: float, sr: int) -> np.ndarray:
    return np.zeros(int(round(max(0.0, seconds) * sr)), dtype=np.float32)


def _fade(x: np.ndarray, sr: int, ms: float = 8.0) -> np.ndarray:
    n = min(len(x) // 2, int(sr * ms / 1000))
    if n > 0:
        x = x.copy()
        ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
        x[:n] *= ramp
        x[-n:] *= ramp[::-1]
    return x


def trim_silence(x: np.ndarray, sr: int, threshold_db: float = -45.0, keep_ms: float = 40.0) -> np.ndarray:
    """Cắt khoảng lặng đầu/cuối câu để nhịp nghỉ do ta đặt, không do mô hình."""
    if x.size == 0:
        return x
    win = max(1, int(sr * 0.01))
    n = len(x) // win
    if n == 0:
        return x
    rms = np.sqrt(np.mean(x[: n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    loud = np.where(20 * np.log10(rms + 1e-12) > threshold_db)[0]
    if loud.size == 0:
        return x
    keep = int(sr * keep_ms / 1000)
    a = max(0, loud[0] * win - keep)
    b = min(len(x), (loud[-1] + 1) * win + keep)
    return x[a:b]


def change_speed(x: np.ndarray, speed: float, sr: int) -> np.ndarray:
    if abs(speed - 1.0) < 1e-3 or x.size == 0:
        return x
    try:
        import librosa   # chỉ cần khi đổi tốc độ
    except ImportError:
        return _stretch_ola(x.astype(np.float32), float(speed), sr)
    return librosa.effects.time_stretch(x.astype(np.float32), rate=float(speed)).astype(np.float32)


def _stretch_ola(x: np.ndarray, speed: float, sr: int) -> np.ndarray:
    """Đổi tốc độ không đổi cao độ khi máy không có librosa (gói cài tối thiểu):
    WSOLA đơn giản — cắt khung 40 ms, dịch theo tốc độ, tìm chỗ khớp sóng rồi chồng mờ."""
    win = int(sr * 0.04)
    hop_out = win // 2
    hop_in = hop_out * speed
    tol = win // 4
    w = np.hanning(win).astype(np.float32)
    n_out = int(len(x) / speed) + win
    out = np.zeros(n_out, dtype=np.float32)
    norm = np.zeros(n_out, dtype=np.float32)
    pos_in, pos_out, prev = 0.0, 0, None
    while int(pos_in) + win + tol < len(x) and pos_out + win < n_out:
        c = int(pos_in)
        if prev is not None:
            lo, hi = max(0, c - tol), min(len(x) - win, c + tol)
            best, score = c, -1e9
            for k in range(lo, hi, 4):
                v = float(np.dot(x[k:k + hop_out], prev))
                if v > score:
                    best, score = k, v
            c = best
        seg = x[c:c + win]
        out[pos_out:pos_out + win] += seg * w
        norm[pos_out:pos_out + win] += w
        prev = x[c + hop_out:c + hop_out + hop_out]
        pos_in += hop_in
        pos_out += hop_out
    norm[norm < 1e-3] = 1.0
    return (out / norm)[:pos_out].astype(np.float32)


def assemble(clips: list[list[np.ndarray]], texts: list[list[str]], sr: int,
             pause_sentence: float, pause_paragraph: float,
             lead_in: float = 0.3, tail: float = 0.6) -> tuple[np.ndarray, list[np.ndarray], list[Mark]]:
    """Ghép câu → đoạn → chương. Trả về (cả chương, từng đoạn, mốc giờ từng câu)."""
    whole: list[np.ndarray] = [_silence(lead_in, sr)]
    paras: list[np.ndarray] = []
    marks: list[Mark] = []
    t = lead_in
    for pi, (pclips, ptexts) in enumerate(zip(clips, texts)):
        if pi:
            whole.append(_silence(pause_paragraph, sr))
            t += pause_paragraph
        pbuf: list[np.ndarray] = []
        for si, (clip, text) in enumerate(zip(pclips, ptexts)):
            if si:
                gap = _silence(pause_sentence, sr)
                whole.append(gap)
                pbuf.append(gap)
                t += pause_sentence
            clip = _fade(np.asarray(clip, dtype=np.float32).reshape(-1), sr)
            dur = len(clip) / sr
            marks.append(Mark(pi + 1, si + 1, t, t + dur, text))
            whole.append(clip)
            pbuf.append(clip)
            t += dur
        paras.append(np.concatenate([_silence(0.15, sr)] + pbuf + [_silence(0.4, sr)]))
    whole.append(_silence(tail, sr))
    audio = np.concatenate(whole)
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak > 0:
        gain = 0.89 / peak        # chuẩn hoá đỉnh về khoảng -1 dBFS
        audio = audio * gain
        paras = [p * gain for p in paras]
    return audio.astype(np.float32), [p.astype(np.float32) for p in paras], marks


def load_music(path: str, sr: int) -> np.ndarray:
    """Đọc file nhạc (wav, mp3, flac, ogg), đưa về mono và đúng tần số mẫu."""
    import soundfile as sf
    x, msr = sf.read(str(path), dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if msr != sr and x.size:
        try:
            import soxr
            x = soxr.resample(x, msr, sr).astype(np.float32)
        except Exception:
            n = int(round(len(x) * sr / msr))
            x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    return x


def voice_envelope(voice: np.ndarray, sr: int, attack: float = 0.08, release: float = 0.6,
                   threshold_db: float = -40.0) -> np.ndarray:
    """Đường bao 0..1: 1 khi có giọng, mượt lên nhanh và xuống chậm."""
    win = max(1, int(sr * 0.02))
    n = int(np.ceil(len(voice) / win))
    pad = np.zeros(n * win, dtype=np.float32)
    pad[:len(voice)] = voice
    rms = np.sqrt(np.mean(pad.reshape(n, win) ** 2, axis=1) + 1e-12)
    on = (20 * np.log10(rms) > threshold_db).astype(np.float32)
    a, r = np.exp(-0.02 / max(attack, 1e-3)), np.exp(-0.02 / max(release, 1e-3))
    env, y = np.empty(n, dtype=np.float32), 0.0
    for i, v in enumerate(on):
        y = v + (y - v) * (a if v > y else r)
        env[i] = y
    return np.repeat(env, win)[:len(voice)]


def mix_music(voice: np.ndarray, sr: int, music_path: str, music_db: float = -22.0,
              duck_db: float = -12.0, fade_in: float = 1.0, fade_out: float = 2.0) -> np.ndarray:
    """Trộn nhạc nền dưới giọng: nhạc lặp cho đủ dài, nhỏ ở mức music_db, và hạ
    thêm duck_db mỗi khi có giọng (ducking), mở dần/tắt dần hai đầu."""
    m = load_music(music_path, sr)
    if m.size == 0:
        return voice
    reps = int(np.ceil(len(voice) / len(m)))
    m = np.tile(m, reps)[:len(voice)]
    peak = float(np.max(np.abs(m))) or 1.0
    m = m / peak
    env = voice_envelope(voice, sr)
    gain = 10 ** ((music_db + duck_db * env) / 20)
    fi, fo = int(sr * fade_in), int(sr * fade_out)
    ramp = np.ones(len(m), dtype=np.float32)
    if fi:
        ramp[:fi] = np.linspace(0, 1, min(fi, len(m)))
    if fo:
        ramp[-fo:] = np.minimum(ramp[-fo:], np.linspace(1, 0, min(fo, len(m))))
    out = voice + m * gain * ramp
    peak = float(np.max(np.abs(out))) or 1.0
    return (out * min(1.0, 0.89 / peak)).astype(np.float32)


def _ts(sec: float) -> str:
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def wrap_subtitle(text: str, width: int = 42) -> list[str]:
    """Chia một câu thành các khối phụ đề ≤ 2 dòng, mỗi dòng ≤ width ký tự."""
    words, lines, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return ["\n".join(lines[i:i + 2]) for i in range(0, len(lines), 2)]


def to_srt(marks: Iterable[Mark]) -> str:
    """Mỗi câu một hoặc vài khối phụ đề; câu dài chia thời gian theo số chữ."""
    out, idx = [], 1
    for m in marks:
        blocks = wrap_subtitle(m.text)
        total = sum(len(b) for b in blocks) or 1
        t = m.start
        for b in blocks:
            d = (m.end - m.start) * len(b) / total
            out.append(f"{idx}\n{_ts(t)} --> {_ts(t + d)}\n{b}\n")
            idx += 1
            t += d
    return "\n".join(out)


def write_marks_csv(path: Path, marks: list[Mark]) -> None:
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["doan", "cau", "bat_dau_giay", "ket_thuc_giay", "do_dai_giay", "bat_dau", "noi_dung"])
        for m in marks:
            w.writerow([m.paragraph, m.sentence, f"{m.start:.2f}", f"{m.end:.2f}",
                        f"{m.end - m.start:.2f}", _ts(m.start), m.text])


def write_audio(path: Path, audio: np.ndarray, sr: int, mp3: bool = False) -> list[Path]:
    import soundfile as sf
    sf.write(str(path), audio, sr, subtype="PCM_16")
    written = [path]
    if mp3:
        try:
            if "MP3" in sf.available_formats():
                p = path.with_suffix(".mp3")
                try:   # chất lượng cao nhất (VBR ~ 190–250 kb/s)
                    sf.write(str(p), audio, sr, format="MP3", compression_level=0.0)
                except TypeError:
                    sf.write(str(p), audio, sr, format="MP3")
                written.append(p)
        except Exception:
            pass
    return written


# ── Giọng đọc ─────────────────────────────────────────────────────────────────
class Narrator:
    """Bọc VieNeu v3 Turbo: chọn giọng có sẵn / giọng đã lưu / nhân bản từ file mẫu."""

    def __init__(self, voice: Optional[str] = None, ref_audio: Optional[str] = None,
                 save_as: Optional[str] = None, precision: str = "fp32",
                 denoise: bool = True, temperature: float = 0.8):
        from vieneu import Vieneu
        from apps import user_voices
        self.tts = Vieneu(precision=precision)
        self.sample_rate = getattr(self.tts, "sample_rate", SAMPLE_RATE)
        user_voices.load_user_voices(self.tts)
        self.ref_audio = None
        self.temperature = temperature
        if ref_audio and save_as:
            self.voice = user_voices.save_user_voice(self.tts, save_as, ref_audio, denoise=denoise,
                                                     description="giọng nhân bản cho kịch bản")
            print(f"✅ Đã lưu giọng '{self.voice}' vào {user_voices.user_voices_path(self.tts)}")
        elif ref_audio:
            self.voice, self.ref_audio = None, ref_audio
        else:
            self.voice = voice
        self.denoise = denoise
        if self.voice is not None and self.tts.resolve_voice_name(self.voice) is None:
            names = ", ".join(n for _, n in self.tts.list_preset_voices())
            raise SystemExit(f"Không tìm thấy giọng '{self.voice}'. Các giọng có: {names}")

    @property
    def voice_id(self) -> str:
        if self.ref_audio:
            return "ref:" + hashlib.sha1(Path(self.ref_audio).read_bytes()).hexdigest()[:16]
        v = self.tts.get_preset_voice(self.voice)
        emb = np.asarray(v.get("speaker_emb"), dtype=np.float32).tobytes()
        return f"voice:{self.voice}:{hashlib.sha1(emb).hexdigest()[:12]}"

    def cache_id(self) -> str:
        return f"{self.voice_id}|t{self.temperature:.2f}"

    def speak(self, text: str) -> np.ndarray:
        return self.tts.infer(text, voice=self.voice, ref_audio=self.ref_audio,
                              denoise=self.denoise, temperature=self.temperature)


def render_chapter(chapter: Chapter, out_dir: Path, speak: Callable[[str], np.ndarray], voice_id: str,
                   sr: int = SAMPLE_RATE, pause_sentence: float = 0.45, pause_paragraph: float = 0.9,
                   speed: float = 1.0, force: bool = False, mp3: bool = True,
                   mp3_all: bool = False, keep_wav: bool = True,
                   cache_dir: Optional[Path] = None, redo: Optional[set] = None,
                   music: Optional[dict] = None,
                   log: Callable[[str], None] = print) -> dict:
    """Đọc một chương (đã qua ``prepare``) và ghi mọi file kết quả."""
    import soundfile as sf
    out_dir.mkdir(parents=True, exist_ok=True)
    cache = Path(cache_dir) if cache_dir else out_dir / ".nhap"
    cache.mkdir(parents=True, exist_ok=True)
    redo = redo or set()
    slug = chapter.slug
    clips: list[list[np.ndarray]] = []
    texts: list[list[str]] = []
    total = sum(len(p.sentences) for p in chapter.paragraphs)
    done = 0
    for p in chapter.paragraphs:
        pc, pt = [], []
        for s in p.sentences:
            done += 1
            key = hashlib.sha1(f"{voice_id}|{s.spoken}".encode("utf-8")).hexdigest()[:20]
            f = cache / f"{key}.wav"
            again = done in redo or (chapter.number, done) in redo
            if f.is_file() and not force and not again:
                clip, _ = sf.read(str(f), dtype="float32")
                log(f"  [{done}/{total}] (đã có) {s.text[:60]}")
            else:
                log(f"  [{done}/{total}] {'đọc lại' if again else 'đọc'}: {strip_tags(s.text)[:60]}")
                clip = np.asarray(speak(s.spoken), dtype=np.float32).reshape(-1)
                sf.write(str(f), clip, sr, subtype="FLOAT")
            clip = change_speed(trim_silence(clip, sr), speed, sr)
            pc.append(clip)
            pt.append(strip_tags(s.text))
        clips.append(pc)
        texts.append(pt)
    audio, paras, marks = assemble(clips, texts, sr, pause_sentence, pause_paragraph)
    files = write_audio(out_dir / f"{slug}.wav", audio, sr, mp3=mp3)
    for i, pa in enumerate(paras, 1):
        files += write_audio(out_dir / f"{slug}-doan-{i:02d}.wav", pa, sr, mp3=mp3_all)
    (out_dir / f"{slug}.srt").write_text(to_srt(marks), encoding="utf-8")
    write_marks_csv(out_dir / f"{slug}-moc.csv", marks)
    files += [out_dir / f"{slug}.srt", out_dir / f"{slug}-moc.csv"]
    if music and music.get("path"):
        mixed = mix_music(audio, sr, music["path"], music_db=float(music.get("db", -22)),
                          duck_db=float(music.get("duck_db", -12)))
        files += write_audio(out_dir / f"{slug}-co-nhac.wav", mixed, sr, mp3=mp3)
        log(f"  🎵 đã trộn nhạc nền → {slug}-co-nhac")
    if not keep_wav:
        for f in [f for f in files if f.suffix == ".wav" and f.with_suffix(".mp3").is_file()]:
            f.unlink()
            files.remove(f)
    return {"seconds": len(audio) / sr, "marks": marks, "files": files}


def write_spoken_text(path: Path, chapter: Chapter) -> None:
    lines = [f"# {chapter.slug}: {chapter.title}", ""]
    for i, p in enumerate(chapter.paragraphs, 1):
        lines.append(f"## Đoạn {i}")
        for s in p.sentences:
            lines.append(s.spoken if s.spoken == s.text else f"{s.spoken}    ← {s.text}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


# ── Dòng lệnh ─────────────────────────────────────────────────────────────────
def _parse_chapters(arg: Optional[str]) -> Optional[set[int]]:
    if not arg:
        return None
    nums: set[int] = set()
    for part in arg.replace(" ", "").split(","):
        if "-" in part:
            a, b = part.split("-", 1)
            nums.update(range(int(a), int(b) + 1))
        elif part:
            nums.add(int(part))
    return nums


def _parse_redo(arg: Optional[str]) -> set:
    """'3,7' → {3, 7}; '1:3,2:5' → {(1, 3), (2, 5)} (chương, câu thứ mấy trong chương)."""
    out: set = set()
    for part in (arg or "").replace(" ", "").split(","):
        if not part:
            continue
        if ":" in part:
            a, b = part.split(":", 1)
            out.add((int(a), int(b)))
        else:
            out.add(int(part))
    return out


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="vieneu-kichban",
        description="Đọc kịch bản tiếng Việt thành giọng nói (VieNeu-TTS v3 Turbo).")
    ap.add_argument("kich_ban", nargs="?", help="file kịch bản .txt / .md (UTF-8)")
    ap.add_argument("--chuong", "-c", help="chương cần đọc, vd 1 hoặc 1,3 hoặc 2-5 (mặc định: tất cả)")
    ap.add_argument("--giong", "-g", help="tên giọng có sẵn hoặc giọng đã lưu")
    ap.add_argument("--giong-mau", help="file ghi âm giọng mẫu (5–10 giây) để nhân bản")
    ap.add_argument("--ten-giong", help="đặt tên và lưu giọng nhân bản để lần sau dùng --giong")
    ap.add_argument("--ra", "-o", help="thư mục kết quả (mặc định: thư mục giong-doc cạnh file kịch bản)")
    ap.add_argument("--tu-dien", help="file từ điển phát âm thêm (dòng: từ gốc = cách đọc)")
    ap.add_argument("--nghi-cau", type=float, default=0.45, help="giây nghỉ giữa hai câu (0.45)")
    ap.add_argument("--nghi-doan", type=float, default=0.9, help="giây nghỉ giữa hai đoạn (0.9)")
    ap.add_argument("--toc-do", type=float, default=1.0, help="tốc độ đọc, vd 0.95 chậm hơn, 1.1 nhanh hơn")
    ap.add_argument("--nhiet-do", type=float, default=0.8,
                    help="độ biến hoá giọng 0.5–1.0 (0.8); thấp = đều, ổn định hơn")
    ap.add_argument("--mp3-tat-ca", action="store_true", help="xuất mp3 cho cả từng đoạn")
    ap.add_argument("--xoa-wav", action="store_true", help="có mp3 rồi thì xoá file wav")
    ap.add_argument("--int8", action="store_true", help="mô hình int8: nhanh hơn ~3 lần (cần CPU hỗ trợ VNNI)")
    ap.add_argument("--khong-loc-on", action="store_true", help="không lọc ồn file giọng mẫu")
    ap.add_argument("--lam-lai", action="store_true", help="đọc lại mọi câu, bỏ qua bản nháp")
    ap.add_argument("--doc-lai-cau", help="chỉ đọc lại các câu này, vd 3,7 hoặc 1:3,2:5 (chương:câu)")
    ap.add_argument("--nhap", help="thư mục bản nháp dùng chung giữa các lần đọc (mặc định: .nhap trong thư mục ra)")
    ap.add_argument("--nhac-nen", help="file nhạc nền (wav/mp3/flac/ogg) để trộn thêm bản -co-nhac")
    ap.add_argument("--nhac-db", type=float, default=-22.0, help="độ lớn nhạc nền, dB (-22)")
    ap.add_argument("--nhac-ha", type=float, default=-12.0, help="hạ nhạc thêm bao nhiêu dB khi có giọng (-12)")
    ap.add_argument("--chi-kiem-tra", action="store_true",
                    help="chỉ bóc tách và áp từ điển, ước lượng thời lượng; không đọc")
    ap.add_argument("--danh-sach-giong", action="store_true", help="in các giọng có sẵn rồi thoát")
    return ap


def main(argv: Optional[list[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.danh_sach_giong:
        narrator = Narrator(precision="int8" if args.int8 else "fp32")
        for label, name in narrator.tts.list_preset_voices():
            print(f"{name:24s} {label}")
        return 0
    if not args.kich_ban:
        if args.giong_mau and args.ten_giong:      # chỉ lưu giọng, chưa đọc gì
            Narrator(ref_audio=args.giong_mau, save_as=args.ten_giong,
                     precision="int8" if args.int8 else "fp32", denoise=not args.khong_loc_on)
            print(f'Từ giờ dùng: --giong "{args.ten_giong}"')
            return 0
        parser.error("cần đường dẫn file kịch bản")
    src = Path(args.kich_ban)
    chapters = parse_script(src.read_text(encoding="utf-8-sig"))
    want = _parse_chapters(args.chuong)
    if want is not None:
        chapters = [c for c in chapters if c.number in want]
    if not chapters:
        print("Không tìm thấy chương nào để đọc.", file=sys.stderr)
        return 1
    dictionary = load_dictionary(Path(args.tu_dien) if args.tu_dien else None)
    out_dir = Path(args.ra) if args.ra else src.resolve().parent / "giong-doc"
    out_dir.mkdir(parents=True, exist_ok=True)
    for c in chapters:
        prepare(c, dictionary)
        write_spoken_text(out_dir / f"{c.slug}-loi-doc.txt", c)

    if args.chi_kiem_tra:
        for c in chapters:
            n = sum(len(p.sentences) for p in c.paragraphs)
            est = estimate_seconds(c, args.nghi_cau, args.nghi_doan) / args.toc_do
            print(f"{c.slug} – {c.title}: {len(c.paragraphs)} đoạn, {n} câu, ước ~{est:.0f} giây")
        print(f"Xem lời đọc sau từ điển trong {out_dir}")
        return 0

    narrator = Narrator(voice=args.giong, ref_audio=args.giong_mau, save_as=args.ten_giong,
                        precision="int8" if args.int8 else "fp32", denoise=not args.khong_loc_on,
                        temperature=args.nhiet_do)
    for c in chapters:
        print(f"\n🎙  {c.slug} – {c.title}")
        res = render_chapter(c, out_dir, narrator.speak, narrator.cache_id(), sr=narrator.sample_rate,
                             pause_sentence=args.nghi_cau, pause_paragraph=args.nghi_doan,
                             speed=args.toc_do, force=args.lam_lai,
                             mp3_all=args.mp3_tat_ca, keep_wav=not args.xoa_wav,
                             cache_dir=Path(args.nhap) if args.nhap else None, redo=_parse_redo(args.doc_lai_cau),
                             music={"path": args.nhac_nen, "db": args.nhac_db, "duck_db": args.nhac_ha}
                             if args.nhac_nen else None)
        print(f"✅ {c.slug}: {res['seconds']:.1f} giây → {out_dir / (c.slug + '.wav')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
