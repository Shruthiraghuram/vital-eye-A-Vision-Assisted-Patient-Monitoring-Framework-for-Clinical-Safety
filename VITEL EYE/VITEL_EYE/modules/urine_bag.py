import cv2
import numpy as np
from sound_alert import play_alert
from email_alert import send_email_alert

def urine_bag_monitor():
    cap = cv2.VideoCapture(0)
    
    if not cap.isOpened():
        print("Cannot open camera")
        return

    # Detect YELLOW color
    # H: 20-40, S: 100-255, V: 100-255 (Yellow/Amber)
    lower_yellow = np.array([20, 100, 100])
    upper_yellow = np.array([40, 255, 255])

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame = cv2.flip(frame, 1)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        mask = cv2.inRange(hsv, lower_yellow, upper_yellow)
        kernel = np.ones((5,5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

        contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        
        max_area = 0
        best_cnt = None

        if contours:
            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area > max_area:
                    max_area = area
                    best_cnt = cnt
            
            if best_cnt is not None and max_area > 500:
                x, y, w, h = cv2.boundingRect(best_cnt)
                cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 255), 2)
                
                # Estimate volume (simplified as pixel area for demo)
                volume_est = max_area / 100  # Arbitrary scale
                
                cv2.putText(frame, f"Urine Vol: {int(volume_est)} units", (x, y-10), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2)
                
                if volume_est > 80: # Threshold
                    cv2.putText(frame, "ALERT: GOING TO OVERFLOW", (20, 100),
                                cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3)
                    play_alert()  # Sound alert for overflow warning
                    send_email_alert("URINE BAG OVERFLOW WARNING", "Urine Bag Monitor",
                                   f"Urine bag is nearing capacity: {int(volume_est)} units. Emptying required.")

        cv2.imshow('VITEL EYE: Urine Bag Monitor (Yellow Detection)', frame)
        
        if cv2.waitKey(1) == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    urine_bag_monitor()
