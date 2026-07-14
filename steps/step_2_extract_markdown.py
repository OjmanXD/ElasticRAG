# import os
# import fitz  # PyMuPDF
# import pandas as pd
# import pytesseract
# from PIL import Image
# import io
# import utils
# import config # <-- make sure config is imported

# # If a Tesseract path is specified in the config, set it for pytesseract
# if config.TESSERACT_CMD_PATH:
#     pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_CMD_PATH

# def _ocr_page(page: fitz.Page) -> str:
#     """
#     Performs OCR on a single PDF page and returns the extracted text,
#     wrapped in a clear delimiter for the LLM.
#     """
#     # Render the page to an image (pixmap)
#     pix = page.get_pixmap(dpi=300)
#     img_data = pix.tobytes("png")
#     image = Image.open(io.BytesIO(img_data))
    
#     # Perform OCR using Tesseract
#     try:
#         # We no longer need the error handling for TesseractNotFoundError here
#         # because if the path is wrong, it will fail loudly on startup, which is better.
#         ocr_text = pytesseract.image_to_string(image, lang='eng')
#     except Exception as e:
#         print(f"An error occurred during OCR processing: {e}")
#         # Optionally re-raise or return an empty string
#         raise
        
#     # Wrap the raw OCR text in a markdown block for clarity
#     return f"""
# --- OCR EXTRACTION FOR IMAGE-BASED PAGE START ---
# {ocr_text}
# --- OCR EXTRACTION FOR IMAGE-BASED PAGE END ---
# """

# def extract_content_as_markdown(pdf_path: str, base_filename: str) -> str:
#     """
#     Extracts content from a PDF using a hybrid approach: tries digital extraction first
#     and falls back to OCR for image-based pages. Saves the result to a file.
#     """
#     print(f"\n--- Step 2: Extracting Content to Markdown (Hybrid Approach) ---")
#     print(f"Processing file: {pdf_path}")
#     output_md_path = os.path.join(config.MARKDOWN_DIR, f"{base_filename}.md")

#     try:
#         doc = fitz.open(pdf_path)
#     except Exception as e:
#         print(f"Error opening PDF file '{pdf_path}': {e}")
#         raise

#     full_text_pages = []
#     for page_num, page in enumerate(doc):
#         # First, try a quick digital text extraction to check if the page is scanned
#         digital_text = page.get_text().strip()
        
#         # --- HYBRID LOGIC DECISION POINT ---
#         if len(digital_text) < config.MIN_TEXT_CHAR_THRESHOLD:
#             print(f"  > Page {page_num + 1} has minimal digital text ({len(digital_text)} chars). Falling back to OCR.")
#             page_content = _ocr_page(page)
#             full_text_pages.append(page_content)
#         else:
#             print(f"  > Page {page_num + 1} has sufficient digital text. Processing digitally.")
#             # This is the original digital extraction logic
#             tables = page.find_tables()
#             table_bboxes = [fitz.Rect(t.bbox) for t in tables]
#             blocks = page.get_text("dict")["blocks"]
            
#             page_content_parts = []
#             for b in blocks:
#                 block_rect = fitz.Rect(b["bbox"])
#                 if any(block_rect.intersects(table_bbox) for table_bbox in table_bboxes):
#                     continue
#                 for l in b.get("lines", []):
#                     line_text_parts = []
#                     for s in l.get("spans", []):
#                         text = s["text"].strip()
#                         if "bold" in s["font"].lower():
#                             line_text_parts.append(f"**{text}**")
#                         else:
#                             line_text_parts.append(text)
#                     page_content_parts.append(" ".join(line_text_parts))
            
#             for i, table in enumerate(tables):
#                 page_content_parts.append(f"\n--- TABLE {i+1} START ---\n")
#                 df = table.to_pandas()
#                 if not all(str(col).startswith('Unnamed:') for col in df.columns):
#                      md_table = df.to_markdown(index=False)
#                 else:
#                      md_table = df.to_markdown(index=False, header=False)
#                 page_content_parts.append(md_table)
#                 page_content_parts.append(f"\n--- TABLE {i+1} END ---\n")

#             full_text_pages.append("\n".join(page_content_parts))
    
#     print(f"\nContent extraction complete. Found {len(full_text_pages)} pages.")
#     final_markdown = "\n\n--- PAGE BREAK ---\n\n".join(full_text_pages)

#     # Save the extracted markdown to a file
#     try:
#         with open(output_md_path, "w", encoding="utf-8") as f:
#             f.write(final_markdown)
#         print(f">>> Successfully saved hybrid extracted markdown to: {output_md_path}")
#     except IOError as e:
#         print(f"Error saving markdown file: {e}")
#         raise

#     return final_markdown



import os
import fitz  # PyMuPDF
import pandas as pd
import pytesseract
from PIL import Image
import io
import utils
import config

# Set Tesseract command path if specified in config
if config.TESSERACT_CMD_PATH and os.path.exists(config.TESSERACT_CMD_PATH):
    pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_CMD_PATH

# --- HELPER FUNCTIONS ---

