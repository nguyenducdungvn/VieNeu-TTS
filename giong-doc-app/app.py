"""Bếp Cô Kỹ – Giọng Đọc: ứng dụng đọc kịch bản bằng giọng nhân bản.

Chạy trên máy của bạn, giao diện mở trong trình duyệt (http://127.0.0.1:7870).
Chỉ dùng thư viện chuẩn Python — không cần cài gì thêm để mở ứng dụng.

Hai chế độ:
  • OFFLINE — dùng thư mục mã nguồn VieNeu-TTS đã tải về máy (lệnh vieneu-kichban).
  • ONLINE  — gửi việc lên một repo GitHub RIÊNG TƯ của bạn; GitHub Actions đọc rồi
              ứng dụng tải kết quả mp3 về máy.

Giấy phép: Apache-2.0 (xem GIAY-PHEP.md).
"""
from __future__ import annotations

import base64
import ctypes
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
import zipfile
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import phan_tich

APP_NAME = "Bếp Cô Kỹ – Giọng Đọc"
VERSION = "1.0.0"
APP_DIR = Path(__file__).resolve().parent
UI_DIR = APP_DIR / "ui"
DATA = Path(os.environ.get("GIONGDOC_DATA") or (APP_DIR / "du-lieu"))
GIONG_DIR = DATA / "giong"
VIEC_DIR = DATA / "viec"
SETTINGS_FILE = DATA / "cai-dat.json"
HISTORY_FILE = DATA / "lich-su.json"
DICT_FILE = DATA / "tu-dien-phat-am.txt"
WORKFLOW_TEMPLATE = APP_DIR / "online" / "doc-ung-dung.yml"
WORKFLOW_PATH = ".github/workflows/doc-ung-dung.yml"
MODEL_REPO_DIR = "models--pnnbao-ump--VieNeu-TTS-v3-Turbo"
IS_WIN = os.name == "nt"

for d in (GIONG_DIR, VIEC_DIR):
    d.mkdir(parents=True, exist_ok=True)

_lock = threading.RLock()


# ── Tiện ích ──────────────────────────────────────────────────────────────────
def slugify(text: str, maxlen: int = 40) -> str:
    t = unicodedata.normalize("NFD", text or "").replace("đ", "d").replace("Đ", "D")
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^A-Za-z0-9]+", "-", t).strip("-").lower()
    return (t or "khong-ten")[:maxlen].strip("-")


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def now_text() -> str:
    return datetime.now().strftime("%d/%m/%Y %H:%M")


# ── Cất token GitHub: Windows mã hoá bằng DPAPI (chỉ tài khoản Windows của bạn mở được) ──
class _Blob(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data: bytes, encrypt: bool) -> bytes:
    crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    buf = ctypes.create_string_buffer(data, len(data))
    src = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = _Blob()
    fn = crypt32.CryptProtectData if encrypt else crypt32.CryptUnprotectData
    if not fn(ctypes.byref(src), None, None, None, None, 0, ctypes.byref(out)):
        raise OSError("DPAPI lỗi")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel32.LocalFree(out.pbData)


def protect(secret: str) -> str:
    if not secret:
        return ""
    if IS_WIN:
        try:
            return "dpapi:" + base64.b64encode(_dpapi(secret.encode(), True)).decode()
        except Exception:
            pass
    return "plain:" + base64.b64encode(secret.encode()).decode()


def unprotect(value: str) -> str:
    if not value:
        return ""
    kind, _, b = value.partition(":")
    raw = base64.b64decode(b)
    if kind == "dpapi":
        return _dpapi(raw, False).decode()
    return raw.decode()


# ── Cài đặt ───────────────────────────────────────────────────────────────────
def _guess_offline_dir() -> str:
    for cand in (APP_DIR.parent, APP_DIR.parent / "VieNeu-TTS", APP_DIR.parent.parent / "VieNeu-TTS"):
        if (cand / "pyproject.toml").is_file() and (cand / "apps" / "kich_ban.py").is_file():
            return str(cand)
    return ""


def default_settings() -> dict:
    return {
        "che_do": "tu-dong",                  # tu-dong | offline | online
        "thu_muc_offline": _guess_offline_dir(),
        "thu_muc_ket_qua": str(APP_DIR.parent / "Ket qua giong doc"),
        "github_repo": "",
        "github_token": "",
        "giu_wav": False,
        "int8": False,
    }


