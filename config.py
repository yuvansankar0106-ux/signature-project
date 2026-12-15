import os
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
MODEL_PATH = os.path.join(BASE_DIR, 'models', 'signature_cnn.keras')
DATABASE = os.path.join(BASE_DIR, 'database.db')
SECRET_KEY = "signature_secret_123"