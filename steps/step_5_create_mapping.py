import os
import json
import config

def create_bulk_mapping(
    structured_json_path: str,
    embeddings_json_path: str,
    base_filename: str,
    primary_part_number: str,
    pdf_url: str
) -> str:
    """
    Maps structured data and embeddings into a final JSON format for bulk ingestion.
    """
    print(f"\n--- Step 5: Creating Bulk Mapping JSON ---")
    output_mapping_path = os.path.join(config.MAPPING_DIR, f"{base_filename}_{primary_part_number}_mapped.json")

    if not os.path.exists(structured_json_path):
        raise FileNotFoundError(f"ERROR: Structured data file not found at '{structured_json_path}'")
    if not os.path.exists(embeddings_json_path):
        raise FileNotFoundError(f"ERROR: Embeddings file not found at '{embeddings_json_path}'")

    print(f"Loading structured data from: {structured_json_path}")
    with open(structured_json_path, 'r', encoding='utf-8') as f:
        structured_data = json.load(f)

    print(f"Loading embeddings from: {embeddings_json_path}")
    with open(embeddings_json_path, 'r', encoding='utf-8') as f:
        embeddings_list = json.load(f)

    parts_list = structured_data.get("parts")
    if not parts_list:
        print("Warning: No 'parts' found in structured data. Output will be empty.")
        return ""

    if len(parts_list) != len(embeddings_list):
        raise ValueError(f"FATAL ERROR: Mismatch between parts ({len(parts_list)}) and embeddings ({len(embeddings_list)}).")
        
    print(f"\nData loaded. Found {len(parts_list)} parts and {len(embeddings_list)} embeddings.")
    print(f"Mapping all chunks to primary part number: '{primary_part_number}'...")
    
    final_mapped_list = []
    for part_context, embedding in zip(parts_list, embeddings_list):
        record = {
            "part_number": primary_part_number,
            "document_name": pdf_url, # The document source is the original URL
            "embedding": embedding,
            "content": json.dumps(part_context) # Content is the stringified JSON of the part
        }
        final_mapped_list.append(record)

    print("Mapping complete.")
    
    if not final_mapped_list:
        print("No records were mapped. Nothing to save.")
        return ""
    
    try:
        with open(output_mapping_path, 'w', encoding='utf-8') as f:
            json.dump(final_mapped_list, f, indent=2)
        print(f"\n>>> Successfully saved the final mapped JSON to: {output_mapping_path}")
    except Exception as e:
        print(f"ERROR: Could not save the final JSON file. {e}")
        raise
        
    return output_mapping_path