def load_settings() -> dict:
    s = default_settings()
    s.update(read_json(SETTINGS_FILE, {}))
    if not s.get("thu_muc_offline"):
        s["thu_muc_offline"] = _guess_offline_dir()
    return s


def public_settings(s: dict) -> dict:
    out = {k: v for k, v in s.items() if k != "github_token"}
    out["co_token"] = bool(s.get("github_token"))
    return out


# ── Hồ sơ giọng ───────────────────────────────────────────────────────────────
GIONG_MAC_DINH = {"toc_do": 1.0, "nghi_cau": 0.45, "nghi_doan": 0.9, "nhiet_do": 0.8}


def list_voices() -> list[dict]:
    out = []
    for d in sorted(GIONG_DIR.iterdir()) if GIONG_DIR.is_dir() else []:
        cfg = read_json(d / "cau-hinh.json", None)
        if cfg and (d / "giong_mau.wav").is_file():
            cfg["id"] = d.name
            out.append(cfg)
    out.sort(key=lambda v: v.get("tao_luc", ""))
    return out


def get_voice(vid: str) -> dict:
    d = GIONG_DIR / slugify(vid, 60)
    cfg = read_json(d / "cau-hinh.json", None)
    if not cfg or not (d / "giong_mau.wav").is_file():
        raise ValueError("Không tìm thấy cấu hình giọng này.")
    cfg["id"] = d.name
    cfg["_wav"] = str(d / "giong_mau.wav")
    return cfg


def save_voice(body: dict) -> dict:
    ten = (body.get("ten") or "").strip()
    if not ten:
        raise ValueError("Hãy đặt tên cho giọng.")
    vid = body.get("id") or slugify(ten)
    d = GIONG_DIR / slugify(vid, 60)
    old = read_json(d / "cau-hinh.json", {})
    cfg = {**GIONG_MAC_DINH, **old}
    cfg["ten"] = ten
    cfg["mo_ta"] = (body.get("mo_ta") or "").strip()
    for k in GIONG_MAC_DINH:
        if body.get(k) not in (None, ""):
            cfg[k] = float(body[k])
    cfg["toc_do"] = min(1.5, max(0.7, cfg["toc_do"]))
    cfg["nhiet_do"] = min(1.0, max(0.3, cfg["nhiet_do"]))
    cfg.setdefault("tao_luc", now_text())
    d.mkdir(parents=True, exist_ok=True)
    if body.get("wav_base64"):
        wav = base64.b64decode(body["wav_base64"])
        if wav[:4] != b"RIFF":
            raise ValueError("File giọng mẫu không phải WAV hợp lệ.")
        (d / "giong_mau.wav").write_bytes(wav)
        cfg["do_dai"] = round(float(body.get("do_dai") or 0), 1)
        cfg["sha"] = hashlib.sha1(wav).hexdigest()[:12]
    elif not (d / "giong_mau.wav").is_file():
        raise ValueError("Chưa có đoạn giọng mẫu.")
    write_json(d / "cau-hinh.json", cfg)
    cfg["id"] = d.name
    return cfg


def delete_voice(vid: str) -> None:
    d = GIONG_DIR / slugify(vid, 60)
    if d.is_dir():
        shutil.rmtree(d)


# ── Kiểm tra chế độ offline ───────────────────────────────────────────────────
def find_uv() -> str | None:
    p = shutil.which("uv")
    if p:
        return p
    for cand in (Path.home() / ".local" / "bin" / ("uv.exe" if IS_WIN else "uv"),
                 Path.home() / ".cargo" / "bin" / ("uv.exe" if IS_WIN else "uv")):
        if cand.is_file():
            return str(cand)
    return None


def hf_cache_dir() -> Path:
    if os.environ.get("HF_HUB_CACHE"):
        return Path(os.environ["HF_HUB_CACHE"])
    home = Path(os.environ.get("HF_HOME") or (Path.home() / ".cache" / "huggingface"))
    return home / "hub"


