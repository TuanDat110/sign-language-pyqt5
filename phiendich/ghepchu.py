from kiemtra.run_model import *
from Core import capture_video
class Act_assembly:
    def __init__(self, main_window, thread, trangthai):
        self.main = main_window
        self.thread = thread
        self.trangthai = trangthai
    def start_compose_static(self):
        """Bắt đầu luồng ghép chữ Tĩnh (YOLO) - (Đã sửa)"""
        
        # 1. TỰ ĐỘNG DỪNG LUỒNG CŨ (nếu có)
        if 1 in self.thread and self.thread[1].is_running:
            print("Đang chạy luồng Động, chuyển sang Tĩnh...")
            self.main.stop_compose() # Gọi hàm dọn dẹp
            
        print("Bắt đầu nhận diện Tĩnh...")
        self.trangthai = True
        self.main.uic.compose_camera_label.show() 
        # self.main.uic.compose_camera_label.raise_()
        self.main.uic.frame3.raise_()


        # 2. Khởi động luồng mới
        self.thread[1] = capture_video(index=0, mode='compose', sub_mode='static')
        
        self.thread[1].signal.connect(self.show_wedcam_compose) 
        self.thread[1].signal_append_text.connect(self.append_to_compose_box)
        self.thread[1].start()

    def start_compose_dynamic(self):
        """Bắt đầu luồng ghép chữ Động (GRU) - (Đã sửa)"""
        
        # 1. TỰ ĐỘNG DỪNG LUỒNG CŨ (nếu có)
        if 1 in self.thread and self.thread[1].is_running:
            print("Đang chạy luồng Tĩnh, chuyển sang Động...")
            self.main.stop_compose() # Gọi hàm dọn dẹp
            
        print("Bắt đầu nhận diện Động...")
        self.trangthai = True
        self.main.uic.compose_camera_label.show() 
        # self.main.uic.compose_camera_label.raise_()
        self.main.uic.frame3.raise_()

        # 2. Khởi động luồng mới
        self.thread[1] = capture_video(index=0, mode='compose', sub_mode='dynamic')
        
        self.thread[1].signal.connect(self.show_wedcam_compose)
        self.thread[1].signal_append_text.connect(self.append_to_compose_box)
        self.thread[1].start()

    def show_wedcam_compose(self, cv_img):
        """Hiển thị camera lên Trang 6 (Ghép chữ)"""
        print("hàm show_wedcam_compose đang chạy ")
        print(self.trangthai)
        if self.trangthai:
            qt_img = None 
            # Kiểm tra xem luồng con đang chạy là 'static' hay 'dynamic'
            if 1 in self.thread and self.thread[1].sub_mode == 'static': # Nếu đang chạy YOLO (.plot())
                qt_img = self.convert_cv_qt_RGB(cv_img) # Gọi hàm RGB
            elif 1 in self.thread and self.thread[1].sub_mode == 'dynamic':
                qt_img = self.convert_cv_qt(cv_img) # Gọi hàm BGR
            if qt_img:
                print("cam đang được bật")
                self.main.uic.compose_camera_label.setPixmap(qt_img)
    def convert_cv_qt(self, cv_img):
        """Convert from an opencv image to QPixmap"""
        rgb_image = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb_image.shape
        bytes_per_line = ch * w
        convert_to_Qt_format = QtGui.QImage(rgb_image.data, w, h, bytes_per_line, QtGui.QImage.Format_RGB888)
        p = convert_to_Qt_format.scaled(301, 281, Qt.IgnoreAspectRatio)
        return QPixmap.fromImage(p)
    def convert_cv_qt_RGB(self, cv_img): # Hàm 2: Dành cho RGB (YOLO .plot())
        """CHUYỂN ĐỔI ẢNH RGB (từ YOLOv8 .plot())"""
        
        # cv_img đã là RGB, KHÔNG convert
        rgb_image = cv_img 
        
        h, w, ch = rgb_image.shape
        bytes_per_line = ch * w
        convert_to_Qt_format = QtGui.QImage(rgb_image.data, w, h, bytes_per_line, QtGui.QImage.Format_RGB888)
        
        # Dùng kích thước của Trang 4 (Bạn có thể đổi 301, 281 nếu muốn)
        p = convert_to_Qt_format.scaled(301, 281, Qt.IgnoreAspectRatio)
        return QPixmap.fromImage(p)
    def append_to_compose_box(self, raw_code):
        print("hàm append_to_compose_box đang chạy")
        # 1. Dịch mã (ví dụ: "sac" -> "s", "aw" -> "ă", "b" -> "b")
        display_char = self.main.compose_map.get(raw_code, raw_code)

        if not display_char: # Nếu là "nothing" (rỗng) thì bỏ qua
            print(f"Nhận được mã: '{raw_code}', Bỏ qua.")
            return

        print(f"Nhận được mã: '{raw_code}', Dịch thành: '{display_char}'")

        # 2. Lấy text hiện tại và con trỏ
        cursor = self.main.uic.compose_text_edit.textCursor()
        current_text = self.main.uic.compose_text_edit.toPlainText()

        # 3. Logic ghép dấu (Đã hỗ trợ VIẾT HOA)
        # Nếu ký tự mới LÀ một dấu (s, f, r, x, j) VÀ text box không rỗng
        if display_char in self.main.vietnamese_accents and len(current_text) > 0:
            last_char_UPPER = current_text[-1] # Lấy ký tự cuối cùng (đang là HOA)

            # Tra cứu tổ hợp (phải chuyển last_char về thường để tra)
            # ví dụ: tra ('a', 's')
            combined_char_UPPER = self.main.accent_combine_map.get((last_char_UPPER.lower(), display_char))

            if combined_char_UPPER:
                # Nếu tìm thấy tổ hợp (ví dụ: 'Á')
                print(f"Ghép dấu: '{last_char_UPPER}' + '{display_char}' -> '{combined_char_UPPER}'")
                # Xóa ký tự cuối cùng (xóa 'A')
                cursor.deletePreviousChar()
                # Chèn ký tự đã ghép (chèn 'Á')
                cursor.insertText(combined_char_UPPER)
            else:
                # Nếu không ghép được (ví dụ: "B" + "s"), chỉ chèn dấu (HOA)
                print(f"Không ghép được, chèn dấu: '{display_char.upper()}'")
                cursor.insertText(display_char.upper())
        else:
            # Nếu ký tự mới là chữ cái (như "ă"), chèn chữ HOA ("Ă")
            print(f"Chèn ký tự: '{display_char.upper()}'")
            cursor.insertText(display_char.upper())