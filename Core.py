import cv2
import numpy as np
import os
import torch
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'
from matplotlib import pyplot as plt
import time
import os
import numpy as np
from PyQt5 import QtCore
from PyQt5.QtCore import QThread, pyqtSignal
import speech_recognition
from decimal import Decimal
from collections import deque
import pygame
from gtts import gTTS
import mediapipe as mp


from PyQt5.QtWidgets import QOpenGLWidget
from PyQt5.QtCore import Qt
from OpenGL.GL import *
from OpenGL.GLU import *
import trimesh
import numpy as np


#Object Detection 
# model_yolo = torch.hub.load('ultralytics/yolov5', 'custom', path='yolov5/best_5M_150_epochs.pt', autoshape=True, verbose=True, device=None)
from ultralytics import YOLO
# 1. Xác định thiết bị (Device) trước tiên
device = 'cuda' if torch.cuda.is_available() else 'cpu'
print(f"--- ĐANG SỬ DỤNG THIẾT BỊ: {device.upper()} ---")
if device == 'cuda':
    print(f"GPU Name: {torch.cuda.get_device_name(0)}")

# 2. Load YOLO và ép sang Device
print("Đang tải model YOLO...")
model_yolo = YOLO('model/yolo.pt')
model_yolo.to(device) # <--- QUAN TRỌNG: Ép YOLO dùng GPU
model_yolo.conf = 0.5
print("Đang Fusing model YOLO...")
model_yolo.fuse()
print("Model YOLO đã sẵn sàng trên:", model_yolo.device)

# 3. Load GRU và ép sang Device
print("Đang tải model GRU...")
model = torch.jit.load("model/gru.pt", map_location=device)
model.to(device)
model.eval()
print("Model GRU đã sẵn sàng.")

# ACTION RECOGNITION
mp_holistic = mp.solutions.holistic # Holistic model
mp_drawing = mp.solutions.drawing_utils # Drawing utilities
def mediapipe_detection(image, model):
    image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB) # COLOR CONVERSION BGR 2 RGB
    image.flags.writeable = False                  # Image is no longer writeable
    results = model.process(image)                 # Make prediction
    image.flags.writeable = True                   # Image is now writeable 
    image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR) # COLOR COVERSION RGB 2 BGR
    return image, results
def draw_landmarks(image, results):
    mp_drawing.draw_landmarks(image, results.right_hand_landmarks, mp_holistic.HAND_CONNECTIONS) # Draw right hand connections
def draw_styled_landmarks(image, results):
    # Draw right hand connections  
    mp_drawing.draw_landmarks(image, results.right_hand_landmarks, mp_holistic.HAND_CONNECTIONS, 
                             mp_drawing.DrawingSpec(color=(245,117,66), thickness=2, circle_radius=4), 
                             mp_drawing.DrawingSpec(color=(245,66,230), thickness=2, circle_radius=2)
                             )
def extract_keypoints(results):
    rh = np.array([[res.x, res.y, res.z] for res in results.right_hand_landmarks.landmark]).flatten() if results.right_hand_landmarks else np.zeros(21*3)
    return np.concatenate([rh])

# Vẽ chữ stop lên màn hình
def draw_class_on_image(label,img):
    font = cv2.FONT_HERSHEY_SIMPLEX
    bottomLeftCornerOfText = (120,200)
    fontScale = 5
    fontColor = (20,20,200)
    thichkness=8
    lineType=2
    cv2.putText(img,label,
               bottomLeftCornerOfText,
               font,
               fontScale,
               fontColor,
               thichkness,
               lineType)
    return img

#khai báo các classes
actions = np.array([  "aw","ee","ow","sac", "hoi","nang","nothing","aa","oo","uw", "nga","huyen" ])
# Danh sách tên class
class_names = ["aw","ee","ow","sac", "hoi","nang","nothing","aa","oo","uw", "nga","huyen"]
label_map = {label:num for num, label in enumerate(actions)}
import torch
import torch.nn as nn

