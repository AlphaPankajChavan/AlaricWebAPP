from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
import base64

def encrypt_data(plaintext, key, iv):
    # Convert key and IV from strings to bytes
    key_bytes = key.encode()
    iv_bytes = iv.encode()

    if len(key_bytes) != 32:
        raise ValueError("Key must be 32 bytes (256 bits).")
    if len(iv_bytes) != 16:
        raise ValueError("IV must be 16 bytes (128 bits).")

    # Create AES cipher in CBC mode
    cipher = AES.new(key_bytes, AES.MODE_CBC, iv_bytes)

    # Encrypt the plaintext with PKCS5 padding (same as PKCS7 for AES block size)
    ciphertext = cipher.encrypt(pad(plaintext.encode(), AES.block_size))

    # Return base64-encoded ciphertext
    return base64.b64encode(ciphertext).decode()

def decrypt_data(ciphertext, key, iv):
    # Convert key, IV, and ciphertext from strings to bytes
    key_bytes = key.encode()
    iv_bytes = iv.encode()
    ciphertext_bytes = base64.b64decode(ciphertext)

    # Ensure key length is 32 bytes (256 bits) and IV is 16 bytes
    if len(key_bytes) != 32:
        raise ValueError("Key must be 32 bytes (256 bits).")
    if len(iv_bytes) != 16:
        raise ValueError("IV must be 16 bytes (128 bits).")

    # Create AES cipher in CBC mode
    cipher = AES.new(key_bytes, AES.MODE_CBC, iv_bytes)

    # Decrypt the ciphertext and unpad using PKCS5 (same as PKCS7 for AES block size)
    plaintext = unpad(cipher.decrypt(ciphertext_bytes), AES.block_size)

    return plaintext.decode()
