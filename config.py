import os
from dotenv import load_dotenv

# --- Load Environment Variables ---
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
ELASTIC_URL = os.getenv("ELASTIC_URL")
ELASTIC_API_KEY = os.getenv("ELASTIC_API_KEY")

# --- Directory Setup ---
OUTPUT_DIR = "StandardSupplyDocuments"

# Specific directories for each step's output
DOWNLOAD_DIR = os.path.join(OUTPUT_DIR, "1_downloaded_pdfs")
MARKDOWN_DIR = os.path.join(OUTPUT_DIR, "2_extracted_markdown")
STRUCTURED_JSON_DIR = os.path.join(OUTPUT_DIR, "3_structured_jsons")
EMBEDDINGS_DIR = os.path.join(OUTPUT_DIR, "4_embeddings")
MAPPING_DIR = os.path.join(OUTPUT_DIR, "5_mapped_jsons_for_ingestion")

# --- OCR Configuration ---
TESSERACT_CMD_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
MIN_TEXT_CHAR_THRESHOLD = 100
OCR_IMAGES_ON_ALL_PAGES = True
MIN_IMAGE_SIZE_FOR_OCR = 30

# --- LLM & ETL Configuration ---
# Batch size for the JSONL file creation
ETL_BATCH_SIZE = 2
ETL_OVERLAP_SIZE = 1
MAX_WORKERS = 5

# UPDATED: Model set to gpt-5-mini as requested
LLM_MODEL = "gpt-5-mini"
EMBEDDING_MODEL = "text-embedding-3-small"
MAX_CHAR_COUNT_FOR_EMBEDDING = 10000

# --- Elasticsearch Configuration ---
ES_INDEX_NAME = "industrial-parts-catalog-index"

# --- Validation ---
def validate_env_vars():
    """Checks if essential environment variables are set."""
    if not all([OPENAI_API_KEY, ELASTIC_URL, ELASTIC_API_KEY]):
        raise ValueError(
            "One or more environment variables are missing. Please check your .env file."
        )
    print("Environment variables loaded successfully.")