import os
from supabase import create_client

url = "https://rfkoylpcuptzkakmqotq.supabase.co"
key = os.environ["SUPABASE_KEY"]

client = create_client(url, key)
table = "mod01_programs"
try:
    # Use select('*') with count and limit 1 to get exact count without big fetch
    resp = client.table(table).select('*', count='exact').limit(1).execute()
    print(f"Response Object: {resp}")
    print(f"Attribute count: {resp.count}")
    print(f"Has data: {len(resp.data) if resp.data else 0}")
except Exception as e:
    print(f"Error: {e}")