# Load model đã trace
device = 'cuda' if torch.cuda.is_available() else 'cpu'
model = torch.jit.load("model/gru.pt", map_location=device)
model.eval()  # Đặt chế độ eval để inference

class TextToSpeechThread(QThread):
    def __init__(self, text_to_speak, index=7):
        super().__init__()
        self.index = index
        self.text_to_speak = text_to_speak
        self.is_running = True
        print(f"Khởi động luồng {self.index} (TTS) để đọc: {self.text_to_speak}")

    def run(self):
        try:
            # 1. Tạo file âm thanh từ text
            tts = gTTS(text=self.text_to_speak, lang='vi', slow=False)
            temp_file = "temp_speech.mp3"
            tts.save(temp_file)

            # 2. Phát file âm thanh bằng pygame
            pygame.mixer.music.load(temp_file)
            pygame.mixer.music.play()

            # 3. Chờ cho đến khi phát xong
            while pygame.mixer.music.get_busy() and self.is_running:
                time.sleep(0.1)

            # 4. Dọn dẹp
            pygame.mixer.music.unload() # Giải phóng file
            os.remove(temp_file) # Xóa file tạm
            print(f"Luồng {self.index} (TTS) đã phát xong.")

        except Exception as e:
            print(f"Lỗi trong luồng TTS: {e}")
        
        self.is_running = False

    def stop(self):
        self.is_running = False
        pygame.mixer.music.stop() # Dừng phát ngay lập tức
        print(f"Đang yêu cầu dừng luồng {self.index} (TTS)...")
        self.wait()




