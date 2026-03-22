import cv2
import numpy as np
import time
import collections
import sys
from sound_alert import play_alert
from email_alert import send_email_alert

class RealTimeECGMonitor:
    def __init__(self, video_source=0):
        # Determine source
        self.source_name = "Camera"
        if isinstance(video_source, str):
            self.source_name = "Video File"
            self.cap = cv2.VideoCapture(video_source)
        else:
            self.cap = cv2.VideoCapture(int(video_source)) # Ensure int for camera index
            
        if not self.cap.isOpened():
             print(f"Error: Could not open video source: {video_source}")
             print("Attempting fallback to Camera 0...")
             self.cap = cv2.VideoCapture(0)

        # Signal Processing Buffers
        self.buffer_size = 300  # Store last 300 frames of data (approx 10 seconds @ 30fps)
        self.signal_buffer = collections.deque(maxlen=self.buffer_size)
        self.smoothed_buffer = collections.deque(maxlen=self.buffer_size) # New buffer for smoothed signal
        self.timestamps = collections.deque(maxlen=self.buffer_size)
        
        # Internal State for Peak Detection
        self.last_beat_time = time.time()
        self.bpm = 0
        self.rr_intervals = collections.deque(maxlen=10) # Store last 10 RR intervals for averaging
        
        # Dynamic Thresholding State
        self.current_threshold = 0
        self.min_val_window = 0
        self.max_val_window = 0
        
        # Adjustable Threshold Percentage (0.0 to 1.0)
        # Default increased to 0.75 (75%) for STRICT detection (ignores T-waves)
        self.threshold_percent = 0.75 
        
        # Visual Feedback State
        self.beat_detected_frame = 0 # Counter to show "BEAT" flash
        
        # Abnormality Thresholds
        self.tachycardia_threshold = 100
        self.bradycardia_threshold = 60
        self.asystole_timeout = 4.0 # Seconds without a beat to trigger Asystole
        
        # Slit Scan Parameters
        self.scan_line_x_percent = 0.5 # Center of screen
        self.scan_line_width = 5 # Narrowed to 5px for sharper detection!
        
        # Framerate tracking
        self.fps_start_time = time.time()
        self.frame_count = 0

    def get_signal_from_slit(self, frame):
        h, w = frame.shape[:2]
        
        # Define the vertical slit ROI
        center_x = int(w * self.scan_line_x_percent)
        x_start = center_x - (self.scan_line_width // 2)
        x_end = center_x + (self.scan_line_width // 2)
        
        # Ensure bounds
        x_start = max(0, x_start)
        x_end = min(w, x_end)
        
        # Extract the slit
        slit = frame[0:h, x_start:x_end]
        
        # Convert to HSV
        hsv = cv2.cvtColor(slit, cv2.COLOR_BGR2HSV)
        
        # Define Green Threshold for "Black screen with Green Line"
        # We need to accept bright greens.
        # H: 35-85 (Greenish)
        # S: 50-255 (Has some color)
        # V: 50-255 (Is not black)
        lower_green = np.array([35, 50, 50])
        upper_green = np.array([85, 255, 255])
        
        # Create Mask
        mask = cv2.inRange(hsv, lower_green, upper_green)
        
        # --- Noise Filtering ---
        # Apply morphological opening to remove small noise (spectles)
        kernel = np.ones((3,3), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        
        # Find all non-zero points (green pixels)
        points = cv2.findNonZero(mask)
        
        if points is None:
            return None # No signal found
            
        # Get Mean Y-coordinate of green pixels in this slit
        # points are (x, y) relative to the slit image
        mean_y = np.mean(points[:, 0, 1])
        
        # Invert Y logic for graph (Screen Y=0 is top, we want graph Y=High to be top)
        # So a pixel at the top (Y=10) should be a High signal value.
        # A pixel at the bottom (Y=400) should be a Low signal value.
        signal_val = h - mean_y 
        
        return signal_val

    def process_signal(self):
        if len(self.signal_buffer) < 30:
            return
            
        # 1. Signal Smoothing
        # Take the average of the last 5 frames to reduce single-frame jitter
        raw_data = np.array(self.signal_buffer)
        if len(raw_data) >= 5:
            smoothed_val = np.mean(raw_data[-5:])
        else:
            smoothed_val = raw_data[-1]
            
        self.smoothed_buffer.append(smoothed_val)
        
        # Proceed with smoothed data
        data = np.array(self.smoothed_buffer)
        times = np.array(self.timestamps)
        
        # Check for flatline/silence
        if len(data) < 10:
            return
            
        # --- Robust Range-Based Peak Detection ---
        
        # 2. Calculate Dynamic Threshold based on Min/Max of recent history
        # Use a LONG window (Full Buffer = 300 frames) to prevent "gain hunting" on pauses
        window_size = len(data) 
        recent_data = data[-window_size:]
        
        # Exclude low values (signal loss/zeros) from statistics if possible
        valid_recent = recent_data[recent_data > 10] # Assume >10 is valid signal
        if len(valid_recent) < 10:
            self.current_threshold = 0
            return
            
        self.min_val_window = np.min(valid_recent)
        self.max_val_window = np.max(valid_recent)
        signal_range = self.max_val_window - self.min_val_window
        
        # If range is too small (flatline noise), don't detect beats.
        # Increased Noise Gate to 30px to stop amplifying dust.
        if signal_range < 30: 
             self.current_threshold = self.max_val_window + 50 # Impossible to cross
        else:
             # Logic: Threshold = Min + (Percentage * Range)
             self.current_threshold = self.min_val_window + (self.threshold_percent * signal_range)
        
        # 3. Peak Logic (Local Maxima)
        # We need at least 3 points to check for a peak (prev, curr, next)
        # Since we are real-time, "curr" is data[-2], "next" is data[-1] (just arrived), "prev" is data[-3]
        if len(data) < 5: return
        
        val_prev = data[-3]
        val_curr = data[-2]
        val_next = data[-1]
        
        time_curr = times[-2] # Corresponding time for the peak candidate
        time_since_last_beat = time_curr - self.last_beat_time
        
        # Condition 1: Amplitude > Threshold (Strict)
        # Condition 2: Local Maxima (Higher than neighbors)
        # Condition 3: Refractory Period > 300ms
        
        is_peak = (val_curr > self.current_threshold) and \
                  (val_curr > val_prev) and \
                  (val_curr >= val_next) and \
                  (time_since_last_beat > 0.3)
                  
        if is_peak:
            # Beat Detected!
            self.last_beat_time = time_curr
            self.beat_detected_frame = 5 # Flash for 5 frames
            
            # Calculate BPM
            # We constrain BPM to physiologically probable range (30-220 bpm => 0.27s - 2.0s interval)
            if 0.27 < time_since_last_beat < 2.0: 
                instant_bpm = 60.0 / time_since_last_beat
                self.rr_intervals.append(instant_bpm)
                
                # Smooth BPM 
                self.bpm = int(np.mean(self.rr_intervals))
            
    def check_abnormalities(self):
        current_time = time.time()
        time_since_last_beat = current_time - self.last_beat_time
        
        # Check signal presence from smoothed buffer
        if len(self.smoothed_buffer) > 0 and self.smoothed_buffer[-1] < 10: # Assuming <10 is noise floor/0
             self.status = "NO SIGNAL DETECTED"
             self.alert_color = (0, 255, 255) # Yellow
             self.bpm_text = "--"
             return

        if time_since_last_beat > self.asystole_timeout:
            self.status = "CRITICAL: ASYSTOLE / NO PULSE"
            self.alert_color = (0, 0, 255)
            self.bpm_text = "0"
            play_alert()  # Sound alert for critical condition
            send_email_alert("CRITICAL: ASYSTOLE", "ECG Monitor",
                           f"No heartbeat detected for {self.asystole_timeout} seconds. Immediate attention required!")
            return

        if self.bpm == 0:
            self.status = "Acquiring Signal..."
            self.alert_color = (0, 255, 255) # Yellow
            self.bpm_text = "--"
            return

        self.bpm_text = str(self.bpm)

        if self.bpm > self.tachycardia_threshold:
            self.status = "ALERT: TACHYCARDIA"
            self.alert_color = (0, 0, 255)
            play_alert()  # Sound alert for tachycardia
            send_email_alert("TACHYCARDIA", "ECG Monitor",
                           f"Heart rate is abnormally high: {self.bpm} BPM (threshold: {self.tachycardia_threshold} BPM)")
        elif self.bpm < self.bradycardia_threshold:
            self.status = "ALERT: BRADYCARDIA"
            self.alert_color = (0, 0, 255)
            play_alert()  # Sound alert for bradycardia
            send_email_alert("BRADYCARDIA", "ECG Monitor",
                           f"Heart rate is abnormally low: {self.bpm} BPM (threshold: {self.bradycardia_threshold} BPM)")
        else:
            self.status = "Normal Sinus Rhythm"
            self.alert_color = (0, 255, 0)

    def draw_ui(self, frame):
        h, w = frame.shape[:2]
        
        # 1. Draw the Scan Line (The Slit)
        center_x = int(w * self.scan_line_x_percent)
        cv2.line(frame, (center_x, 0), (center_x, h), (255, 255, 0), 2)
        cv2.line(frame, (center_x-1, 0), (center_x-1, h), (0, 0, 0), 1) # Outline for contrast
        cv2.line(frame, (center_x+1, 0), (center_x+1, h), (0, 0, 0), 1)
        
        cv2.putText(frame, "SCAN LINE (CENTER)", (center_x + 10, h//2), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1)

        # 2. Draw Header Background
        cv2.rectangle(frame, (0, 0), (w, 120), (0, 0, 0), -1)
        
        # 3. BPM Display
        cv2.putText(frame, f"BPM: {self.bpm_text}", (20, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.5, self.alert_color, 3)
        
        # 4. Status Message
        cv2.putText(frame, self.status, (280, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.8, self.alert_color, 2)
        
        # Show Current Threshold Percentage
        thresh_display = int(self.threshold_percent * 100)
        cv2.putText(frame, f"Threshold Level (W/S): {thresh_display}% of Peak", (20, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1)
        
        # 5. Beat Indicator
        if self.beat_detected_frame > 0:
            cv2.circle(frame, (w - 50, 50), 20, (0, 0, 255), -1) # Red flash
            cv2.putText(frame, "BEAT", (w - 80, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
            self.beat_detected_frame -= 1
        
        # Show Source
        cv2.putText(frame, f"Src: {self.source_name}", (w - 150, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (100, 100, 100), 1)
        
        # 6. Live Graph (Bottom)
        self.draw_live_graph(frame, w, h)
        
        # 7. Instructions
        cv2.putText(frame, "Align Camera so Green ECG Line crosses the Cyan Scan Line", (20, h - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1)

    def draw_live_graph(self, frame, w, h):
        graph_h = 150
        graph_y = h - graph_h - 40 # 40px padding from bottom
        
        # Background
        cv2.rectangle(frame, (0, graph_y), (w, graph_y + graph_h), (20, 20, 20), -1)
        
        if len(self.smoothed_buffer) < 2:
            return

        # Normalize data based on a fixed range or dynamic range?
        # Dynamic range with a minimum floor to see noise
        data = np.array(self.smoothed_buffer)
        
        # Filter out 0s (no signal) for scaling
        valid_data = data[data > 10]
        if len(valid_data) == 0:
            return
            
        min_val = np.min(valid_data)
        max_val = np.max(valid_data)
        
        # Ensure a minimum range to avoid amplifying noise
        if max_val - min_val < 50:
            mid = (max_val + min_val) / 2
            max_val = mid + 25
            min_val = mid - 25
            
        scale_denom = max_val - min_val
        if scale_denom == 0: scale_denom = 1
        
        def to_screen_y(val):
            norm = (val - min_val) / scale_denom
            # Clamp 0-1
            norm = max(0.0, min(1.0, norm))
            return int(graph_y + graph_h - (norm * graph_h * 0.9) - (graph_h * 0.05))

        # Draw Signal
        points = []
        for i, val in enumerate(data):
            if val < 10: continue
            x = int((i / self.buffer_size) * w)
            y = to_screen_y(val)
            points.append((x, y))
            
        if len(points) > 1:
            cv2.polylines(frame, [np.array(points)], False, (0, 255, 0), 2)
            
        # Draw Threshold Line (Cyan)
        # We project the current threshold across the graph
        thresh_y = to_screen_y(self.current_threshold)
        cv2.line(frame, (0, thresh_y), (w, thresh_y), (255, 255, 0), 1)
        cv2.putText(frame, "Threshold", (5, thresh_y - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 0), 1)
        
        # Draw Peak Line (Dashed-ish approx)
        max_y = to_screen_y(self.max_val_window)
        # cv2.line(frame, (0, max_y), (w, max_y), (100, 100, 100), 1) # Reduce clutter


    def run(self):
        print(f"VITEL EYE: ECG Module Started (Source: {self.source_name})")
        
        cv2.namedWindow("VITEL EYE: Real-Time ECG Monitor")
        
        while True:
            ret, frame = self.cap.read()
            if not ret:
                print("End of stream or failed to grab frame.")
                if self.source_name == "Video File":
                     print("Restarting video...")
                     self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                     
                     # --- CRITICAL FIX: RESET BUFFERS ON LOOP ---
                     self.signal_buffer.clear()
                     self.smoothed_buffer.clear()
                     self.timestamps.clear()
                     self.rr_intervals.clear()
                     self.last_beat_time = time.time()
                     # -------------------------------------------
                     
                     continue
                else:
                    break
                
            frame = cv2.flip(frame, 1)
            
            # Processing
            signal_val = self.get_signal_from_slit(frame)
            
            if signal_val is not None:
                self.signal_buffer.append(signal_val)
                self.timestamps.append(time.time())
            else:
                self.signal_buffer.append(0) # 0 indicates loss of signal
                self.timestamps.append(time.time())
            
            self.process_signal()
            self.check_abnormalities()
            
            # UI
            self.draw_ui(frame)
            
            cv2.imshow("VITEL EYE: Real-Time ECG Monitor", frame)
            
            key = cv2.waitKey(1)
            if key == ord('q'):
                break
            elif key == ord('w'):
                 # Increase (raise threshold)
                 self.threshold_percent = min(0.95, self.threshold_percent + 0.05)
            elif key == ord('s'):
                 # Decrease (lower threshold)
                 self.threshold_percent = max(0.3, self.threshold_percent - 0.05)
        
        self.cap.release()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    # Check for command line args
    source = 0
    if len(sys.argv) > 1:
        source = sys.argv[1]
        
    monitor = RealTimeECGMonitor(video_source=source)
    monitor.run()
