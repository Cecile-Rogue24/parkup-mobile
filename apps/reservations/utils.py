import base64
import io

import qrcode


def qr_data_uri(text, box_size=6):
    """QR code PNG encodé en data URI (affiché dans le pass d'accès)."""
    img = qrcode.make(text, box_size=box_size, border=1)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