class capture_video(QThread):
    signal = pyqtSignal(np.ndarray)
    signal_1 = pyqtSignal(int)
    signal_append_text = pyqtSignal(str) # <-- THÊM TÍN HIỆU MỚI
    signal_inference_time = pyqtSignal(str) # <--- Thêm tín hiệu
    # === THAY THẾ HÀM NÀY ===
    def __init__(self, index, mode='test', sub_mode='static'):
        self.index = index
        self.mode = mode # 'test' (bài kiểm tra) hoặc 'compose' (ghép chữ)
        self.sub_mode = sub_mode # 'static' (YOLO) hoặc 'dynamic' (GRU)
        
        self.Object = True
        self.Action = False
        self.is_running = True  # Cờ điều khiển
        print(f"Bắt đầu luồng, index={self.index}, mode={self.mode}, sub_mode={self.sub_mode}")
        super(capture_video,self).__init__()

    # === THAY THẾ HÀM NÀY ===
    def run(self):
        
        # 1. Khởi tạo camera BÊN TRONG hàm run()
        cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        if not cap.isOpened():
            print("Lỗi (run): Không thể mở camera.")
            self.is_running = False # Báo lỗi và dừng
            
        if not self.is_running: # Nếu camera lỗi
            if cap and cap.isOpened():
                cap.release()
            return

        try:
            # 2. Truyền 'cap' vào các hàm con
            if self.mode == 'test':
                self.run_test(cap) # Chạy logic bài kiểm tra
            elif self.mode == 'compose':
                if self.sub_mode == 'static':
                    self.run_compose_static(cap) # Chạy logic ghép chữ Tĩnh (YOLO)
                elif self.sub_mode == 'dynamic':
                    self.run_compose_dynamic(cap) # Chạy logic ghép chữ Động (GRU)

        finally:
            # 3. Luôn giải phóng camera khi kết thúc
            if cap and cap.isOpened():
                cap.release()
            print(f"Đã giải phóng camera, luồng {self.index} kết thúc.")

    
    def run_test(self,cap):
        """Logic cho Bài Kiểm tra (code cũ của bạn)"""
        # cap = cv2.VideoCapture(0,cv2.CAP_DSHOW)
        # width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        # height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cau_hoi_ke_tiep=1
        cau_hoi_hien_tai = 0
        sequence = []
        sentence = []
        predictions = []
        threshold = 95
        count=[]
        score_numpy = 0 
        score_python =0
        noca = 0 #numbers of correct answer
        thresh_score = 50 #minimun score để xem đó là 1 nhận diện tốt 
        sentence_display = ""
        # Thông số đầu vào
        SEQUENCE_LENGTH = 30
        PREDICTION_THRESHOLD = 0.5  # Ngưỡng dự đoán 50%

        prev_frame_time = 0
        new_frame_time = 0
        
        while (self.Object == True) & (self.Action == False) and self.is_running :
            # 1. BẮT ĐẦU TÍNH FPS
            new_frame_time = time.time()

            ret, frame = cap.read()
            if not ret or not self.is_running: # Kiểm tra cờ dừng
                break

            # 2. ĐO THỜI GIAN AI (INFERENCE TIME)
            t1 = time.time() # Bấm giờ bắt đầu

            detections = model_yolo(frame[..., ::-1])

            t2 = time.time() # Bấm giờ kết thúc

            # Tính thời gian xử lý (chuyển sang milisecond cho dễ nhìn)
            infer_time_ms = (t2 - t1) * 1000
            for det in detections:  # Duyệt qua từng Result trong list
                boxes = det.boxes  # Lấy thông tin bounding box
                if len(boxes) > 0:  # Nếu có phát hiện
                        for box in boxes:
                            x1, y1, x2, y2 = map(int, box.xyxy[0])  # Lấy tọa độ
                            conf = box.conf[0].item()  # Độ tin cậy
                            clas = int(box.cls[0].item())  # Lớp
                            print(clas)
                            name = model_yolo.names[clas]  # Tên lớp
                            num_confidence = round(conf * 100)
                            if (clas == 0):
                                cv2.rectangle(frame,(x1,y1),(x2,y2), (56,87,249),5)
                                cv2.putText(frame, name, (x1+3,y1-10),cv2.FONT_HERSHEY_DUPLEX,1,(56,87,255),2)
                                cv2.putText(frame, str(num_confidence) + '%', (x1+40,y1-10),cv2.FONT_HERSHEY_SIMPLEX,1,(56,87,255),2)
                            if (clas == 1):
                                cv2.rectangle(frame,(x1,y1),(x2,y2), (75,150,238),5)
                                cv2.putText(frame, name, (x1+3,y1-10),cv2.FONT_HERSHEY_DUPLEX,1,(75,150,255),2)
                                cv2.putText(frame, str(num_confidence) + '%', (x1+40,y1-10),cv2.FONT_HERSHEY_SIMPLEX,1,(75,150,255),2)
                            if (clas == 22):
                                cv2.rectangle(frame,(x1,y1),(x2,y2), (94,211,244),5)
                                cv2.putText(frame, name, (x1+3,y1-10),cv2.FONT_HERSHEY_DUPLEX,1,(94,211,255),2)
                                cv2.putText(frame, str(num_confidence) + '%', (x1+40,y1-10),cv2.FONT_HERSHEY_SIMPLEX,1,(94,211,255),2)
                            if (clas == 5):
                                cv2.rectangle(frame,(x1,y1),(x2,y2), (40,201,150),5)
                                cv2.putText(frame, name, (x1+3,y1-10),cv2.FONT_HERSHEY_DUPLEX,1,(40,201,159),2)
                                cv2.putText(frame, str(num_confidence) + '%', (x1+40,y1-10),cv2.FONT_HERSHEY_SIMPLEX,1,(40,201,159),2)
                            if (clas == 4):
                                cv2.rectangle(frame,(x1,y1),(x2,y2), (224,217,174),5)
                                cv2.putText(frame, name, (x1+3,y1-10),cv2.FONT_HERSHEY_DUPLEX,1,(224,217,179),2)
                                cv2.putText(frame, str(num_confidence) + '%', (x1+40,y1-10),cv2.FONT_HERSHEY_SIMPLEX,1,(224,217,179),2)
                            # Câu lệnh để đọc kết quả, đọc 10 lần nếu chỉ số tin cậy 10 lần đều cùng trên 1 mức nào đó thì công nhận đó là kết quả đúng
                            if (name == "A") & (num_confidence > thresh_score) & (cau_hoi_hien_tai == 1)  :
                                noca = noca+1
                                if (noca == 10):
                                    print("ban da tra loi dung chữ B")
                                    self.signal_inference_time.emit(f"{infer_time_ms:.1f} ms")
                                    noca = 0
                                    cau_hoi_ke_tiep = 2                
                            if (name == "DD") & (num_confidence > thresh_score) & (cau_hoi_hien_tai == 2)  :
                                noca = noca+1
                                if (noca == 10):
                                    print("ban da tra loi dung chữ đ")
                                    self.signal_inference_time.emit(f"{infer_time_ms:.1f} ms")
                                    noca = 0
                                    cau_hoi_ke_tiep = 3    
                            if (name == "A") & (num_confidence > thresh_score) & (cau_hoi_hien_tai == 3)  :
                                noca = noca+1
                                if (noca == 10):
                                    print("ban da tra loi dung chữ A")
                                    self.signal_inference_time.emit(f"{infer_time_ms:.1f} ms")
                                    noca = 0
                                    cau_hoi_ke_tiep = 4    
                            if (name == "E") & (num_confidence > thresh_score) & (cau_hoi_hien_tai == 4)  :
                                noca = noca+1
                                if (noca == 10):
                                    print("ban da tra loi dung chữ E")
                                    self.signal_inference_time.emit(f"{infer_time_ms:.1f} ms")
                                    noca = 0
                                    cau_hoi_ke_tiep = 5    
                            if (name == "Y") & (num_confidence > thresh_score) & (cau_hoi_hien_tai == 5)  :
                                noca = noca+1
                                if (noca == 2):
                                    print("ban da tra loi dung chữ Y")
                                    self.signal_inference_time.emit(f"{infer_time_ms:.1f} ms")
                                    noca = 0
                                    cau_hoi_ke_tiep = 6
                                    self.Action = True
                                    self.Object = False    
            if ret:

                # 4. TÍNH VÀ HIỆN FPS (Hiện liên tục trên khung hình)
                fps = 1 / (new_frame_time - prev_frame_time)
                prev_frame_time = new_frame_time
                
                # Vẽ FPS lên góc video (Màu xanh lá)
                cv2.putText(frame, f"FPS: {int(fps)}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 
                            1, (0, 255, 0), 2, cv2.LINE_AA)
                self.signal.emit(frame)
            if cau_hoi_ke_tiep != cau_hoi_hien_tai :
                cau_hoi_hien_tai = cau_hoi_ke_tiep
                print("Bạn đã trả lời đúng")
                print(f"câu hỏi hiện tại là show_video_tra_loi_dung{cau_hoi_hien_tai}")
                self.signal_1.emit(cau_hoi_hien_tai)
            #print('fps', 1/(time.time()-t))
            if cv2.waitKey(1) & 0xFF == ord('q'):
                self.is_running = False # Chỉ cần set cờ
                break
        
        while (self.Object == False) & (self.Action == True) and self.is_running :
            
            prev_frame_time_action = 0
            new_frame_time_action = 0


            frames_queue = deque(maxlen=SEQUENCE_LENGTH)
            state = "start"
            start_time = time.time()
            predicted_class = ""
            prediction_score = 0.0
            with mp_holistic.Holistic(min_detection_confidence=0.5, min_tracking_confidence=0.5) as holistic:
                while cap.isOpened() and self.is_running:

                    new_frame_time_action = time.time()

                    ret, frame = cap.read()
                    if not ret or not self.is_running: # Kiểm tra cờ dừng
                        break
                    

                    current_time = time.time()

                    if state == "start":
                        # 🟢 Hiển thị thông báo thu thập trong 2 giây
                        if current_time - start_time < 2:
                            cv2.putText(frame, "STARTING COLLECTION", (50, 100),
                                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 3, cv2.LINE_AA)
                        else:
                            state = "collect"
                            frames_queue.clear()  # Xóa dữ liệu cũ

                    elif state == "collect":
                        # 🟡 Thu thập SEQUENCE_LENGTH frames
                    
                        frame, results = mediapipe_detection(frame, holistic)

                        # Draw landmarks
                        draw_styled_landmarks(frame, results)

                        # 2. Prediction logic
                        keypoints = extract_keypoints(results)
                        frames_queue.append(keypoints)
                        # count.append(keypoints)
                        # frames_queue.append(frame_resized)

                        cv2.putText(frame, f"Collecting: {len(frames_queue)}/{SEQUENCE_LENGTH}", (30, 50),
                                    cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 0, 0), 2, cv2.LINE_AA)

                        if len(frames_queue) == SEQUENCE_LENGTH:
                            state = "predict"

                    elif state == "predict":

                        t1 = time.time()  # ⏱ START inference
                        # 🔴 Dự đoán
                        sequence_tensor = np.expand_dims(frames_queue, axis=0)  # Thêm chiều batch
                        sequence_tensor = torch.tensor(sequence_tensor, dtype=torch.float32).to(device)
                        with torch.no_grad():
                # Dự đoán
                                    res_tensor = model(sequence_tensor)  # Gọi mô hình trực tiếp
                                    res = torch.softmax(res_tensor[0], dim=-1).cpu().numpy()  # Chuyển logits thành xác suất
                                    predicted_index = np.argmax(res)
                                    prediction_score = res[predicted_index]
                                    print(prediction_score)
                        t2 = time.time()  # ⏱ END inference  

                        action_infer_time_ms = (t2 - t1) * 1000

                        if prediction_score >= PREDICTION_THRESHOLD:
                            if (actions[np.argmax(res)] == "aw") & (cau_hoi_hien_tai == 6):
                                predicted_class = class_names[predicted_index] if predicted_index < len(class_names) else "Không xác định"
                                self.signal_inference_time.emit(f"{action_infer_time_ms:.1f} ms")
                                cau_hoi_ke_tiep= 7
                                
                            if (actions[np.argmax(res)] == "ee") & (cau_hoi_hien_tai == 7):
                                predicted_class = class_names[predicted_index] if predicted_index < len(class_names) else "Không xác định"
                                self.signal_inference_time.emit(f"{action_infer_time_ms:.1f} ms")
                                cau_hoi_ke_tiep= 8

                            if (actions[np.argmax(res)] == "ow") & (cau_hoi_hien_tai == 8):
                                predicted_class = class_names[predicted_index] if predicted_index < len(class_names) else "Không xác định"
                                self.signal_inference_time.emit(f"{action_infer_time_ms:.1f} ms")
                                cau_hoi_ke_tiep= 9

                            if (actions[np.argmax(res)] == "sac") & (cau_hoi_hien_tai == 9):
                                predicted_class = class_names[predicted_index] if predicted_index < len(class_names) else "Không xác định"
                                self.signal_inference_time.emit(f"{action_infer_time_ms:.1f} ms")
                                cau_hoi_ke_tiep= 10

                            if (actions[np.argmax(res)] == "hoi") & (cau_hoi_hien_tai == 10):
                                predicted_class = class_names[predicted_index] if predicted_index < len(class_names) else "Không xác định"
                                self.signal_inference_time.emit(f"{action_infer_time_ms:.1f} ms")
                                cau_hoi_ke_tiep= 11

                            if (actions[np.argmax(res)] == "nang") & (cau_hoi_hien_tai == 11):
                                predicted_class = class_names[predicted_index] if predicted_index < len(class_names) else "Không xác định"
                                self.signal_inference_time.emit(f"{action_infer_time_ms:.1f} ms")
                                cau_hoi_ke_tiep= 12
                            else:
                                predicted_class = class_names[predicted_index]
                            

                        start_time = current_time  # Cập nhật thời gian để hiển thị kết quả
                        state = "show_result"

                    elif state == "show_result":
                        # 🟠 Hiển thị kết quả trong 2 giây nếu độ tin cậy >= ngưỡng
                        if prediction_score >= PREDICTION_THRESHOLD:
                            cv2.putText(frame, f"Class: {predicted_class}", (30, 50),
                                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2, cv2.LINE_AA)
                            cv2.putText(frame, f"Score: {round(Decimal(prediction_score * 100), 2)}%", (30, 100),
                                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2, cv2.LINE_AA)
                        else:
                            cv2.putText(frame, "Prediction confidence below threshold", (30, 50),
                                        cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2, cv2.LINE_AA)

                        if current_time - start_time >= 2:
                            state = "start"  # Quay lại thu thập
                    if ret:
                        
                        fps_action = 1 / (new_frame_time_action - prev_frame_time_action + 1e-8)
                        prev_frame_time_action = new_frame_time_action

                        cv2.putText(frame, f"FPS: {int(fps_action)}",
                                    (400, 30), cv2.FONT_HERSHEY_SIMPLEX,
                                    1, (255, 255, 0), 2, cv2.LINE_AA)

                        

                        self.signal.emit(frame)
                    if cau_hoi_ke_tiep != cau_hoi_hien_tai :
                        cau_hoi_hien_tai = cau_hoi_ke_tiep
                        self.signal_1.emit(cau_hoi_hien_tai)

                    if cv2.waitKey(1) & 0xFF == ord('q'):
                        self.is_running = False # Chỉ cần set cờ
                        break

    def run_compose_static(self, cap):
        """Logic Ghép chữ Tĩnh (YOLO) - Chạy liên tục"""
        noca = 0
        thresh_score = 50
        last_sent_name = "" # Chữ cái vừa gửi
        
        while self.is_running: # Vòng lặp chính
            ret, frame = cap.read()
            if not ret or not self.is_running:
                break
            
            detections = model_yolo(frame[..., ::-1])
            # .plot() tự động vẽ Bounding Box, Class, và Score
            frame_with_boxes = detections[0].plot() 
            # =====================================
            detected_name = ""
            boxes = detections[0].boxes
            if len(boxes) > 0:
                    best_box = max(boxes, key=lambda b: b.conf[0].item())
                    conf = best_box.conf[0].item() * 100
                    if conf > thresh_score:
                        detected_name = model_yolo.names[int(best_box.cls[0].item())]
                        # ... (Bạn có thể thêm code vẽ vời vào đây) ...
                    
            
            # Logic gửi (gửi nếu thấy ký hiệu mới trong 10 frame)
            if detected_name and detected_name != last_sent_name:
                noca += 1
                if noca >= 10: 
                    print(f"Gửi ký hiệu tĩnh: {detected_name}")
                    self.signal_append_text.emit(detected_name)
                    last_sent_name = detected_name 
                    noca = 0 
            elif not detected_name:
                last_sent_name = "" # Reset nếu không thấy gì
                noca = 0

            if ret:
                self.signal.emit(frame_with_boxes) # Gửi frame camera về

    def run_compose_dynamic(self, cap):
        """Logic Ghép chữ Động (GRU) - Chạy liên tục"""
        SEQUENCE_LENGTH = 30
        PREDICTION_THRESHOLD = 0.5
        frames_queue = deque(maxlen=SEQUENCE_LENGTH)
        state = "start"
        start_time = time.time()
        
        with mp_holistic.Holistic(min_detection_confidence=0.5, min_tracking_confidence=0.5) as holistic:
            while self.is_running: # Vòng lặp chính
                ret, frame = cap.read()
                if not ret or not self.is_running:
                    break
                
                current_time = time.time()
                
                if state == "start":
                    if current_time - start_time < 2:
                        cv2.putText(frame, "STARTING...", (50, 100), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 3, cv2.LINE_AA)
                    else:
                        state = "collect"
                        frames_queue.clear()
                
                elif state == "collect":
                    frame, results = mediapipe_detection(frame, holistic)
                    draw_styled_landmarks(frame, results)
                    keypoints = extract_keypoints(results)
                    frames_queue.append(keypoints)
                    cv2.putText(frame, f"Collecting: {len(frames_queue)}/{SEQUENCE_LENGTH}", (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 0, 0), 2, cv2.LINE_AA)
                    
                    if len(frames_queue) == SEQUENCE_LENGTH:
                        state = "predict"
                
                elif state == "predict":
                    # ... (Code dự đoán GRU của bạn) ...
                    sequence_tensor = np.expand_dims(frames_queue, axis=0)
                    sequence_tensor = torch.tensor(sequence_tensor, dtype=torch.float32).to(device)
                    
                    
                    with torch.no_grad():
                        res_tensor = model(sequence_tensor)
                        res = torch.softmax(res_tensor[0], dim=-1).cpu().numpy()
                        prediction_score = np.max(res)
                        
                        if prediction_score >= PREDICTION_THRESHOLD:
                            detected_action = actions[np.argmax(res)]
                            if detected_action != "nothing": # Không gửi "nothing"
                                print(f"Gửi hành động: {detected_action}")
                                self.signal_append_text.emit(detected_action)
                        
                    # === SỬA Ở ĐÂY ===
                    state = "start" # Tự động quay lại trạng thái "start"
                    start_time = time.time() # Reset timer để chờ 2 giây
                    # KHÔNG DÙNG break
                
                if ret:
                    self.signal.emit(frame) # Gửi frame camera về
    def stop(self):
        self.is_running = False
        #self.wait()
        print(f"Đang yêu cầu dừng luồng {self.index}...")
        self.wait() # 2. Chờ cho đến khi hàm 'run' kết thúc hẳn
        print("stop object detection", self.index)
        print(f"Đã dừng luồng {self.index}.")

