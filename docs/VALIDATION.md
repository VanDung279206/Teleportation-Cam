# Kiểm tra phiên bản 0.9.0

- 144 kiểm thử đạt trên Windows. Các phép thử dùng thời điểm chụp mô phỏng để kiểm tra bốn thời gian chờ, thay đổi cài đặt, mất kết nối, khung bị gián đoạn và chế độ tiết kiệm.
- Kiểm tra hai đường xuất bằng ảnh mẫu. Khi hết giờ, lệnh hiện cùng khung hình bị chặn. Ảnh nền hoặc hình ổ khóa tiếp tục được gửi sau khi người quay lại và sau khi tắt tùy chọn. Lệnh hiện ở khung sau mở khóa.
- Đã kiểm tra tùy chọn lưu qua lần mở ứng dụng tiếp theo, trạng thái đếm ngược và thao tác khóa từ khay. Chưa đo độ chính xác nhận diện người rời khung hình bằng webcam thật hoặc trong cuộc gọi.

# Kiểm tra phiên bản 0.8.1

- 129 kiểm thử đạt trên Windows, gồm kiểm tra tên cửa sổ, đọc tùy chọn từ phiên bản cũ và dùng lại thư mục ảnh nền đã lưu.
- Đã chạy thử giao diện và nạp tài nguyên từ EXE mà không bật webcam. Đã đối chiếu tên sản phẩm, phiên bản và nội dung giấy phép trong bộ cài Windows.
- Chưa thử nâng cấp trực tiếp trên máy đang cài AnimeCam FX hoặc thử cuộc gọi thực tế của phiên bản này.

# Kiểm tra phiên bản 0.8.0

- 127 kiểm thử đạt trên Windows. Hai đường xuất mô phỏng giữ nền cũ trong lúc ghi và xem lại. Sau khi xác nhận, cả hai nhận cùng đoạn nền ngay cả khi hình webcam trực tiếp thay đổi.
- Đã kiểm tra phát lặp theo thời gian, chuyển tiếp cuối đoạn, giới hạn bộ nhớ, gián đoạn webcam, hủy, đổi về nền tĩnh, xem lại từng khung và loại bản ghi khi nhận diện người giữa hai lần lưu khung.
- Một đoạn mẫu 720p dài 5 giây gồm 60 khung JPEG chiếm 6.572.870 byte. Con số này chỉ tính dữ liệu nén của mẫu thử. Mức sử dụng thực tế phụ thuộc vào cảnh và bộ nhớ dành cho giải mã.
- Chưa thử tính năng ghi nền với người thật trong cuộc gọi. Cần kiểm tra đoạn xem trước vì nhận diện người có thể bỏ sót.

# Kiểm tra phiên bản 0.7.0

- 114 kiểm thử đạt trên Windows. Phép thử 720p ghép hai loạt ảnh có vật che ở hai vị trí, với độ sáng thay đổi theo kênh màu. Ảnh ghép khớp từng điểm ảnh của nền mẫu.
- Kiểm tra vùng chưa quan sát, giới hạn vá 6%, nhận diện tay và mặt, thay đổi cảnh, mất khung hình, vùng chọn lật gương và từ chối bản xem trước đã hết hiệu lực.
- Hai đường xuất mô phỏng giữ hình khóa đến khi người dùng xác nhận. Hủy quét hoặc ngắt webcam không tự đưa bản quét vào cuộc gọi.
- Dùng hình và mặt nạ tổng hợp. Chưa đo chất lượng nhận diện người hay độ chính xác của ảnh ghép trong cuộc gọi thực tế.

# Kiểm tra phiên bản 0.6.3

- 103 kiểm thử đạt trên Windows. Với chế độ ẩn khi bật camera, hai đầu ra mô phỏng nhận nền đã nhớ từ khung đầu tiên, kể cả khi bật lật gương và chế độ gỡ lỗi.
- Kiểm tra webcam trùng tên, thay đổi thứ tự thiết bị, ảnh thiếu, hỏng, sai kích thước và chế độ Tương thích. Ứng dụng giữ hình ổ khóa khi chưa có nền hợp lệ và người dùng chọn ẩn khi bật camera.
- Kiểm tra lưu, xem lại và quên nền bằng ảnh mẫu. Xóa bản đã nhớ không làm đổi hình đang truyền. Chưa thử tính năng trong cuộc gọi thật.