def model_cached() -> bool:
    snap = hf_cache_dir() / MODEL_REPO_DIR / "snapshots"
    if not snap.is_dir():
        return False
    return any(p.suffix in (".onnx", ".data", ".safetensors") and p.stat().st_size > 1_000_000
               for p in snap.rglob("*") if p.is_file())


def venv_python(folder: Path) -> Path | None:
    for c in (folder / ".venv" / "Scripts" / "python.exe", folder / ".venv" / "bin" / "python"):
        if c.is_file():
            return c
    return None


def offline_status(s: dict) -> dict:
    folder = Path(s.get("thu_muc_offline") or "")
    has_code = bool(s.get("thu_muc_offline")) and (folder / "apps" / "kich_ban.py").is_file()
    st = {
        "thu_muc": str(folder) if s.get("thu_muc_offline") else "",
        "co_ma_nguon": has_code,
        "co_moi_truong": bool(has_code and venv_python(folder)),
        "co_uv": bool(find_uv()),
        "co_mo_hinh": model_cached(),
    }
    st["san_sang"] = st["co_ma_nguon"] and st["co_moi_truong"] and st["co_mo_hinh"]
    if not st["co_ma_nguon"]:
        st["goi_y"] = "Chọn thư mục VieNeu-TTS đã tải về (thư mục có file pyproject.toml và thư mục apps)."
    elif not st["co_moi_truong"] or not st["co_mo_hinh"]:
        st["goi_y"] = "Bấm 'Cài đặt / tải mô hình' (cần mạng một lần, khoảng 1–1,5 GB, tải tiếp được nếu đứt)."
    else:
        st["goi_y"] = "Sẵn sàng đọc offline, không cần mạng."
    return st


# ── GitHub (chế độ online) ────────────────────────────────────────────────────
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class GitHub:
    API = "https://api.github.com"

    def __init__(self, repo: str, token: str):
        repo = (repo or "").strip().strip("/")
        repo = re.sub(r"^https?://github\.com/", "", repo).removesuffix(".git")
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            raise ValueError("Repo phải có dạng chu-tai-khoan/ten-repo.")
        if not token:
            raise ValueError("Chưa có token GitHub.")
        self.repo, self.token = repo, token

    def req(self, method: str, path: str, body=None, *, raw: bool = False, follow: bool = True, timeout: int = 60):
        url = path if path.startswith("http") else f"{self.API}{path}"
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "giong-doc-app"})
        if data is not None:
            r.add_header("Content-Type", "application/json")
        opener = urllib.request.build_opener() if follow else urllib.request.build_opener(_NoRedirect)
        try:
            with opener.open(r, timeout=timeout) as resp:
                payload = resp.read()
                return payload if raw else (json.loads(payload) if payload else {})
        except urllib.error.HTTPError as e:
            if not follow and e.code in (301, 302, 303, 307, 308):
                return {"_location": e.headers.get("Location")}
            msg = e.read().decode("utf-8", "replace")[:300]
            if e.code == 401:
                raise RuntimeError("Token GitHub không hợp lệ hoặc đã hết hạn.") from None
            if e.code == 403:
                raise RuntimeError(f"GitHub từ chối (403): token thiếu quyền. {msg}") from None
            if e.code == 404:
                raise FileNotFoundError(path) from None
            raise RuntimeError(f"GitHub lỗi {e.code}: {msg}") from None

    def file_sha(self, path: str) -> str | None:
        try:
            return self.req("GET", f"/repos/{self.repo}/contents/{urllib.parse.quote(path)}").get("sha")
        except FileNotFoundError:
            return None

    def put_file(self, path: str, content: bytes, message: str) -> str:
        body = {"message": message, "content": base64.b64encode(content).decode()}
        sha = self.file_sha(path)
        if sha:
            body["sha"] = sha
        res = self.req("PUT", f"/repos/{self.repo}/contents/{urllib.parse.quote(path)}", body, timeout=180)
        return res["commit"]["sha"]

    def check(self) -> dict:
        info = self.req("GET", f"/repos/{self.repo}")
        has_wf = self.file_sha(WORKFLOW_PATH) is not None
        return {"repo": info.get("full_name"), "rieng_tu": bool(info.get("private")),
                "co_workflow": has_wf, "url": info.get("html_url")}

    def install_workflow(self) -> str:
        return self.put_file(WORKFLOW_PATH, WORKFLOW_TEMPLATE.read_bytes(), "Cài workflow đọc giọng cho ứng dụng")

    def run_for_commit(self, sha: str) -> dict | None:
        runs = self.req("GET", f"/repos/{self.repo}/actions/runs?head_sha={sha}&per_page=10").get("workflow_runs", [])
        runs = [r for r in runs if r.get("path", "").endswith("doc-ung-dung.yml")] or runs
        return runs[0] if runs else None

    def download_artifact(self, run_id: int) -> bytes:
        arts = self.req("GET", f"/repos/{self.repo}/actions/runs/{run_id}/artifacts").get("artifacts", [])
        if not arts:
            raise RuntimeError("Chạy xong nhưng không thấy kết quả (artifact).")
        res = self.req("GET", arts[0]["archive_download_url"], follow=False)
        loc = res.get("_location") if isinstance(res, dict) else None
        if not loc:
            raise RuntimeError("Không lấy được đường tải kết quả.")
        with urllib.request.urlopen(urllib.request.Request(loc, headers={"User-Agent": "giong-doc-app"}),
                                    timeout=300) as r:
            return r.read()


