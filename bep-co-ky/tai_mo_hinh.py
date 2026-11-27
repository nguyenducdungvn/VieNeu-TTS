"""Tải mô hình VieNeu-TTS v3 Turbo về máy, chịu được mạng yếu.

Tải lần lượt từng file (mỗi lúc một file). File đang tải dở được giữ lại và tải
tiếp từ chỗ dừng; mạng đứt thì tự chờ rồi thử lại, tối đa 200 lần mỗi file.
Chạy lại bao nhiêu lần cũng được: file nào đã đủ thì bỏ qua.

    python tai_mo_hinh.py            # bản fp32 (mặc định)
    python tai_mo_hinh.py --int8     # thêm bản int8 (nhanh hơn, cho CPU đời mới)
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "60")
os.environ.setdefault("HF_HUB_ETAG_TIMEOUT", "60")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

from huggingface_hub import hf_hub_download  # noqa: E402

V3 = "pnnbao-ump/VieNeu-TTS-v3-Turbo"
CODEC = "OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX"
GRAPH = ["config.json", "tokenizer.json", "vieneu_v3_heads.npz", "vieneu_prefill.onnx",
         "vieneu_decode_step.onnx", "vieneu_acoustic_cached.onnx", "vieneu_backbone_shared.data"]
CODEC_FILES = ["codec_browser_onnx_meta.json", "moss_audio_tokenizer_encode.onnx",
               "moss_audio_tokenizer_encode.data", "moss_audio_tokenizer_decode_full.onnx",
               "moss_audio_tokenizer_decode_step.onnx", "moss_audio_tokenizer_decode_shared.data"]


def file_list(int8: bool) -> list[tuple[str, str, str | None, bool]]:
    """(repo, file, subfolder, bắt buộc?)"""
    subs = ["onnx_update"] + (["onnx_int8"] if int8 else [])
    items = [(V3, f, s, True) for s in subs for f in GRAPH]
    items += [(V3, "speaker_encoder.onnx", None, True), (V3, "denoiser.onnx", None, False),
              (V3, "voices_v3_turbo.json", None, False)]
    items += [(CODEC, f, None, not f.endswith(".json")) for f in CODEC_FILES]
    return items


def cached(repo: str, fn: str, sub: str | None) -> str | None:
    try:
        return hf_hub_download(repo, fn, subfolder=sub, local_files_only=True)
    except Exception:
        return None


def main() -> int:
    items = file_list("--int8" in sys.argv)
    n = len(items)
    print(f"Tải mô hình: {n} file. Mạng đứt thì tự thử lại; tắt máy rồi chạy lại vẫn tải tiếp được.", flush=True)
    for i, (repo, fn, sub, required) in enumerate(items, 1):
        name = f"{sub}/{fn}" if sub else fn
        p = cached(repo, fn, sub)
        if p:
            print(f"[{i}/{n}] ✓ đã có: {name}", flush=True)
            continue
        for attempt in range(1, 201):
            try:
                print(f"[{i}/{n}] đang tải: {name}" + (f" (lần {attempt})" if attempt > 1 else ""), flush=True)
                p = hf_hub_download(repo, fn, subfolder=sub)
                mb = os.path.getsize(p) / 1e6
                print(f"[{i}/{n}] ✓ xong: {name} ({mb:.1f} MB)", flush=True)
                break
            except Exception as e:  # noqa: BLE001
                kind = type(e).__name__
                if "NotFound" in kind or "404" in str(e):
                    if not required:
                        print(f"[{i}/{n}] – bỏ qua (không có trên máy chủ): {name}", flush=True)
                        break
                    print(f"❌ Không thấy file bắt buộc {name} trên máy chủ: {e}", flush=True)
                    return 2
                wait = min(60, 5 + attempt * 3)
                print(f"    mạng chập chờn ({kind}), chờ {wait} giây rồi tải tiếp…", flush=True)
                time.sleep(wait)
        else:
            print(f"❌ Thử 200 lần vẫn chưa tải được {name}. Kiểm tra mạng rồi chạy lại.", flush=True)
            return 1
    print("✅ Đã có đủ mô hình. Từ giờ đọc không cần mạng.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
