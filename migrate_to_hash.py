import os
import hashlib
import config
import utils

def get_file_hash(file_path: str) -> str:
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()

def migrate():
    print("--- Starting Migration to Hash-based Naming ---")
    
    # 1. Get list of all downloaded PDFs
    pdf_files = [f for f in os.listdir(config.DOWNLOAD_DIR) if f.endswith(".pdf")]
    
    for pdf_name in pdf_files:
        old_base = os.path.splitext(pdf_name)[0]
        # Ignore files that are already hex hashes (64 chars)
        if len(old_base) == 64 and all(c in "0123456789abcdef" for c in old_base):
            continue

        pdf_path = os.path.join(config.DOWNLOAD_DIR, pdf_name)
        file_hash = get_file_hash(pdf_path)
        print(f"\nProcessing: {old_base} -> {file_hash}")

        # Define mapping of old files to new files
        targets = [
            (config.DOWNLOAD_DIR, f"{old_base}.pdf", f"{file_hash}.pdf"),
            (config.MARKDOWN_DIR, f"{old_base}.md", f"{file_hash}.md"),
            (config.STRUCTURED_JSON_DIR, f"{old_base}.json", f"{file_hash}.json"),
            (config.STRUCTURED_JSON_DIR, f"{old_base}_normalized.json", f"{file_hash}_normalized.json"),
            (config.EMBEDDINGS_DIR, f"{old_base}_embeddings.json", f"{file_hash}_embeddings.json"),
        ]

        for folder, old_name, new_name in targets:
            old_file_path = os.path.join(folder, old_name)
            new_file_path = os.path.join(folder, new_name)

            if os.path.exists(old_file_path):
                # If the hash-named file already exists, we just delete the old one
                if os.path.exists(new_file_path) and old_file_path != new_file_path:
                    print(f"  > Target {new_name} exists. Deleting redundant old file.")
                    os.remove(old_file_path)
                else:
                    print(f"  > Renaming {old_name} to {new_name}")
                    os.rename(old_file_path, new_file_path)
            else:
                print(f"  > Skipping {old_name} (not found)")

    print("\n✅ Migration Complete! You can now use the hash-based pipeline.")

if __name__ == "__main__":
    migrate()