# Kiểm tra phiên bản 0.6.2

- 94 kiểm thử đạt trên Windows. Khi bật **Ẩn ngay khi bật camera**, cả hai đầu ra mô phỏng đều nhận hình ổ khóa từ khung đầu tiên. F8 hiện ngay, F9 chỉ mở khóa khi bắt đầu được hiệu ứng xuất hiện.
- Kiểm tra F10 khi hàng đợi đầy, mất kết nối trước lần chụp đầu, cử chỉ trong lúc khóa, bật tắt hiệu ứng, nhập PNG và chụp lại nền. Kiểm tra chế độ xem gỡ lỗi không chèn hình gốc khi đang khóa.
- Dùng hình tổng hợp và thiết bị mô phỏng. Chưa thử khóa ẩn trong cuộc gọi thực tế.

# Kiểm tra phiên bản 0.6.1

- 87 kiểm thử đạt trên Windows. Kiểm thử đọc và ghi PNG kiểm tra điểm ảnh gốc, đường dẫn tiếng Việt, ảnh lỗi và giới hạn kích thước.
- Kiểm thử pipeline xác nhận ảnh đúng kích thước dùng được khi ẩn. Ảnh sai kích thước giữ nguyên nền hiện tại.
- Kiểm thử giao diện xác nhận ảnh PNG được xem trước và chỉ đưa vào phiên camera sau khi bấm **Dùng ảnh này**. Phép thử dùng hình mẫu.

# Kiểm tra bản thử nghiệm macOS 0.6.0

- GitHub Actions trên macOS 15 arm64 đã biên dịch thư viện AVFoundation và chạy bộ kiểm thử. Có 79 kiểm thử đạt và 4 kiểm thử dành cho Windows được bỏ qua. Bộ kiểm thử hồi quy trên Windows đạt 83 kiểm thử.
- Gói ứng dụng đã mở giao diện và chạy suy luận trên ảnh mẫu. Phép thử tải mô hình, giải mã âm thanh và nạp các thành phần camera macOS mà không mở webcam.
- Bản thử nghiệm dành cho Mac Apple Silicon với macOS 14 trở lên. Chưa thử webcam vật lý, OBS Virtual Camera hoặc cuộc gọi thực tế trên Mac.

# Kiểm tra phiên bản 0.5.2

- Kiểm thử mẫu mô phỏng sáng và tối dần, che nền, đổi ánh sáng cục bộ, dịch camera, mất hình và chụp nền mới.
- Kiểm thử pipeline kiểm tra hai đường xuất Windows và OBS bằng ảnh mẫu. Khi ẩn hoàn toàn, mọi điểm ảnh được tính từ nền đã lưu với cùng một mức chỉnh sáng. Ảnh nền gốc được giữ nguyên cho **Xem nền**.
- Chưa thử thay đổi ánh sáng trong cuộc gọi thực tế.

# Kiểm tra phiên bản 0.5.1

- Windows liệt kê Integrated Webcam và đọc được 12 khung 1280×720 qua định danh thiết bị. Media Foundation trả lỗi khi thử định danh không tồn tại.
- Kiểm thử tự động mô phỏng đổi thứ tự, mất kết nối và kết nối lại. Cả đầu ra Windows lẫn OBS chỉ nhận nền đã lưu khi webcam bị ngắt rồi hoạt động lại trong lúc đang ẩn.
- Chưa thử rút và cắm lại webcam USB thật.

# Kiểm tra phiên bản 0.5.0

Đã kiểm tra trên Windows 11 x64.

- 75 bài kiểm thử Python đạt. Ruff đạt.
- Camera ảo được đăng ký bằng thành phần cài trong Program Files và xuất hiện trong danh sách của Windows. Phép thử qua Camera Frame Server nhận đúng NV12 1280×720, kiểm tra dấu thời gian, yêu cầu lấy hình, khung đen khi xóa ảnh hoặc ảnh quá hạn, và trạng thái chờ sau khi đóng bộ đọc.
- Chrome nhận **Teleportation Cam (Windows Virtual Camera)** và truyền hình qua hai đầu WebRTC cục bộ. Đầu nhận thấy hình mẫu sáng khi hiện và ảnh nền khi ẩn. Khi đóng kết nối, camera ảo hết yêu cầu hình. Phép thử dùng ảnh mẫu, không mở webcam vật lý.
- Một bộ đọc Windows DirectShow cũng nhận đúng cả hình mẫu và ảnh nền ở 1280×720.
- Chưa nghiệm thu cuộc gọi trên dịch vụ Google Meet và Zoom, cũng như thao tác cử chỉ với người thật ở phía nhận.

