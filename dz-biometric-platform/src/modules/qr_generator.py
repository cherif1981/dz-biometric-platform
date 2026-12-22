"""وحدة توليد رموز QR موقّعة رقمياً لهويات بيومترية."""
import qrcode, json, base64
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes, serialization


def generate_secure_qr(identity_data: dict, pem_private: bytes,
                       output_path: str = "secure_qr.png") -> str:
    """توليد QR يحتوي على بيانات هوية موقّعة بـ ECDSA/SHA-256."""
    payload = json.dumps(identity_data, sort_keys=True, ensure_ascii=False).encode("utf-8")
    priv = serialization.load_pem_private_key(pem_private, password=None)
    signature = priv.sign(payload, ec.ECDSA(hashes.SHA256()))
    package = {
        "payload":   base64.b64encode(payload).decode(),
        "signature": base64.b64encode(signature).decode(),
    }
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M,
                       box_size=8, border=4)
    qr.add_data(json.dumps(package))
    qr.make(fit=True)
    qr.make_image(fill_color="black", back_color="white").save(output_path)
    return output_path