class speech_to_text(QThread):
    signal_2 = pyqtSignal(str)
    def __init__(self, index):
        self.index = index
        self.is_running = True # <-- Thêm cờ
        print("start record", self.index)
        super().__init__()

    def run(self):
        robot_ear = speech_recognition.Recognizer()
        with speech_recognition.Microphone() as mic:
            print("Robot: Tôi đang lắng nghe bạn")
            audio = robot_ear.record(mic, duration=3)
        try:
            you = robot_ear.recognize_google(audio, language="vi")
        except:
            you = ""

        self.signal_2.emit(you) #gửi kết quả thu được về 

    def stop(self):
        self.is_running = False # <-- Thêm cờ
        print("stop record", self.index)
        # self.terminate()
        self.wait()

class Screen3D(QThread):
    signal_6 = pyqtSignal(np.ndarray)

    def __init__(self, video_name):
        self.video_name = video_name
        self.is_running = True 
        super().__init__()

    def run(self):
        # Dùng os.path.join để nối đường dẫn chuẩn xác trên mọi hệ điều hành
        self.root_path = "assets/trangphiedich/3d_videos"
        self.path = os.path.join(self.root_path, f"{self.video_name}.mp4")

        # Kiểm tra file tồn tại trực tiếp (nhanh hơn là listdir cả thư mục)
        if os.path.exists(self.path):
            print(f"Path của đoạn text là: {self.path}")
            cap = cv2.VideoCapture(self.path)
            
            while self.is_running:
                ret, cv_vid = cap.read()
                
                # --- LOGIC MỚI: Xử lý khi hết video ---
                if not ret:
                    # 1. Tua về frame 0
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    # 2. Đọc frame 0
                    ret_first, frame_first = cap.read()
                    # 3. Gửi hiển thị frame 0
                    if ret_first:
                        self.signal_6.emit(frame_first)
                    # 4. Thoát
                    break
                # --------------------------------------

                self.signal_6.emit(cv_vid)
                time.sleep(0.03)  # ~30 FPS
            
            cap.release()
        else:
            print(f"Không tìm thấy video: {self.path}")
            print("Không có trong từ điển")

    def stop(self):
        self.is_running = False
        self.wait()