def _ocr_image_from_bytes(image_bytes: bytes) -> str:
    """Helper function to perform OCR on an image provided as bytes."""
    try:
        image = Image.open(io.BytesIO(image_bytes))
        ocr_text = pytesseract.image_to_string(image, lang='eng')
        if ocr_text.strip():
            return f"\n--- OCR FROM IMAGE START ---\n{ocr_text.strip()}\n--- OCR FROM IMAGE END ---\n"
    except Exception as e:
        print(f"    > Warning: Could not perform OCR on an image. Error: {e}")
    return ""

def _extract_rich_components(page: fitz.Page, doc: fitz.Document) -> str:
    """Extracts rich components: formatted text, tables, and OCR'd images."""
    page_content_parts = []
    
    # 1. Extract Digital Text Blocks and Tables
    tables = page.find_tables()
    table_bboxes = [fitz.Rect(t.bbox) for t in tables]
    blocks = page.get_text("dict")["blocks"]
    
    for b in blocks:
        if any(fitz.Rect(b["bbox"]).intersects(table_bbox) for table_bbox in table_bboxes):
            continue
        for l in b.get("lines", []):
            line_parts = [f"**{s['text'].strip()}**" if "bold" in s["font"].lower() else s["text"].strip() for s in l.get("spans", [])]
            page_content_parts.append(" ".join(line_parts))
            
    for i, table in enumerate(tables):
        page_content_parts.append(f"\n--- TABLE {i+1} START ---\n")
        df = table.to_pandas()
        has_header = not all(str(col).startswith('Unnamed:') for col in df.columns)
        md_table = df.to_markdown(index=False, headers=(df.columns if has_header else []))
        page_content_parts.append(md_table)
        page_content_parts.append(f"\n--- TABLE {i+1} END ---\n")

    # 2. Extract and OCR Images (if enabled)
    if config.OCR_IMAGES_ON_ALL_PAGES:
        for img_index, img in enumerate(page.get_images(full=True)):
            xref = img[0]
            base_image = doc.extract_image(xref)
            if base_image["width"] >= config.MIN_IMAGE_SIZE_FOR_OCR and base_image["height"] >= config.MIN_IMAGE_SIZE_FOR_OCR:
                page_content_parts.append(_ocr_image_from_bytes(base_image["image"]))

    return "\n".join(filter(None, page_content_parts))

def _extract_layout_preserved_text(page: fitz.Page, char_width=3, line_height=11) -> str:
    """Extracts text by creating a character canvas to preserve layout."""
    canvas_cols = int(page.rect.width // char_width) + 1
    canvas_rows = int(page.rect.height // line_height) + 1
    canvas = [[" " for _ in range(canvas_cols)] for _ in range(canvas_rows)]

    for word in page.get_text("words"):
        x0, y0, _, _, text, *_ = word
        col, row = int(x0 // char_width), int(y0 // line_height)
        if 0 <= row < canvas_rows and 0 <= col + len(text) < canvas_cols:
            for i, char in enumerate(text):
                canvas[row][col + i] = char
                
    return "\n".join("".join(line).rstrip() for line in canvas if any(c != " " for c in line))

# --- MAIN EXTRACTION FUNCTION ---

def extract_content_as_markdown(pdf_path: str, base_filename: str) -> str:
    """
    Extracts content using the "Triple-Threat" Hybrid Approach and saves it.
    """
    print(f"\n--- Step 2: Extracting Content (Triple-Threat Hybrid) ---")
    print(f"Processing file: {pdf_path}")
    output_md_path = os.path.join(config.MARKDOWN_DIR, f"{base_filename}.md")

    try:
        doc = fitz.open(pdf_path)
    except Exception as e:
        print(f"Error opening PDF file '{pdf_path}': {e}")
        raise

    all_page_blocks = []
    for page_num, page in enumerate(doc):
        print(f"  > Processing page {page_num + 1}/{len(doc)}...")
        
        # 1. Get the Primary Rich Content
        rich_content = _extract_rich_components(page, doc)
        
        # 2. Get the Supplementary Layout-Preserved Text
        layout_text = _extract_layout_preserved_text(page)
        
        # 3. Combine them into a single block for the LLM
        combined_block = (
            "--- PRIMARY RICH CONTENT START ---\n"
            f"{rich_content}\n"
            "--- PRIMARY RICH CONTENT END ---\n\n"
            "--- SUPPLEMENTARY LAYOUT-PRESERVED TEXT START ---\n"
            f"{layout_text}\n"
            "--- SUPPLEMENTARY LAYOUT-PRESERVED TEXT END ---"
        )
        all_page_blocks.append(combined_block)
    
    print(f"\nContent extraction complete.")
    final_markdown = "\n\n--- PAGE BREAK ---\n\n".join(all_page_blocks)

    try:
        with open(output_md_path, "w", encoding="utf-8") as f:
            f.write(final_markdown)
        print(f">>> Successfully saved 'Triple-Threat' markdown to: {output_md_path}")
    except IOError as e:
        print(f"Error saving markdown file: {e}")
        raise

    return final_markdown