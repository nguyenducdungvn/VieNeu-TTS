# Giới thiệu – Bếp Cô Kỹ Giọng Đọc

Ứng dụng đọc kịch bản tiếng Việt thành giọng nói bằng giọng nhân bản của bạn, xuất MP3 kèm phụ đề và mốc giờ. Làm cho kênh YouTube **Bếp Cô Kỹ**.

- **Mã nguồn ứng dụng**: thư mục `giong-doc-app` trong [nguyenducdungvn/VieNeu-TTS](https://github.com/nguyenducdungvn/VieNeu-TTS)
- **Giấy phép của ứng dụng**: Apache License 2.0, giống dự án gốc. Toàn văn giấy phép nằm trong file `LICENSE` ở thư mục gốc VieNeu-TTS.

## Nguồn gốc và giấy phép các thành phần

| Thành phần | Tác giả | Giấy phép | Dùng để |
|---|---|---|---|
| [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) | Phạm Nguyễn Ngọc Bảo (pnnbao97) | Apache-2.0 | Bộ máy đọc tiếng Việt, nhân bản giọng tức thì |
| [Mô hình VieNeu-TTS v3 Turbo](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo) | pnnbao-ump | Xem trang mô hình | Trọng số mô hình giọng nói |
| [MOSS Audio Tokenizer Nano](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano) | OpenMOSS Team | Xem trang mô hình | Bộ mã hoá / giải mã âm thanh |
| [sea-g2p](https://github.com/pnnbao97/sea-g2p) | Phạm Nguyễn Ngọc Bảo | Apache-2.0 | Chuẩn hoá chữ, số → âm vị tiếng Việt |
| ONNX Runtime | Microsoft | MIT | Chạy mô hình trên CPU |
| [uv](https://github.com/astral-sh/uv) | Astral | Apache-2.0 / MIT | Cài Python và thư viện |
| [FFmpeg](https://ffmpeg.org) (bản Windows đóng gói trong [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg)) | Nhóm FFmpeg | GPL-3.0 (ffmpeg) · BSD-2 (imageio-ffmpeg) | Ghép video, giọng và phụ đề (tab ⑤). Ứng dụng chỉ gọi ffmpeg như một chương trình riêng, không sửa mã của nó |
| GitHub Actions | GitHub | Điều khoản GitHub | Máy chủ đọc ở chế độ Online |

Phần do fork **nguyenducdungvn/VieNeu-TTS** thêm vào, cũng theo Apache-2.0:

- công cụ dòng lệnh `vieneu-kichban` (`apps/kich_ban.py`): bóc tách kịch bản, từ điển phát âm, ghép nhịp nghỉ, xuất MP3, SRT và CSV;
- ứng dụng `giong-doc-app`: giao diện, hồ sơ giọng, cắt giọng mẫu, hai chế độ Offline và Online, ghép video (`ghep_video.py`).

Trước khi dùng giọng đọc vào mục đích thương mại, hãy mở trang của từng mô hình (hai liên kết trong bảng) để đọc đúng giấy phép mới nhất.

## Trích dẫn dự án gốc

```
Pham Nguyen Ngoc Bao (2026). VieNeu-TTS: Advanced Vietnamese Text-to-Speech
with Instant Voice Cloning. https://huggingface.co/pnnbao-ump/VieNeu-TTS
```

## Dùng có trách nhiệm

- **Chỉ nhân bản giọng của chính bạn**, hoặc của người đã đồng ý rõ ràng. Không dùng để giả giọng người khác, lừa đảo, hay tạo phát ngôn mà người đó không nói.
- Mỗi file âm thanh VieNeu tạo ra đều có **dấu nhận dạng (watermark) không nghe thấy được**, để có thể nhận biết đó là giọng do máy tạo.
- Khi đăng YouTube, nên ghi trong mô tả video rằng giọng đọc được tạo bằng AI từ giọng của chính bạn. YouTube yêu cầu khai báo nội dung tổng hợp trông như thật.

## Quyền riêng tư

- **Chế độ Offline**: giọng mẫu, văn bản và kết quả chỉ nằm trên máy bạn.
- **Chế độ Online**: giọng mẫu và văn bản được gửi lên repo GitHub **riêng tư** của bạn để GitHub Actions đọc. Kết quả được giữ 3 ngày rồi tự xoá.
- Token GitHub được mã hoá bằng Windows DPAPI và chỉ lưu trên máy bạn.

## Các phiên bản

- **1.2.0**: tab ⑤ Ghép video: ghép MP4 phim + giọng MP3 + phụ đề SRT (kèm theo hoặc in lên hình), giữ hoặc tắt nhạc của phim, cảnh báo khi video và giọng lệch độ dài; ffmpeg tải từng phần 4 MB.
- **1.1.1**: cài đặt tải từng phần nhỏ cho mạng yếu (gói thư viện 17 × 4 MB, mô hình tải tiếp khi đứt); chỉ cài thư viện tối thiểu; đọc offline không cần mạng.
- **1.1.0** (27/11/2026):
  - nhạc nền tự hạ nhỏ khi có giọng;
  - đọc lại từng câu, có bản nháp dùng chung;
  - hàng đợi nhiều kịch bản (thả nhiều file cùng lúc);
  - thẻ cảm xúc [cười] [thở dài] [hắng giọng];
  - MP3 chất lượng cao nhất.
- **1.0.0** (27/11/2026):
  - hai chế độ Offline và Online;
  - nhiều cấu hình giọng, cắt giọng mẫu và thu micro trong trình duyệt;
  - xuất MP3, SRT, CSV.

## Không bảo hành

Phần mềm được cung cấp "nguyên trạng" (AS IS), không kèm bảo đảm nào, theo điều 7–8 của giấy phép Apache 2.0.
