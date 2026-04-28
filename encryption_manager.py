# encryption_manager.py
import os # File system management
import base64 # Binary to text conversion for JSON
from datetime import datetime # Dates and times for capsules
# Cryptography library
from cryptography.hazmat.primitives.ciphers.aead import AESGCM # Symmetric encryption
from cryptography.hazmat.primitives import serialization, hashes # Serialization and hashing
from cryptography.hazmat.primitives.asymmetric import rsa, padding # Asymmetric encryption and padding


def b64enc(b: bytes) -> str:
    """
    The function converts binary data into a Base64 text string.
    Receives: b (bytes) - The binary data to convert.
    Returns: str - The converted Base64 text string.
    """
    return base64.b64encode(b).decode('utf-8')


def b64dec(s: str) -> bytes:
    """
    The function converts a Base64 text string back into binary data.
    Receives: s (str) - The Base64 text string.
    Returns: bytes - The original binary data.
    """
    return base64.b64decode(s.encode('utf-8'))

class EncryptionManager:
    """
        Manages the security of the system, including key generation, encryption, and decryption.
    """
    KEY_DIR = "keys"
    @staticmethod
    def ensure_keys_exist(username: str):
        """
            The function checks if a user has RSA keys, and creates a new pair if they do not.
            Receives: username (str) - The name of the user.
            Returns: tuple - The file paths to the private and public keys.
        """
        os.makedirs(EncryptionManager.KEY_DIR, exist_ok=True)
        priv_path = os.path.join(EncryptionManager.KEY_DIR, f"{username}_priv.pem")
        pub_path = os.path.join(EncryptionManager.KEY_DIR, f"{username}_pub.pem")

        # creating public and private keys
        if not (os.path.exists(priv_path) and os.path.exists(pub_path)):
            private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            public = private.public_key()

            # saves keys into file paths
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
        """
            The function loads the user's private key from their local file.
            Receives: username (str) - The name of the user.
            Returns: RSAPrivateKey - The private key object used for decryption.
        """
        priv_path = os.path.join(EncryptionManager.KEY_DIR, f"{username}_priv.pem")
        if not os.path.exists(priv_path):
            raise FileNotFoundError(f"No private key found for {username}")

        with open(priv_path, "rb") as f:
            return serialization.load_pem_private_key(f.read(), password=None)

    @staticmethod
    def encrypt_for_recipient(recipient_pub_pem: bytes, plaintext: bytes) -> dict:
        """
            The function encrypts the message using AES, and encrypts the AES key using the recipient's RSA public key.
            Receives: recipient_pub_pem (bytes) - The recipient's public key, plaintext (bytes) - The message to encrypt.
            Returns: dict - An envelope containing the encrypted key, nonce, and ciphertext.
        """
        # creating a symmetric key
        aes_key = AESGCM.generate_key(bit_length=256)
        aes = AESGCM(aes_key)
        nonce = os.urandom(12)
        ciphertext = aes.encrypt(nonce, plaintext, None)

        # encrypting the symmetric key using the public key of the user
        pub = serialization.load_pem_public_key(recipient_pub_pem)
        enc_key = pub.encrypt(
            aes_key,
            padding.OAEP(
                mgf=padding.MGF1(hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )
        # returning key and message
        return {
            "encrypted_key": b64enc(enc_key),
            "nonce": b64enc(nonce),
            "ciphertext": b64enc(ciphertext),
            "created_at": datetime.utcnow().isoformat() + "Z"
        }

    @staticmethod
    def decrypt_envelope(priv_key, envelope: dict) -> bytes:
        """
            The function decrypts the AES key using the private RSA key, then uses it to decrypt the message.
            Receives: priv_key (RSAPrivateKey) - The user's private key, envelope (dict) - The encrypted data dictionary.
            Returns: bytes - The original decoded message.
        """
        # base64 to binari
        enc_key = b64dec(envelope["encrypted_key"])
        nonce = b64dec(envelope["nonce"])
        ciphertext = b64dec(envelope["ciphertext"])

        # decrypting the symmetric key using the user's private key
        aes_key = priv_key.decrypt(
            enc_key,
            padding.OAEP(
                mgf=padding.MGF1(hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )
        # decrypting the message
        aes = AESGCM(aes_key)
        return aes.decrypt(nonce, ciphertext, None)