# Teleportation Cam

Ứng dụng webcam cho Windows và macOS: đưa hai ngón tay lên trán để biến mất, làm lại để xuất hiện cùng vệt sáng và âm thanh ngắn. Video được xử lý ngay trên máy bằng MediaPipe và OpenCV.

## Tải và cài đặt

Chọn bản phù hợp trên [trang phát hành mới nhất](https://github.com/VanDung279206/Teleportation-Cam/releases/latest). Không cần cài Python.

- **Windows x64** — tải [bộ cài EXE](https://github.com/VanDung279206/Teleportation-Cam/releases/download/v0.8.1/TeleportationCam-Setup-0.8.1.exe). Đối chiếu mã SHA-256 với `SHA256SUMS.txt` bằng lệnh PowerShell `Get-FileHash .\TeleportationCam-Setup-0.8.1.exe`.
- **Mac Apple Silicon** — tải [bản thử nghiệm DMG](https://github.com/VanDung279206/Teleportation-Cam/releases/download/v0.8.1/TeleportationCam-0.8.1-macOS-arm64.dmg).

Từ phiên bản 0.8.1, ứng dụng dùng tên **Teleportation Cam** trên cả Windows và macOS. Các bản phát hành cũ có tên **AnimeCam FX**.

1. Cài ứng dụng, mở **Teleportation Cam**.
2. Bấm **Bật camera**. Để tự chụp nền, rời khung hình và giữ camera cố định. Nếu muốn ngồi tại chỗ, chọn **Camera → Quét nền tại chỗ…**.
3. Quay lại, đưa hai ngón tay lên trán và giữ khoảng 0,5 giây. Hạ tay trước khi làm lại.

### macOS

Bản thử nghiệm chạy trên Mac Apple Silicon với macOS 14 trở lên. Mở tệp DMG, kéo **Teleportation Cam** vào **Applications**, sau đó mở ứng dụng và cấp quyền Camera khi được hỏi.

Để đối chiếu tệp tải về, tải thêm `SHA256SUMS-macOS.txt` từ trang phát hành, đặt cạnh tệp DMG rồi chạy `shasum -a 256 -c SHA256SUMS-macOS.txt` trong Terminal. Gói thử nghiệm dùng chữ ký ad hoc và chưa được Apple notarize.

Để gửi hiệu ứng vào cuộc gọi, cài [OBS Studio 30 trở lên](https://obsproject.com/download). Trong OBS, bật **Start Virtual Camera**, cấp quyền cho tiện ích camera của OBS theo yêu cầu của macOS, rồi dừng camera ảo và thoát OBS. Trong Teleportation Cam, bật webcam, bấm **Bật camera ảo** và chọn **OBS Virtual Camera** trong ứng dụng gọi.

Mac dùng AVFoundation để liệt kê và kết nối lại webcam theo thiết bị đã chọn. Phím F8/F9/F10 dùng trong cửa sổ ứng dụng. Phím tắt toàn hệ thống, tùy chọn khởi động cùng Windows và camera ảo Teleportation Cam tích hợp có trên bản Windows.

## Dùng trong cuộc gọi

Trên Windows 11 x64, giữ mục **Camera ảo Teleportation Cam** trong bộ cài và chấp nhận yêu cầu quyền quản trị của Windows. Mở Teleportation Cam, bấm **Bật camera ảo**, rồi chọn **Teleportation Cam (Windows Virtual Camera)** trong danh sách camera của ứng dụng gọi video.

- Camera ảo xuất video 720p với tối đa 30 khung hình/giây. Khi phần mềm gọi bắt đầu lấy hình, Teleportation Cam tự bật webcam ở chế độ dùng chung. Webcam do cuộc gọi bật sẽ tự dừng khi không còn ứng dụng nào lấy hình. Webcam bật thủ công tiếp tục chạy đến khi bạn dừng.
- Muốn camera ảo sẵn sàng ngay sau khi mở Teleportation Cam, bật **Cài đặt → Sẵn sàng khi mở ứng dụng**. Có thể dùng cùng **Khởi động cùng Windows** để chạy trong khay hệ thống. Chọn **Thoát** sẽ gỡ camera ảo khỏi danh sách thiết bị của phiên hiện tại.
- Trên Windows 10 hoặc khi dùng chế độ **Tương thích**, chọn **Cài đặt → OBS Virtual Camera** rồi dùng camera ảo của [OBS Studio](https://obsproject.com/).
- Để gỡ phần đăng ký camera Windows, vào **Ứng dụng đã cài đặt** và gỡ **Teleportation Cam - Windows Virtual Camera**. Thành phần này được cài cho máy, còn Teleportation Cam được cài riêng theo tài khoản.

## Điều khiển hiệu ứng

Muốn vào cuộc gọi khi đang ẩn, bật **Cài đặt → Ẩn ngay khi bật camera** trước khi mở webcam. Tùy chọn này mặc định tắt và áp dụng cho mỗi lần bật camera, kể cả khi cuộc gọi tự bật webcam trên Windows. Trong ứng dụng gọi, chọn camera ảo. Camera vật lý vẫn truyền hình gốc.

**F10** khóa ẩn cho phiên camera hiện tại và tạm dừng cử chỉ. Khi chưa có nền, màn hình hiện biểu tượng ổ khóa. Bạn có thể chụp nền hoặc mở PNG trong lúc ẩn. Kiểm tra ảnh nền trước khi dùng vì ảnh này sẽ được gửi vào cuộc gọi. Nhấn **F8** để hiện ngay hoặc **F9** để hiện kèm hiệu ứng khi đã có nền và bật dịch chuyển.

### Tự khóa khi vắng người

Từ bản 0.9.0, mở **Cài đặt → Quyền riêng tư → Tự khóa khi vắng người** và chọn **3, 5, 10 hoặc 30 giây**. Tùy chọn mặc định tắt. Các bộ cài 0.8.1 ở trên chưa có tính năng này.

Khi đang hiện hình, ứng dụng đếm ngược dưới khung xem trước nếu không phát hiện người. Có người quay lại trước khi hết giờ hoặc webcam bị ngắt thì ứng dụng hủy đếm. Trong lúc đếm, camera ảo vẫn truyền hình trực tiếp. Để khóa ngay, bấm **F10** hoặc chọn **Khóa ẩn ngay** từ biểu tượng khay hệ thống.

Khi hết giờ, camera ảo chuyển sang nền hoặc hình ổ khóa. Quay lại trước webcam hay tắt bộ đếm đều giữ nguyên khóa. Dùng **F8** hoặc **F9** như trên để hiện lại. Khóa chỉ áp dụng cho phiên camera hiện tại. Bật thêm **Ẩn ngay khi bật camera** nếu muốn bắt đầu mọi phiên trong trạng thái ẩn.

Tính năng này dựa vào nhận diện người, có thể bỏ sót hoặc nhận nhầm. Nếu có người khác vẫn trong khung hình, ứng dụng có thể tiếp tục truyền hình.

### Ảnh nền

Bật webcam rồi mở **Camera → Ảnh nền…** để xem ảnh nền gốc. Bấm **Lưu PNG…** để lưu ảnh nền đã chụp vào tệp bạn chọn. Lần sau, chọn **Mở PNG…**, xem trước và bấm **Dùng ảnh này**. Ảnh cần khớp kích thước khung hình. Dùng lại ảnh khi camera và góc đặt vẫn phù hợp.

### Nền động

Từ phiên bản 0.8.0, bạn có thể ghi 5 giây phòng trống để rèm cửa, cây hoặc ánh sáng vẫn chuyển động khi bạn biến mất. Camera ảo phát lặp đoạn đã ghi. Những thay đổi mới trong phòng sẽ không xuất hiện trong đoạn nền.

1. Bật webcam, chọn **Camera → Nền động… → Khóa ẩn và ghi**. Chờ khóa ẩn rồi rời khung hình. Camera ảo giữ nền cũ hoặc hình ổ khóa trong lúc ghi và xem lại.
2. Giữ webcam cố định. Nếu ứng dụng phát hiện người, hình bị gián đoạn hoặc cảnh thay đổi nhiều, ứng dụng bỏ lượt ghi đó và chờ để ghi lại.
3. Xem lại đoạn nền. Bạn có thể bấm **Tạm dừng** và kéo thanh thời gian để kiểm tra từng khung. Nhận diện người có thể bỏ sót. Chọn **Ghi lại** nếu thấy người hay chi tiết riêng tư trong ảnh.
4. Bấm **Dùng nền động** để áp dụng, hoặc **Hủy** để giữ nền cũ. Cả hai thao tác đều giữ khóa ẩn. Quay về cửa sổ chính và bấm **F9** để xuất hiện với hiệu ứng khi đã có nền và bật dịch chuyển, hoặc **F8** để hiện ngay.

Để dừng phát lặp và giữ một khung ảnh, chọn **Camera → Nền động… → Dùng nền tĩnh**. Chụp, quét hoặc áp dụng ảnh PNG mới cũng thay thế đoạn nền. **Lưu PNG…** và **Nhớ nền này** chỉ lưu ảnh tĩnh.

Ứng dụng không thu âm và chỉ giữ đoạn nền trong RAM cho phiên webcam hiện tại. Khung nền được ghi tối đa 1280 × 720, 12 hình/giây. Mỗi đoạn có giới hạn 32 MiB cho dữ liệu ảnh nén. Khi webcam kết nối lại hoặc đổi kích thước, hãy ghi lại nền.

### Quét nền khi vẫn ngồi trước webcam

1. Giữ webcam cố định. Nếu đang trong cuộc gọi và muốn ẩn trong lúc quét, bấm **F10**. Khi chưa có nền, camera ảo hiện hình ổ khóa. Nếu đang hiện hình, người trong cuộc gọi vẫn thấy bạn trong lúc quét.
2. Mở **Camera → Quét nền tại chỗ…**. Nghiêng người sang một bên, giữ yên khoảng nửa giây rồi đổi bên. Vùng kẻ sọc là phần webcam chưa thấy đủ rõ. Di chuyển người để lộ vùng đó, kể cả phần dưới khung hình.
3. Khi còn thiếu tối đa 6%, bạn có thể tiếp tục quét hoặc bấm **Vá vùng thiếu**. Ứng dụng ước lượng vùng này từ màu xung quanh. Đồ vật bị che có thể trông sai.
4. Kiểm tra tóc, tay và các mép đồ vật trong bản xem trước. Kéo chuột khoanh chỗ cần quét lại sau khi ảnh đã đầy. Nếu webcam bị xê dịch, bấm **Quét lại**.
5. Bấm **Dùng nền này** để áp dụng cho phiên hiện tại. **Hủy** giữ nền cũ. F10 vẫn giữ khóa sau khi quét. Nhấn **F9** để xuất hiện có hiệu ứng khi bật dịch chuyển hoặc **F8** để hiện ngay.

Ứng dụng xử lý trên máy và chỉ hiển thị bản quét trong cửa sổ xem trước cho tới khi bạn xác nhận. Cử chỉ và tự chụp nền tạm dừng trong lúc quét. Nếu có vùng bị che quá lớn, hãy dịch ghế hoặc dùng cách chụp nền trống. Muốn dùng lại trong phiên sau, chọn **Ảnh nền… → Nhớ nền này**.

### Nhớ nền riêng cho từng webcam

1. Chụp nền trống hoặc dùng một ảnh PNG. Trong **Camera → Ảnh nền…**, kiểm tra ảnh rồi bấm **Nhớ nền này**.
2. Lần sau, ứng dụng tự nạp ảnh nếu đúng webcam và độ phân giải. Bật thêm **Cài đặt → Ẩn ngay khi bật camera** nếu muốn gửi nền từ khung hình đầu tiên. Khi ảnh lỗi hoặc sai kích thước, chế độ ẩn giữ hình ổ khóa trong lúc chờ nền mới.
3. Khi đổi góc máy, chụp lại nền và chọn **Thay nền đã nhớ**. Để dùng lại bản cũ trong phiên hiện tại, bấm **Xem lại → Dùng ảnh này**.

Ứng dụng chỉ lưu bản sao PNG trong thư mục dữ liệu cục bộ `backgrounds` khi bạn chọn nhớ nền. Bạn có thể chọn webcam và mở **Ảnh nền… → Quên nền** ngay cả khi camera tắt. Thao tác này xóa bản sao trên máy, giữ nguyên ảnh đang dùng trong phiên và các tệp PNG đã xuất riêng.

Tính năng nhớ nền cần webcam có định danh ổn định trên macOS hoặc ở chế độ **Dùng chung** trên Windows. Chế độ **Tương thích** vẫn hỗ trợ mở và lưu PNG thủ công.

| Phím | Thao tác |
| --- | --- |
| F9 | Biến mất / xuất hiện có hiệu ứng |
| F10 | Khóa ẩn ngay, kể cả khi chưa có ảnh nền |
| F8 | Hiện ngay, bỏ qua hiệu ứng và âm thanh |
| Ctrl+B | Chụp nền thủ công sau 3 giây |

Các phím trên dùng khi cửa sổ Teleportation Cam đang được chọn. Để điều khiển khi đang ở ứng dụng khác, vào **Cài đặt → Phím tắt ngoài ứng dụng** và chọn một tổ hợp. Ví dụ, chọn **Ctrl+Shift** để dùng **Ctrl+Shift+F8/F9/F10** khi camera đang chạy. Nếu Windows báo một phím bị trùng, chọn tổ hợp khác.

Khi ẩn hoàn toàn, camera ảo chỉ gửi hình tạo từ ảnh nền hoặc đoạn nền đã duyệt. Âm thanh hiệu ứng phát trên máy. Muốn người trong cuộc gọi nghe tiếng hiệu ứng, cần chia sẻ âm thanh máy hoặc dùng thiết bị âm thanh ảo.

## Camera và tự chụp nền

Mặc định **Camera → Chế độ → Dùng chung (Windows)**: ứng dụng đọc qua Windows Frame Server, không điều khiển lại thông số phần cứng. Ứng dụng khác vẫn có thể đọc camera thật nếu driver hỗ trợ. Camera thật chỉ cho hình gốc; hiệu ứng được gửi qua camera ảo.

Trong chế độ **Dùng chung**, chọn **Thiết bị** theo tên và bấm **Làm mới** sau khi thêm webcam. Ứng dụng nhớ thiết bị đã chọn và tự nối lại khi Windows nhận ra thiết bị đó. Nếu cắm sang cổng USB khác và Windows cấp định danh mới, chọn lại webcam. Khi mất kết nối trong lúc đang ẩn, nền trống vẫn được truyền. Hãy chụp lại nền sau khi hiện lại.

Chế độ dùng chung giữ độ phân giải và tốc độ hình Windows đang dùng. Nếu camera không hỗ trợ, chọn **Tương thích**; chế độ này có thể chiếm riêng webcam. Bấm **Tắt camera** để nhả webcam. Ứng dụng không tự chuyển sang chế độ chiếm riêng khi dùng chung thất bại.

Tự chụp nền chờ cảnh không có người ổn định khoảng 2 giây, chịu được dao động sáng nhẹ và nhiễu cảm biến. Sau khi đã chụp, nền không tự bị ghi đè. Bấm **Chờ chụp nền mới** khi muốn chụp lại. Camera chuyển động, hình quá tối/sáng hoặc thay đổi ánh sáng lớn vẫn cần đợi ổn định.

**Camera → Nền thích nghi ánh sáng** chỉnh nhẹ độ sáng toàn ảnh trong lúc ẩn khi nhiều vùng nền cùng sáng lên hoặc tối đi. Khi phần nền nhìn thấy quá ít hay cảnh đổi mạnh, ứng dụng giữ mức sáng đã có. **Ảnh nền…** hiển thị ảnh gốc.

## Chạy từ mã nguồn

Cần Windows 10/11 x64, Python 3.12 và Visual Studio C++ x64 Build Tools kèm Windows SDK 10.0.22000 trở lên để biên dịch các thành phần camera. Để thử camera ảo trên Windows 11 từ mã nguồn, cài thành phần camera bằng bộ cài đã build trước.

```powershell
.\scripts\setup.ps1
.\scripts\build-native.ps1
.\scripts\run.ps1
```

Nếu không dùng Python Launcher, truyền đường dẫn Python vào bước thiết lập:

```powershell
.\scripts\setup.ps1 -Python 'C:\duong-dan\python.exe'
```

Bước thiết lập tải mô hình từ Google MediaPipe, kiểm tra SHA-256 trong `models/checksums.json`. Khi chạy webcam, ứng dụng không tải thêm mô hình và không gửi hình lên mạng.

## Kiểm thử và đóng gói

Trên Mac Apple Silicon, dùng Python 3.12 arm64 và Xcode Command Line Tools. Cài `requirements-dev.txt` trong môi trường ảo rồi chạy `bash scripts/build-macos.sh`. Script kiểm thử mô hình, âm thanh và giao diện của gói ứng dụng trước khi tạo DMG trong `dist/`.

### Windows

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check animecam tests tools scripts main.py launcher.py
.\scripts\build-installer.ps1
.\scripts\verify-windows-virtual-camera.ps1
.\artifacts\native\verify_windows_virtual_camera.exe --registered
```

Bộ cài được tạo trong `dist/`. Payload gồm EXE, thư viện, mô hình và tài nguyên cần thiết. Tên bộ cài là `TeleportationCam-Setup-<phiên-bản>.exe`.

Hai lệnh kiểm tra camera ảo dùng hình tổng hợp, không mở webcam vật lý. Lệnh có `--registered` kiểm tra thiết bị qua Windows Camera Frame Server và cần thành phần camera Windows đã được cài.

Các probe sau mở thiết bị thật, chỉ ghi thông số và không lưu ảnh/video. Chạy từng lệnh riêng để tránh tranh webcam:

```powershell
.\.venv\Scripts\python.exe tools/live_smoke.py --camera 0 --virtual --seconds 4
.\.venv\Scripts\python.exe tools/verify_camera_sharing.py
.\.venv\Scripts\python.exe tools/verify_pipeline_sharing.py
```

Kết quả và giới hạn kiểm tra: [docs/VALIDATION.md](docs/VALIDATION.md). Các thay đổi theo phiên bản: [CHANGELOG.md](CHANGELOG.md).

## Các phần chính

| Thư mục / tệp | Công dụng |
| --- | --- |
| `animecam/` | Pipeline webcam, nhận cử chỉ, nền, hiệu ứng, âm thanh và giao diện |
| `native/shared_camera.cpp` | Camera dùng chung qua Windows Media Foundation |
| `assets/` | Icon, biểu tượng điều khiển, âm thanh và thông tin nguồn |
| `models/checksums.json` | Mã kiểm tra các mô hình tải về |
| `tests/` | Kiểm thử thuật toán, pipeline, giao diện và vòng đời camera |
| `tools/` | Chẩn đoán thiết bị thật và benchmark cho phát triển |
| `scripts/` | Thiết lập môi trường, chạy ứng dụng và đóng gói |
| `installer/` | Cấu hình PyInstaller và bộ cài NSIS |

## Giấy phép

Mã nguồn do dự án Teleportation Cam viết được cấp phép theo [MIT](LICENSE). Bạn có thể sử dụng, sửa đổi và phân phối mã này, kể cả cho mục đích thương mại. Khi chia sẻ bản sao hoặc phần đáng kể của mã, hãy giữ nguyên thông báo bản quyền và giấy phép.

Các thư viện, mô hình AI và [âm thanh mặc định](assets/sound-source.json) có điều khoản riêng. Nếu bạn phân phối bản đóng gói, hãy xem [thông tin về các thành phần bên thứ ba](THIRD_PARTY_NOTICES.md), đặc biệt là pyvirtualcam (GPLv2).
