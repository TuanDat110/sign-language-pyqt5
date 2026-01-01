import sys
import os
import numpy as np
import trimesh
import json
from PIL import Image
from PyQt5.QtWidgets import (QApplication, QMainWindow, QVBoxLayout, QWidget, 
                            QPushButton, QHBoxLayout, QLabel, QLineEdit,
                            QSlider, QSpinBox, QProgressBar, QFileDialog, QCheckBox)
from PyQt5.QtCore import QTimer, Qt, QThread, pyqtSignal
from PyQt5.QtOpenGL import QGLWidget
from OpenGL.GL import *
from OpenGL.GLU import *
from pathlib import Path
import re


class OBJLoader(QThread):
    """Thread để load OBJ files + UV maps không block UI"""
    progress = pyqtSignal(int, int)
    finished = pyqtSignal(list, object)  # frames, uv_data
    error = pyqtSignal(str)
    
    def __init__(self, folder_path, uv_json_path=None, texture_path=None):
        super().__init__()
        self.folder_path = folder_path
        self.uv_json_path = uv_json_path
        self.texture_path = texture_path
    
    def run(self):
        try:
            frames = []
            uv_data = None
            
            # Load UV mapping nếu có
            if self.uv_json_path and os.path.exists(self.uv_json_path):
                with open(self.uv_json_path, 'r') as f:
                    uv_data = json.load(f)
            
            # Tìm mesh files
            obj_files = list(Path(self.folder_path).glob("*.obj"))
            ply_files = list(Path(self.folder_path).glob("*.ply"))
            mesh_files = obj_files + ply_files
            
            if not mesh_files:
                self.error.emit("Không tìm thấy file OBJ/PLY nào trong folder")
                return
            
            def extract_number(filename):
                numbers = re.findall(r'\d+', filename.stem)
                return int(numbers[-1]) if numbers else 0
            
            mesh_files = sorted(mesh_files, key=extract_number)
            total = len(mesh_files)
            
            for i, mesh_path in enumerate(mesh_files):
                mesh = trimesh.load(str(mesh_path), force='mesh')
                
                # Căn giữa
                center = mesh.centroid
                mesh.vertices -= center
                
                # Normalize scale
                max_extent = np.max(mesh.extents)
                if max_extent > 0:
                    mesh.vertices /= (max_extent / 2.0)
                
                # Tính normals
                if not hasattr(mesh, 'vertex_normals') or len(mesh.vertex_normals) == 0:
                    mesh.compute_vertex_normals()
                
                frames.append(mesh)
                self.progress.emit(i + 1, total)
            
            self.finished.emit(frames, uv_data)
            
        except Exception as e:
            self.error.emit(f"Lỗi khi load: {str(e)}")