class Screen_Letter(QThread):
    signal_8 = pyqtSignal(np.ndarray)

    def __init__(self, letter):
        self.letter = letter
        self.is_running = True 
        super().__init__()

    def run(self):
        self.root_path = "assets/Hoc_chu/3d_videos"
        
        # Kiểm tra file tồn tại (Dùng os.path.join sẽ an toàn hơn f-string thủ công)
        video_full_path = os.path.join(self.root_path, f"{self.letter}.mp4")

        if os.path.exists(video_full_path):
            print(f"Path của đoạn text là: {video_full_path}")
            cap = cv2.VideoCapture(video_full_path)
            
            while self.is_running:
                ret, cv_vid = cap.read()
                
                # --- PHẦN CHỈNH SỬA: Xử lý khi hết video ---
                if not ret:
                    # 1. Tua video về vị trí 0 (frame đầu tiên)
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    
                    # 2. Đọc lại frame đầu tiên đó
                    ret_first, frame_first = cap.read()
                    
                    # 3. Gửi frame đầu tiên lên màn hình để hiển thị
                    if ret_first:
                        self.signal_8.emit(frame_first)
                    
                    # 4. Thoát vòng lặp
                    break 
                # -------------------------------------------

                self.signal_8.emit(cv_vid)
                time.sleep(0.03)  # ~30 FPS
            
            cap.release()
        else:
            print(f"Không tìm thấy video: {video_full_path}")

    def stop(self):
        self.is_running = False
        self.wait() # Đợi thread kết thúc an toàn


