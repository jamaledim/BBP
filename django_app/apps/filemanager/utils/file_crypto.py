import os
from cryptography.fernet import Fernet
from dotenv import load_dotenv

from django_app.core.settings import ENV_FILE_PATH

load_dotenv(ENV_FILE_PATH)
CRYPTO_KEY = os.getenv("CRYPTO_KEY")
fernet = Fernet(CRYPTO_KEY)

def encrypt_string(string:str):
    return fernet.encrypt(string)

def decrypt_token(token:str):
    return fernet.decrypt(token).decode()