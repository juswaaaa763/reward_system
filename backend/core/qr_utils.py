import qrcode
import json
import hashlib
import hmac
from io import BytesIO
from django.conf import settings
from django.core.files.base import ContentFile
from datetime import datetime, timedelta
from django.utils import timezone

def generate_qr_signature(event_uuid, timestamp):
    message = f"{event_uuid}:{timestamp}"
    secret = settings.QR_SECRET_KEY.encode()
    signature = hmac.new(secret, message.encode(), hashlib.sha256).hexdigest()
    return signature

def verify_qr_signature(event_uuid, timestamp, signature):
    expected_signature = generate_qr_signature(event_uuid, timestamp)
    return hmac.compare_digest(signature, expected_signature)

def generate_qr_code(event):
    timestamp = timezone.now().isoformat()
    signature = generate_qr_signature(str(event.event_uuid), timestamp)
    
    payload = {
        "event_uuid": str(event.event_uuid),
        "event_id": event.id,
        "timestamp": timestamp,
        "signature": signature
    }
    
    qr_data = json.dumps(payload)
    
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(qr_data)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    
    buffer = BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    
    filename = f"event_{event.id}_{event.event_uuid}.png"
    event.qr_signature = signature
    
    return ContentFile(buffer.read(), name=filename)

def validate_qr_scan(qr_data, event):
    try:
        if isinstance(qr_data, str):
            payload = json.loads(qr_data)
        else:
            payload = qr_data
        
        event_uuid = payload.get('event_uuid')
        event_id = payload.get('event_id')
        timestamp = payload.get('timestamp')
        signature = payload.get('signature')
        
        if not all([event_uuid, event_id, timestamp, signature]):
            return False, "Invalid QR code format"
        
        if str(event.event_uuid) != event_uuid:
            return False, "QR code does not match this event"
        
        if event.id != event_id:
            return False, "Event ID mismatch"
        
        if not verify_qr_signature(event_uuid, timestamp, signature):
            return False, "Invalid QR code signature"
        
        qr_expiry_hours = getattr(settings, 'QR_CODE_EXPIRY_HOURS', 24)
        qr_timestamp = datetime.fromisoformat(timestamp)
        now = timezone.now()
        if qr_timestamp.tzinfo is None:
            qr_timestamp = timezone.make_aware(qr_timestamp)
        age = now - qr_timestamp
        
        if age > timedelta(hours=qr_expiry_hours):
            return False, f"QR code expired"
        
        if not event.can_scan():
            return False, "Event scanning period has ended"
        
        return True, "QR code is valid"
        
    except json.JSONDecodeError:
        return False, "Invalid QR code data format"
    except Exception as e:
        return False, f"Validation error: {str(e)}"