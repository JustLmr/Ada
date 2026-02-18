import cv2
import mediapipe as mp
import math
import numpy as np
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, ISimpleAudioVolume

class HandController:
    def __init__(self):
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            min_detection_confidence=0.7,
            min_tracking_confidence=0.7
        )
        self.mp_draw = mp.solutions.drawing_utils
        self.is_locked = False 
        
    def _set_spotify_volume(self, volume_level):
        try:
            sessions = AudioUtilities.GetAllSessions()
            for session in sessions:
                if session.Process and session.Process.name() == "Spotify.exe":
                    volume = session._ctl.QueryInterface(ISimpleAudioVolume)
                    volume.SetMasterVolume(volume_level, None)
                    return
        except Exception:
            pass

    def process(self, frame):
        img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.hands.process(img_rgb)
        h, w, c = frame.shape
        
        # --- UI DURUM METİNLERİ ---
        if self.is_locked:
            ui_color = (0, 0, 255) # Kırmızı
            status_text = "KILITLI"
        else:
            ui_color = (0, 255, 0) # Yeşil
            status_text = "AYAR YAPILABILIR"

        cv2.rectangle(frame, (10, 10), (350, 60), (0, 0, 0), cv2.FILLED)
        cv2.putText(frame, status_text, (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.8, ui_color, 2)

        if results.multi_hand_landmarks:
            for hand_landmarks in results.multi_hand_landmarks:
                self.mp_draw.draw_landmarks(frame, hand_landmarks, self.mp_hands.HAND_CONNECTIONS)
                
                lm_list = []
                for id, lm in enumerate(hand_landmarks.landmark):
                    cx, cy = int(lm.x * w), int(lm.y * h)
                    lm_list.append([id, cx, cy])

                if lm_list:
                    x1, y1 = lm_list[4][1], lm_list[4][2]
                    x2, y2 = lm_list[8][1], lm_list[8][2]

                    # --- PARMAK DURUMLARI ---
                    fingers = []
                    # Baş parmak (Sağ/Sol el farkı için basit kontrol)
                    if lm_list[4][0] > lm_list[3][0]: fingers.append(1)
                    else: fingers.append(0)
                    
                    # Diğer 4 parmak
                    for id in [8, 12, 16, 20]:
                        if lm_list[id][2] < lm_list[id-2][2]: fingers.append(1)
                        else: fingers.append(0)

                    # -----------------------------------------------------------
                    # HAREKETLER
                    # -----------------------------------------------------------

                    # 1. ALMAN 3'LÜSÜ -> SES FULL (%100) & KİLİTLE
                    if fingers == [1, 1, 1, 0, 0]:
                        self._set_spotify_volume(1.0)
                        self.is_locked = True
                        cv2.putText(frame, "SES FULL (100)", (10, 150), cv2.FONT_HERSHEY_PLAIN, 2, (0, 0, 255), 2)

                    # 2. SADECE BAŞ PARMAK (LIKE) -> SADECE KİLİTLE (SESİ DEĞİŞTİRME)
                    # (Baş açık, diğerleri kapalı)
                    elif fingers == [1, 0, 0, 0, 0]:
                        self.is_locked = True
                        cv2.putText(frame, "KILITLENDI", (10, 150), cv2.FONT_HERSHEY_PLAIN, 2, (0, 0, 255), 2)

                    # 3. YUMRUK -> SES SIFIR (%0) & KİLİTLE
                    elif fingers == [0, 0, 0, 0, 0]:
                        self._set_spotify_volume(0.0)
                        self.is_locked = True
                        cv2.putText(frame, "SES SIFIR (MUTE)", (10, 150), cv2.FONT_HERSHEY_PLAIN, 2, (0, 0, 255), 2)

                    # 4. 5 PARMAK -> KİLİDİ AÇ
                    elif fingers == [1, 1, 1, 1, 1]:
                        self.is_locked = False
                        cv2.putText(frame, "KILIT ACILDI", (10, 150), cv2.FONT_HERSHEY_PLAIN, 2, (0, 255, 0), 2)

                    # 5. İNCE AYAR (ÇİMDİK) -> Sadece kilit açıkken
                    elif not self.is_locked:
                        length = math.hypot(x2 - x1, y2 - y1)
                        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                        cv2.line(frame, (x1, y1), (x2, y2), (255, 0, 255), 3)
                        cv2.circle(frame, (cx, cy), 10, (255, 0, 255), cv2.FILLED)

                        min_dist = 20
                        max_dist = 130
                        vol_level = np.interp(length, [min_dist, max_dist], [0.0, 1.0])
                        vol_percent = int(vol_level * 100)

                        bar_height = int(np.interp(length, [min_dist, max_dist], [400, 150]))
                        cv2.rectangle(frame, (50, 150), (85, 400), (0, 255, 0), 3)
                        cv2.rectangle(frame, (50, bar_height), (85, 400), (0, 255, 0), cv2.FILLED)
                        cv2.putText(frame, f'%{vol_percent}', (40, 450), cv2.FONT_HERSHEY_COMPLEX, 1, (0, 255, 0), 3)

                        self._set_spotify_volume(vol_level)

        return frame

def main():
    cap = cv2.VideoCapture(0)
    controller = HandController()
    print("Spotify Kontrol Başladı. Çıkmak için 'q' tuşuna bas.")
    
    while True:
        success, img = cap.read()
        if not success: break
        img = controller.process(img)
        cv2.imshow("Spotify El Kontrol", img)
        if cv2.waitKey(1) & 0xFF == ord('q'): break
            
    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()