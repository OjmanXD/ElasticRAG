# import sys
# import argparse
# from elasticsearch import Elasticsearch
# import config

# def main():
#     """
#     A command-line tool to delete all documents from an Elasticsearch index
#     that match a specific document_name (PDF URL).
#     """
#     parser = argparse.ArgumentParser(
#         description="Delete all documents from an index based on the source document_name (URL).",
#         formatter_class=argparse.RawTextHelpFormatter
#     )
#     parser.add_argument(
#         "document_url", 
#         help="The full URL of the source PDF whose documents you want to delete.\n"
#              "Example: 'https://.../Kamvalok_1711DL-AL15_SS.pdf'"
#     )
#     parser.add_argument(
#         "--index",
#         default=config.ES_INDEX_NAME,
#         help=f"The Elasticsearch index to target (default: {config.ES_INDEX_NAME})."
#     )
#     parser.add_argument(
#         "--yes",
#         "-y",
#         action="store_true",
#         help="Bypass the interactive confirmation prompt. Use with caution."
#     )
#     args = parser.parse_args()

#     # --- Step 1: Validate configuration and connect to Elasticsearch ---
#     if not all([config.ELASTIC_URL, config.ELASTIC_API_KEY]):
#         print("ERROR: ELASTIC_URL or ELASTIC_API_KEY not found in your environment or .env file.")
#         sys.exit(1)

#     try:
#         print(f"Connecting to Elasticsearch at {config.ELASTIC_URL}...")
#         client = Elasticsearch(
#             hosts=[config.ELASTIC_URL],
#             api_key=config.ELASTIC_API_KEY,
#             verify_certs=True
#         )
#         if not client.ping():
#             raise ConnectionError("Connection failed.")
#         print("Connection successful.")
#     except Exception as e:
#         print(f"ERROR: Could not connect to Elasticsearch. {e}")
#         sys.exit(1)

#     # --- Step 2: Build the 'delete by query' body ---
#     query_body = {
#         "query": {
#             "term": {
#                 # Use '.keyword' for an exact, case-sensitive match on the URL.
#                 # This is more precise than 'match' for this use case.
#                 "document_name.keyword": {
#                     "value": args.document_url
#                 }
#             }
#         }
#     }

#     # --- Step 3: SAFETY CHECK ---
#     # Perform a search first to show what will be deleted.
#     print("\n--- SAFETY CHECK ---")
#     print(f"Searching for documents in index '{args.index}' from source:")
#     print(f"'{args.document_url}'")
    
#     try:
#         search_response = client.search(index=args.index, body=query_body, size=1000)
#         hits = search_response['hits']['hits']
#         count = len(hits)

#         if count == 0:
#             print("\nNo matching documents found. Nothing to delete.")
#             sys.exit(0)

#         print(f"\nFound {count} document(s) that will be deleted:")
#         # Show the first few document IDs as a sample
#         for i, hit in enumerate(hits[:10]):
#             print(f"  - ID: {hit['_id']}")
#         if count > 10:
#             print(f"  ... and {count - 10} more.")

#         # --- Step 4: Confirmation Prompt ---
#         if not args.yes:
#             confirm = input("\nAre you sure you want to delete these documents? (y/N): ")
#             if confirm.lower() != 'y':
#                 print("Operation cancelled by user.")
#                 sys.exit(0)
        
#         # --- Step 5: Execute the Delete By Query operation ---
#         print("\nProceeding with deletion...")
#         delete_response = client.delete_by_query(index=args.index, body=query_body)
        
#         print("\n✅ --- SUCCESS --- ✅")
#         print(f"Delete operation complete.")
#         print(f"  - Documents deleted: {delete_response.get('deleted', 0)}")
#         if delete_response.get('failures'):
#             print(f"  - Failures: {len(delete_response.get('failures'))}")
#             print("Warning: Some documents failed to delete. Check Elasticsearch logs for details.")

#     except Exception as e:
#         print(f"\n❌ --- FAILED --- ❌")
#         print(f"An error occurred during the operation: {e}")

# if __name__ == "__main__":
#     main()


import os
from elasticsearch import Elasticsearch
import config

def delete_documents_by_pdf(pdf_url_to_delete: str):
    """
    Deletes all documents in the Elasticsearch index that match the given PDF URL.
    """
    print(f"\n--- Deleting Documents for: {pdf_url_to_delete} ---")
    
    # 1. Validate Environment
    if not all([config.ELASTIC_URL, config.ELASTIC_API_KEY]):
        print("Error: Missing ELASTIC_URL or ELASTIC_API_KEY in .env")
        return

    # 2. Connect to Elasticsearch
    try:
        client = Elasticsearch(
            hosts=[config.ELASTIC_URL], 
            api_key=config.ELASTIC_API_KEY,
            verify_certs=True
        )
        if not client.ping():
            raise ConnectionError("Could not connect to Elasticsearch.")
    except Exception as e:
        print(f"Connection Error: {e}")
        return

    # 3. Construct the Delete Query
    # We use a 'term' query because 'document_name' is mapped as a 'keyword'.
    # It requires an exact string match.
    query = {
        "query": {
            "term": {
                "document_name": pdf_url_to_delete
            }
        }
    }

    # 4. Execute Deletion
    try:
        # Check if index exists first
        if not client.indices.exists(index=config.ES_INDEX_NAME):
            print(f"Index '{config.ES_INDEX_NAME}' does not exist.")
            return

        print(f"Executing delete_by_query on index '{config.ES_INDEX_NAME}'...")
        response = client.delete_by_query(
            index=config.ES_INDEX_NAME, 
            body=query, 
            refresh=True # Force refresh so results are immediately visible
        )

        # 5. Report Results
        deleted_count = response.get('deleted', 0)
        failures = response.get('failures', [])
        
        print(f"\n>>> Deletion Complete.")
        print(f"  - Documents deleted: {deleted_count}")
        
        if failures:
            print(f"  - Failures: {failures}")
        
        if deleted_count == 0:
            print("  (Warning: 0 documents were deleted. Check if the URL matches exactly what is in the index.)")

    except Exception as e:
        print(f"Error during deletion: {e}")

if __name__ == "__main__":
    # --- USAGE ---
    # Paste the exact URL you want to remove here:
    TARGET_PDF_URL = "https://cdn.dylog.ai/documents/Weatherhead_H14504-250R_CAT.pdf"
    
    delete_documents_by_pdf(TARGET_PDF_URL)