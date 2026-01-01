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
from OpenGL.arrays import vbo

import re

class OBJLoader(QThread):
    finished = pyqtSignal(list, object)  # frames, uv_data
    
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
                    print("load_json")
            
            # Tìm mesh files
            # obj_files = list(Path(self.folder_path).glob("*.obj"))
            ply_files = list(Path(self.folder_path).glob("*.ply"))
            mesh_files =  ply_files
            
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
            
            self.finished.emit(frames, uv_data)
            
        except Exception as e:
            print("error")

class OBJ3DVideoViewer(QGLWidget):
    """Widget hiển thị 3D video với VBO optimization"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.frames = []
        self.current_frame_idx = 0
        self.is_playing = False
        self.fps = 24
        
        # Camera
        self.xRot, self.yRot = 10, 0
        self.zoom = -4
        self.lastPos = None
        
        # Display
        self.wireframe_mode = False
        self.show_axes = False
        self.use_texture = False
        
        # Texture data
        self.texture_id = None
        self.uv_coords = None
        self.uv_per_face = False
        
        # VBO cache - lưu VBO cho mỗi frame
        self.vbo_cache = {}
        self.current_vbo = None
        
        self.timer = QTimer()
        self.timer.timeout.connect(self.next_frame)
        
        self.mesh_color = (0.4, 0.7, 1.0)
    
    def load_texture(self, texture_path):
        """Load texture image"""
        print("load_texture")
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
        """Load UV coordinates từ JSON cho SMPL-X"""
        try:
            if isinstance(uv_data, list):
                arr = np.array(uv_data, dtype=np.float32)
                
                if arr.ndim == 2 and arr.shape[1] == 2:
                    self.uv_coords = arr
                    print(f"✅ Loaded {len(self.uv_coords)} UV coordinates")
                elif arr.ndim == 1 and len(arr) % 2 == 0:
                    self.uv_coords = arr.reshape(-1, 2)
                    print(f"✅ Loaded {len(self.uv_coords)} UV coordinates (reshaped)")
                else:
                    print(f"⚠️ UV array shape không hợp lệ: {arr.shape}")
                    return False
                
                num_uvs = len(self.uv_coords)
                if num_uvs == 10475:
                    print(f"✅ Per-vertex UV mapping")
                    self.uv_per_face = False
                elif num_uvs == 62724:
                    print(f"✅ Per-face-vertex UV mapping (with seams)")
                    self.uv_per_face = True
                else:
                    print(f"⚠️ UV count: {num_uvs}")
                    self.uv_per_face = (num_uvs > 20000)
                
                return True
            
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
    
    def build_vbo_for_frame(self, frame_idx):
        """Build VBO cho một frame để tăng tốc rendering"""
        if frame_idx in self.vbo_cache:
            return self.vbo_cache[frame_idx]
        
        mesh = self.frames[frame_idx]
        verts = np.array(mesh.vertices, dtype=np.float32)
        faces = np.array(mesh.faces, dtype=np.int32)
        norms = np.array(mesh.vertex_normals, dtype=np.float32)
        
        # Build interleaved array: [v.x, v.y, v.z, n.x, n.y, n.z, u, v] per vertex
        vertex_data = []
        
        has_uv = self.uv_coords is not None
        
        for face_idx, face in enumerate(faces):
            for i, v_idx in enumerate(face):
                # Position
                vertex_data.extend(verts[v_idx])
                # Normal
                vertex_data.extend(norms[v_idx])
                # UV
                if has_uv:
                    if self.uv_per_face:
                        uv_idx = face_idx * 3 + i
                    else:
                        uv_idx = v_idx
                    
                    if uv_idx < len(self.uv_coords):
                        vertex_data.extend(self.uv_coords[uv_idx])
                    else:
                        vertex_data.extend([0.0, 0.0])
                else:
                    vertex_data.extend([0.0, 0.0])
        
        vertex_array = np.array(vertex_data, dtype=np.float32)
        vertex_vbo = vbo.VBO(vertex_array)
        
        self.vbo_cache[frame_idx] = {
            'vbo': vertex_vbo,
            'count': len(faces) * 3,
            'has_uv': has_uv
        }
        
        return self.vbo_cache[frame_idx]
    
    def clear_vbo_cache(self):
        """Clear VBO cache"""
        for cache_data in self.vbo_cache.values():
            if cache_data['vbo']:
                cache_data['vbo'].delete()
        self.vbo_cache.clear()
    
    def toggle_texture(self, enabled):
        self.use_texture = enabled and self.texture_id is not None
        self.update()
    
    def load_frames(self, frames):
        self.clear_vbo_cache()
        self.frames = frames
        self.current_frame_idx = 0
        self.update()
    
    def clear_frames(self):
        self.clear_vbo_cache()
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
        
        # Enable vertex arrays
        glEnableClientState(GL_VERTEX_ARRAY)
        glEnableClientState(GL_NORMAL_ARRAY)
        glEnableClientState(GL_TEXTURE_COORD_ARRAY)
        # self.load_texture(self.)
    def resizeGL(self, w, h):
        glViewport(0, 0, w, h)
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        gluPerspective(45, w / h if h != 0 else 1, 0.1, 100.0)
        glMatrixMode(GL_MODELVIEW)
    
    def paintGL(self):
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glLoadIdentity()
        
        # Camera cố định zoom - NHƯNG cho phép xoay bằng chuột
        glTranslatef(0.0, -0.5, -1.8)  
        glRotatef(180, 0, 0, 1)  # Xoay model 180° để đứng thẳng
        glRotatef(180, 0, 1, 0)  # Xoay 180° quanh trục Y để nhìn mặt trước
        glRotatef(self.xRot, 1, 0, 0)  # Xoay lên/xuống bằng chuột
        glRotatef(self.yRot, 0, 1, 0)  # Xoay trái/phải bằng chuột
        if self.show_axes:
            self.draw_axes()
        
        if self.frames and 0 <= self.current_frame_idx < len(self.frames):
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
                    glColor3f(1.0, 1.0, 1.0)
                else:
                    glDisable(GL_TEXTURE_2D)
                    glColor3fv(self.mesh_color)
            
            self.draw_mesh_vbo()

    def draw_mesh_vbo(self):
        """Vẽ mesh dùng VBO - NHANH HƠN NHIỀU!"""
        vbo_data = self.build_vbo_for_frame(self.current_frame_idx)
        
        vertex_vbo = vbo_data['vbo']
        count = vbo_data['count']
        
        vertex_vbo.bind()
        
        # Stride = 8 floats (3 pos + 3 normal + 2 uv)
        stride = 8 * 4  # 8 floats × 4 bytes
        
        glVertexPointer(3, GL_FLOAT, stride, vertex_vbo)
        glNormalPointer(GL_FLOAT, stride, vertex_vbo + 12)  # offset 3 floats
        glTexCoordPointer(2, GL_FLOAT, stride, vertex_vbo + 24)  # offset 6 floats
        
        glDrawArrays(GL_TRIANGLES, 0, count)
        
        vertex_vbo.unbind()
    
    def draw_axes(self):
        glDisable(GL_LIGHTING)
        glDisable(GL_TEXTURE_2D)
        glDisableClientState(GL_VERTEX_ARRAY)
        glDisableClientState(GL_NORMAL_ARRAY)
        glDisableClientState(GL_TEXTURE_COORD_ARRAY)
        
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
        
        glEnableClientState(GL_VERTEX_ARRAY)
        glEnableClientState(GL_NORMAL_ARRAY)
        glEnableClientState(GL_TEXTURE_COORD_ARRAY)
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
