# Các phiên bản

## 0.9.0

- Thêm **Tự khóa khi vắng người** với thời gian chờ 3, 5, 10 hoặc 30 giây. Mặc định tắt.
- Hiện thời gian còn lại dưới khung xem trước và trong chú thích biểu tượng ứng dụng ở khay hệ thống.
- Thêm lệnh **Khóa ẩn ngay** ở khay hệ thống. Tự khóa và khóa thủ công đều giữ hình nền hoặc ổ khóa cho đến khi bạn chủ động hiện lại trong phiên.

## 0.8.1

- Thống nhất tên Teleportation Cam trên Windows và macOS, từ giao diện đến bộ cài và biểu tượng khởi động.
- Giữ tùy chọn và ảnh nền webcam đã lưu khi nâng cấp từ AnimeCam FX.
- Bổ sung giấy phép MIT cho mã nguồn của dự án và kèm thông tin giấy phép trong bộ cài.

## 0.8.0

- **Nền động** ghi 5 giây phòng trống và phát lặp khi ẩn, với nửa giây chuyển mượt giữa cuối và đầu đoạn.
- Giữ khóa ẩn trong lúc ghi và xem lại. Tự bỏ lượt ghi khi phát hiện người hoặc cảnh thay đổi nhiều.
- Tạm dừng, kéo thanh thời gian để kiểm tra từng khung và xác nhận trước khi dùng. Đoạn nền không thu âm và chỉ nằm trong RAM của phiên webcam.

## 0.7.0

- Thêm **Quét nền tại chỗ** để ghép những phần căn phòng lộ ra khi bạn nghiêng người sang hai bên.
- Xem tiến độ, khoanh vùng cần quét lại hoặc vá phần còn thiếu khi đã quét ít nhất 94%.
- Xác nhận trước khi thay nền. F10 vẫn giữ khóa ẩn trong và sau khi quét. Khi webcam mất kết nối hoặc đổi kích thước khung hình, ứng dụng hủy bản quét dở.

## 0.6.3

- **Camera → Ảnh nền… → Nhớ nền này** lưu một ảnh riêng cho webcam đang dùng. Ảnh được nạp từ khung hình đầu tiên khi đúng thiết bị và kích thước.
- Có thể xem và xóa nền đã nhớ khi camera tắt. Chụp lại nền trong phiên chỉ thay bản đã nhớ khi bạn chọn **Thay nền đã nhớ**.

## 0.6.2

- Thêm **Ẩn ngay khi bật camera** trong Cài đặt. Khi chưa có ảnh nền, camera ảo hiển thị biểu tượng ổ khóa.
- F10 khóa ẩn và tạm dừng cử chỉ. F8 hiện ngay, F9 hiện với hiệu ứng khi có nền và đang bật dịch chuyển.
- Chụp lại nền khi đang ẩn giữ nguyên trạng thái ẩn. F10 giữ nguyên các tùy chọn hiệu ứng của bạn.

## 0.6.1

- Lưu ảnh nền thành PNG và dùng lại trong phiên khác. Xem trước ảnh nhập và xác nhận trước khi dùng.
- Kiểm tra định dạng và kích thước ảnh trước khi đổi nền.

## 0.6.0

- Bản thử nghiệm macOS Apple Silicon với webcam AVFoundation, cấp quyền Camera và bộ cài DMG.
- Bản Mac gửi hình hiệu ứng vào cuộc gọi qua OBS Virtual Camera.

## 0.5.2

- Nền trống khi đang ẩn có thể sáng hoặc tối dần theo thay đổi ánh sáng nhẹ. Hình ẩn hoàn toàn vẫn được tạo từ ảnh nền đã chụp.
- Tắt **Nền thích nghi ánh sáng** trong thẻ Camera để giữ nguyên độ sáng ảnh nền.

## 0.5.1

- Hiện tên webcam trong chế độ Dùng chung. Nút **Làm mới** cập nhật danh sách thiết bị.
- Nhớ webcam theo định danh Windows và tự nối lại đúng thiết bị. Nếu đang ẩn, hình xuất vẫn giữ nền trống khi mất kết nối và khi webcam hoạt động lại.

## 0.5.0

- Tích hợp camera ảo Teleportation Cam cho Windows 11, xuất hình đã xử lý ở 720p mà không cần OBS.
- Webcam có thể tự bật khi ứng dụng khác lấy hình và tự dừng khi luồng kết thúc.
- Thêm tùy chọn bật sẵn camera ảo khi mở AnimeCam FX. Vẫn có thể chọn OBS trong Cài đặt.

## 0.4.1

- Mở ảnh nền đã chụp bằng nút **Xem nền** trong thẻ Camera.
- Thêm phím tắt Windows tùy chọn để ẩn, hiện hoặc dịch chuyển khi đang thao tác ở ứng dụng khác.

## 0.4.0

- Tự chụp nền chịu được dao động sáng nhẹ và nhiễu, vẫn chặn người và chuyển động.
- Mặc định mở camera ở chế độ dùng chung của Windows; thêm chế độ Tương thích tùy chọn.
- Giữ kích thước hình xuất khi client khác đổi định dạng camera; khi đang ẩn không làm lộ người.
- Giữ một ứng dụng, một icon và bộ cài gọn.

## 0.3.1

- Giao diện desktop nền sáng; thống nhất font Calibri, gồm menu và hộp thoại.
- Bỏ khung bo tròn, nhãn màu và chữ in hoa.

## 0.3.0

- Bỏ lối mở riêng Meet/Zoom.
- Làm gọn giao diện và payload cài đặt.

## 0.2.0

- Bộ cài Windows theo tài khoản người dùng, icon Desktop/Start Menu, khay hệ thống và tùy chọn khởi động cùng Windows.

## 0.1.3

- Âm thanh Goku Instant Transmission từ tệp, có chọn âm thanh khác.
- Tự chụp nền khi không có người và cảnh ổn định.

## 0.1.2

- Giao diện tiếng Việt; xuất hiện lại với hiệu ứng ngắn và âm thanh.

## 0.1.1

- Ẩn hoàn toàn bằng ảnh nền, sửa viền đen khi biến mất.
