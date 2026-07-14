import os
import requests
import utils
import config

def download_pdf(pdf_url: str) -> tuple[str, str]:
    """
    Downloads a PDF and returns (local_path, content_hash).
    Uses content hashing to detect duplicates even if URLs are different.
    """
    print(f"\n--- Step 1: Downloading PDF ---")
    
    # Create a temporary filename for the initial download
    temp_filename = "temp_download_under_process.pdf"
    temp_path = os.path.join(config.DOWNLOAD_DIR, temp_filename)
    
    print(f"URL: {pdf_url}")

    try:
        # 1. Download the file
        response = requests.get(pdf_url, stream=True)
        response.raise_for_status()
        with open(temp_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        # 2. Calculate Content Hash
        content_hash = utils.get_file_hash(temp_path)
        
        # 3. Determine Final Path based on Hash
        final_pdf_path = os.path.join(config.DOWNLOAD_DIR, f"{content_hash}.pdf")
        
        # If we already have this file content, delete temp and use existing
        if os.path.exists(final_pdf_path):
            print(f">>> Content already exists (Hash: {content_hash}). Skipping duplicate download.")
            os.remove(temp_path)
        else:
            os.rename(temp_path, final_pdf_path)
            print(f">>> Successfully downloaded and hashed: {final_pdf_path}")
            
        return final_pdf_path, content_hash

    except Exception as e:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        print(f"Error: Failed to download the PDF. {e}")
        raise