class OBJ3DVideoViewer(QGLWidget):
    """Widget hiển thị 3D video với texture support"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.frames = []
        self.current_frame_idx = 0
        self.is_playing = False
        self.fps = 24
        
        # Camera
        self.xRot, self.yRot = 20, 45
        self.zoom = -4
        self.lastPos = None
        
        # Display
        self.wireframe_mode = False
        self.show_axes = True
        self.use_texture = False
        
        # Texture data
        self.texture_id = None
        self.uv_coords = None  # UV coordinates từ JSON
        self.uv_faces = None   # Face indices cho UV (nếu có)
        self.uv_per_face = False  # True nếu UV là per-face-vertex (62724 entries)
        
        self.timer = QTimer()
        self.timer.timeout.connect(self.next_frame)
        
        self.mesh_color = (0.4, 0.7, 1.0)
    
    def load_texture(self, texture_path):
        """Load texture image"""
        try:
            img = Image.open(texture_path)
            img = img.transpose(Image.FLIP_TOP_BOTTOM)
            img_data = np.array(img.convert('RGB'), dtype=np.uint8)
            
            if self.texture_id:
                glDeleteTextures([self.texture_id])
            
            self.texture_id = glGenTextures(1)
            glBindTexture(GL_TEXTURE_2D, self.texture_id)
            
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
            
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, img.width, img.height,
                        0, GL_RGB, GL_UNSIGNED_BYTE, img_data)
            
            return True
        except Exception as e:
            print(f"Lỗi load texture: {e}")
            return False
    
    def load_uv_mapping(self, uv_data):
        """
        Load UV coordinates từ JSON cho SMPL-X
        
        SMPL-X có:
        - 10,475 vertices
        - 20,908 faces
        
        UV formats:
        1. Per-vertex: 10,475 UV coords [[u,v], ...]
        2. Per-face-vertex: 62,724 UV coords (20,908 × 3) [[u,v], ...]
           -> Mỗi vertex trong mỗi face có UV riêng (cho seams)
        """
        try:
            # Case 1: Pure array [[u, v], [u, v], ...]
            if isinstance(uv_data, list):
                arr = np.array(uv_data, dtype=np.float32)
                
                # Kiểm tra shape
                if arr.ndim == 2 and arr.shape[1] == 2:
                    self.uv_coords = arr
                    print(f"✅ Loaded {len(self.uv_coords)} UV coordinates")
                elif arr.ndim == 1 and len(arr) % 2 == 0:
                    self.uv_coords = arr.reshape(-1, 2)
                    print(f"✅ Loaded {len(self.uv_coords)} UV coordinates (reshaped)")
                else:
                    print(f"⚠️ UV array shape không hợp lệ: {arr.shape}")
                    return False
                
                # Detect format
                num_uvs = len(self.uv_coords)
                if num_uvs == 10475:
                    print(f"✅ Per-vertex UV mapping (SMPL-X standard)")
                    self.uv_per_face = False
                elif num_uvs == 62724:  # 20908 faces × 3
                    print(f"✅ Per-face-vertex UV mapping (with seams)")
                    self.uv_per_face = True
                else:
                    print(f"⚠️ UV count: {num_uvs} (expected 10,475 or 62,724 for SMPL-X)")
                    # Thử detect tự động
                    self.uv_per_face = (num_uvs > 20000)
                
                return True
            
            # Case 2: Dict format (fallback)
            elif isinstance(uv_data, dict):
                if 'uv_coords' in uv_data:
                    self.uv_coords = np.array(uv_data['uv_coords'], dtype=np.float32)
                elif 'uv' in uv_data:
                    self.uv_coords = np.array(uv_data['uv'], dtype=np.float32)
                elif 'uvs' in uv_data:
                    self.uv_coords = np.array(uv_data['uvs'], dtype=np.float32)
                
                return self.uv_coords is not None
            
            return False
            
        except Exception as e:
            print(f"❌ Lỗi load UV mapping: {e}")
            return False
    
    def toggle_texture(self, enabled):
        """Bật/tắt texture"""
        self.use_texture = enabled and self.texture_id is not None
        self.update()
    
    def load_frames(self, frames):
        self.frames = frames
        self.current_frame_idx = 0
        self.update()
    
    def clear_frames(self):
        self.frames = []
        self.current_frame_idx = 0
        self.stop()
        self.update()
    
    def play(self):
        if self.frames and not self.is_playing:
            self.is_playing = True
            self.timer.start(int(1000 / self.fps))
    
    def pause(self):
        self.is_playing = False
        self.timer.stop()
    
    def stop(self):
        self.is_playing = False
        self.timer.stop()
        self.current_frame_idx = 0
        self.update()
    
    def next_frame(self):
        if self.frames:
            self.current_frame_idx = (self.current_frame_idx + 1) % len(self.frames)
            self.update()
    
    def prev_frame(self):
        if self.frames:
            self.current_frame_idx = (self.current_frame_idx - 1) % len(self.frames)
            self.update()
    
    def set_frame(self, frame_idx):
        if 0 <= frame_idx < len(self.frames):
            self.current_frame_idx = frame_idx
            self.update()
    
    def set_fps(self, fps):
        self.fps = max(1, fps)
        if self.is_playing:
            self.timer.start(int(1000 / self.fps))
    
    def toggle_wireframe(self):
        self.wireframe_mode = not self.wireframe_mode
        self.update()
    
    def reset_camera(self):
        self.xRot, self.yRot = 20, 45
        self.zoom = -4
        self.update()
    
    def initializeGL(self):
        glEnable(GL_DEPTH_TEST)
        glEnable(GL_LIGHTING)
        glEnable(GL_LIGHT0)
        glEnable(GL_COLOR_MATERIAL)
        glShadeModel(GL_SMOOTH)
        glEnable(GL_NORMALIZE)
        
        glClearColor(0.12, 0.12, 0.15, 1.0)
        
        glLightfv(GL_LIGHT0, GL_POSITION, [2.0, 2.0, 2.0, 0.0])
        glLightfv(GL_LIGHT0, GL_AMBIENT, [0.3, 0.3, 0.3, 1.0])
        glLightfv(GL_LIGHT0, GL_DIFFUSE, [0.9, 0.9, 0.9, 1.0])
        glLightfv(GL_LIGHT0, GL_SPECULAR, [0.5, 0.5, 0.5, 1.0])
        
        glMaterialfv(GL_FRONT, GL_SPECULAR, [0.3, 0.3, 0.3, 1.0])
        glMaterialf(GL_FRONT, GL_SHININESS, 20.0)
    
    def resizeGL(self, w, h):
        glViewport(0, 0, w, h)
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        gluPerspective(45, w / h if h != 0 else 1, 0.1, 100.0)
        glMatrixMode(GL_MODELVIEW)
    
    def paintGL(self):
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glLoadIdentity()
        
        glTranslatef(0.0, 0.0, self.zoom)
        glRotatef(self.xRot, 1, 0, 0)
        glRotatef(self.yRot, 0, 1, 0)
        
        if self.show_axes:
            self.draw_axes()
        
        if self.frames and 0 <= self.current_frame_idx < len(self.frames):
            mesh = self.frames[self.current_frame_idx]
            
            if self.wireframe_mode:
                glDisable(GL_LIGHTING)
                glDisable(GL_TEXTURE_2D)
                glPolygonMode(GL_FRONT_AND_BACK, GL_LINE)
                glColor3f(0.8, 0.8, 0.8)
            else:
                glEnable(GL_LIGHTING)
                glPolygonMode(GL_FRONT_AND_BACK, GL_FILL)
                
                if self.use_texture and self.texture_id:
                    glEnable(GL_TEXTURE_2D)
                    glBindTexture(GL_TEXTURE_2D, self.texture_id)
                    glColor3f(1.0, 1.0, 1.0)  # White để texture hiển thị đúng màu
                else:
                    glDisable(GL_TEXTURE_2D)
                    glColor3fv(self.mesh_color)
            
            self.draw_mesh(mesh)
    
    def draw_mesh(self, mesh):
        """Vẽ mesh với hoặc không có texture"""
        verts = np.array(mesh.vertices, dtype=np.float32)
        faces = np.array(mesh.faces, dtype=np.int32)
        norms = np.array(mesh.vertex_normals, dtype=np.float32)
        
        has_uv = self.use_texture and self.uv_coords is not None
        
        # Validation cho per-vertex UV
        if has_uv and not self.uv_per_face and len(self.uv_coords) != len(verts):
            print(f"⚠️ UV count ({len(self.uv_coords)}) != vertex count ({len(verts)})")
            has_uv = False
        
        # Validation cho per-face-vertex UV
        if has_uv and self.uv_per_face:
            expected_uv = len(faces) * 3
            if len(self.uv_coords) != expected_uv:
                print(f"⚠️ Per-face UV count ({len(self.uv_coords)}) != faces×3 ({expected_uv})")
                has_uv = False
        
        glBegin(GL_TRIANGLES)
        for face_idx, face in enumerate(faces):
            for i, v_idx in enumerate(face):
                # Normal
                glNormal3fv(norms[v_idx])
                
                # UV coordinate
                if has_uv:
                    if self.uv_per_face:
                        # Per-face-vertex: UV index = face_idx * 3 + i
                        uv_idx = face_idx * 3 + i
                        if uv_idx < len(self.uv_coords):
                            uv = self.uv_coords[uv_idx]
                            glTexCoord2f(uv[0], uv[1])
                    else:
                        # Per-vertex: UV index = vertex index
                        if v_idx < len(self.uv_coords):
                            uv = self.uv_coords[v_idx]
                            glTexCoord2f(uv[0], uv[1])
                
                # Vertex position
                glVertex3fv(verts[v_idx])
        glEnd()
    
    def draw_axes(self):
        glDisable(GL_LIGHTING)
        glDisable(GL_TEXTURE_2D)
        glLineWidth(2.0)
        glBegin(GL_LINES)
        
        glColor3f(1.0, 0.0, 0.0)
        glVertex3f(0.0, 0.0, 0.0)
        glVertex3f(1.5, 0.0, 0.0)
        
        glColor3f(0.0, 1.0, 0.0)
        glVertex3f(0.0, 0.0, 0.0)
        glVertex3f(0.0, 1.5, 0.0)
        
        glColor3f(0.0, 0.0, 1.0)
        glVertex3f(0.0, 0.0, 0.0)
        glVertex3f(0.0, 0.0, 1.5)
        
        glEnd()
        glLineWidth(1.0)
        glEnable(GL_LIGHTING)
    
    def mousePressEvent(self, event):
        self.lastPos = event.pos()
    
    def mouseMoveEvent(self, event):
        if self.lastPos:
            dx = event.x() - self.lastPos.x()
            dy = event.y() - self.lastPos.y()
            
            if event.buttons() & Qt.LeftButton:
                self.xRot += dy * 0.5
                self.yRot += dx * 0.5
                self.update()
            elif event.buttons() & Qt.RightButton:
                self.zoom += dy * 0.01
                self.update()
            
            self.lastPos = event.pos()
    
    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        self.zoom += delta / 240.0
        self.zoom = max(-20, min(-0.5, self.zoom))
        self.update()


class TextTo3DVideoApp(QMainWindow):
    """Main application với texture support"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Text to 3D Video Viewer (with UV Texture)")
        self.setGeometry(100, 100, 1400, 900)
        
        self.loader_thread = None
        self.current_folder = None
        self.uv_json_path = None
        self.texture_path = None
        
        self.init_ui()
    
    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        
        # === INPUT SECTION ===
        input_section = QHBoxLayout()
        
        input_section.addWidget(QLabel("📝 Text:"))
        
        self.text_input = QLineEdit()
        self.text_input.setPlaceholderText("Type text here...")
        self.text_input.returnPressed.connect(self.on_text_submit)
        input_section.addWidget(self.text_input, stretch=1)
        
        self.btn_submit = QPushButton("🔍 Load 3D Video")
        self.btn_submit.clicked.connect(self.on_text_submit)
        input_section.addWidget(self.btn_submit)
        
        self.btn_browse = QPushButton("📁 Browse Folder")
        self.btn_browse.clicked.connect(self.browse_folder)
        input_section.addWidget(self.btn_browse)
        
        main_layout.addLayout(input_section)
        
        # === FILE PATHS SECTION ===
        file_section = QVBoxLayout()
        
        # UV JSON
        uv_row = QHBoxLayout()
        uv_row.addWidget(QLabel("UV Map JSON:"))
        self.uv_path_label = QLabel("No file")
        self.uv_path_label.setStyleSheet("color: #888;")
        uv_row.addWidget(self.uv_path_label, stretch=1)
        self.btn_browse_uv = QPushButton("Browse UV JSON")
        self.btn_browse_uv.clicked.connect(self.browse_uv_json)
        uv_row.addWidget(self.btn_browse_uv)
        file_section.addLayout(uv_row)
        
        # Texture
        tex_row = QHBoxLayout()
        tex_row.addWidget(QLabel("Texture Image:"))
        self.tex_path_label = QLabel("No file")
        self.tex_path_label.setStyleSheet("color: #888;")
        tex_row.addWidget(self.tex_path_label, stretch=1)
        self.btn_browse_tex = QPushButton("Browse Texture")
        self.btn_browse_tex.clicked.connect(self.browse_texture)
        tex_row.addWidget(self.btn_browse_tex)
        file_section.addLayout(tex_row)
        
        main_layout.addLayout(file_section)
        
        # === VIEWER ===
        self.viewer = OBJ3DVideoViewer()
        main_layout.addWidget(self.viewer, stretch=1)
        
        # === PROGRESS ===
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        main_layout.addWidget(self.progress_bar)
        
        # === CONTROLS ===
        control_layout = QVBoxLayout()
        
        # Row 1: Transport
        row1 = QHBoxLayout()
        
        self.btn_play = QPushButton("▶️ Play")
        self.btn_play.clicked.connect(self.viewer.play)
        row1.addWidget(self.btn_play)
        
        self.btn_pause = QPushButton("⏸️ Pause")
        self.btn_pause.clicked.connect(self.viewer.pause)
        row1.addWidget(self.btn_pause)
        
        self.btn_stop = QPushButton("⏹️ Stop")
        self.btn_stop.clicked.connect(self.viewer.stop)
        row1.addWidget(self.btn_stop)
        
        row1.addWidget(QLabel("|"))
        
        self.btn_prev = QPushButton("⏮️")
        self.btn_prev.clicked.connect(self.viewer.prev_frame)
        row1.addWidget(self.btn_prev)
        
        self.btn_next = QPushButton("⏭️")
        self.btn_next.clicked.connect(self.viewer.next_frame)
        row1.addWidget(self.btn_next)
        
        row1.addWidget(QLabel("|"))
        
        self.btn_wireframe = QPushButton("🔲 Wireframe")
        self.btn_wireframe.clicked.connect(self.viewer.toggle_wireframe)
        row1.addWidget(self.btn_wireframe)
        
        # Texture toggle
        self.chk_texture = QCheckBox("🎨 Show Texture")
        self.chk_texture.stateChanged.connect(self.on_texture_toggle)
        row1.addWidget(self.chk_texture)
        
        self.btn_reset_cam = QPushButton("🎥 Reset Camera")
        self.btn_reset_cam.clicked.connect(self.viewer.reset_camera)
        row1.addWidget(self.btn_reset_cam)
        
        row1.addStretch()
        control_layout.addLayout(row1)
        
        # Row 2: Timeline
        row2 = QHBoxLayout()
        
        self.frame_label = QLabel("Frame: 0/0")
        self.frame_label.setMinimumWidth(100)
        row2.addWidget(self.frame_label)
        
        self.timeline_slider = QSlider(Qt.Horizontal)
        self.timeline_slider.valueChanged.connect(self.on_timeline_change)
        row2.addWidget(self.timeline_slider, stretch=1)
        
        control_layout.addLayout(row2)
        
        # Row 3: Settings
        row3 = QHBoxLayout()
        
        row3.addWidget(QLabel("FPS:"))
        self.fps_spinbox = QSpinBox()
        self.fps_spinbox.setRange(1, 120)
        self.fps_spinbox.setValue(24)
        self.fps_spinbox.valueChanged.connect(self.viewer.set_fps)
        row3.addWidget(self.fps_spinbox)
        
        row3.addStretch()
        
        self.status_label = QLabel("Ready - Load UV JSON and Texture to enable texturing")
        self.status_label.setStyleSheet("color: #888; font-style: italic;")
        row3.addWidget(self.status_label)
        
        control_layout.addLayout(row3)
        
        main_layout.addLayout(control_layout)
        
        # Update timer
        self.ui_timer = QTimer()
        self.ui_timer.timeout.connect(self.update_ui)
        self.ui_timer.start(100)
    
    def browse_uv_json(self):
        """Browse for UV JSON file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select UV Map JSON", "", "JSON Files (*.json)"
        )
        if file_path:
            self.uv_json_path = file_path
            self.uv_path_label.setText(os.path.basename(file_path))
            self.uv_path_label.setStyleSheet("color: #0a0;")
            
            # Load UV data
            try:
                with open(file_path, 'r') as f:
                    uv_data = json.load(f)
                if self.viewer.load_uv_mapping(uv_data):
                    self.status_label.setText("✅ UV mapping loaded")
                else:
                    self.status_label.setText("⚠️ Invalid UV JSON format")
            except Exception as e:
                self.status_label.setText(f"❌ Error loading UV: {e}")
    
    def browse_texture(self):
        """Browse for texture image"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select Texture Image", "", 
            "Images (*.png *.jpg *.jpeg *.bmp *.tga)"
        )
        if file_path:
            self.texture_path = file_path
            self.tex_path_label.setText(os.path.basename(file_path))
            self.tex_path_label.setStyleSheet("color: #0a0;")
            
            if self.viewer.load_texture(file_path):
                self.status_label.setText("✅ Texture loaded")
                self.chk_texture.setEnabled(True)
            else:
                self.status_label.setText("❌ Error loading texture")
    
    def on_texture_toggle(self, state):
        """Toggle texture on/off"""
        self.viewer.toggle_texture(state == Qt.Checked)
    
    def on_text_submit(self):
        text = self.text_input.text().strip()
        if not text:
            self.status_label.setText("⚠️ Please enter text")
            return
        
        folder_path = self.map_text_to_folder(text)
        
        if folder_path and os.path.exists(folder_path):
            self.load_obj_sequence(folder_path)
        else:
            self.status_label.setText(f"❌ No 3D video found for '{text}'")
    
    def map_text_to_folder(self, text):
        text_to_folder_map = {
            "hello": "data/hello_sequence",
            "wave": "data/wave_sequence",
            "dance": "data/dance_sequence",
        }
        return text_to_folder_map.get(text.lower())
    
    def browse_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select OBJ Sequence Folder")
        if folder:
            self.load_obj_sequence(folder)
    
    def load_obj_sequence(self, folder_path):
        self.current_folder = folder_path
        self.status_label.setText(f"⏳ Loading from {os.path.basename(folder_path)}...")
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        
        self.viewer.clear_frames()
        
        self.loader_thread = OBJLoader(folder_path, self.uv_json_path, self.texture_path)
        self.loader_thread.progress.connect(self.on_load_progress)
        self.loader_thread.finished.connect(self.on_load_finished)
        self.loader_thread.error.connect(self.on_load_error)
        self.loader_thread.start()
    
    def on_load_progress(self, current, total):
        progress = int((current / total) * 100)
        self.progress_bar.setValue(progress)
        self.status_label.setText(f"Loading... {current}/{total} frames")
    
    def on_load_finished(self, frames, uv_data):
        self.progress_bar.setVisible(False)
        self.viewer.load_frames(frames)
        
        # Load UV data nếu có và chưa load
        if uv_data is not None and self.viewer.uv_coords is None:
            self.viewer.load_uv_mapping(uv_data)
        
        self.timeline_slider.setMaximum(len(frames) - 1)
        self.timeline_slider.setValue(0)
        
        tex_status = " with texture" if self.viewer.use_texture else ""
        self.status_label.setText(f"✅ Loaded {len(frames)} frames{tex_status}")
    
    def on_load_error(self, error_msg):
        self.progress_bar.setVisible(False)
        self.status_label.setText(f"❌ {error_msg}")
    
    def on_timeline_change(self, value):
        if not self.viewer.is_playing:
            self.viewer.set_frame(value)
    
    def update_ui(self):
        if self.viewer.frames:
            total = len(self.viewer.frames)
            current = self.viewer.current_frame_idx + 1
            self.frame_label.setText(f"Frame: {current}/{total}")
            
            self.timeline_slider.blockSignals(True)
            self.timeline_slider.setValue(self.viewer.current_frame_idx)
            self.timeline_slider.blockSignals(False)


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    window = TextTo3DVideoApp()
    window.show()
    
    sys.exit(app.exec_())