def github_from(s: dict) -> GitHub:
    return GitHub(s.get("github_repo", ""), unprotect(s.get("github_token", "")))


# ── Việc (job) ────────────────────────────────────────────────────────────────
JOBS: dict[str, "Job"] = {}
PROGRESS = re.compile(r"\[(\d+)/(\d+)\]")


class Job:
    def __init__(self, kind: str, ten: str):
        self.id = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
        self.kind, self.ten = kind, ten
        self.trang_thai = "dang-chay"
        self.log: list[str] = []
        self.tien_do = 0.0
        self.thu_muc = ""
        self.tep: list[str] = []
        self.loi = ""
        self.link = ""
        self.bat_dau = time.time()
        self.ket_thuc = None
        self.proc: subprocess.Popen | None = None
        self.huy = False
        JOBS[self.id] = self

    def write(self, line: str) -> None:
        line = line.rstrip()
        if not line:
            return
        m = PROGRESS.search(line)
        if m and int(m.group(2)):
            self.tien_do = max(self.tien_do, min(0.98, int(m.group(1)) / int(m.group(2))))
        with _lock:
            self.log.append(line)
            if len(self.log) > 600:
                del self.log[:100]

    def as_dict(self) -> dict:
        return {"id": self.id, "loai": self.kind, "ten": self.ten, "trang_thai": self.trang_thai,
                "log": self.log[-300:], "tien_do": round(self.tien_do, 3), "thu_muc": self.thu_muc,
                "tep": self.tep, "loi": self.loi, "link": self.link,
                "giay": round((self.ket_thuc or time.time()) - self.bat_dau)}

    def finish(self, ok: bool, err: str = "") -> None:
        self.trang_thai = "xong" if ok else ("huy" if self.huy else "loi")
        self.loi = err
        self.tien_do = 1.0 if ok else self.tien_do
        self.ket_thuc = time.time()
        if self.kind == "doc":
            hist = read_json(HISTORY_FILE, [])
            hist.insert(0, {"id": self.id, "ten": self.ten, "luc": now_text(), "trang_thai": self.trang_thai,
                            "thu_muc": self.thu_muc, "tep": self.tep, "giay": round(self.ket_thuc - self.bat_dau)})
            write_json(HISTORY_FILE, hist[:200])


def _stream(job: Job, cmd: list[str], cwd: str | None = None, env: dict | None = None) -> int:
    job.write("$ " + " ".join(f'"{c}"' if " " in c else c for c in cmd))
    flags = 0x08000000 if IS_WIN else 0     # CREATE_NO_WINDOW
    full_env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", **(env or {})}
    job.proc = subprocess.Popen(cmd, cwd=cwd, env=full_env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                creationflags=flags)
    buf = b""
    while True:
        chunk = job.proc.stdout.read1(4096) if hasattr(job.proc.stdout, "read1") else job.proc.stdout.read(1)
        if not chunk:
            break
        buf += chunk
        while True:
            m = re.search(rb"[\r\n]", buf)
            if not m:
                break
            line, buf = buf[:m.start()], buf[m.end():]
            job.write(line.decode("utf-8", "replace"))
    if buf:
        job.write(buf.decode("utf-8", "replace"))
    return job.proc.wait()


