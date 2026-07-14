import os
import json
import time
import utils
import config

# File to track the current active batch ID
BATCH_STATUS_FILE = os.path.join(config.OUTPUT_DIR, "batch_job_status.json")

def _create_batch_file(markdown_content: str, base_filename: str) -> str:
    """Creates the JSONL file required for OpenAI Batch API."""
    print("  > Preparing JSONL file for Batch API...")
    pages = [p.strip() for p in markdown_content.split("\n\n--- PAGE BREAK ---\n\n") if p.strip()]
    
    jsonl_path = os.path.join(config.OUTPUT_DIR, f"{base_filename}_batch_requests.jsonl")
    
    with open(jsonl_path, 'w', encoding='utf-8') as f:
        i = 0
        while i < len(pages):
            start_page_num = i + 1
            end_idx = min(i + config.ETL_BATCH_SIZE, len(pages))
            page_text_batch = "\n---\n".join(pages[i:end_idx])
            
            # --- ORIGINAL PROMPT ---
            prompt = f"""
You are an expert-level information extraction system. Your sole mission is to parse text from an industrial product catalog and transform it into a highly structured, part-centric JSON.

**Input Format per Page:**
You will receive text for each page in two distinct blocks:
1.  `PRIMARY RICH CONTENT`: This is your main source. It contains structured information like **bold text**, tables, and text from images (marked with OCR delimiters).
2.  `SUPPLEMENTARY LAYOUT-PRESERVED TEXT`: This is a plain text "safety net" that preserves the visual layout of the page.

**Your Primary Task:**
Synthesize information from **BOTH** blocks to create the most complete and accurate JSON representation possible. Use the `PRIMARY` block as your foundation, and use the `SUPPLEMENTARY` block to find and add any text or details that the primary block may have missed. Do not create duplicate entries if information appears in both blocks.

**JSON Schema and Rules:**
For each distinct product or product series you identify, you MUST create a JSON object with the following keys:
1.  `"part_name"`: The name or series of the product (e.g., "Series SC101").
2.  `"part_number"`: The primary part number or series identifier (e.g., "SC101").
3.  `"part_description"`: A concise description of the product.
4.  `"specifications"`: A comprehensive nested object containing ALL technical details.

**Critical Instructions for the `"specifications"` Object:**
- **Tables of Sizes:** If you encounter a table, you MUST create a `"sizes"` key. The value of `"sizes"` must be an **array of objects**, where each object represents a single row.
- **Lists of Features:** If you encounter a bulleted or itemized list of features, you MUST create a `"features"` key. The value must be an **array of strings**.
- **All Other Data:** Any other technical detail MUST be captured as a simple **key-value pair** directly inside the `"specifications"` object.
- **Catch-All for Remaining Information:** After extracting all structured data, if there is any leftover text from either block (general prose, marketing slogans, footnotes) that does not fit the categories above, you MUST create a `"remaining_information"` key. The value must be an **array of strings**. This is a critical final step to ensure zero data loss.

**Final Output Constraints:**
- Your entire output must be a single, valid JSON object starting with `{{ "parts": [...] }}`.
- Do NOT include any text, explanations, or markdown code fences before or after the JSON.
- If no products are found, return `{{ "parts": [] }}`.
- Do not omit any data. If it's in the text from either block, it must be in the JSON.

Proceed with the analysis of the following text from page(s) starting around page {start_page_num}.

Markdown Text:
\"\"\"
{page_text_batch}
\"\"\"
"""
            # Create Batch Request Object
            request_obj = {
                "custom_id": f"req_page_{start_page_num}",
                "method": "POST",
                "url": "/v1/chat/completions",
                "body": {
                    "model": config.LLM_MODEL, 
                    "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"}
                }
            }
            
            f.write(json.dumps(request_obj) + "\n")
            
            increment = config.ETL_BATCH_SIZE - config.ETL_OVERLAP_SIZE
            i += increment if increment > 0 else 1

    return jsonl_path

def structure_markdown_to_json(client, markdown_content: str, pdf_url: str, base_filename: str) -> str | None:
    """
    Manages the OpenAI Batch API lifecycle.
    Returns path to output file if complete, or None if processing.
    """
    print(f"\n--- Step 3: Structuring Content (Batch API: {config.LLM_MODEL}) ---")
    output_json_path = os.path.join(config.STRUCTURED_JSON_DIR, f"{base_filename}.json")

    # 1. CHECK STATUS
    if os.path.exists(BATCH_STATUS_FILE):
        with open(BATCH_STATUS_FILE, 'r') as f:
            status_data = json.load(f)
        
        batch_id = status_data.get("batch_id")
        print(f"Found active batch ID: {batch_id}")
        
        try:
            batch = client.batches.retrieve(batch_id)
            print(f"Batch Status: {batch.status.upper()}")
            
            if batch.status == "completed":
                print("Batch completed. Downloading results...")
                
                if batch.output_file_id:
                    file_response = client.files.content(batch.output_file_id)
                    file_content = file_response.text
                    
                    aggregated_parts = []
                    # Parse JSONL response
                    for line in file_content.splitlines():
                        if not line.strip(): continue
                        res = json.loads(line)
                        try:
                            # Response content is nested in body -> choices -> message -> content
                            content_str = res['response']['body']['choices'][0]['message']['content']
                            data = json.loads(content_str)
                            if "parts" in data and isinstance(data["parts"], list):
                                aggregated_parts.extend(data["parts"])
                        except Exception as e:
                            print(f"Error parsing batch result line: {e}")

                    # Save consolidated JSON
                    final_json = {
                        "catalog_title": pdf_url,
                        "parts": aggregated_parts
                    }
                    with open(output_json_path, "w", encoding="utf-8") as f:
                        json.dump(final_json, f, indent=2, ensure_ascii=False)
                    
                    print(f">>> Saved final JSON to: {output_json_path}")
                    os.remove(BATCH_STATUS_FILE) # Clean up status
                    return output_json_path
                else:
                    print("Error: Batch finished but output_file_id is missing.")
                    return None

            elif batch.status in ["failed", "expired", "cancelled"]:
                print(f"Batch failed ({batch.status}). Removing status file to allow retry.")
                os.remove(BATCH_STATUS_FILE)
                return None
            else:
                print(f"Batch is still processing. Please wait.")
                return None

        except Exception as e:
            print(f"Error checking batch status: {e}")
            return None

    # 2. SUBMIT NEW BATCH
    else:
        print("No active batch. Creating new submission...")
        jsonl_path = _create_batch_file(markdown_content, base_filename)
        
        try:
            print(f"Uploading batch file: {jsonl_path}...")
            batch_input_file = client.files.create(
                file=open(jsonl_path, "rb"),
                purpose="batch"
            )
            
            print(f"Starting batch job ({config.LLM_MODEL})...")
            batch_job = client.batches.create(
                input_file_id=batch_input_file.id,
                endpoint="/v1/chat/completions",
                completion_window="24h",
                metadata={"description": f"Extraction: {base_filename}"}
            )
            
            status_data = {
                "batch_id": batch_job.id,
                "file_id": batch_input_file.id,
                "created_at": time.time()
            }
            with open(BATCH_STATUS_FILE, 'w') as f:
                json.dump(status_data, f)
                
            print(f">>> BATCH SUBMITTED. ID: {batch_job.id}")
            return None
            
        except Exception as e:
            print(f"Error submitting batch: {e}")
            return None