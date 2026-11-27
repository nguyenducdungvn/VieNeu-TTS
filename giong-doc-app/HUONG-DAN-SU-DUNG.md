# Hướng dẫn sử dụng – Bếp Cô Kỹ Giọng Đọc

Ứng dụng đọc kịch bản thành giọng nói bằng **giọng của bạn**, rồi lưu file **MP3** vào máy. Bạn chỉ cần một đoạn ghi âm giọng mẫu dài 6–12 giây.

Ứng dụng chạy ngay trên máy bạn. Giao diện mở trong trình duyệt Chrome hoặc Edge, nhưng không đưa gì lên Internet, trừ khi bạn chọn chế độ Online.

## 1. Mở ứng dụng

1. Mở thư mục `VieNeu-TTS\giong-doc-app`.
2. Bấm đúp **`CHAY-UNG-DUNG.bat`**.
3. Một cửa sổ đen hiện ra, rồi trình duyệt tự mở trang `http://127.0.0.1:7870`.
4. **Giữ cửa sổ đen mở** trong lúc dùng. Đóng cửa sổ đen là tắt ứng dụng.

Lần đầu, nếu máy chưa có Python, ứng dụng tự cài bằng công cụ **uv** (khoảng 30 MB). Lần sau mở gần như tức thì.

Ứng dụng có 4 bước theo thứ tự các tab: **① Chế độ chạy → ② Giọng mẫu → ③ Đọc văn bản → ④ Kết quả**.

## 2. Tab ① Chế độ chạy

Có ba lựa chọn:

- **Tự động** (nên chọn): máy đã cài offline thì đọc trên máy; chưa cài thì gửi lên GitHub.
- **Offline**: đọc ngay trên máy này. Chỉ cần mạng **một lần** để tải mô hình.
- **Online**: GitHub đọc giúp. Hợp khi máy chưa tải được mô hình, mạng yếu, hoặc máy yếu.

### 2.1. Cài chế độ Offline (một lần)

1. Ô **Thư mục mã nguồn VieNeu-TTS** thường đã tự điền sẵn, ví dụ `D:\New App 2026\Bep co Ky Web\Youtube Bep Co Ky\VieNeu-TTS`. Nếu trống, dán đường dẫn thư mục đã tải về rồi bấm **Lưu**.
2. Bấm **Cài đặt / tải mô hình**. Ứng dụng làm hai bước:
   - cài thư viện Python, khoảng 300–500 MB;
   - tải mô hình giọng nói, khoảng 1 GB.
3. Khi đủ 3 dấu ✓ (Mã nguồn, Môi trường, Mô hình) là xong. **Từ đó đọc không cần mạng.**

**Mạng yếu, bị đứt giữa chừng:** cứ bấm lại **Cài đặt / tải mô hình**. Phần đã tải được giữ lại, máy chỉ tải tiếp phần còn thiếu.

Ô **Chế độ nhanh int8** đọc nhanh gấp khoảng 3 lần, nhưng chỉ dùng cho CPU đời mới (Intel thế hệ 10 trở lên, AMD Ryzen 5000 trở lên). Nếu tiếng bị rè thì bỏ chọn ô này.

### 2.2. Cài chế độ Online (một lần)

Chế độ Online dùng repo GitHub **riêng tư** `nguyenducdungvn/bep-co-ky-giong-doc` (đã tạo sẵn và đã cài sẵn workflow). Bạn chỉ cần tạo một **token** để ứng dụng được gửi việc lên repo đó.

**Tạo token (khoảng 2 phút):**

1. Vào GitHub → ảnh đại diện → **Settings** → **Developer settings** → **Personal access tokens** → **Fine-grained tokens** → **Generate new token**.
2. Điền các mục:
   - **Token name**: `Giong Doc`
   - **Expiration**: 90 ngày (hết hạn thì tạo lại)
   - **Repository access**: **Only select repositories** → chọn `bep-co-ky-giong-doc`
   - **Permissions → Repository permissions**:
     - **Contents**: Read and write
     - **Actions**: Read and write
     - **Workflows**: Read and write (chỉ cần nếu muốn ứng dụng tự cài workflow)
3. Bấm **Generate token**, rồi **copy** dãy ký tự bắt đầu bằng `github_pat_…`.
4. Trong ứng dụng, điền ô **Repo riêng tư** là `nguyenducdungvn/bep-co-ky-giong-doc`, dán token vào ô **Token GitHub**, rồi bấm **Lưu**.
5. Bấm **Kiểm tra kết nối**. Phải thấy cả "riêng tư ✓" và "workflow: có ✓".

