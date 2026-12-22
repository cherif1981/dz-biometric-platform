"""وحدة قراءة رموز QR والتحقق من توقيعها الرقمي."""
import json, base64
from PIL import Image
from pyzbar.pyzbar import decode
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.exceptions import InvalidSignature


def read_and_verify_qr(image_path: str, pem_public: bytes) -> dict:
    """قراءة QR، التحقق من التوقيع، وإرجاع بيانات الهوية."""
    objs = decode(Image.open(image_path))
    if not objs:
        raise ValueError("لا يوجد رمز QR في الصورة.")
    package = json.loads(objs[0].data.decode("utf-8"))
    payload   = base64.b64decode(package["payload"])
    signature = base64.b64decode(package["signature"])
    pub = serialization.load_pem_public_key(pem_public)
    try:
        pub.verify(signature, payload, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        raise ValueError("فشل التحقق من التوقيع: QR مزوّر أو تالف.")
    return json.loads(payload.decode("utf-8"))
