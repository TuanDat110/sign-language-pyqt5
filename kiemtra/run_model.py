import cv2
import numpy as np
import os
import torch
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'
from matplotlib import pyplot as plt
import time
import numpy as np

from PyQt5 import QtGui, QtCore

from PyQt5.QtCore import QThread, pyqtSignal, Qt, QTimer

from PyQt5.QtGui import QPixmap,QImage

from PyQt5.QtWidgets import QApplication, QMainWindow,QFileDialog, QMessageBox
from decimal import Decimal
from collections import deque

from gtts import gTTS
import mediapipe as mp


from PyQt5.QtCore import Qt
from OpenGL.GL import *
from OpenGL.GLU import *
import trimesh
import numpy as np
from Core import show_video_tra_loi_dung
import sys
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
class Check_answer():
    def __init__(self, MainWindow, thread, trangthai):
        self.trangthai = trangthai
        self.main = MainWindow
        self.thread = thread
    def cau_tra_loi_dung(self):
        print("hiện video trả lời đúng")
        # === THÊM 2 DÒNG NÀY ===
        self.main.uic.label_8.show()   # 1. Hiện label
        self.main.uic.label_8.raise_() # 2. Đưa nó lên trên cùng
        # ======================
        
        self.thread[3] = show_video_tra_loi_dung(index=3)
        self.thread[3].start()
        self.thread[3].signal_3.connect(self.show_video)

        # === THÊM MỚI: Hẹn giờ 1 giây (1000ms) để ẩn video ===
        QTimer.singleShot(1000, self.hide_correct_video)

    def hide_correct_video(self):
        """Tự động ẩn video 'Chính xác' và dừng luồng của nó."""
        # Kiểm tra xem luồng 3 có đang chạy không
        if 3 in self.thread and self.thread[3].isRunning():
            self.thread[3].stop() # Dừng luồng video
        self.main.uic.label_8.hide()   # Ẩn label

    def chuyen_cau_hoi(self, number_signal):
        def handler(self, val):
            print("Handler called with:", val)
        if (number_signal == 111) & (self.main.cau_hoi_hien_tai == 1) :            
            self.main.uic.label_6.setPixmap(QPixmap("assets/a.png"))
            self.main.uic.frame1.raise_()
            self.thread[4].stop()
            
            
        elif (number_signal == 111):
            self.main.uic.label_6.clear()
        if (number_signal == 11) & (self.main.cau_hoi_hien_tai == 2):            
            self.main.uic.label_6.setPixmap(QPixmap("assets/đ.png"))
            self.thread[4].stop()
            self.thread[3].stop()
            
        if (number_signal == 11) & (self.main.cau_hoi_hien_tai == 3):            
            self.main.uic.label_6.setPixmap(QPixmap("assets/a_2.png"))
            self.thread[4].stop()
            self.thread[3].stop()
            
        if (number_signal == 11) & (self.main.cau_hoi_hien_tai == 4):            
            self.main.uic.label_6.setPixmap(QPixmap("assets/e.png"))
            self.thread[4].stop()
            self.thread[3].stop()
            
        if (number_signal == 11) & (self.main.cau_hoi_hien_tai == 5):            
            self.main.uic.label_6.setPixmap(QPixmap("assets/y.png"))
            self.thread[4].stop()
            self.thread[3].stop()
            
        if (number_signal == 11) & (self.main.cau_hoi_hien_tai == 6):        
            self.main.uic.label_6.setPixmap(QPixmap("assets/ă.png"))
            print("ă")
            self.thread[3].stop()
            
            #self.stop_capture_video_1() 

        #if (number_signal == 125) & (self.main.cau_hoi_hien_tai == 6):
            print("đã làm được bước này")   
            self.thread[4].stop()            
            print("đang thực hiện recognition")

        if (number_signal == 11) & (self.main.cau_hoi_hien_tai == 7):            
            self.main.uic.label_6.setPixmap(QPixmap("assets/ê.png"))
            print("ê")
            self.thread[4].stop()
            
        if (number_signal == 11) & (self.main.cau_hoi_hien_tai == 8):            
            self.main.uic.label_6.setPixmap(QPixmap("assets/ơ.png"))
            print("ơ")
            self.thread[4].stop()
            
        if (number_signal == 11) & (self.main.cau_hoi_hien_tai == 9):            
            self.main.uic.label_6.setPixmap(QPixmap("assets/dau sac.png"))
            print("sắc")
            self.thread[4].stop()
            
        if (number_signal == 11) & (self.main.cau_hoi_hien_tai == 10):            
            self.main.uic.label_6.setPixmap(QPixmap("assets/dau hoi.png"))
            print("hỏi")
            self.thread[4].stop() 
            
        if (number_signal == 11) & (self.main.cau_hoi_hien_tai == 11):            
            self.main.uic.label_6.setPixmap(QPixmap("assets/dau nang.png"))
            print("nặng")
            self.thread[4].stop() 
            
        if (number_signal == 11) & (self.main.cau_hoi_hien_tai == 12):            
            self.main.uic.label_6.clear()
            

            # Dừng timer (vì đã xong) và video "Chính xác" của câu 12
            self.thread[4].stop()
            if 3 in self.thread and self.thread[3].isRunning():
                self.thread[3].stop()
            
            # Tạo và hiển thị QMessageBox
            msgBox = QMessageBox(self.main)
            msgBox.setWindowTitle("Hoàn thành")
            msgBox.setText("Kết thúc kiểm tra!")
            msgBox.setIcon(QMessageBox.Information)
            # Thêm nút OK và Tắt (Close/Cancel)
            msgBox.setStandardButtons(QMessageBox.Ok | QMessageBox.Close)
            msgBox.setDefaultButton(QMessageBox.Ok)
            # Chạy hộp thoại và chờ kết quả
            reply = msgBox.exec_()
            # Nếu người dùng nhấn OK, gọi hàm reset
            if reply == QMessageBox.Ok:
               self.main.reset_kiem_tra_page()     

            print("kết thúc kiểm tra")
             
            self.trangthai = False
    def show_video(self, cv_vid):
        """Updates the image_label with a new opencv image"""
        print("hiện ra video")
        qt_vid = self.convert_video(cv_vid)
        self.main.uic.label_8.setPixmap(qt_vid)
    def convert_video(self, cv_vid):
        """Convert from an opencv image to QPixmap"""
        rgb_image = cv2.cvtColor(cv_vid, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb_image.shape
        bytes_per_line = ch * w
        convert_to_Qt_format = QtGui.QImage(rgb_image.data, w, h, bytes_per_line, QtGui.QImage.Format_RGB888)
        p = convert_to_Qt_format.scaled(451, 261, Qt.KeepAspectRatio)
        return QPixmap.fromImage(p)