Trên Windows, token được **mã hoá** (DPAPI) trước khi lưu: chỉ tài khoản Windows của bạn mở được. Đừng gửi token cho ai, kể cả dán vào khung chat.

**Chi phí:** repo riêng tư có 2.000 phút GitHub Actions miễn phí mỗi tháng. Mỗi chương khoảng 3–8 phút, tức đủ cho khoảng 250–600 chương mỗi tháng.

### 2.3. Nơi lưu kết quả

Mặc định ứng dụng lưu vào `...\Youtube Bep Co Ky\Ket qua giong doc`. Muốn đổi chỗ thì sửa đường dẫn rồi bấm **Lưu**. Mỗi lần đọc tạo một thư mục con mới, tên gồm ngày giờ, tên bản đọc và tên giọng.

## 3. Tab ② Giọng mẫu – lưu nhiều cấu hình giọng

Mỗi **cấu hình giọng** gồm một đoạn giọng mẫu cộng cách đọc: tốc độ, khoảng nghỉ và độ biến hoá. Bạn lưu được bao nhiêu cấu hình cũng được, ví dụ "Cô Kỹ – kể chuyện", "Cô Kỹ – quảng cáo nhanh", "Giọng Shorts".

### 3.1. Thêm giọng

1. Gõ **Tên giọng**, và ghi chú nếu muốn.
2. Đưa giọng mẫu vào bằng một trong hai cách:
   - **Thả file ghi âm** (.m4a của iPhone, .mp3, .wav, .ogg…) vào ô viền nét đứt;
   - hoặc bấm **● Thu trực tiếp bằng micro**, đọc 8–12 giây rồi bấm **■ Dừng thu**.
3. Ứng dụng hiện dạng sóng âm và **tự cắt phần im lặng** ở đầu và cuối. Phần màu vàng là đoạn sẽ dùng.
   - Kéo hai thanh **Bắt đầu / Kết thúc** để chỉnh tay.
   - Bấm **▶ Nghe đoạn đã chọn** để nghe thử.
   - Nên chọn đoạn **6–12 giây, nói liền, không tiếng ồn**.
4. Chỉnh **Cách đọc**:

| Thông số | Ý nghĩa | Gợi ý |
|---|---|---|
| Tốc độ | Nhanh hay chậm hơn giọng gốc | Phim tài liệu: 0.92–0.97 · Shorts: 1.05 |
| Nghỉ giữa câu | Khoảng lặng sau mỗi câu | 0.45–0.6 s |
| Nghỉ giữa đoạn | Khoảng lặng giữa hai đoạn (cảnh) | 0.9–1.5 s |
| Độ biến hoá | Thấp thì đều, chắc; cao thì tự nhiên, nhiều cảm xúc | 0.7–0.8 |

5. Bấm **Lưu cấu hình giọng**. Ứng dụng tự cân âm lượng và lưu đoạn đã cắt.

### 3.2. Sửa hoặc xoá giọng

- Bấm **Sửa** để đổi tên hay thông số. Muốn thay cả đoạn mẫu thì thả file mới vào.
- Bấm **Dùng để đọc** để chuyển sang tab ③ với giọng đó.
- Bấm **Xoá** để xoá cấu hình.

### 3.3. Mẹo thu giọng mẫu tốt

- Phòng yên tĩnh, có rèm hoặc tủ vải để đỡ vang. Tắt quạt và điều hoà.
- Điện thoại cách miệng 20–30 cm, nói đều, **đúng giọng bạn muốn dùng cho video**. Máy bắt chước cả cảm xúc và nhịp của đoạn mẫu.
- Đọc một đoạn có nhiều âm khác nhau, ví dụ:
  > Hôm nay, chúng ta cùng nhau tìm hiểu câu chuyện về quế và hồi, hai thứ gia vị quen thuộc trong nồi phở của người Việt, nhưng lại mang trong mình cả ba nghìn năm lịch sử.

## 4. Tab ③ Đọc văn bản

1. **Đưa văn bản vào** bằng cách dán chữ vào ô Nội dung, hoặc thả file `.txt`, `.md`, `.docx` (Word) hay `.srt` (phụ đề).
2. Ứng dụng tự phân tích:
   - Dòng có `Chương 1 – Tên` dùng để **chia chương**.
   - Chữ trong `[ngoặc vuông]` (chỉ dẫn hình ảnh) và `(Lưu ý cho người làm …)` **không được đọc**.
   - Mỗi dòng là một **đoạn**: giữa hai đoạn máy nghỉ lâu hơn.
   - Bên dưới hiện số câu và **thời lượng ước tính** của từng chương. **Bỏ chọn** chương nào không cần đọc.
