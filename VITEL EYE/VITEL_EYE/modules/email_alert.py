import smtplib
import time
import threading
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

try:
    from email_config import EMAIL_CONFIG
except ImportError:
    EMAIL_CONFIG = None
    print("[Email Alert] Warning: email_config.py not found. Email alerts disabled.")


class EmailAlert:
    """Email alert system for VITEL EYE patient monitoring"""

    def __init__(self):
        self.config = EMAIL_CONFIG
        self.last_email_time = {}  # Track last email time per alert type
        self.email_enabled = self.config is not None

        if self.email_enabled:
            # Validate config
            required_keys = ["sender_email", "sender_password", "recipient_emails"]
            for key in required_keys:
                if key not in self.config or not self.config[key]:
                    print(f"[Email Alert] Warning: '{key}' not configured. Email alerts disabled.")
                    self.email_enabled = False
                    break

            # Check if using placeholder values
            if self.email_enabled and "your_email@gmail.com" in self.config.get("sender_email", ""):
                print("[Email Alert] Warning: Using placeholder email. Please configure email_config.py")
                self.email_enabled = False

    def _get_cooldown(self):
        """Get cooldown period from config"""
        return self.config.get("email_cooldown_seconds", 60) if self.config else 60

    def _can_send_email(self, alert_type):
        """Check if enough time has passed since last email of this type"""
        current_time = time.time()
        last_time = self.last_email_time.get(alert_type, 0)
        return current_time - last_time >= self._get_cooldown()

    def _send_email_thread(self, alert_type, module_name, message):
        """Send email in background thread"""
        try:
            # Create email
            msg = MIMEMultipart()
            msg["From"] = self.config["sender_email"]
            msg["To"] = ", ".join(self.config["recipient_emails"])
            msg["Subject"] = f"[VITEL EYE ALERT] {alert_type} - {module_name}"

            # Build email body
            hospital_name = self.config.get("hospital_name", "VITEL EYE")
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            body = f"""
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  VITEL EYE - PATIENT MONITORING ALERT
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ALERT TYPE: {alert_type}
MODULE: {module_name}
TIME: {timestamp}
FACILITY: {hospital_name}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
DETAILS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

{message}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
RECOMMENDED ACTION:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Please check the patient immediately and verify the monitoring equipment.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
This is an automated alert from VITEL EYE Smart Patient Monitoring System.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

            msg.attach(MIMEText(body, "plain"))

            # Send email
            server = smtplib.SMTP(
                self.config.get("smtp_server", "smtp.gmail.com"),
                self.config.get("smtp_port", 587)
            )
            server.starttls()
            server.login(self.config["sender_email"], self.config["sender_password"])
            server.sendmail(
                self.config["sender_email"],
                self.config["recipient_emails"],
                msg.as_string()
            )
            server.quit()

            print(f"[Email Alert] Sent: {alert_type} - {module_name}")

        except smtplib.SMTPAuthenticationError:
            print("[Email Alert] Authentication failed. Check your email/app password in email_config.py")
        except Exception as e:
            print(f"[Email Alert] Failed to send email: {e}")

    def send(self, alert_type, module_name, message=""):
        """
        Send an email alert if enabled and cooldown has passed.

        Args:
            alert_type: Type of alert (e.g., "TACHYCARDIA", "LOW FLUID")
            module_name: Name of the module (e.g., "ECG Monitor", "IV Fluid")
            message: Additional details about the alert
        """
        if not self.email_enabled:
            return False

        if not self._can_send_email(alert_type):
            return False

        self.last_email_time[alert_type] = time.time()

        # Send in background thread
        thread = threading.Thread(
            target=self._send_email_thread,
            args=(alert_type, module_name, message),
            daemon=True
        )
        thread.start()
        return True


# Global instance
_email_alert = EmailAlert()


def send_email_alert(alert_type, module_name, message=""):
    """
    Convenience function to send email alert.

    Args:
        alert_type: Type of alert (e.g., "TACHYCARDIA", "LOW FLUID")
        module_name: Name of the module (e.g., "ECG Monitor")
        message: Additional details
    """
    return _email_alert.send(alert_type, module_name, message)


def is_email_enabled():
    """Check if email alerts are enabled"""
    return _email_alert.email_enabled