def offline_setup(job: Job, s: dict) -> None:
    folder = Path(s["thu_muc_offline"])
    uv = find_uv()
    try:
        if not uv:
            job.write("Chưa có uv — đang cài uv (công cụ quản lý Python)…")
            if IS_WIN:
                rc = _stream(job, ["powershell", "-NoProfile", "-ExecutionPolicy", "ByPass", "-c",
                                   "irm https://astral.sh/uv/install.ps1 | iex"])
            else:
                rc = _stream(job, ["sh", "-c", "curl -LsSf https://astral.sh/uv/install.sh | sh"])
            uv = find_uv()
            if rc or not uv:
                raise RuntimeError("Không cài được uv. Kiểm tra mạng rồi thử lại.")
        env = {"UV_HTTP_TIMEOUT": "300", "HF_HUB_DOWNLOAD_TIMEOUT": "120", "HF_HUB_ETAG_TIMEOUT": "60"}
        job.write("Bước 1/2: cài thư viện vào thư mục mã nguồn (uv sync)…")
        job.tien_do = 0.1
        if _stream(job, [uv, "sync"], cwd=str(folder), env=env):
            raise RuntimeError("uv sync lỗi. Mạng yếu thì cứ bấm lại, phần đã tải được giữ lại.")
        job.write("Bước 2/2: tải mô hình giọng nói (khoảng 1 GB, tải tiếp được nếu đứt)…")
        job.tien_do = 0.4
        if _stream(job, [uv, "run", "--project", str(folder), "vieneu-kichban", "--danh-sach-giong"],
                   cwd=str(folder), env=env):
            raise RuntimeError("Tải mô hình chưa xong. Bấm lại để tải tiếp.")
        job.write("✅ Cài đặt offline xong. Từ giờ đọc không cần mạng.")
        job.finish(True)
    except Exception as e:
        job.write(f"❌ {e}")
        job.finish(False, str(e))


def _collect_outputs(out: Path, keep_wav: bool) -> list[str]:
    files = sorted(p for p in out.rglob("*") if p.is_file() and ".nhap" not in p.parts)
    if not keep_wav:
        for p in [p for p in files if p.suffix == ".wav" and p.with_suffix(".mp3").is_file()]:
            p.unlink()
        files = [p for p in files if p.exists()]
    return [str(p) for p in files if p.suffix in (".mp3", ".wav", ".srt", ".csv", ".txt")]


def run_offline(job: Job, s: dict, text_file: Path, voice: dict, out: Path) -> None:
    folder = Path(s["thu_muc_offline"])
    args = [str(text_file), "--giong-mau", voice["_wav"], "--ra", str(out),
            "--toc-do", str(voice["toc_do"]), "--nghi-cau", str(voice["nghi_cau"]),
            "--nghi-doan", str(voice["nghi_doan"]), "--nhiet-do", str(voice["nhiet_do"]), "--mp3-tat-ca"]
    if DICT_FILE.is_file() and DICT_FILE.read_text(encoding="utf-8").strip():
        args += ["--tu-dien", str(DICT_FILE)]
    if s.get("int8"):
        args.append("--int8")
    env = {"HF_HUB_OFFLINE": "1"} if model_cached() else {}
    uv, py = find_uv(), venv_python(folder)
    if uv:
        cmd = [uv, "run", "--project", str(folder), "vieneu-kichban", *args]
        if model_cached():
            env["UV_OFFLINE"] = "1"
    elif py:
        cmd = [str(py), "-m", "apps.kich_ban", *args]
    else:
        raise RuntimeError("Chưa cài môi trường offline. Vào tab Chế độ chạy và bấm 'Cài đặt / tải mô hình'.")
    job.write("Chế độ OFFLINE — đọc trên máy này." + (" (không dùng mạng)" if env else ""))
    rc = _stream(job, cmd, cwd=str(folder), env=env)
    if job.huy:
        raise RuntimeError("Đã huỷ.")
    if rc:
        raise RuntimeError(f"Lệnh đọc dừng với mã lỗi {rc}. Xem nhật ký ở trên.")


