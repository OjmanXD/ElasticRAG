import argparse
import sys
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

def main():
    """Main pipeline to process a PDF from URL to Elasticsearch."""
    parser = argparse.ArgumentParser(description="Full ETL pipeline for processing industrial product catalogs.")
    parser.add_argument("pdf_url", type=str, help="The public URL of the PDF to process.")
    parser.add_argument("primary_part_number", type=str, help="The primary part number to associate with all extracted data.")
    args = parser.parse_args()

    try:
        # --- Initial Setup ---
        config.validate_env_vars()
        utils.setup_directories()
        client = utils.initialize_openai_client()
        base_filename = utils.get_base_filename_from_url(args.pdf_url)

        # --- Execute Pipeline Steps ---
        # 1. Download PDF from URL
        local_pdf_path = step_1_download_pdf.download_pdf(args.pdf_url)

        # 2. Extract content to Markdown
        markdown_content = step_2_extract_markdown.extract_content_as_markdown(local_pdf_path, base_filename)
        if not markdown_content:
            raise ValueError("Markdown extraction resulted in empty content. Halting pipeline.")

        # 3. Structure Markdown to JSON using LLM
        structured_json_path = step_3_structure_json.structure_markdown_to_json(client, markdown_content, args.pdf_url, base_filename)
        if not structured_json_path:
            raise ValueError("JSON structuring failed or produced no output file. Halting pipeline.")

        # 4. Create embeddings for each part
        embeddings_path = step_4_create_embeddings.create_embeddings(client, structured_json_path, base_filename)
        if not embeddings_path:
            raise ValueError("Embedding creation failed or produced no output file. Halting pipeline.")

        # 5. Create the final mapping for ES Ingestion
        mapped_json_path = step_5_create_mapping.create_bulk_mapping(
            structured_json_path, embeddings_path, base_filename, args.primary_part_number, args.pdf_url
        )
        if not mapped_json_path:
            raise ValueError("Bulk mapping failed or produced no output file. Halting pipeline.")

        # 6. Ingest data into Elasticsearch
        step_6_ingest_into_es.ingest_to_elasticsearch(mapped_json_path)
        
        print("\n✅ --- PIPELINE COMPLETED SUCCESSFULLY --- ✅")

    except Exception as e:
        print(f"\n❌ --- PIPELINE FAILED --- ❌")
        print(f"An error occurred: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()