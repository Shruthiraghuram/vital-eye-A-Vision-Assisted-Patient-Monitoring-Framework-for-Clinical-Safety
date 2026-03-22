# Email Configuration for VITEL EYE Alert System
#
# SETUP INSTRUCTIONS:
# 1. Enable 2-Factor Authentication on your Gmail account
# 2. Go to: https://myaccount.google.com/apppasswords
# 3. Generate an "App Password" for "Mail"
# 4. Copy the 16-character password below (without spaces)
#
# IMPORTANT: Keep this file secure and never commit to public repositories!

EMAIL_CONFIG = {
    # Sender Gmail account
    "sender_email": "shruyuva@gmail.com",
    "sender_password": "zeyjtkxmarulclda",  # 16-char app password (not your Gmail password!)

    # Recipient(s) - who should receive alerts
    "recipient_emails": [
        "shruthiraghuram2004@gmail.com"
    ],

    # SMTP Settings (Gmail defaults)
    "smtp_server": "smtp.gmail.com",
    "smtp_port": 587,

    # Alert Settings
    "email_cooldown_seconds": 60,  # Minimum time between emails (prevents spam)
    "include_timestamp": True,
    "hospital_name": "VITEL EYE Medical Center",  # Customize this
}
