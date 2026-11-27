# Gói cài đặt chia nhỏ – VieNeu-TTS (Bếp Cô Kỹ)

Nhánh này chỉ chứa **gói thư viện Python cho Windows (Python 3.12, 64-bit)**, chia thành các phần 4 MB để tải được trên mạng yếu.
Trình cài `bep-co-ky/cai-dat-tung-phan.ps1` (gọi từ `1-CAI-DAT.bat` hoặc nút "Cài đặt / tải mô hình" trong ứng dụng) tự tải từng phần,
tải tiếp khi đứt mạng, kiểm tra SHA-256 rồi ghép lại.

- `phan/v2/manifest.txt` (mỗi phiên bản gói một thư mục, tránh bộ đệm CDN trả bản cũ): tên, kích thước, SHA-256 từng phần
- `phan/v2/tong.txt`: SHA-256 của cả gói sau khi ghép

Các gói bên trong là bản gốc, không sửa đổi, tải từ PyPI (mỗi gói giữ giấy phép riêng của nó, phần lớn MIT / BSD / Apache-2.0):
sea-g2p 0.9.1, onnxruntime 1.24.3, numpy 2.2.6, soundfile 0.13.1, soxr 1.0.0, kaldi-native-fbank 1.22.3, tokenizers 0.22.2,
huggingface-hub 0.36.0, hf-xet 1.2.0 và các gói phụ thuộc (colorama, requests, urllib3, certifi, idna, charset-normalizer, tqdm, filelock,
fsspec, packaging, pyyaml, typing-extensions, protobuf, flatbuffers, sympy, mpmath, cffi, pycparser).
