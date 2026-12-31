import os
from supabase import create_client
url = 'https://rfkoylpcuptzkakmqotq.supabase.co'
key = os.environ["SUPABASE_KEY"]
client = create_client(url, key)
try:
    print("Mod04 Sections:", client.table('mod04_sections').select('capacity, enrolled_count').limit(5).execute())
except Exception as e: print("error", e)
