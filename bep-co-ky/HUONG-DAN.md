# Đọc kịch bản bằng giọng của bạn (Bếp Cô Kỹ)

Công cụ `vieneu-kichban` đọc file kịch bản tiếng Việt thành giọng nói. Máy đọc bằng
giọng của bạn, nhân bản từ một đoạn ghi âm ngắn. Mọi thứ chạy ngay trên máy tính
của bạn (không cần card đồ hoạ), dựa trên mô hình VieNeu-TTS v3 Turbo.

## Công cụ làm gì

- Bỏ phần chỉ dẫn hình ảnh `[ ... ]` và các ghi chú `(Lưu ý cho người làm: ...)`.
- Tách kịch bản thành chương, đoạn (mỗi dòng là một cảnh) và câu.
- Sửa cách đọc tên riêng nước ngoài, ví dụ Herodotus → "Hê rô đốt",
  Ceylon → "Xây lan", Tamiflu → "Ta mi phlu". Số, năm và phần trăm máy tự đọc
  đúng: "năm 2005" → "năm hai nghìn không trăm lẻ năm".
- Đọc từng câu, đặt khoảng nghỉ đều giữa câu (0,45 giây) và giữa đoạn (0,9 giây).
- Câu nào đã đọc thì được lưu nháp. Sửa một câu rồi chạy lại, máy chỉ đọc lại đúng câu đó.

Kết quả nằm trong thư mục `giong-doc` cạnh file kịch bản:

| File | Dùng để |
|---|---|
| `chuong-01.wav` / `.mp3` | Cả chương, kéo thẳng vào CapCut |
| `chuong-01-doan-01.wav` … | Từng đoạn = từng cảnh, để cắt ghép từng phần |
| `chuong-01.srt` | Phụ đề theo câu, khớp sẵn với file âm thanh |
| `chuong-01-moc.csv` | Mốc giờ từng câu, để chỉnh độ dài cảnh trong video |
| `chuong-01-loi-doc.txt` | Lời máy thật sự đọc, để soát cách đọc tên riêng |

## Cài lần đầu (Windows)

1. Tải mã nguồn về máy: trên GitHub bấm **Code → Download ZIP**, rồi giải nén,
   ví dụ vào `Documents\VieNeu-TTS`.
2. Mở thư mục `bep-co-ky` và bấm đúp **`1-CAI-DAT.bat`**. Lần đầu mất khoảng 5–15
   phút vì phải tải mô hình, khoảng 1 GB.

## Thu giọng mẫu (chỉ làm một lần)

Máy học giọng từ một đoạn ghi âm 5–10 giây. Đoạn thu càng giống giọng bạn khi
đọc phim thì kết quả càng giống.

- Thu bằng điện thoại (Ghi âm hoặc Voice Memos) hay micro máy tính, cầm cách
  miệng khoảng 20–30 cm.
- Thu trong phòng yên tĩnh: không nhạc, không quạt, không tiếng vọng. Phòng có
  rèm hay tủ quần áo thì tốt hơn phòng trống.
- Đọc đúng giọng và nhịp bạn muốn dùng cho video, tự nhiên, không đọc to quá.
- Đọc liền một đoạn và không ho. Hai đầu chừa khoảng nửa giây im lặng.

Câu mẫu gợi ý (khoảng 10 giây):

> Hôm nay, chúng ta cùng nhau tìm hiểu câu chuyện về quế và hồi, hai thứ gia vị
> quen thuộc trong nồi phở của người Việt, nhưng lại mang trong mình cả ba nghìn
> năm lịch sử.

Chép file ghi âm (.m4a, .mp3 hay .wav) vào máy, rồi **kéo file đó thả vào
`2-LUU-GIONG-CUA-TOI.bat`**. Giọng được lưu với tên "Giong cua toi".

## Đọc kịch bản

Kéo file kịch bản (.txt, mã UTF-8) thả vào **`3-DOC-KICH-BAN.bat`**, rồi nhập số
chương cần đọc, ví dụ `1`.

Nếu máy đọc sai một từ, thêm một dòng vào `bep-co-ky/tu-dien-phat-am.txt`, ví dụ
`Pernod = Pẹc nô`, rồi chạy lại. Máy chỉ đọc lại những câu có từ đó.

## Dùng bằng dòng lệnh

```bat
uv run vieneu-kichban kichban.txt --chuong 1 --giong "Giong cua toi"
uv run vieneu-kichban kichban.txt --chi-kiem-tra          :: chỉ soát chữ, ước thời lượng
uv run vieneu-kichban kichban.txt -c 2-4 --toc-do 0.95    :: đọc chậm hơn 5%
uv run vieneu-kichban kichban.txt -c 1 --nghi-cau 0.6 --nghi-doan 1.2
uv run vieneu-kichban --danh-sach-giong                   :: các giọng có sẵn
```

Các tuỳ chọn khác:

- `--int8`: đọc nhanh hơn khoảng 3 lần, chỉ dùng được trên CPU đời mới.
- `--lam-lai`: bỏ bản nháp và đọc lại tất cả.
- `--giong-mau file.wav`: dùng một file mẫu trực tiếp, không cần lưu giọng trước.

## Lưu ý

- Chỉ nhân bản giọng của chính bạn, hoặc của người đã đồng ý.
- Mỗi file âm thanh VieNeu tạo ra có gắn dấu nhận dạng (watermark) không nghe thấy được.
- File ghi âm giọng mẫu chỉ nằm trên máy của bạn. Giọng đã lưu nằm ở
  `%USERPROFILE%\.vieneu\user_voices_v3_turbo.json`. Đừng đưa hai file này lên GitHub.
