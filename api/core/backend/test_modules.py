import os
from supabase import create_client
url = 'https://rfkoylpcuptzkakmqotq.supabase.co'
key = os.environ["SUPABASE_KEY"]
client = create_client(url, key)
try:
    print("Mod01 Programs:", client.table('mod01_programs').select('*').limit(3).execute())
except Exception as e: print("error", e)
try:
    print("Mod05 Companies:", client.table('mod05_companies').select('*').limit(3).execute())
except Exception as e: print("error", e)