def run_online(job: Job, s: dict, text: str, voice: dict, out: Path) -> None:
    gh = github_from(s)
    job.write(f"Chế độ ONLINE — gửi việc lên repo riêng tư {gh.repo}.")
    wav = Path(voice["_wav"]).read_bytes()
    vpath = f"giong/{voice['id']}-{hashlib.sha1(wav).hexdigest()[:10]}.wav"
    if gh.file_sha(vpath) is None:
        job.write("Tải giọng mẫu lên (một lần cho mỗi giọng)…")
        gh.put_file(vpath, wav, f"Giọng mẫu {voice['ten']}")
    jid = job.id
    gh.put_file(f"jobs/{jid}.txt", text.encode("utf-8"), f"Văn bản {job.ten}")
    cfg = {"id": jid, "ten": job.ten, "kich_ban": f"jobs/{jid}.txt", "giong": vpath,
           "toc_do": voice["toc_do"], "nghi_cau": voice["nghi_cau"], "nghi_doan": voice["nghi_doan"],
           "nhiet_do": voice["nhiet_do"],
           "tu_dien": DICT_FILE.read_text(encoding="utf-8") if DICT_FILE.is_file() else ""}
    sha = gh.put_file(f"jobs/{jid}.json", json.dumps(cfg, ensure_ascii=False, indent=1).encode("utf-8"),
                      f"Đọc: {job.ten}")
    job.write("Đã gửi. Đang chờ GitHub nhận việc…")
    job.tien_do = 0.05
    run, t0 = None, time.time()
    while not run:
        if job.huy:
            raise RuntimeError("Đã huỷ.")
        if time.time() - t0 > 180:
            raise RuntimeError("GitHub chưa chạy việc sau 3 phút. Kiểm tra repo đã có workflow và Actions đang bật.")
        time.sleep(5)
        run = gh.run_for_commit(sha)
    job.link = run.get("html_url", "")
    job.write(f"GitHub đang chạy: {job.link}")
    last, t0 = "", time.time()
    while True:
        if job.huy:
            try:
                gh.req("POST", f"/repos/{gh.repo}/actions/runs/{run['id']}/cancel")
            except Exception:
                pass
            raise RuntimeError("Đã huỷ.")
        run = gh.req("GET", f"/repos/{gh.repo}/actions/runs/{run['id']}")
        st = run.get("status")
        if st != last:
            job.write({"queued": "Đang xếp hàng…", "in_progress": "Đang cài đặt và đọc (thường 3–8 phút)…"}
                      .get(st, f"Trạng thái: {st}"))
            last = st
        el = time.time() - t0
        job.tien_do = max(job.tien_do, min(0.9, 0.1 + el / 600))
        if st == "completed":
            break
        time.sleep(10)
    if run.get("conclusion") != "success":
        raise RuntimeError(f"GitHub báo lỗi ({run.get('conclusion')}). Mở liên kết để xem chi tiết: {job.link}")
    job.write("Đọc xong trên GitHub. Đang tải kết quả về máy…")
    data = gh.download_artifact(run["id"])
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        z.extractall(out)
    job.write(f"Đã tải {len(data) // 1024} KB.")


def run_job(job: Job, s: dict, mode: str, text: str, voice: dict) -> None:
    try:
        stamp = datetime.now().strftime("%Y%m%d-%H%M")
        out = Path(s["thu_muc_ket_qua"]) / f"{stamp} {slugify(job.ten, 50)} - {slugify(voice['ten'], 24)}"
        out.mkdir(parents=True, exist_ok=True)
        job.thu_muc = str(out)
        work = VIEC_DIR / job.id
        work.mkdir(parents=True, exist_ok=True)
        text_file = work / "kich-ban.txt"
        text_file.write_text(text, encoding="utf-8")
        (out / "kich-ban.txt").write_text(text, encoding="utf-8")
        if mode == "offline":
            run_offline(job, s, text_file, voice, out)
        else:
            run_online(job, s, text, voice, out)
        job.tep = _collect_outputs(out, bool(s.get("giu_wav")))
        n = len([t for t in job.tep if t.endswith(".mp3")])
        job.write(f"✅ Xong: {n} file mp3 trong {out}")
        job.finish(True)
    except Exception as e:
        job.write(f"❌ {e}")
        if not isinstance(e, (RuntimeError, ValueError)):
            job.write(traceback.format_exc())
        job.finish(False, str(e))