# Kiểm tra phiên bản 0.4.0

Đã kiểm tra trên Windows 11 x64, Python 3.12. Không dùng các kết quả dưới đây để suy ra mọi loại webcam hoặc phần mềm gọi video đều tương thích.

## Kiểm thử tự động

- 71 bài kiểm thử đạt; Ruff đạt.
- Các kiểm tra bao gồm hình học cử chỉ, giữ/nhả tay và cooldown; renderer ẩn hoàn toàn; âm thanh; thay đổi thiết lập giao diện; IPC hai tiến trình; khởi động cùng Windows; giải phóng tài nguyên.
- Tự chụp nền được kiểm bằng chuỗi ảnh có dao động sáng, nhiễu, vật chuyển động và người quay lại trong lúc chụp. Mask được kiểm soát trong các bài thử thuật toán; đây không phải nghiệm thu người rời phòng dưới ánh sáng thật.
- Camera dùng chung không tự fallback sang camera chiếm riêng. Native session được mở và đóng trên cùng luồng sở hữu COM.
- Khi ứng dụng khác đổi định dạng camera, kích thước hình xuất giữ ổn định. Nếu đang ẩn, frame xuất vẫn chỉ có ảnh nền, không lộ hình trực tiếp.

## Kiểm tra thiết bị thật

| Phép thử | Kết quả |
| --- | --- |
| Camera dùng chung → Media Foundation, hai tiến trình | Cả hai nhận hình không đen đồng thời |
| Media Foundation → camera dùng chung, hai tiến trình | Cả hai nhận hình không đen đồng thời |
| Camera dùng chung → DirectShow, hai tiến trình | Cả hai nhận hình không đen đồng thời |
| DirectShow → camera dùng chung, hai tiến trình | Cả hai nhận hình không đen đồng thời |
| Pipeline AI → OBS trong khi client thứ hai đọc webcam | 152 frame gửi OBS; client thứ hai nhận 103 frame, không lỗi |
| Pipeline webcam → AI → OBS trong 4 giây | 117 frame, median 30,16 FPS; mở lại camera sau khi dừng thành công |
| Runtime đóng gói → AI → OBS trong 3 giây | 74 frame, không lỗi; mở lại camera sau dừng thành công |
| Bộ cài và EXE đã cài | Mở giao diện thành công, mã kiểm tra EXE khớp payload |

Bốn phép thử camera dùng hai tiến trình Windows/OpenCV trên cùng webcam, mỗi bên nhận 60–62 frame không đen trong khoảng 2 giây giao nhau. Đây không phải thao tác nghiệm thu trực tiếp trong Zoom hoặc Meet. Trong phép thử pipeline đồng thời, hình xuất giữ 1280×720 trong khi client thứ hai dùng 640×480.

Các probe không lưu ảnh hoặc video. Log, đường dẫn cài cá nhân và báo cáo máy cục bộ không đưa vào repo.

## Phạm vi chưa nghiệm thu

- Chất lượng cử chỉ và nền khi một người thực hiện toàn bộ thao tác trước webcam có người quan sát.
- Hình và âm thanh ở phía nhận cuộc gọi Meet/Zoom/Discord.
- Chạy liên tục 20 phút, mọi webcam, mọi driver, 1080p và rút cáp giữa phiên.

Khả năng chia sẻ camera phụ thuộc Windows và driver. Thành phần dùng chung đặt `MF_DEVSOURCE_ATTRIBUTE_FRAMESERVER_SHARE_MODE=1` tại lúc tạo media source; xem [tài liệu Microsoft](https://learn.microsoft.com/en-us/windows/win32/medfound/mf-devsource-attribute-frameserver-share-mode).

## Chạy lại

```powershell
.\scripts\build-native.ps1
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check animecam tests tools scripts main.py launcher.py
.\.venv\Scripts\python.exe tools/live_smoke.py --camera 0 --virtual --seconds 4
.\.venv\Scripts\python.exe tools/verify_camera_sharing.py
.\.venv\Scripts\python.exe tools/verify_pipeline_sharing.py
```

Không chạy các probe camera đồng thời với nhau.
