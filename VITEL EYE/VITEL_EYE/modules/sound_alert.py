import platform
import subprocess
import time
import threading

class SoundAlert:
    """Cross-platform sound alert system with cooldown to prevent spam"""

    def __init__(self, cooldown_seconds=3.0):
        self.cooldown = cooldown_seconds
        self.last_alert_time = 0
        self.system = platform.system()

    def _play_sound_thread(self):
        """Play sound in background thread to avoid blocking"""
        try:
            if self.system == "Darwin":  # macOS
                # Use system sound
                subprocess.run(["afplay", "/System/Library/Sounds/Glass.aiff"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            elif self.system == "Windows":
                import winsound
                # Play system alert sound (frequency=1000Hz, duration=500ms)
                winsound.Beep(1000, 500)
            else:  # Linux
                # Try paplay (PulseAudio) or aplay (ALSA)
                try:
                    subprocess.run(["paplay", "/usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2)
                except Exception:
                    # Fallback to terminal bell
                    print('\a', end='', flush=True)
        except Exception:
            # Silent fallback - just print bell character
            print('\a', end='', flush=True)

    def play(self):
        """Play alert sound if cooldown has passed"""
        current_time = time.time()
        print(current_time, "kvjfjkkj")
        if current_time - self.last_alert_time >= self.cooldown:
            self.last_alert_time = current_time
            # Play sound in background thread to avoid blocking video processing
            thread = threading.Thread(target=self._play_sound_thread, daemon=True)
            thread.start()
            return True
        return False

# Global instance for easy import
_alert = SoundAlert(cooldown_seconds=3.0)

def play_alert():
    """Convenience function to play alert sound"""
    return _alert.play()

def set_cooldown(seconds):
    """Set the cooldown period between alerts"""
    _alert.cooldown = seconds
