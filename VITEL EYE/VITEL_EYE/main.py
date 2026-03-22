import customtkinter as ctk
import subprocess
import sys
import os
import threading
from tkinter import filedialog
from datetime import datetime

# Set theme
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class VitelEyeDashboard(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("VITEL EYE - Smart Patient Monitoring")
        self.geometry("900x600")
        
        # Configure grid
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=0)  # Header row - fixed height
        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Header Frame (contains title and clock)
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.grid(row=0, column=0, columnspan=2, pady=(10, 5), sticky="ew")

        # Title
        self.label_title = ctk.CTkLabel(self.header_frame, text="VITEL EYE Monitoring Framework", font=("Roboto Medium", 24))
        self.label_title.pack(pady=(10, 2))

        # Real-time Clock Display
        self.clock_label = ctk.CTkLabel(self.header_frame, text="", font=("Roboto", 14), text_color="#00BFFF")
        self.clock_label.pack(pady=(0, 5))
        self.update_clock()

        self.module_widgets = {}  # Store widgets for each module to update them later

        # Module Buttons
        self.create_module_card("IV Fluid Monitoring", "Monitor fluid levels and alerts", 1, 0, "iv_fluid.py")
        self.create_module_card("Urine Bag Monitoring", "Monitor urine output levels", 1, 1, "urine_bag.py")
        self.create_module_card("Patient Motion Detection", "Detect abnormal patient movements", 2, 0, "patient_motion.py")
        self.create_module_card("ECG Monitoring", "Simulate/Monitor ECG signals", 2, 1, "ecg_monitor.py")

        self.processes = {}

        # Start polling for process status
        self.check_process_status()

    def update_clock(self):
        """Update the clock label with current date and time"""
        now = datetime.now()
        time_string = now.strftime("%A, %B %d, %Y  |  %I:%M:%S %p")
        self.clock_label.configure(text=time_string)
        # Update every 1000ms (1 second)
        self.after(1000, self.update_clock)

    def create_module_card(self, title, description, row, col, script_name):
        frame = ctk.CTkFrame(self)
        frame.grid(row=row, column=col, padx=20, pady=20, sticky="nsew")
        
        # Grid layout for the card
        frame.columnconfigure(0, weight=1)
        frame.columnconfigure(1, weight=1)
        
        label_title = ctk.CTkLabel(frame, text=title, font=("Roboto Medium", 18))
        label_title.grid(row=0, column=0, columnspan=2, pady=(20, 5))
        
        label_desc = ctk.CTkLabel(frame, text=description, font=("Roboto", 12), text_color="gray")
        label_desc.grid(row=1, column=0, columnspan=2, pady=(0, 10))
        
        # Status Indicator
        status_label = ctk.CTkLabel(frame, text="Status: Stopped", text_color="red", font=("Roboto", 12, "bold"))
        status_label.grid(row=2, column=0, columnspan=2, pady=5)
        
        # Buttons
        # Changed to handle_module_start to allow custom logic per module
        btn_start = ctk.CTkButton(frame, text="Start Module", fg_color="green", hover_color="darkgreen",
                                  command=lambda: self.handle_module_start(script_name))
        btn_start.grid(row=3, column=0, padx=10, pady=20)
        
        btn_stop = ctk.CTkButton(frame, text="Stop Module", fg_color="red", hover_color="darkred", state="disabled",
                                 command=lambda: self.stop_module(script_name))
        btn_stop.grid(row=3, column=1, padx=10, pady=20)

        # Store widgets to update them later
        self.module_widgets[script_name] = {
            "status_label": status_label,
            "btn_start": btn_start,
            "btn_stop": btn_stop
        }

    def handle_module_start(self, script_name):
        """Intercepts start command to add custom logic for specific modules"""
        if script_name == "ecg_monitor.py":
            self.open_ecg_selection_dialog(script_name)
        else:
            self.launch_module(script_name)

    def open_ecg_selection_dialog(self, script_name):
        """Opens a popup to choose between Camera and Video File"""
        dialog = ctk.CTkToplevel(self)
        dialog.title("Select Input Source")
        dialog.geometry("300x150")
        dialog.attributes("-topmost", True)
        
        # Center in screen (approx)
        dialog.update_idletasks()
        x = self.winfo_x() + (self.winfo_width() // 2) - 150
        y = self.winfo_y() + (self.winfo_height() // 2) - 75
        dialog.geometry(f"+{x}+{y}")

        label = ctk.CTkLabel(dialog, text="Choose ECG Input Source:", font=("Roboto", 14))
        label.pack(pady=20)

        def start_camera():
            dialog.destroy()
            self.launch_module(script_name, args=["0"])

        def start_video():
            dialog.destroy()
            file_path = filedialog.askopenfilename(
                title="Select ECG Video File",
                filetypes=[("Video Files", "*.mp4;*.avi;*.mov;*.mkv"), ("All Files", "*.*")]
            )
            if file_path:
                self.launch_module(script_name, args=[file_path])

        btn_cam = ctk.CTkButton(dialog, text="Live Camera", command=start_camera)
        btn_cam.pack(pady=5)
        
        btn_vid = ctk.CTkButton(dialog, text="Upload Video", command=start_video)
        btn_vid.pack(pady=5)

    def launch_module(self, script_name, args=None):
        # Check if already running
        if script_name in self.processes:
            proc = self.processes[script_name]
            if proc is not None and proc.poll() is None:
                print(f"{script_name} is already running.")
                return

        script_path = os.path.join(os.path.dirname(__file__), "modules", script_name)
        if not os.path.exists(script_path):
            print(f"Error: Module {script_name} not found at {script_path}")
            return

        print(f"Launching {script_name}...")
        try:
            # Launch the process with optional arguments
            cmd = [sys.executable, script_path]
            if args:
                cmd.extend(args)
                
            proc = subprocess.Popen(cmd)
            self.processes[script_name] = proc
            
            # Update UI instantly
            self.update_module_ui(script_name, True)
            
        except Exception as e:
            print(f"Failed to launch {script_name}: {e}")

    def stop_module(self, script_name):
        if script_name in self.processes:
            proc = self.processes[script_name]
            if proc is not None and proc.poll() is None: # If running
                print(f"Stopping {script_name}...")
                proc.terminate() # Try graceful termination
                # For OpenCV windows, sometimes specific handling is needed, but terminate is usually fine
            
            self.processes[script_name] = None
            self.update_module_ui(script_name, False)

    def update_module_ui(self, script_name, is_running):
        widgets = self.module_widgets.get(script_name)
        if widgets:
            if is_running:
                widgets["status_label"].configure(text="Status: Running", text_color="green")
                widgets["btn_start"].configure(state="disabled", fg_color="gray")
                widgets["btn_stop"].configure(state="normal", fg_color="red")
            else:
                widgets["status_label"].configure(text="Status: Stopped", text_color="red")
                widgets["btn_start"].configure(state="normal", fg_color="green")
                widgets["btn_stop"].configure(state="disabled", fg_color="gray")

    def check_process_status(self):
        """Periodically check if processes have ended externally (e.g. user closed window)"""
        for script_name, proc in list(self.processes.items()): # Use list() to avoid runtime error during iteration
            if proc is not None:
                if proc.poll() is not None: # Process has ended
                    self.update_module_ui(script_name, False)
                    self.processes[script_name] = None # Clear reference
        
        # Schedule next check in 1000ms
        self.after(1000, self.check_process_status)

if __name__ == "__main__":
    app = VitelEyeDashboard()
    app.mainloop()