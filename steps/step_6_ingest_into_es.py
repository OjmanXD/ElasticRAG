import os
import json
import sys
from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk
import config
import utils

def _generate_bulk_actions(data, index_name):
    """
    Generator function to yield Elasticsearch bulk actions.
    This version creates a globally unique ID by deriving it from the 
    document_name (URL) field to prevent overwrites from different source files.
    """
    for i, record in enumerate(data):
        # --- STEP 2: The Core Logic Change ---
        # Get the full URL from the record
        pdf_url = record.get('document_name', '')
        
        # Use our existing utility function to extract a clean, unique filename
        base_filename = utils.get_base_filename_from_url(pdf_url)
        
        # Construct the new, robust, and globally unique document ID
        doc_id = f"{record.get('part_number', 'N/A')}_{base_filename}_{i}"
        
        # The _source of the document remains unchanged. No mapping modification needed.
        yield {
            "_index": index_name,
            "_id": doc_id,
            "_source": record
        }

def ingest_to_elasticsearch(mapped_json_path: str):
    """Connects to Elasticsearch and performs bulk ingestion of the mapped data."""
    print(f"\n--- Step 6: Ingesting Data into Elasticsearch ---")

    if not all([config.ELASTIC_URL, config.ELASTIC_API_KEY]):
        print("ERROR: ELASTIC_URL or ELASTIC_API_KEY not found. Check .env file.")
        return
    if not os.path.exists(mapped_json_path):
        print(f"ERROR: Input file not found at '{mapped_json_path}'. Aborting.")
        return

    with open(mapped_json_path, 'r', encoding='utf-8') as f:
        data_to_ingest = json.load(f)
    if not data_to_ingest:
        print("Data file is empty. Nothing to ingest.")
        return

    try:
        print(f"Connecting to Elasticsearch...")
        client = Elasticsearch(hosts=[config.ELASTIC_URL], api_key=config.ELASTIC_API_KEY, verify_certs=True)
        if not client.ping(): raise ConnectionError("Connection failed.")
        print("Connection successful.")
    except Exception as e:
        print(f"ERROR: Could not connect to Elasticsearch. {e}")
        return

    try:
        embedding_dim = len(data_to_ingest[0]['embedding'])
        print(f"Detected embedding dimension: {embedding_dim}")
        
        mapping = {
            "properties": {
                "embedding": {"type": "dense_vector", "dims": embedding_dim, "index": True, "similarity": "cosine"},
                "part_number": {"type": "keyword"},
                "document_name": {"type": "keyword"},
                "content": {"type": "text"} 
            }
        }
        
        if not client.indices.exists(index=config.ES_INDEX_NAME):
            print(f"Index '{config.ES_INDEX_NAME}' does not exist. Creating it...")
            client.indices.create(index=config.ES_INDEX_NAME, mappings=mapping)
        else:
            print(f"Index '{config.ES_INDEX_NAME}' already exists.")

    except Exception as e:
        print(f"ERROR: Failed to create or check index. {e}")
        return

    print(f"\nStarting bulk ingestion of {len(data_to_ingest)} documents into '{config.ES_INDEX_NAME}'...")
    try:
        with client.options(request_timeout=120):
            success, failed = bulk(
                client,
                _generate_bulk_actions(data_to_ingest, config.ES_INDEX_NAME),
                chunk_size=10,
                raise_on_error=False,
                raise_on_exception=True
            )
        
        print(f"\n>>> Ingestion complete.")
        print(f"  - Successfully indexed: {success} documents")
        print(f"  - Failed to index: {len(failed)} documents")
        
        if failed:
            print("\n--- DETAILS OF FAILED DOCUMENTS (first 10) ---")
            for i, fail_item in enumerate(failed[:10]):
                error_info = fail_item.get('index', {})
                print(f"\n{i+1}. Failure Details: {error_info.get('error')}")

    except Exception as e:
        print(f"ERROR: A critical exception occurred during the bulk operation. {e}")