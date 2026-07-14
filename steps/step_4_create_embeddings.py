import os
import json
import utils
import config
import math

# (The _convert_part_to_text function remains the same as before)
def _convert_part_to_text(part_data: dict) -> str:
    # ... (no changes needed in this helper function)
    text_blocks = []
    text_blocks.append(f"Part Name: {part_data.get('part_name', 'N/A')}")
    if part_data.get('part_number'):
        text_blocks.append(f"Part Number: {part_data.get('part_number')}")
    text_blocks.append(f"Description: {part_data.get('part_description', 'N/A')}")
    specs = part_data.get('specifications', {})
    if specs:
        text_blocks.append("\nSpecifications:")
        for key, value in specs.items():
            if key == "features" and isinstance(value, list):
                features_str = "\n  - " + "\n  - ".join(value)
                text_blocks.append(f"  Features:{features_str}")
            elif key == "sizes" and isinstance(value, list):
                text_blocks.append("  Sizes and Variations:")
                for size_info in value:
                    size_details = []
                    for sk, sv in size_info.items():
                        if isinstance(sv, dict):
                            packing_str = ", ".join([f"{pk}: {pv}" for pk, pv in sv.items()])
                            size_details.append(f"    - {sk.replace('_', ' ').title()}: {packing_str}")
                        else:
                            size_details.append(f"    - {sk.replace('_', ' ').title()}: {sv}")
                    text_blocks.append("\n".join(size_details))
                    text_blocks.append("    ---")
            else:
                text_blocks.append(f"  - {key.replace('_', ' ').title()}: {value}")
    return "\n".join(text_blocks)


def _split_large_part(part_data: dict) -> list[dict]:
    """Splits a part object with oversized text content into smaller sub-parts."""
    print(f"    > Oversized part detected: '{part_data.get('part_name')}'. Splitting into smaller chunks...")
    
    # Combine the most likely text-heavy fields into a single block to be split
    text_to_split = []
    if part_data.get('part_description'):
        text_to_split.append(part_data['part_description'])
    if part_data.get('specifications', {}).get('remaining_information'):
        text_to_split.extend(part_data['specifications']['remaining_information'])
    
    # Split by paragraphs (double newlines)
    paragraphs = "\n\n".join(text_to_split).split('\n\n')
    
    sub_parts = []
    current_chunk = ""
    for para in paragraphs:
        if len(current_chunk) + len(para) + 2 > config.MAX_CHAR_COUNT_FOR_EMBEDDING:
            if current_chunk: # Add the completed chunk as a new sub-part
                sub_parts.append(current_chunk)
                current_chunk = ""
        current_chunk += (para + "\n\n")
    if current_chunk: # Add the last remaining chunk
        sub_parts.append(current_chunk)

    new_part_objects = []
    total_chunks = len(sub_parts)
    for i, chunk in enumerate(sub_parts):
        new_part = {
            "part_name": f"{part_data.get('part_name')} (Part {i+1} of {total_chunks})",
            "part_number": part_data.get('part_number'),
            "part_description": chunk,
            # Carry over other simple specifications if they exist
            "specifications": {k: v for k, v in part_data.get('specifications', {}).items() if not isinstance(v, list)}
        }
        new_part_objects.append(new_part)
        
    print(f"    > Split into {total_chunks} smaller parts.")
    return new_part_objects

def create_embeddings(client, structured_json_path: str, base_filename: str) -> tuple[str, str]:
    print(f"\n--- Step 4: Creating Embeddings (with chunking) ---")
    
    output_embeddings_path = os.path.join(config.EMBEDDINGS_DIR, f"{base_filename}_embeddings.json")
    normalized_json_path = os.path.join(config.STRUCTURED_JSON_DIR, f"{base_filename}_normalized.json")

    if not os.path.exists(structured_json_path):
        raise FileNotFoundError(f"Error: Structured JSON file not found at '{structured_json_path}'")
        
    with open(structured_json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    if "parts" not in data or not data["parts"]:
        print("No 'parts' found in JSON file. Nothing to embed.")
        return "", ""

    # --- NORMALIZATION STEP ---
    print("\nNormalizing parts and checking for oversized content...")
    candidate_parts = []
    for part in data["parts"]:
        text_representation = _convert_part_to_text(part)
        if len(text_representation) > config.MAX_CHAR_COUNT_FOR_EMBEDDING:
            candidate_parts.extend(_split_large_part(part))
        else:
            candidate_parts.append(part)
    
    # --- EMBEDDING STEP (with alignment logic) ---
    final_successful_parts = []
    all_embeddings = []
    
    print(f"\nStarting embedding process for {len(candidate_parts)} parts...")
    for i, part in enumerate(candidate_parts):
        text_to_embed = _convert_part_to_text(part)
        print(f"  ({i+1}/{len(candidate_parts)}) Embedding part: '{part.get('part_name', 'Unknown')}'...")

        try:
            response = client.embeddings.create(input=text_to_embed, model=config.EMBEDDING_MODEL)
            # If successful, add both to our synced lists
            all_embeddings.append(response.data[0].embedding)
            final_successful_parts.append(part)
        except Exception as e:
            # If it fails (e.g., Token limit), we skip it and DON'T add it to final_successful_parts
            print(f"    ERROR: Could not embed part '{part.get('part_name', 'Unknown')}'. REMOVING from index. Error: {e}")
            continue

    print(f"\nEmbedding process complete. Successfully embedded {len(all_embeddings)} out of {len(candidate_parts)} parts.")

    if not all_embeddings:
        print("No embeddings were generated. Nothing to save.")
        return "", ""

    # --- SAVE SYNCHRONIZED DATA ---
    
    # 1. Save only the parts that were successfully embedded
    normalized_data = {
        "catalog_title": data.get("catalog_title"), 
        "parts": final_successful_parts
    }
    with open(normalized_json_path, 'w', encoding='utf-8') as f:
        json.dump(normalized_data, f, indent=2)
    print(f">> Saved synchronized parts list ({len(final_successful_parts)}) to: {normalized_json_path}")

    # 2. Save the embeddings
    with open(output_embeddings_path, 'w', encoding='utf-8') as f:
        json.dump(all_embeddings, f)
    print(f">> Successfully saved {len(all_embeddings)} embeddings to: {output_embeddings_path}")
        
    return normalized_json_path, output_embeddings_path