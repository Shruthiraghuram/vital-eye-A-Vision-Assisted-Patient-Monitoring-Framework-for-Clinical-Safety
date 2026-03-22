import cv2
import numpy as np
from sound_alert import play_alert
from email_alert import send_email_alert

def patient_motion_monitor():
    cap = cv2.VideoCapture(0)
    
    if not cap.isOpened():
        print("Cannot open camera")
        return
        
    fgbg = cv2.createBackgroundSubtractorMOG2(history=500, varThreshold=50, detectShadows=False)

    while True:
        ret, frame = cap.read()
        if not ret:
            break
            
        frame = cv2.flip(frame, 1)
        
        # Apply background subtraction
        fgmask = fgbg.apply(frame)
        
        # Remove noise
        kernel = np.ones((5,5), np.uint8)
        fgmask = cv2.morphologyEx(fgmask, cv2.MORPH_OPEN, kernel)
        
        # Find contours of moving objects
        contours, _ = cv2.findContours(fgmask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        motion_detected = False
        
        for cnt in contours:
            if cv2.contourArea(cnt) > 2000: # Threshold for significant motion
                x, y, w, h = cv2.boundingRect(cnt)
                cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 0, 255), 2)
                motion_detected = True
        
        status_text = "Status: Monitoring..."
        color = (0, 255, 0)
        
        if motion_detected:
            status_text = "ALERT: MOVEMENT DETECTED"
            color = (0, 0, 255)
            play_alert()  # Sound alert for motion detected
            send_email_alert("MOVEMENT DETECTED", "Patient Motion Monitor",
                           "Abnormal patient movement has been detected. Please check on the patient.")
            
        cv2.putText(frame, status_text, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)
        
        cv2.imshow('VITEL EYE: Patient Motion Detection', frame)
        cv2.imshow('Motion Mask', fgmask)
        
        if cv2.waitKey(1) == ord('q'):
            break
            
    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    patient_motion_monitor()
