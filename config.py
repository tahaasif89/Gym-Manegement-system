# Site Configuration - change the gym name/info here (this software can be sold to any gym)
GYM_NAME = "Hexa Gym"
GYM_SHORT = "HEXA"
GYM_TAGLINE = "Fitness Club"
GYM_CITY = "Lahore"
GYM_ADDRESS = "Main Boulevard, Gulberg III, Lahore"
GYM_PHONE = "0300-111-2222"
GYM_EMAIL = "info@hexagym.com"

# Flask session secret key (change it to any random text)
SECRET_KEY = "hexa-gym-secret-key-2026"

# Payment methods members can choose on Pay Online / Registration
ONLINE_METHODS = ["Cash", "Visa Card", "Mastercard", "Stripe", "PayPal", "Google Pay", "Apple Pay"]

# Payment methods the Admin can record at the reception (card/wallet payments are made by members online)
ADMIN_METHODS = ["Cash", "Bank Transfer"]
