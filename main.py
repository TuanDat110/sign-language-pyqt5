import cv2
import os
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'
import os
import six
import sys
import numpy as np
from PyQt5 import QtGui, QtCore
from PyQt5.QtCore import  Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QApplication, QMainWindow, QMessageBox, QDialog
from Giao_dien_test import Ui_MainWindow
from PyQt5 import QtWidgets
from Sub_page_5_nckh import Ui_Form
from Chuyen_co_dau_thanh_khong_dau import ma_hoa_telex
import pygame
from Core import TextToSpeechThread, capture_video, speech_to_text, Screen3D, show_video_tra_loi_dung, Timer_4s, Screen_Letter
from page2 import PopupWindow
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.uic = Ui_MainWindow()
        self.uic.setupUi(self)
        self.uic.stackedWidget.setCurrentWidget(self.uic.page)
        self.trangthai = False
        self.object_detection = True
        self.action_recognition = False
        self.cau_hoi_hien_tai = 0
        self.TEXT = ""
        self.thread = {} #ban đầu ko có luồng nào chạy riêng 
        from kiemtra.run_model import Check_answer
        self.checker = Check_answer(self, self.thread, self.trangthai)
        from phiendich.ghepchu import Act_assembly
        self.Act = Act_assembly(self, self.thread, self.trangthai)

        # self.uic.label_10.setAlignment(QtCore.Qt.AlignCenter)
        self.uic.label_8.hide() # <-- THÊM DÒNG NÀY ĐỂ ẨN NÓ ĐI
        # === THÊM DÒNG NÀY ĐỂ CĂN GIỮA ĐỀ BÀI ===
        # self.uic.label_6.setAlignment(QtCore.Qt.AlignCenter)
        # Trong __init__ hoặc sau khi setupUi()
        self.uic.label_8.setStyleSheet("background-color: transparent; border: none;") 
        # layout = QtWidgets.QVBoxLayout(self.uic.frame)
        # layout.addWidget(self.viewer)
        # "border: none;" sẽ xóa viền (nếu có)
        # === THÊM MỚI: KHỞI TẠO PYGAME MIXER ===
        pygame.init()
        pygame.mixer.init()
        self.compose_map = {
            "aw": "Ă", "aa": "Â", "DD": "Đ", "ee": "Ê", "oo": "Ô",
            "ow": "Ơ", "uw": "Ư",
            "sac": "s", "huyen": "f", "hoi": "r", "nga": "x", "nang": "j",
            "nothing": ""
        }
        self.accent_combine_map = {
            ('a', 's'): 'Á', ('a', 'f'): 'À', ('a', 'r'): 'Ả', ('a', 'x'): 'Ã', ('a', 'j'): 'Ạ',
            ('ă', 's'): 'Ắ', ('ă', 'f'): 'Ằ', ('ă', 'r'): 'Ẳ', ('ă', 'x'): 'Ẵ', ('ă', 'j'): 'Ặ',
            ('â', 's'): 'Ấ', ('â', 'f'): 'Ầ', ('â', 'r'): 'Ẩ', ('â', 'x'): 'Ẫ', ('â', 'j'): 'Ậ',
            ('e', 's'): 'É', ('e', 'f'): 'È', ('e', 'r'): 'Ẻ', ('e', 'x'): 'Ẽ', ('e', 'j'): 'Ẹ',
            ('ê', 's'): 'Ế', ('ê', 'f'): 'Ề', ('ê', 'r'): 'Ể', ('ê', 'x'): 'Ễ', ('ê', 'j'): 'Ệ',
            ('i', 's'): 'Í', ('i', 'f'): 'Ì', ('i', 'r'): 'Ỉ', ('i', 'x'): 'Ĩ', ('i', 'j'): 'Ị',
            ('o', 's'): 'Ó', ('o', 'f'): 'Ò', ('o', 'r'): 'Ỏ', ('o', 'x'): 'Õ', ('o', 'j'): 'Ọ',
            ('ô', 's'): 'Ố', ('ô', 'f'): 'Ồ', ('ô', 'r'): 'Ổ', ('ô', 'x'): 'Ỗ', ('ô', 'j'): 'Ộ',
            ('ơ', 's'): 'Ớ', ('ơ', 'f'): 'Ờ', ('ơ', 'r'): 'Ở', ('ơ', 'x'): 'Ỡ', ('ơ', 'j'): 'Ợ',
            ('u', 's'): 'Ú', ('u', 'f'): 'Ù', ('u', 'r'): 'Ủ', ('u', 'x'): 'Ũ', ('u', 'j'): 'Ụ',
            ('ư', 's'): 'Ứ', ('ư', 'f'): 'Ừ', ('ư', 'r'): 'Ử', ('ư', 'x'): 'Ữ', ('ư', 'j'): 'Ự',
            ('y', 's'): 'Ý', ('y', 'f'): 'Ỳ', ('y', 'r'): 'Ỷ', ('y', 'x'): 'Ỹ', ('y', 'j'): 'Ỵ',
            }

        self.vietnamese_accents = ['s', 'f', 'r', 'x', 'j']

        # === THÊM MỚI: Tạo QLabel pop-up ===
        # self.popup_image_label = QtWidgets.QLabel(self.uic.page_3) # Đặt nó vào trang 3
        # Đặt vị trí và kích thước (ví dụ: giữa màn hình)
        popup_width = 200
        popup_height = 200
        page_width = self.uic.page_3.width()
        page_height = self.uic.page_3.height()
        popup_x = (page_width ) // 2
        popup_y = (page_height ) // 2 - 50 # Nhích lên 1 chút
        self.uic.label_10.hide() # Ẩn label_10 cũ đi

        # Tạo khung QTextEdit mới
        self.text_translate_input = QtWidgets.QTextEdit(self.uic.page_5)
        # Đặt nó vào đúng vị trí của label_10 cũ
        self.text_translate_input.setGeometry(self.uic.label_10.geometry())
        # Thêm dòng chữ hướng dẫn        
        self.text_translate_input.setPlaceholderText("Mời bạn nói (nhấn Micro), hoặc nhập từ muốn dịch...")
        # (Optional) Căn chỉnh style cho đẹp
        font = QtGui.QFont()
        font.setFamily("UTM Cookies") # Giữ font cũ
        font.setPointSize(16)
        self.text_translate_input.setFont(font)
        self.text_translate_input.setStyleSheet(" border-radius: 5px;")

        self.uic.btn_compose_stop.clicked.connect(self.stop_compose)
        # === SỬA KẾT NỐI NÚT START TEST CŨ ===
        self.uic.pushButton_24.clicked.connect(self.start_test)
        self.uic.pushButton_24.setCursor(Qt.PointingHandCursor) # Đổi tên hàm
        self.uic.btn_compose_static.clicked.connect(self.Act.start_compose_static)
        self.uic.btn_compose_static.setCursor(Qt.PointingHandCursor)
        self.uic.btn_compose_dynamic.clicked.connect(self.Act.start_compose_dynamic)
        self.uic.btn_compose_dynamic.setCursor(Qt.PointingHandCursor)
        self.uic.btn_compose_read.clicked.connect(self.read_composed_text)
        self.uic.btn_compose_read.setCursor(Qt.PointingHandCursor)

        # khai bao nut nhan
            #các nút chọn page chế dộ
        # self.uic.push_3d.clicked.connect(self.check_exist)
        # self.uic.push_3d.setCursor(Qt.PointingHandCursor)
        self.uic.pushButton.clicked.connect(self.page_chon_che_do)
        self.uic.pushButton.setCursor(Qt.PointingHandCursor)
        self.uic.pushButton_3.clicked.connect(self.page_hoc_chu) 
        self.uic.pushButton_3.setCursor(Qt.PointingHandCursor)
        self.uic.pushButton_4.clicked.connect(self.page_kiem_tra)
        self.uic.pushButton_4.setCursor(Qt.PointingHandCursor)
        self.uic.pushButton_5.clicked.connect(self.page_phien_dich)
        self.uic.pushButton_5.setCursor(Qt.PointingHandCursor)
        self.uic.pushButton_55.clicked.connect(self.page_phien_dich_noi_kihieu)
        self.uic.pushButton_55.setCursor(Qt.PointingHandCursor)
        self.uic.pushButton_56.clicked.connect(self.page_phien_dich_kihieu_noi)
        self.uic.pushButton_56.setCursor(Qt.PointingHandCursor)
            #các home khác nhau
        self.uic.pushButton_13.clicked.connect(self.home_from_hoc_chu) #nút home page học chữ
        self.uic.pushButton_13.setCursor(Qt.PointingHandCursor)
        self.uic.pushButton_57.clicked.connect(self.page_chon_che_do)#nút home page chọn chế độ phiên dịch
        self.uic.pushButton_57.setCursor(Qt.PointingHandCursor)
        self.uic.pushButton_54.clicked.connect(self.home_from_page_5)#nút home page chế độ phiên dịch nn nói sang nn kí hiệu
        self.uic.pushButton_54.setCursor(Qt.PointingHandCursor)
        self.uic.pushButton_58.clicked.connect(self.home_from_page_6) #Nút home của nn kí hiệu sang nói
        self.uic.pushButton_58.setCursor(Qt.PointingHandCursor)
        self.uic.pushButton_32.clicked.connect(self.stop_video_in_page_chon_che_do) #nút home page kiểm tra
        self.uic.pushButton_32.setCursor(Qt.PointingHandCursor)

        self.uic.home.clicked.connect(self.home_from_hoc_chu) #nút home page kiểm tra
        self.uic.home.setCursor(Qt.PointingHandCursor)
        self.uic.home_2.clicked.connect(self.home_from_hoc_chu) #nút home page kiểm tra
        self.uic.home_2.setCursor(Qt.PointingHandCursor)
        self.uic.home_3.clicked.connect(self.home_from_hoc_chu) #nút home page kiểm tra
        self.uic.home_3.setCursor(Qt.PointingHandCursor)
        self.uic.home_4.clicked.connect(self.home_from_hoc_chu) #nút home page kiểm tra
        self.uic.home_4.setCursor(Qt.PointingHandCursor)
        self.uic.home_5.clicked.connect(self.home_from_hoc_chu) #nút home page kiểm tra
        self.uic.home_5.setCursor(Qt.PointingHandCursor)
        self.uic.exit.clicked.connect(self.back_To_page0)
        self.uic.exit.setCursor(Qt.PointingHandCursor)


        self.uic.pushButton_52.clicked.connect(self.open_sub_page_5)  #nút thu giọng nói
        self.uic.pushButton_52.setCursor(Qt.PointingHandCursor)
        self.uic.pushButton_53.clicked.connect(self.process_and_send_text) 
        self.uic.pushButton_53.setCursor(Qt.PointingHandCursor)

        #Khai báo chữ cái
        # ==================== KHAI BÁO CÁC CHỮ CÁI ====================
        self.uic.pushButton_2.clicked.connect(lambda: self.Gui_chu('a'))
        self.uic.pushButton_33.clicked.connect(lambda: self.show_video_from_letter("ă"))
        self.uic.pushButton_41.clicked.connect(lambda: self.show_video_from_letter("â"))
        self.uic.pushButton_7.clicked.connect(lambda: self.Gui_chu("b"))
        self.uic.pushButton_8.clicked.connect(lambda: self.Gui_chu("c"))
        self.uic.pushButton_6.clicked.connect(lambda: self.Gui_chu("d"))
        self.uic.pushButton_42.clicked.connect(lambda: self.Gui_chu("đ"))
        self.uic.pushButton_9.clicked.connect(lambda: self.Gui_chu("e"))
        self.uic.pushButton_43.clicked.connect(lambda: self.show_video_from_letter("ê"))
        self.uic.pushButton_10.clicked.connect(lambda: self.Gui_chu("g"))
        self.uic.pushButton_11.clicked.connect(lambda: self.Gui_chu("h"))
        self.uic.pushButton_12.clicked.connect(lambda: self.Gui_chu("i"))
        self.uic.pushButton_15.clicked.connect(lambda: self.Gui_chu("k"))
        self.uic.pushButton_19.clicked.connect(lambda: self.Gui_chu("l"))
        self.uic.pushButton_17.clicked.connect(lambda: self.Gui_chu("m"))
        self.uic.pushButton_20.clicked.connect(lambda: self.Gui_chu("n"))
        self.uic.pushButton_18.clicked.connect(lambda: self.Gui_chu("o"))
        self.uic.pushButton_44.clicked.connect(lambda: self.show_video_from_letter("ô"))
        self.uic.pushButton_45.clicked.connect(lambda: self.show_video_from_letter("ơ"))
        self.uic.pushButton_21.clicked.connect(lambda: self.Gui_chu("p"))
        self.uic.pushButton_16.clicked.connect(lambda: self.Gui_chu("q"))
        self.uic.pushButton_14.clicked.connect(lambda: self.Gui_chu("r"))
        self.uic.pushButton_38.clicked.connect(lambda: self.Gui_chu("s"))
        self.uic.pushButton_22.clicked.connect(lambda: self.Gui_chu("t"))
        self.uic.pushButton_31.clicked.connect(lambda: self.Gui_chu("u"))
        self.uic.pushButton_46.clicked.connect(lambda: self.show_video_from_letter("ư"))
        self.uic.pushButton_28.clicked.connect(lambda: self.Gui_chu("v"))
        self.uic.pushButton_34.clicked.connect(lambda: self.Gui_chu("x"))
        self.uic.pushButton_27.clicked.connect(lambda: self.Gui_chu("y"))
        self.uic.pushButton_47.clicked.connect(lambda: self.show_video_from_letter("sac"))
        self.uic.pushButton_48.clicked.connect(lambda: self.show_video_from_letter("huyen"))
        self.uic.pushButton_49.clicked.connect(lambda: self.show_video_from_letter("hoi"))
        self.uic.pushButton_50.clicked.connect(lambda: self.show_video_from_letter("nga"))
        self.uic.pushButton_51.clicked.connect(lambda: self.show_video_from_letter("nang"))

        # ==================== KHAI BÁO CÁC CHỮ SỐ ====================
        self.uic.pushButton_36.clicked.connect(lambda: self.Gui_chu("0"))
        self.uic.pushButton_25.clicked.connect(lambda: self.Gui_chu("1"))
        self.uic.pushButton_29.clicked.connect(lambda: self.Gui_chu("2"))
        self.uic.pushButton_30.clicked.connect(lambda: self.Gui_chu("3"))
        self.uic.pushButton_23.clicked.connect(lambda: self.Gui_chu("4"))
        self.uic.pushButton_26.clicked.connect(lambda: self.Gui_chu("5"))
        self.uic.pushButton_35.clicked.connect(lambda: self.Gui_chu("6"))
        self.uic.pushButton_37.clicked.connect(lambda: self.Gui_chu("7"))
        self.uic.pushButton_40.clicked.connect(lambda: self.Gui_chu("8"))
        self.uic.pushButton_39.clicked.connect(lambda: self.Gui_chu("9"))
        # self.uic.push_3d.clicked.connect(lambda: self.Gui_chu("9"))



        #page 4
        self.uic.pushButton_24.clicked.connect(self.start_test) #mở đề kiểm tra
        self.uic.btn_compose_read.setCursor(Qt.PointingHandCursor)
        self.uic.dictionary.clicked.connect(self.open_dictionary)
        self.uic.btn_compose_read.setCursor(Qt.PointingHandCursor)
    def push3d(self):
        self.uic.openGLWidget.deleteLater()
        self.uic.openGLWidget = self.viewer
    # === THÊM HÀM MỚI NÀY VÀO MAINWINDOW ===
    def reset_kiem_tra_page(self):
        """Dừng tất cả các luồng và reset Trang 4 về trạng thái ban đầu."""
        print("Resetting Trang Kiểm tra...")
        self.trangthai = False
        # 1. Dừng tất cả các luồng đang chạy (nếu có)
        
        if 1 in self.thread and self.thread[1].is_running:
            self.thread[1].stop() # Dừng luồng Camera/AI
            print("Đã dừng luồng 1 (Camera/AI)")
        if 3 in self.thread and self.thread[3].is_running:
            self.thread[3].stop() # Dừng luồng video "Chính xác"
            print("Đã dừng luồng 3 (Video 'Chính xác')")
        if 4 in self.thread and self.thread[4].is_running:
            self.thread[4].stop() # Dừng luồng đếm giờ
            print("Đã dừng luồng 4 (Timer)")

        
        
        # 2. Reset các cờ trạng thái
        self.trangthai = False
        self.cau_hoi_hien_tai = 0
        self.object_detection = True
        self.action_recognition = False

        # 3. Xóa nội dung các label động
        self.uic.label_6.hide() # Xóa "Đề bài"
        self.uic.label_7.hide() # Xóa "Camera"
        self.uic.label_8.hide()  # Ẩn "Video chính xác"

        # 4. Reset thanh tiến độ về màu xám
        progress_labels = [
            self.uic.label_12, self.uic.label_13, self.uic.label_14,
            self.uic.label_15, self.uic.label_16, self.uic.label_17,
            self.uic.label_18, self.uic.label_19, self.uic.label_20,
            self.uic.label_21, self.uic.label_22
        ]
        for label in progress_labels:
            label.setPixmap(QPixmap("assets/Nut_T4_1.png"))
        
        print("Trang Kiểm tra đã được reset.")

    # === THÊM MỚI: Hàm để ẩn QLabel pop-up ===
    def hide_popup_image(self, event):
        """Ẩn QLabel pop-up khi nhấn chuột vào nó."""
        self.popup_image_label.hide()
    # =======================================
        
    #Hàm thông báo thoát khỏi giao diện 
    def closeEvent(self, event):
        if self.trangthai == True:
            self.stop_capture_video()
            self.trangthai = False
        reply = QMessageBox.question(self, 'Thoát chương trình', 'Bạn có chắc chắn muốn thoát chương trình không?',
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            event.accept()
            print('Thoát chương trình')
        else:
            event.ignore()
            
    # === THÊM HÀM MỚI NÀY ===
    def read_composed_text(self):
        """Lấy text từ box ghép chữ và cho luồng TTS đọc nó."""
        
        # 1. Lấy text
        text_to_read = self.uic.compose_text_edit.toPlainText()
        
        if not text_to_read:
            QMessageBox.warning(self, "Chưa có chữ", "Không có chữ nào để đọc.")
            return
            
        # 2. Kiểm tra xem có đang đọc không (tránh nhấn nhiều lần)
        if 7 in self.thread and self.thread[7].is_running:
            QMessageBox.warning(self, "Đang bận", "Đang đọc... Vui lòng chờ.")
            return

        # 3. Bắt đầu luồng đọc
        self.thread[7] = TextToSpeechThread(text_to_read, index=7)
        self.thread[7].start()
            
    # các lệnh mở page
    def page_chon_che_do(self):
        self.reset_kiem_tra_page() # Dọn dẹp luồng Trang 4 (Kiểm tra)
        self.stop_compose()        # Dọn dẹp luồng Trang 6 (Phiên dịch)
        self.uic.stackedWidget.setCurrentWidget(self.uic.page_2)
    def page_hoc_chu(self):
        self.reset_kiem_tra_page() # Dọn dẹp luồng Trang 4 (Kiểm tra)
        self.stop_compose()        # Dọn dẹp luồng Trang 6 (Phiên dịch)
        self.uic.stackedWidget.setCurrentWidget(self.uic.page_3)
    def page_kiem_tra(self):
        # self.reset_kiem_tra_page() # Dọn dẹp luồng Trang 4 (Kiểm tra)
        self.stop_compose()        # Dọn dẹp luồng Trang 6 (Phiên dịch)
        self.uic.stackedWidget.setCurrentWidget(self.uic.page_4)
    def page_phien_dich_noi_kihieu(self):
        self.reset_kiem_tra_page() # Dọn dẹp luồng Trang 4 (Kiểm tra)
        self.stop_compose()        # Dọn dẹp luồng Trang 6 (Phiên dịch)
        self.uic.stackedWidget.setCurrentWidget(self.uic.page_5)

    def page_phien_dich(self):
        self.reset_kiem_tra_page() # Dọn dẹp luồng Trang 4 (Kiểm tra)
        self.stop_compose()        # Dọn dẹp luồng Trang 6 (Phiên dịch)
        self.uic.stackedWidget.setCurrentWidget(self.uic.page_7)
    def page_phien_dich_kihieu_noi(self):
        self.reset_kiem_tra_page() # Dọn dẹp luồng Trang 4 (Kiểm tra)
        # self.stop_compose()        # Dọn dẹp luồng Trang 6 (Phiên dịch)
        self.uic.stackedWidget.setCurrentWidget(self.uic.page_6)


    # === THÊM HÀM MỚI NÀY ===
    def home_from_page_5(self):
        """Reset Trang 5 (Nói->Ký hiệu) và về Trang 7 (Menu Dịch)"""
        print("Resetting Trang 5 (Nói->Ký hiệu)...")
        
        # 1. Dừng luồng ghi âm (thread[2]) nếu nó đang chạy
        if 2 in self.thread and self.thread[2].is_running:
            self.thread[2].stop()
            self.Second_window.close() # Đóng cửa sổ phụ "đang ghi âm"
        
        # 2. Xóa text
        self.text_translate_input.clear()
        self.TEXT = "" 
        
        if 6 in self.thread and self.thread[6].is_running:
            self.thread[6].stop()
            print("đã clear")
        self.uic.screen_3d.clear()
        # self.clear_frame(self.uic.frame)
        # 3. Chuyển về Trang 7 (Menu Dịch)
        self.page_phien_dich()

    # === THÊM HÀM MỚI NÀY ===
    def home_from_page_6(self):
        """Reset Trang 6 (Ký hiệu->Nói) và về Trang 7 (Menu Dịch)"""
        print("Resetting Trang 6 (Ký hiệu->Nói)...")
        
        # 1. Gọi hàm dừng luồng camera/AI
        self.stop_compose() 
        
        # 2. Xóa text
        self.uic.compose_text_edit.clear()
        
        # 3. Chuyển về Trang 7 (Menu Dịch)
        self.page_phien_dich()
    def open_sub_page_5(self):
        # mở màn hình nhỏ hiện chữ đang ghi âm
        self.text_translate_input.clear()
        self.Second_window = QtWidgets.QMainWindow()
        self.uic1 = Ui_Form()
        self.uic1.setupUi(self.Second_window)
        self.Second_window.show()
        # chạy đa luồng, ghi âm
        self.thread[2] = speech_to_text(index=2)
        self.thread[2].start() #kích hoạt luồng 2 mở
        self.thread[2].signal_2.connect(self.show_text_from_speech) 
        so_nam="5"
        # serialcom.write(so_nam.encode())
    
    def show_text_from_speech(self, text):
        self.TEXT = text
        if self.TEXT != "":
            print(self.TEXT)
            # === SỬA Ở ĐÂY ===
            self.text_translate_input.setText(self.TEXT) # Đặt text vào khung nhập liệu
            check_text = self.text_translate_input.toPlainText()
            if check_text.strip() != "":
                self.show_video_from_text(check_text)
            # =================
            self.Second_window.close()
            if 2 in self.thread and self.thread[2].is_running:
                self.thread[2].stop()
 #===========================show video 3d ================================================
    def show_video_from_text(self, text_input):
            text_to_video = text_input
            print(f"Đoạn text được lấy từ speech là {text_to_video}")

            # --- BƯỚC 1: Dừng thread cũ (quan trọng) ---
            if 6 in self.thread:
                # Kiểm tra xem nó có đang chạy không
                if self.thread[6].isRunning():
                    self.thread[6].stop()
                # Xóa tham chiếu cũ (Optional - để sạch bộ nhớ)
                # del self.thread[6] 

            # --- BƯỚC 2: Khởi tạo và chạy thread mới ---
            self.thread[6] = Screen3D(text_to_video)
            self.thread[6].signal_6.connect(self.show_video_3d)
            self.thread[6].start()

    def show_video_from_letter(self, letter):
        letter_path = f"assets/Hoc_chu/Text/{letter}_text.png"
        letter_pxm = QPixmap(letter_path)
        self.uic.screen_letter.setPixmap(letter_pxm)
        self.uic.screen_letter.setScaledContents(True)
        print(f"Đã nhấn chữ {letter}")
        if 8 in self.thread and getattr(self.thread[8], "is_running", False):
            self.thread[8].stop()
        self.thread[8] = Screen_Letter(letter)
        self.thread[8].start()
        self.thread[8].signal_8.connect(self.show_chu_dong)
        
    def process_and_send_text(self): # Đổi tên hàm
        text_to_process = self.text_translate_input.toPlainText() 
        print(f"người dùng vừa nhập từ {text_to_process}")
        self.show_video_from_text(text_to_process)

    def stop_compose(self):
        """Dừng luồng nhận diện ghép chữ và ẩn camera."""
        print("Đã nhấn 'Xong', dừng nhận diện ghép chữ.")
        
        # 1. Đặt cờ để ngừng vẽ camera
        self.trangthai = False 
        
        # 2. Dừng luồng an toàn
        if 1 in self.thread and self.thread[1].is_running:
            self.thread[1].stop() 
            print("Đã dừng luồng 1 (Ghép chữ)")
        
        # 3. Ẩn khung camera
        self.uic.compose_camera_label.hide() 
        
    # === HÀM MỚI ĐỂ RESET TRANG HỌC CHỮ ===
    def back_To_page0(self):
        self.uic.stackedWidget.setCurrentWidget(self.uic.page)
    def home_from_hoc_chu(self):
        """Về Home và reset trang học chữ"""
        for key, t in self.thread.items():
            if getattr(t, "is_running", False):
                t.stop()
                t.wait()  # hoặc join()
        print("Tất cả thread đã dừng.")
        # 1. Ẩn QLabel pop-up nếu nó đang hiện
        if hasattr(self, 'popup_image_label'): # Kiểm tra xem đã tạo popup chưa
            self.popup_image_label.hide()
            
        # (Nếu bạn vẫn dùng label_4 cũ, hãy thêm dòng này)
        # self.uic.label_4.clear() 

        print("Trang Học chữ đã được reset.")        
        # 2. Xóa text
        self.text_translate_input.clear()
        self.TEXT = "" 
        self.uic.screen_3d.clear()
        # 3. Chuyển về Trang 7 (Menu Dịch)
        self.page_phien_dich()
        # self.clear_frame(self.uic.frame)
        # 2. Chuyển về trang chọn chế độ (Trang 2)
        self.page_chon_che_do()
    def clear_frame(self, frame):
        for i in reversed(range(frame.layout().count())):
            widget = frame.layout().itemAt(i).widget()
            if widget is not None:
                widget.setParent(None)
    #Gửi các chữ cái
    def Gui_chu(self, ky_tu):
            # --- BƯỚC 1: Dừng video thread (nếu đang chạy) ---
            # Kiểm tra xem slot số 8 có thread nào không
            if 8 in self.thread:
                # Kiểm tra xem thread đó có đang chạy không
                if self.thread[8].isRunning():
                    # Gọi hàm stop() bạn đã viết trong class Screen_Letter
                    self.thread[8].stop() 
                    # (Tùy chọn) Đợi một chút để thread dừng hẳn việc bắn tín hiệu
                    # self.thread[8].wait() 

            # --- BƯỚC 2: Hiển thị ảnh tĩnh ---
            # Lúc này thread video đã dừng, việc setPixmap sẽ an toàn và đứng yên
            letter_path = f"assets/Hoc_chu/Text/{ky_tu}_text.png"
            sign_path = f"assets/Hoc_chu/handsign/{ky_tu}_handsign.jpg"

            # Kiểm tra file tồn tại để tránh crash app (Optional nhưng nên làm)
            # if not os.path.exists(letter_path): print(f"Thiếu file: {letter_path}")
            
            letter = QPixmap(letter_path)
            sign = QPixmap(sign_path)

            self.uic.screen_letter.setPixmap(letter)
            self.uic.screen_letter.setScaledContents(True)
            
            self.uic.screen_sign.setPixmap(sign)
            self.uic.screen_sign.setScaledContents(True)
            
            print(f"Đã hiển thị ảnh tĩnh cho ký tự: {ky_tu}")
        #page 4
    def stop_capture_video(self):
        self.thread[5].stop()
        print("stop 5 ảo")
        
        
    def stop_capture_video_1(self):
        self.thread[1].stop()
        print("dừng ctri 1")

    def stop_video_in_page_chon_che_do(self):
        """Hàm này đã được sửa để gọi đúng thread[1]"""
        self.reset_kiem_tra_page()
        self.uic.stackedWidget.setCurrentWidget(self.uic.page_2)
        if self.trangthai == True:        #nếu đang bật nhận diện 
            
            # SỬA LỖI Ở ĐÂY: Gọi đúng hàm stop_capture_video_1
            self.stop_capture_video_1()   
            
            self.trangthai = False #trạng thái bật nhận diện = false
    def update_inference_time(self, time_str):
        """Hàm nhận tín hiệu thời gian từ Core.py và hiển thị lên giao diện"""
        
        # 1. Kiểm tra và tạo Label nếu chưa có (Phòng hờ)
        if not hasattr(self, 'lb_thong_so'):
            self.lb_thong_so = QtWidgets.QLabel(self)
            # Tọa độ (x, y, rộng, cao) - Bạn chỉnh x,y sao cho dễ nhìn nhất
            self.lb_thong_so.setGeometry(QtCore.QRect(30, 50, 250, 40)) 
            # Chỉnh màu chữ Vàng, nền đen mờ
            self.lb_thong_so.setStyleSheet("color: yellow; font-size: 16px; font-weight: bold; background-color: rgba(0,0,0,0.8); padding: 5px; border-radius: 5px;")
            
        # 2. Cập nhật nội dung và hiện lên
        self.lb_thong_so.setText(f"AI Speed: {time_str}")
        self.lb_thong_so.show()
        self.lb_thong_so.raise_() # Đảm bảo nổi lên trên cùng

        # 3. [MẸO] Tự động ẩn sau 2 giây (2000 ms) để gọn giao diện
        QtCore.QTimer.singleShot(2000, self.lb_thong_so.hide) 
    def start_test(self):  
        
        # === THÊM ĐOẠN CODE QUAN TRỌNG NÀY ===
        # 1. Tự động dừng bất kỳ luồng (test HOẶC compose) cũ nào
        if 1 in self.thread and self.thread[1].is_running:
            print("Phát hiện luồng 1 (cũ) vẫn đang chạy. Dừng nó...")
            
            # Dùng 1 trong 2 hàm reset để dừng luồng 1
            if self.thread[1].mode == 'test':
                 self.reset_kiem_tra_page() # Dừng luồng test
            elif self.thread[1].mode == 'compose':
                 self.stop_compose() # Dừng luồng compose
            
            # (An toàn) Đợi luồng cũ chết hẳn
            self.thread[1].wait() 
            print("Luồng cũ đã dừng. Bắt đầu luồng mới...")
        # ====================================

        self.trangthai = True
        # # === HIỆN VÀ KÉO LÊN TRÊN ===
        self.uic.label_6.show()    # <--- LỖI Ở ĐÂY (Bị comment out)
        self.uic.label_6.raise_() # <--- LỖI Ở ĐÂY
        self.uic.label_7.show()    # <--- LỖI Ở ĐÂY (Bị comment out)
        self.uic.label_7.raise_() # <--- LỖI Ở ĐÂY
        # # # =============================

        # SỬA Ở ĐÂY: Thêm mode='test'
        self.thread[1] = capture_video(index=0, mode='test')

        self.thread[1].start()
        self.thread[1].signal.connect(self.show_wedcam) 
        self.thread[1].signal_1.connect(self.phan_loai_so_tt)

        self.thread[1].signal_inference_time.connect(self.update_inference_time)

        print("đang thực hiện detection")
    def Time_count(self):
        # from kiemtra.run_model import Check_answer
        self.thread[4] = Timer_4s(index=4)
        self.thread[4].start()
        print("Time_count đã run")
        # self.checker = Check_answer(self, self.thread)
        self.thread[4].signal_4.connect(self.checker.chuyen_cau_hoi)

    def show_wedcam(self, cv_img):
        """Updates the image_label with a new opencv image"""
        if self.trangthai == True:
            qt_img = self.convert_cv_qt(cv_img) #convert lại hình sao cho phù hợp với chuẩn của pyqt5
            self.uic.label_7.setPixmap(qt_img)

    def phan_loai_so_tt(self, number_question):
        # from kiemtra.run_model import Check_answer
        # self.checker = Check_answer(self, self.thread)
        print("hàm này đã được gọi")
        print(f"number question is {number_question}")
        if number_question == 1:
            self.cau_hoi_hien_tai = 1
            self.Time_count()            
        if number_question == 2:
            self.cau_hoi_hien_tai = 2
            self.uic.label_12.setPixmap(QPixmap("assets/Nut_T4_2.png"))
            self.checker.cau_tra_loi_dung()
            self.Time_count()
        if number_question == 3:
            self.cau_hoi_hien_tai = 3
            self.uic.label_13.setPixmap(QPixmap("assets/Nut_T4_2.png"))
            self.checker.cau_tra_loi_dung()
            self.Time_count()
        if number_question == 4:
            self.cau_hoi_hien_tai = 4
            self.uic.label_14.setPixmap(QPixmap("assets/Nut_T4_2.png"))
            self.checker.cau_tra_loi_dung()
            self.Time_count()
        if number_question == 5:
            self.cau_hoi_hien_tai = 5
            self.uic.label_15.setPixmap(QPixmap("assets/Nut_T4_2.png"))
            self.checker.cau_tra_loi_dung()
            self.Time_count()
        if number_question == 6:
            self.cau_hoi_hien_tai = 6
            self.uic.label_16.setPixmap(QPixmap("assets/Nut_T4_2.png"))
            self.checker.cau_tra_loi_dung()
            self.Time_count()     
        if number_question == 7:
            self.cau_hoi_hien_tai =7
            self.uic.label_17.setPixmap(QPixmap("assets/Nut_T4_2.png"))
            self.checker.cau_tra_loi_dung()
            self.Time_count()            
        if number_question == 8:
            self.cau_hoi_hien_tai = 8
            self.uic.label_18.setPixmap(QPixmap("assets/Nut_T4_2.png"))
            self.checker.cau_tra_loi_dung()
            self.Time_count()            
        if number_question == 9:
            self.cau_hoi_hien_tai = 9
            self.uic.label_19.setPixmap(QPixmap("assets/Nut_T4_2.png"))
            self.checker.cau_tra_loi_dung()
            self.Time_count()            
        if number_question == 10:
            self.cau_hoi_hien_tai = 10
            self.uic.label_20.setPixmap(QPixmap("assets/Nut_T4_2.png"))
            self.checker.cau_tra_loi_dung()
            self.Time_count()
        if number_question == 11:
            self.cau_hoi_hien_tai = 11
            self.uic.label_21.setPixmap(QPixmap("assets/Nut_T4_2.png"))
            self.checker.cau_tra_loi_dung()
            self.Time_count()
        if number_question == 12:
            self.cau_hoi_hien_tai = 12
            self.uic.label_22.setPixmap(QPixmap("assets/Nut_T4_2.png"))
            self.checker.cau_tra_loi_dung()
            self.Time_count()

    def show_wedcam_2(self, cv_img):
        """Updates the image_label with a new opencv image"""
        qt_img = self.convert_cv_qt(cv_img) #convert lại hình sao cho phù hợp với chuẩn của pyqt5
        self.uic.label_7.setPixmap(qt_img)   
    def show_chu_dong(self, cv_img):
        qt_img = self.convert_cv_qt(cv_img) #convert lại hình sao cho phù hợp với chuẩn của pyqt5
        self.uic.screen_sign.setPixmap(qt_img)         
    def convert_cv_qt(self, cv_img):
        """Convert from an opencv image to QPixmap"""
        rgb_image = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb_image.shape
        bytes_per_line = ch * w
        convert_to_Qt_format = QtGui.QImage(rgb_image.data, w, h, bytes_per_line, QtGui.QImage.Format_RGB888)
        p = convert_to_Qt_format.scaled(301, 281, Qt.IgnoreAspectRatio)
        return QPixmap.fromImage(p)

    def convert_cv_qt_2(self, cv_img):
        """Convert from an opencv image to QPixmap"""
        rgb_image = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb_image.shape
        bytes_per_line = ch * w
        convert_to_Qt_format = QtGui.QImage(rgb_image.data, w, h, bytes_per_line, QtGui.QImage.Format_RGB888)
        p = convert_to_Qt_format.scaled(301, 281, Qt.IgnoreAspectRatio)
        return QPixmap.fromImage(p)
    
    # def show_video_2(self, cv_vid):
    #     """Updates the image_label with a new opencv image"""
    #     qt_vid = self.convert_video(cv_vid)
    #     self.uic.label_8.setPixmap(qt_vid)
    # def show_video_3(self, cv_vid):
    #     """Updates the image_label with a new opencv image"""
    #     qt_vid = self.convert_video(cv_vid)
    #     self.uic.label_8.setPixmap(qt_vid)

    def show_video_3d(self, cv_img):
        qt_img = self.convert_cv_qt_3d(cv_img)
        self.uic.screen_3d.setPixmap(qt_img)

    def convert_cv_qt_3d(self, cv_img):
        rgb_image = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb_image.shape
        bytes_per_line = ch * w
        convert_to_Qt_format = QtGui.QImage(rgb_image.data, w, h, bytes_per_line, QtGui.QImage.Format_RGB888)
        p = convert_to_Qt_format.scaled(350, 200, Qt.KeepAspectRatio)
        return QPixmap.fromImage(p)
    def open_dictionary(self):
        self.popup = PopupWindow(self)
        self.popup.show()
    def check_exist(self):
        check_text = self.text_translate_input.toPlainText()
        if check_text.strip() != "":
            self.Dis.connection(check_text)
if __name__ == "__main__":
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
    QtWidgets.QApplication.setHighDpiScaleFactorRoundingPolicy(
        QtCore.Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    main_win = MainWindow()
    main_win.show()
    sys.exit(app.exec_())