3. Chọn **Giọng đọc** và **Chế độ**. Để "Theo cài đặt" thì dùng lựa chọn ở tab ①.
4. Đặt **Tên bản đọc**, ví dụ `Que Hoi - Chuong 2`.
5. Bấm **▶ Đọc và xuất MP3**. Thanh tiến độ và nhật ký cho biết máy đang đọc câu nào.
   - Offline: một chương khoảng 1 phút thường mất 2–6 phút, tuỳ máy.
   - Online: thường mất 3–8 phút, gồm cả lúc GitHub cài đặt.
6. Xong thì nghe thử ngay trong trang, hoặc bấm **📂 Mở thư mục kết quả**.

### Từ điển phát âm

Gặp tên riêng hay từ nước ngoài bị đọc sai, mở **Từ điển phát âm**, thêm một dòng theo dạng `từ gốc = cách đọc`, rồi bấm **Lưu từ điển** và đọc lại:

```
Pernod = Pẹc nô
Ceylon = Tích Lan
```

Từ điển đã có sẵn nhiều tên: Herodotus, Pliny, Phoenicia, Ceylon, Colombo, VOC, Tamiflu, Roche, shikimic, Illicium… Số, năm và phần trăm máy tự đọc đúng, ví dụ "2005" đọc thành "hai nghìn không trăm lẻ năm".

## 5. Kết quả nhận được

Mỗi lần đọc, thư mục kết quả có:

| File | Dùng để |
|---|---|
| `chuong-01.mp3` | Cả chương, kéo thẳng vào CapCut hoặc Premiere |
| `chuong-01-doan-01.mp3`, `-doan-02.mp3`… | Từng đoạn, tương ứng từng cảnh, để ghép riêng |
| `chuong-01.srt` | Phụ đề theo câu, khớp sẵn với giọng (CapCut: Văn bản → Nhập phụ đề) |
| `chuong-01-moc.csv` | Mốc giờ từng câu (mở bằng Excel), để canh hình |
| `kich-ban.txt` | Văn bản đã đọc |

Tab **④ Kết quả** lưu lại các lần đọc trước, nghe lại hoặc mở thư mục được.

## 6. Xử lý sự cố

| Gặp | Cách xử lý |
|---|---|
| Bấm `.bat` rồi cửa sổ đóng ngay | Chuột phải `CHAY-UNG-DUNG.bat` → Edit, xem dòng lỗi; hoặc mở cmd, chạy lại để đọc thông báo |
| Trình duyệt không tự mở | Tự mở `http://127.0.0.1:7870` |
| "Chưa có chế độ nào sẵn sàng" | Cài Offline (mục 2.1) hoặc nhập token Online (mục 2.2) |
| Offline báo thiếu mô hình | Bấm lại **Cài đặt / tải mô hình** khi có mạng |
| Online báo "token không hợp lệ" | Token hết hạn hoặc chép thiếu: tạo token mới, dán lại, **Lưu** |
| Online báo "thiếu quyền (403)" | Token thiếu quyền Contents hoặc Actions (mục 2.2) |
| Online chờ mãi không chạy | Vào repo → tab **Actions**, xem có thông báo cần bật Actions không |
| Giọng ra không giống | Thu lại mẫu: rõ hơn, ít ồn, 8–12 giây; giảm **Độ biến hoá** xuống 0.7 |
| Đọc sai một từ | Thêm vào **Từ điển phát âm** |
| Đọc lặp hoặc lắp bắp ở câu rất ngắn | Ghép câu ngắn vào câu bên cạnh, hoặc đọc lại (mỗi lần đọc có chút khác) |
| Micro không thu được | Cho phép trình duyệt dùng micro (biểu tượng ổ khoá trên thanh địa chỉ) |

## 7. Dữ liệu của bạn nằm ở đâu

- **Cấu hình giọng**: `giong-doc-app\du-lieu\giong\<tên-giọng>\` (gồm `giong_mau.wav` và `cau-hinh.json`). Muốn mang sang máy khác thì chép cả thư mục `du-lieu`.
- **Cài đặt và token đã mã hoá**: `giong-doc-app\du-lieu\cai-dat.json`. Không chia sẻ file này.
- **Mô hình offline**: `%USERPROFILE%\.cache\huggingface\` (khoảng 1 GB).
- **Chế độ Online**: giọng mẫu và văn bản được đưa lên repo **riêng tư** của bạn (thư mục `giong/` và `jobs/`). Kết quả GitHub chỉ giữ 3 ngày. Muốn dọn thì vào repo xoá thư mục `jobs/`.

Đừng đưa thư mục `du-lieu` lên GitHub công khai.
