from phiendich.core_3d import OBJ3DVideoViewer, OBJLoader
import os
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'
import os
from PyQt5.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout
class Display:
    def __init__(self, main_window, thread, trangthai):
        self.main = main_window
        self.trangthai = trangthai
        self.thread = thread
        self.viewer = OBJ3DVideoViewer()
        self.main_layout = QVBoxLayout(self.main.uic.frame)
        # self.loader = OBJLoader(self.ply_path, self.uv_map, self.texture_path)
        self.thread = {}
    def connection(self, text):
        self.root_path = "E:/install/AI/Code/Project/sign-language_app-PyQT5-main/assets/trangphiedich/3d_files"
        self.threed_files = os.listdir(self.root_path)
        if text in self.threed_files:
            self.ply_path = f"E:/install/AI/Code/Project/sign-language_app-PyQT5-main/assets/trangphiedich/3d_files/{text}"
            self.uv_map = "E:/install/AI/Code/Project/sign-language_app-PyQT5-main/assets/trangphiedich/uvmap.json"
            self.texture_path = "E:/install/AI/Code/Project/sign-language_app-PyQT5-main/assets/trangphiedich/skin2.png"
            self.thread[10] = OBJLoader(self.ply_path, self.uv_map, self.texture_path)
            self.thread[10].start()
            self.thread[10].finished.connect(self.viewon)
        else:
            print("Không có nội dung trên")
    def viewon(self, frames, uv_data):
        # Thêm viewer vào layout nếu chưa có
        if self.viewer.parent() is None:
            self.main_layout.addWidget(self.viewer, stretch=1)
            self.viewer.show()  # ⚠️ bắt buộc để Qt tạo OpenGL context

        # Nạp dữ liệu
        self.viewer.load_frames(frames)

        # Nạp UV mapping nếu có
        if uv_data:
            print("✅ Load UV thành công")
            self.viewer.load_uv_mapping(uv_data)

        # 🟩 Đảm bảo OpenGL context đang active trước khi gọi glGenTextures
        self.viewer.makeCurrent()   # <--- dòng quan trọng nhất
        ok = self.viewer.load_texture(self.texture_path)
        print("✅ Texture loaded:", ok)

        # Kích hoạt hiển thị texture
        self.viewer.toggle_texture(True)

        # Play animation
        self.viewer.play()