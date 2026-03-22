import cv2
import numpy as np
import time
from sound_alert import play_alert
from email_alert import send_email_alert

def iv_fluid_monitor():
    cap = cv2.VideoCapture(0)
    
    if not cap.isOpened():
        print("Cannot open camera")
        return

    # default to detecting BLUE fluid (simulation)
    # H: 100-130, S: 50-255, V: 50-255 (Blue-ish)
    lower_blue = np.array([100, 50, 50])
    upper_blue = np.array([130, 255, 255])

    while True:
        ret, frame = cap.read()
        if not ret:
            print("Can't receive frame (stream end?). Exiting ...")
            break

        # Flip for mirror effect
        frame = cv2.flip(frame, 1)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        # Create mask
        mask = cv2.inRange(hsv, lower_blue, upper_blue)
        
        # Morphological operations to remove noise
        kernel = np.ones((5,5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

        # Find contours
        contours, _ = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)

        fluid_level = 0
        max_area = 0
        best_cnt = None

        if contours:
            # Find largest contour (assumed to be the bag)
            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area > max_area:
                    max_area = area
                    best_cnt = cnt
            
            if best_cnt is not None and max_area > 500: # Threshold
                x, y, w, h = cv2.boundingRect(best_cnt)
                cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
                
                # Estimate level based on height of bounding box vs frame height (simplified)
                # Or just use the pixel height of the liquid
                pixel_height = h
                fluid_level = (pixel_height / frame.shape[0]) * 100 # % of screen height
                
                cv2.putText(frame, f"Fluid Detected: {int(fluid_level)}%", (x, y-10), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
                
                if fluid_level < 10:
                    cv2.putText(frame, "ALERT: LOW FLUID", (50, 50),
                                cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3)
                    play_alert()  # Sound alert for low fluid
                    send_email_alert("LOW IV FLUID", "IV Fluid Monitor",
                                   f"IV fluid level is critically low: {int(fluid_level)}%. Replacement needed.")

        cv2.imshow('VITEL EYE: IV Fluid Monitor (Blue Detection)', frame)
        cv2.imshow('Mask', mask)

        if cv2.waitKey(1) == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    iv_fluid_monitor()