class show_video_tra_loi_dung(QThread):
    signal_3 = pyqtSignal(np.ndarray)
    def __init__(self, index):
        self.index = index
        self.is_running = True
        print("start post video", self.index)
        super().__init__()


    def run(self):
        cap = cv2.VideoCapture("assets/trangkiemtra/no_background.mp4")  # 'D:/8.Record video/My Video.mp4'
        while self.is_running: # <-- Sửa vòng lặp
            ret, cv_vid = cap.read()
            if not ret:
                break
            self.signal_3.emit(cv_vid)
            print("Emit frame!")
            time.sleep(0.03)  # ~30 FPS
        cap.release()
    def stop(self):
        self.is_running = False # <-- Sửa
        print("stop post video", self.index)
        # self.terminate()
        self.wait()


class Timer_4s(QtCore.QThread):
    signal_4 = pyqtSignal(int)

    def __init__(self, index=0):
        self.index = index
        self.is_running = True
        super().__init__()
    

    def run(self):
        print('Starting thread...', self.index)
        counter = 0
        while self.is_running:
            counter += 1
            time.sleep(1)
            if counter == 1:
                number_signal= 111 #chưa đếm
                print("Emitting:", number_signal)
                print("Thread object:", self)
                self.signal_4.emit(number_signal)
                print("oke")
            if counter == 4:
                number_signal = 11 #11 là đếm xong
                self.signal_4.emit(number_signal)
                print(counter)
            if counter == 7:
                number_signal = 123 #chưa đếm
                self.signal_4.emit(number_signal)
                print(counter)
            if counter == 9:
                number_signal = 125 #chưa đếm
                self.signal_4.emit(number_signal)
                print(counter)

    def stop(self):
        self.is_running = False # <-- Sửa
        print('Stopping thread counter', self.index)
        # self.terminate()
        self.wait()