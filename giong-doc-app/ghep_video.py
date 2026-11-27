"""Ghép video hoàn chỉnh: hình (mp4 xuất từ phim Motion) + giọng đọc (mp3) + phụ đề (srt).

Dùng ffmpeg. Thứ tự tìm ffmpeg:
  1. biến môi trường FFMPEG
  2. du-lieu/cong-cu/ffmpeg.exe (ứng dụng tự tải từng phần nhỏ khi cần)
  3. ffmpeg trong PATH

Chạy riêng bằng dòng lệnh:
  python ghep_video.py --video phim.mp4 --giong chuong-01.mp3 [--phu-de chuong-01.srt]
         [--ra ket-qua.mp4] [--bat-dau 0] [--nhac-phim -14|tat|giu] [--kieu-phu-de kem|in|khong]

Chỉ dùng thư viện chuẩn Python. Giấy phép: Apache-2.0.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

IS_WIN = os.name == "nt"
APP_DIR = Path(__file__).resolve().parent
DATA = Path(os.environ.get("GIONGDOC_DATA") or (APP_DIR / "du-lieu"))
TOOL_DIR = DATA / "cong-cu"
FF_PACK = "ffmpeg-v1"
FF_BASE = f"https://raw.githubusercontent.com/nguyenducdungvn/VieNeu-TTS/goi-cai-dat/phan/{FF_PACK}"
FF_MEMBER = "imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe"
NO_WINDOW = 0x08000000 if IS_WIN else 0

Log = Callable[[str], None]


# ── Tìm / tải ffmpeg ──────────────────────────────────────────────────────────
def find_ffmpeg() -> str | None:
    env = os.environ.get("FFMPEG")
    if env and Path(env).is_file():
        return env
    local = TOOL_DIR / ("ffmpeg.exe" if IS_WIN else "ffmpeg")
    if local.is_file():
        return str(local)
    return shutil.which("ffmpeg")


def _get(url: str, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "BepCoKy-GiongDoc"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _download_part(url: str, dest: Path, sha: str, log: Log, tries: int = 60) -> None:
    """Tải một phần nhỏ, tải tiếp khi đứt (Range), kiểm SHA-256."""
    for n in range(1, tries + 1):
        if dest.is_file() and hashlib.sha256(dest.read_bytes()).hexdigest() == sha:
            return
        have = dest.stat().st_size if dest.is_file() else 0
        try:
            hdr = {"User-Agent": "BepCoKy-GiongDoc"}
            if have:
                hdr["Range"] = f"bytes={have}-"
            req = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(req, timeout=60) as r, open(dest, "ab" if have and r.status == 206 else "wb") as f:
                while True:
                    b = r.read(64 * 1024)
                    if not b:
                        break
                    f.write(b)
            if hashlib.sha256(dest.read_bytes()).hexdigest() != sha:
                dest.write_bytes(b"")   # hỏng: tải lại từ đầu phần này
                raise IOError("sai mã kiểm tra")
            return
        except Exception as e:  # noqa: BLE001
            log(f"   đứt mạng ({e}); thử lại {n}/{tries} sau {min(30, 2 * n)} s…")
            time.sleep(min(30, 2 * n))
    raise RuntimeError(f"Không tải được {dest.name}. Bấm lại để tải tiếp – phần đã tải vẫn được giữ.")


def install_ffmpeg(log: Log) -> str:
    """Tải ffmpeg cho Windows thành từng phần 4 MB (khoảng 39 MB), ghép lại, lấy ffmpeg.exe."""
    found = find_ffmpeg()
    if found:
        log(f"Đã có ffmpeg: {found}")
        return found
    if not IS_WIN:
        raise RuntimeError("Máy này không phải Windows: hãy cài ffmpeg bằng trình quản lý gói (vd: sudo apt install ffmpeg).")
    parts_dir = TOOL_DIR / "tai-ve" / FF_PACK
    parts_dir.mkdir(parents=True, exist_ok=True)
    log("Tải danh sách phần của ffmpeg…")
    manifest = _get(f"{FF_BASE}/manifest.txt").decode("utf-8").split("\n")
    total_line = _get(f"{FF_BASE}/tong.txt").decode("utf-8").split()
    entries = [ln.split() for ln in manifest if ln.strip()]
    for i, (name, size, sha) in enumerate(entries, 1):
        log(f"[{i}/{len(entries)}] {name} ({int(size) // 1024} KB)")
        _download_part(f"{FF_BASE}/{name}", parts_dir / name, sha, log)
    whl = parts_dir / total_line[0]
    with open(whl, "wb") as out:
        for name, _, _ in entries:
            out.write((parts_dir / name).read_bytes())
    if hashlib.sha256(whl.read_bytes()).hexdigest() != total_line[2]:
        whl.unlink()
        raise RuntimeError("Gói ghép lại bị sai mã kiểm tra – bấm lại để tải lại.")
    exe = TOOL_DIR / "ffmpeg.exe"
    with zipfile.ZipFile(whl) as z, open(exe, "wb") as f:
        f.write(z.read(FF_MEMBER))
    shutil.rmtree(TOOL_DIR / "tai-ve", ignore_errors=True)
    log(f"✅ Đã cài ffmpeg: {exe}")
    return str(exe)


# ── Đọc thông tin file ───────────────────────────────────────────────────────
def probe(ffmpeg: str, path: Path) -> dict:
    """Thời lượng (giây), có tiếng không, kích thước hình – đọc từ ffmpeg -i (không cần ffprobe)."""
    p = subprocess.run([ffmpeg, "-hide_banner", "-i", str(path)], capture_output=True, creationflags=NO_WINDOW)
    txt = p.stderr.decode("utf-8", "replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", txt)
    if not m:
        raise RuntimeError(f"Không đọc được file: {path.name}")
    dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    size = re.search(r"Video:.*?(\d{3,5})x(\d{3,5})", txt)
    return {"giay": round(dur, 3), "co_hinh": " Video:" in txt, "co_tieng": " Audio:" in txt,
            "rong": int(size.group(1)) if size else 0, "cao": int(size.group(2)) if size else 0}


# ── Phụ đề ───────────────────────────────────────────────────────────────────
TS = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)")


def _ts(sec: float) -> str:
    ms = max(0, int(round(sec * 1000)))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def shift_srt(text: str, offset: float) -> str:
    if not offset:
        return text
    def rep(m: re.Match) -> str:
        sec = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) + int(m.group(4).ljust(3, "0")[:3]) / 1000
        return _ts(sec + offset)
    return TS.sub(rep, text)


def read_text(p: Path) -> str:
    raw = p.read_bytes()
    for enc in ("utf-8-sig", "cp1258", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def guess_srt(voice: Path) -> Path | None:
    for cand in (voice.with_suffix(".srt"), voice.with_name(re.sub(r"-co-nhac$", "", voice.stem) + ".srt")):
        if cand.is_file():
            return cand
    return None


# ── Ghép ─────────────────────────────────────────────────────────────────────
STYLE = ("FontName=Arial,FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00151010,BackColour=&H80000000,"
         "BorderStyle=1,Outline=2,Shadow=1,Bold=1,MarginV=26")


def merge(video: Path, voice: Path, out: Path | None = None, srt: Path | None = None, *, start: float = 0.0,
          film_music: str = "-14", subs: str = "kem", log: Log = print, ffmpeg: str | None = None,
          run: Callable[[list[str], str | None], int] | None = None) -> dict:
    """Ghép và trả về {'tep': [...], 'canh_bao': [...]}.

    film_music: số dB (vd '-14') = giữ nhạc của phim ở mức nhỏ hơn; 'tat' = bỏ; 'giu' = giữ nguyên.
    subs: 'kem' = phụ đề kèm theo (bật/tắt được trong trình phát) · 'in' = in thẳng lên hình · 'khong'.
    """
    ffmpeg = ffmpeg or find_ffmpeg()
    if not ffmpeg:
        raise RuntimeError("Chưa có ffmpeg – bấm 'Cài ffmpeg' trong tab Ghép video (tải từng phần nhỏ, ~39 MB).")
    video, voice = Path(video).resolve(), Path(voice).resolve()
    for p, ten in ((video, "video"), (voice, "giọng đọc")):
        if not p.is_file():
            raise RuntimeError(f"Không thấy file {ten}: {p}")
    if srt is None and subs != "khong":
        srt = guess_srt(voice)
    if subs != "khong" and (srt is None or not Path(srt).is_file()):
        log("Không có file phụ đề .srt – ghép không phụ đề.")
        subs, srt = "khong", None
    out = Path(out).resolve() if out else video.with_name(video.stem + " - hoan chinh.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)

    v, a = probe(ffmpeg, video), probe(ffmpeg, voice)
    if not v["co_hinh"]:
        raise RuntimeError("File video không có hình.")
    voice_end = start + a["giay"]
    warn: list[str] = []
    log(f"Video: {v['giay']:.1f} s ({v['rong']}×{v['cao']}) · Giọng: {a['giay']:.1f} s, bắt đầu ở {start:.2f} s")
    extend = 0.0
    if voice_end > v["giay"] + 0.05:
        extend = voice_end - v["giay"] + 0.5
        warn.append(f"Giọng dài hơn video {voice_end - v['giay']:.1f} s: khung hình cuối được giữ thêm {extend:.1f} s. "
                    "Nên kiểm tra lại bản xuất video (có thể là bản cũ).")
    elif v["giay"] - voice_end > 12:
        warn.append(f"Video dài hơn giọng {v['giay'] - voice_end:.1f} s – có thể là bản xuất CŨ, chưa khớp giọng. "
                    "Hãy xuất lại video từ trang phim (nút mũi tên tải xuống).")
    for w in warn:
        log("⚠️ " + w)

    tmp = Path(tempfile.mkdtemp(prefix="ghep-"))
    try:
        srt_shift = None
        if srt is not None:
            srt_shift = tmp / "phude.srt"
            srt_shift.write_text(shift_srt(read_text(Path(srt).resolve()), start), encoding="utf-8")

        cmd = [ffmpeg, "-hide_banner", "-loglevel", "warning", "-stats", "-y", "-i", str(video), "-i", str(voice)]
        if srt_shift is not None and subs == "kem":
            cmd += ["-i", str(srt_shift)]
        # tiếng: giọng (dời theo start) + nhạc phim (nếu giữ)
        delay = int(round(start * 1000))
        afil = f"[1:a]adelay={delay}|{delay},apad[vo]" if delay else "[1:a]apad[vo]"
        mix = "[vo]"
        use_film = v["co_tieng"] and film_music != "tat"
        if use_film:
            gain = 0.0 if film_music == "giu" else float(film_music)
            afil += f";[0:a]volume={gain}dB,apad[fm];[vo][fm]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[mx]"
            mix = "[mx]"
        total = v["giay"] + extend
        afil += f";{mix}atrim=0:{total:.3f},asetpts=PTS-STARTPTS,aformat=channel_layouts=stereo[aout]"

        vfil = []
        if extend:
            vfil.append(f"tpad=stop_mode=clone:stop_duration={extend:.3f}")
        if subs == "in":
            vfil.append(f"subtitles=phude.srt:force_style='{STYLE}'")
        reencode = bool(vfil)
        if vfil:
            cmd += ["-filter_complex", f"[0:v]{','.join(vfil)}[vout];{afil}", "-map", "[vout]"]
        else:
            cmd += ["-filter_complex", afil, "-map", "0:v"]
        cmd += ["-map", "[aout]"]
        if subs == "kem":
            cmd += ["-map", "2:s", "-c:s", "mov_text", "-metadata:s:s:0", "language=vie",
                    "-metadata:s:s:0", "title=Tiếng Việt", "-disposition:s:0", "default"]
        cmd += (["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p"] if reencode
                else ["-c:v", "copy"])
        cmd += ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{total:.3f}", "-movflags", "+faststart", str(out)]

        log("Đang ghép" + (" và in phụ đề lên hình (mất vài phút)…" if subs == "in" else "…"))
        code = run(cmd, str(tmp)) if run else subprocess.run(cmd, cwd=str(tmp), creationflags=NO_WINDOW).returncode
        if code:
            raise RuntimeError("ffmpeg báo lỗi khi ghép (xem nhật ký phía trên).")
        files = [str(out)]
        if srt_shift is not None:
            side = out.with_suffix(".srt")
            side.write_text(srt_shift.read_text(encoding="utf-8"), encoding="utf-8")
            files.append(str(side))
        r = probe(ffmpeg, out)
        log(f"✅ Xong: {out.name} · {r['giay']:.1f} s · {out.stat().st_size / 1e6:.1f} MB")
        return {"tep": files, "canh_bao": warn, "video_giay": v["giay"], "giong_giay": a["giay"]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Ghép video + giọng đọc + phụ đề thành video hoàn chỉnh.")
    ap.add_argument("--video", required=False)
    ap.add_argument("--giong")
    ap.add_argument("--phu-de")
    ap.add_argument("--ra")
    ap.add_argument("--bat-dau", type=float, default=0.0, help="giây giọng bắt đầu trong video (mặc định 0)")
    ap.add_argument("--nhac-phim", default="-14", help="dB cho nhạc của phim, 'tat' để bỏ, 'giu' để giữ nguyên")
    ap.add_argument("--kieu-phu-de", default="kem", choices=["kem", "in", "khong"])
    ap.add_argument("--cai-ffmpeg", action="store_true", help="chỉ tải ffmpeg rồi thoát")
    a = ap.parse_args(argv)
    if a.cai_ffmpeg:
        install_ffmpeg(print)
        return 0
    if not (a.video and a.giong):
        ap.error("cần --video và --giong")
    merge(Path(a.video), Path(a.giong), Path(a.ra) if a.ra else None, Path(a.phu_de) if a.phu_de else None,
          start=a.bat_dau, film_music=a.nhac_phim, subs=a.kieu_phu_de)
    return 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
    sys.exit(main())
