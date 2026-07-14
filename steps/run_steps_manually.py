import os
import hashlib
import utils
import config
from steps import (
    step_1_download_pdf,
    step_2_extract_markdown,
    step_3_structure_json,
    step_4_create_embeddings,
    step_5_create_mapping,
    step_6_ingest_into_es,
)

def run_manually():
    """
    Manually run the pipeline with hash-based skip logic, local PDF fallback, 
    and graceful handling of async Batch API processing.
    """
    print("--- Running Pipeline (Batch API & Hash-Aware) ---")

    # --- CONFIGURATION ---
    PDF_URL = "https://www.aprsupply.com/ASSETS/DOCUMENTS/ITEMS/EN/N80VSL2-65-01PD.pdf"
    PRIMARY_PART_NUMBER = "2065341"
    LOCAL_PDF_FALLBACK_PATH = "downloadedpdfs\\N80VSL2-65-01PD.pdf"  # <-- Set your local PDF path here
    
    # --- SETUP ---
    config.validate_env_vars()
    utils.setup_directories()
    openai_client = utils.initialize_openai_client()
    url_base_filename = utils.get_base_filename_from_url(PDF_URL)

    try:
        # --- STEP 1: DOWNLOAD & HASH (WITH LOCAL FALLBACK) ---
        try:
            print(f"Attempting to download PDF from {PDF_URL}...")
            # Returns (str, str)
            local_pdf_path, content_hash = step_1_download_pdf.download_pdf(PDF_URL)
            print(f"Downloaded successfully. Content Hash: {content_hash}")
            
        except Exception as download_error:
            print(f"[WARNING] Download failed ({download_error}). Falling back to local PDF...")
            
            # Verify the local file actually exists
            if not os.path.exists(LOCAL_PDF_FALLBACK_PATH):
                raise FileNotFoundError(f"Local fallback PDF not found at: {LOCAL_PDF_FALLBACK_PATH}")
            
            local_pdf_path = LOCAL_PDF_FALLBACK_PATH
            
            # Generate a hash for the local file so caching logic still works
            with open(local_pdf_path, "rb") as f:
                content_hash = hashlib.md5(f.read()).hexdigest()
                
            print(f"Using local PDF. Generated Content Hash: {content_hash}")

        # --- STEP 2: MARKDOWN EXTRACTION ---
        md_path = os.path.join(config.MARKDOWN_DIR, f"{content_hash}.md")
        if os.path.exists(md_path):
            print(f"[SKIP] Step 2: Markdown for hash {content_hash} already exists.")
            with open(md_path, "r", encoding="utf-8") as f:
                markdown_content = f.read()
        else:
            markdown_content = step_2_extract_markdown.extract_content_as_markdown(local_pdf_path, content_hash)

        # --- STEP 3: STRUCTURE JSON (BATCH API) ---
        structured_json_path = os.path.join(config.STRUCTURED_JSON_DIR, f"{content_hash}.json")
        
        if os.path.exists(structured_json_path):
            print(f"[SKIP] Step 3: Structured JSON for hash {content_hash} already exists.")
        else:
            structured_json_path = step_3_structure_json.structure_markdown_to_json(
                openai_client, markdown_content, PDF_URL, content_hash
            )

        # --- SAFETY CHECK / GRACEFUL EXIT FOR BATCH API ---
        # If the batch is still processing, Step 3 returns None.
        if not structured_json_path:
            print("\n⚠️ Pipeline paused: Waiting for OpenAI Batch API to complete.")
            print("Run this script again later to check the status, download the results, and continue.")
            return  # Exit gracefully here, DO NOT proceed to Step 4

        # --- STEP 4: EMBEDDINGS ---
        normalized_json_path = os.path.join(config.STRUCTURED_JSON_DIR, f"{content_hash}_normalized.json")
        embeddings_path = os.path.join(config.EMBEDDINGS_DIR, f"{content_hash}_embeddings.json")
        
        if os.path.exists(embeddings_path) and os.path.exists(normalized_json_path):
            print(f"[SKIP] Step 4: Embeddings for hash {content_hash} already exist.")
        else:
            normalized_json_path, embeddings_path = step_4_create_embeddings.create_embeddings(
                openai_client, structured_json_path, content_hash
            )

        # --- STEP 5: MAPPING ---
        mapped_json_path = step_5_create_mapping.create_bulk_mapping(
            normalized_json_path, 
            embeddings_path, 
            url_base_filename, 
            PRIMARY_PART_NUMBER, 
            PDF_URL
        )

        # --- STEP 6: INGESTION ---
        if mapped_json_path:
            step_6_ingest_into_es.ingest_to_elasticsearch(mapped_json_path)
        
        print("\n✅ --- MANUAL EXECUTION COMPLETED --- ✅")

    except Exception as e:
        print(f"\n❌ --- MANUAL EXECUTION FAILED --- ❌")
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    run_manually()