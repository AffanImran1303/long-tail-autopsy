from collector.db import init_db, upsert_pool_and_snapshot
from collector.client import fetch_new_pools

def main():
    print("Initializing database...")
    init_db()
    
    print("Fetching new Solana pools from CoinGecko...")
    data = fetch_new_pools(page=1)
    
    pools_list = data.get("data", [])
    print(f"Found {len(pools_list)} pools returned by API.")
    
    inserted_count = 0
    for pool in pools_list:
        # We removed the buggy pre-filter here. db.py handles the $5k rule now.
        if upsert_pool_and_snapshot(pool):
            inserted_count += 1
            
    print(f"Successfully inserted {inserted_count} new pools.")

if __name__ == "__main__":
    main()