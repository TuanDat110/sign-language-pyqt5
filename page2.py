from PyQt5.QtWidgets import QApplication, QMainWindow, QMessageBox, QDialog
from dictionary import Ui_Dialog
class PopupWindow(QDialog):
    def __init__(self, main_window):
        super().__init__()
        self.ui = Ui_Dialog()
        self.ui.setupUi(self)
        self.main = main_window
        self.ui.token1.clicked.connect(lambda: self.paste_text('ăn'))
        self.ui.token2.clicked.connect(lambda: self.paste_text("mẹ"))
        self.ui.token3.clicked.connect(lambda: self.paste_text("bố"))
        self.ui.token4.clicked.connect(lambda: self.paste_text('buồn'))
        self.ui.token5.clicked.connect(lambda: self.paste_text('vui'))
        self.ui.token6.clicked.connect(lambda: self.paste_text('chạy'))
        self.ui.token7.clicked.connect(lambda: self.paste_text("cười"))
        self.ui.token8.clicked.connect(lambda: self.paste_text("lạnh"))
        self.ui.token9.clicked.connect(lambda: self.paste_text('ngồi'))
        self.ui.token10.clicked.connect(lambda: self.paste_text('ngủ'))
        self.ui.token11.clicked.connect(lambda: self.paste_text('nói'))
    def paste_text(self, text):
        self.main.text_translate_input.setText(text) 
        self.close()



