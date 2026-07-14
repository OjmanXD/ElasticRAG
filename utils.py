import os
import requests
import openai
from urllib.parse import urlparse
import config
import hashlib

def get_base_filename_from_url(url: str) -> str:
    """Extracts the filename without extension from a URL."""
    try:
        path = urlparse(url).path
        filename = os.path.basename(path)
        base_filename, _ = os.path.splitext(filename)
        return base_filename
    except Exception as e:
        print(f"Warning: Could not extract filename from URL '{url}'. Using 'unknown_document'. Error: {e}")
        return "unknown_document"

def setup_directories():
    """Creates all necessary output directories defined in the config."""
    print("\nSetting up output directories...")
    dirs_to_create = [
        config.DOWNLOAD_DIR,
        config.MARKDOWN_DIR,
        config.STRUCTURED_JSON_DIR,
        config.EMBEDDINGS_DIR,
        config.MAPPING_DIR,
    ]
    for dir_path in dirs_to_create:
        os.makedirs(dir_path, exist_ok=True)
    print("Directory setup complete.")

def initialize_openai_client():
    """Initializes and returns the OpenAI client, handling potential errors."""
    if not config.OPENAI_API_KEY:
        raise ValueError("OpenAI API key not found. Please check your .env file and config.py.")
    try:
        client = openai.OpenAI(api_key=config.OPENAI_API_KEY)
        print("OpenAI client initialized successfully.")
        return client
    except Exception as e:
        raise ConnectionError(f"Error initializing OpenAI client: {e}")

def get_file_hash(file_path: str) -> str:
    """Generates a SHA-256 hash of the file content."""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        # Read file in chunks to handle large PDFs
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()