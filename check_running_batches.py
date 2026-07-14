import os
from datetime import datetime
from dotenv import load_dotenv
from openai import OpenAI

def list_openai_batches():

    # Load environment variables from .env
    load_dotenv()

    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise ValueError("OPENAI_API_KEY not found in .env file")

    # Initialize OpenAI client
    client = OpenAI(api_key=api_key)

    print("\n==============================")
    print(" OpenAI Batch Jobs Dashboard ")
    print("==============================\n")

    try:
        batches = client.batches.list()

        if not batches.data:
            print("No batches found on this account.")
            return

        for batch in batches.data[:3]:

            created_time = datetime.fromtimestamp(batch.created_at)

            print(f"Batch ID       : {batch.id}")
            print(f"Status         : {batch.status}")
            print(f"Created At     : {created_time}")

            if batch.request_counts:
                print(f"Total Requests : {batch.request_counts.total}")
                print(f"Completed      : {batch.request_counts.completed}")
                print(f"Failed         : {batch.request_counts.failed}")

            # Highlight active batches
            if batch.status in ["validating", "in_progress", "finalizing"]:
                print("⚡ ACTIVE BATCH")

            print("-" * 40)

    except Exception as e:
        print("Error retrieving batches:")
        print(e)


if __name__ == "__main__":
    list_openai_batches()