def choose_mode(s: dict, asked: str | None) -> str:
    mode = asked if asked in ("offline", "online") else s.get("che_do", "tu-dong")
    if mode in ("offline", "online"):
        return mode
    if offline_status(s)["san_sang"]:
        return "offline"
    if s.get("github_repo") and s.get("github_token"):
        return "online"
    raise ValueError("Chưa có chế độ nào sẵn sàng: cài offline hoặc nhập repo + token cho online (tab Chế độ chạy).")


# ── Máy chủ HTTP ──────────────────────────────────────────────────────────────
def _allowed_file(p: Path, s: dict) -> bool:
    p = p.resolve()
    roots = [Path(s["thu_muc_ket_qua"]).resolve(), DATA.resolve()]
    return p.is_file() and any(r == p or r in p.parents for r in roots)


def open_folder(path: str) -> None:
    if IS_WIN:
        os.startfile(path)  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


class Handler(BaseHTTPRequestHandler):
    server_version = "GiongDoc/" + VERSION

    def log_message(self, *a):
        pass

    def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data, code: int = 200):
        self._send(code, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n > 60 * 1024 * 1024:
            raise ValueError("Dữ liệu quá lớn.")
        return json.loads(self.rfile.read(n) or b"{}")

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, b"forbidden", "text/plain")
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        try:
            if u.path in ("/", "/index.html"):
                return self._send(200, (UI_DIR / "index.html").read_bytes(), "text/html; charset=utf-8")
            m = re.fullmatch(r"/tai-lieu/(HUONG-DAN-SU-DUNG|GIAY-PHEP)\.md", u.path)
            if m:
                return self._send(200, (APP_DIR / f"{m.group(1)}.md").read_bytes(), "text/plain; charset=utf-8")
            if u.path == "/api/trang-thai":
                s = load_settings()
                return self._json({"ung_dung": APP_NAME, "phien_ban": VERSION, "cai_dat": public_settings(s),
                                   "offline": offline_status(s), "giong": list_voices(),
                                   "tu_dien": DICT_FILE.read_text(encoding="utf-8") if DICT_FILE.is_file() else "",
                                   "he_dieu_hanh": "windows" if IS_WIN else sys.platform})
            if u.path == "/api/giong":
                return self._json(list_voices())
            m = re.fullmatch(r"/api/giong/([\w-]+)/mau\.wav", u.path)
            if m:
                v = get_voice(m.group(1))
                return self._send(200, Path(v["_wav"]).read_bytes(), "audio/wav")
            m = re.fullmatch(r"/api/viec/([\w-]+)", u.path)
            if m:
                job = JOBS.get(m.group(1))
                return self._json(job.as_dict()) if job else self._json({"loi": "Không có việc này."}, 404)
            if u.path == "/api/viec":
                return self._json([j.as_dict() for j in JOBS.values() if j.trang_thai == "dang-chay"])
            if u.path == "/api/lich-su":
                return self._json(read_json(HISTORY_FILE, []))
            if u.path == "/api/tep":
                p = Path(q.get("p", [""])[0])
                if not _allowed_file(p, load_settings()):
                    return self._json({"loi": "Không mở được file này."}, 403)
                ctype = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".srt": "text/plain; charset=utf-8",
                         ".csv": "text/csv; charset=utf-8", ".txt": "text/plain; charset=utf-8"}.get(
                    p.suffix.lower(), "application/octet-stream")
                return self._send(200, p.read_bytes(), ctype)
            return self._send(404, b"not found", "text/plain")
        except Exception as e:
            return self._json({"loi": str(e)}, 400)

    def do_POST(self):
        if not self._host_ok():
            return self._send(403, b"forbidden", "text/plain")
        u = urllib.parse.urlparse(self.path)
        try:
            body = self._body()
            s = load_settings()
            if u.path == "/api/cai-dat":
                for k in ("che_do", "thu_muc_offline", "thu_muc_ket_qua", "github_repo"):
                    if k in body:
                        s[k] = str(body[k]).strip().strip('"')
                for k in ("giu_wav", "int8"):
                    if k in body:
                        s[k] = bool(body[k])
                if body.get("github_token"):
                    s["github_token"] = protect(body["github_token"].strip())
                if body.get("xoa_token"):
                    s["github_token"] = ""
                write_json(SETTINGS_FILE, s)
                return self._json({"ok": True, "cai_dat": public_settings(s), "offline": offline_status(s)})
            if u.path == "/api/giong":
                return self._json(save_voice(body))
            if u.path == "/api/giong/xoa":
                delete_voice(body.get("id", ""))
                return self._json({"ok": True})
            if u.path == "/api/tu-dien":
                DICT_FILE.write_text(body.get("noi_dung", ""), encoding="utf-8")
                return self._json({"ok": True})
            if u.path == "/api/doc-file":
                text = phan_tich.file_to_text(body.get("ten", ""), base64.b64decode(body.get("base64", "")))
                return self._json({"noi_dung": text})
            if u.path == "/api/phan-tich":
                return self._json(phan_tich.summary(body.get("noi_dung", ""), float(body.get("toc_do") or 1)))
            if u.path == "/api/online/kiem-tra":
                return self._json(github_from(s).check())
            if u.path == "/api/online/cai-workflow":
                github_from(s).install_workflow()
                return self._json({"ok": True})
            if u.path == "/api/offline/cai-dat":
                if not offline_status(s)["co_ma_nguon"]:
                    raise ValueError("Hãy chọn đúng thư mục mã nguồn VieNeu-TTS trước.")
                job = Job("cai-dat", "Cài đặt offline")
                threading.Thread(target=offline_setup, args=(job, s), daemon=True).start()
                return self._json(job.as_dict())
            if u.path == "/api/chay":
                text = (body.get("noi_dung") or "").strip()
                chuong = {int(x) for x in body.get("chuong") or []}
                if chuong:
                    text = phan_tich.only_chapters(text, chuong)
                if not phan_tich.parse(text):
                    raise ValueError("Văn bản trống — dán chữ hoặc thả file vào trước.")
                voice = get_voice(body.get("giong", ""))
                mode = choose_mode(s, body.get("che_do"))
                if mode == "offline" and not offline_status(s)["co_ma_nguon"]:
                    raise ValueError("Chế độ offline chưa có thư mục mã nguồn VieNeu-TTS.")
                ten = (body.get("ten") or "").strip() or "Bản đọc"
                job = Job("doc", ten)
                job.write(f"Giọng: {voice['ten']} · tốc độ {voice['toc_do']} · chế độ {mode.upper()}")
                threading.Thread(target=run_job, args=(job, s, mode, text, voice), daemon=True).start()
                return self._json(job.as_dict())
            m = re.fullmatch(r"/api/viec/([\w-]+)/huy", u.path)
            if m and m.group(1) in JOBS:
                job = JOBS[m.group(1)]
                job.huy = True
                if job.proc and job.proc.poll() is None:
                    job.proc.terminate()
                return self._json({"ok": True})
            if u.path == "/api/mo-thu-muc":
                root = Path(s["thu_muc_ket_qua"])
                root.mkdir(parents=True, exist_ok=True)
                p = Path(body.get("duong_dan") or root).resolve()
                if not (p == root.resolve() or root.resolve() in p.parents or p == GIONG_DIR.resolve()):
                    raise ValueError("Chỉ mở được thư mục kết quả.")
                open_folder(str(p))
                return self._json({"ok": True})
            return self._json({"loi": "Không có chức năng này."}, 404)
        except Exception as e:
            return self._json({"loi": str(e)}, 400)


def main() -> None:
    port = int(os.environ.get("GIONGDOC_PORT") or 7870)
    for p in range(port, port + 20):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), Handler)
            break
        except OSError:
            continue
    else:
        raise SystemExit("Không mở được cổng mạng nội bộ.")
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"{APP_NAME} {VERSION} đang chạy tại {url}")
    print("Giữ cửa sổ này mở trong lúc dùng. Đóng cửa sổ = tắt ứng dụng.")
    if not os.environ.get("GIONGDOC_NO_BROWSER"):
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    main()
