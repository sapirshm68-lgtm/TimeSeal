# encryption_manager.py
import os
import base64
from datetime import datetime
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import rsa, padding

def b64enc(b: bytes) -> str:
    return base64.b64encode(b).decode('utf-8')

def b64dec(s: str) -> bytes:
    return base64.b64decode(s.encode('utf-8'))

class EncryptionManager:
    KEY_DIR = "keys"
    @staticmethod
    def ensure_keys_exist(username: str):
        os.makedirs(EncryptionManager.KEY_DIR, exist_ok=True)

        priv_path = os.path.join(EncryptionManager.KEY_DIR, f"{username}_priv.pem")
        pub_path = os.path.join(EncryptionManager.KEY_DIR, f"{username}_pub.pem")

        if not (os.path.exists(priv_path) and os.path.exists(pub_path)):
            private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            public = private.public_key()

            with open(priv_path, "wb") as f:
                f.write(private.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.PKCS8,
                    encryption_algorithm=serialization.NoEncryption()
                ))

            with open(pub_path, "wb") as f:
                f.write(public.public_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PublicFormat.SubjectPublicKeyInfo
                ))

        return priv_path, pub_path

    @staticmethod
    def load_private(username: str):
        priv_path = os.path.join(EncryptionManager.KEY_DIR, f"{username}_priv.pem")
        if not os.path.exists(priv_path):
            raise FileNotFoundError(f"No private key found for {username}")

        with open(priv_path, "rb") as f:
            return serialization.load_pem_private_key(f.read(), password=None)

    @staticmethod
    def encrypt_for_recipient(recipient_pub_pem: bytes, plaintext: bytes) -> dict:
        # 1. יצירת מפתח סימטרי (AES) חדש להודעה הזו
        aes_key = AESGCM.generate_key(bit_length=256)
        aes = AESGCM(aes_key)
        nonce = os.urandom(12)
        ciphertext = aes.encrypt(nonce, plaintext, None)

        # 2. הצפנת המפתח הסימטרי באמצעות המפתח הציבורי של המקבל (RSA)
        pub = serialization.load_pem_public_key(recipient_pub_pem)
        enc_key = pub.encrypt(
            aes_key,
            padding.OAEP(
                mgf=padding.MGF1(hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )

        return {
            "encrypted_key": b64enc(enc_key),
            "nonce": b64enc(nonce),
            "ciphertext": b64enc(ciphertext),
            "created_at": datetime.utcnow().isoformat() + "Z"
        }

    @staticmethod
    def decrypt_envelope(priv_key, envelope: dict) -> bytes:
        # פריקת הנתונים מ-Base64
        enc_key = b64dec(envelope["encrypted_key"])
        nonce = b64dec(envelope["nonce"])
        ciphertext = b64dec(envelope["ciphertext"])

        # 1. פענוח המפתח הסימטרי באמצעות המפתח הפרטי שלי (RSA)
        aes_key = priv_key.decrypt(
            enc_key,
            padding.OAEP(
                mgf=padding.MGF1(hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )
        # 2. פענוח ההודעה עצמה (AES)
        aes = AESGCM(aes_key)
        return aes.decrypt(nonce, ciphertext, None)