from dotenv import load_dotenv
load_dotenv()

import time
from datetime import datetime, timezone
from collector.client import fetch_new_pools
from collector.db import get_db_connection, init_db

def run_backfill(max_pages=50):
    init_db()
    print("Starting historical backfill...")
    
    page = 1
    total_inserted = 0
    
    while page <= max_pages:
        print(f"Fetching page {page}...")
        try:
            # We use 168 hours (7 days) to fetch pools that are at least a week old
            data = fetch_new_pools(page=page, min_age_hours=168)
        except Exception as e:
            print(f"API Error on page {page}: {e}")
            break

        pools_list = data.get("data", [])
        if not pools_list:
            print("No more pools returned. Stopping.")
            break

        for pool in pools_list:
            attrs = pool.get("attributes", {})
            created_at_str = attrs.get("pool_created_at")
            if not created_at_str:
                continue
                
            # Apply the $5k liquidity rule
            try:
                liquidity = float(attrs.get("reserve_in_usd", "0") or 0)
            except ValueError:
                liquidity = 0.0

            if liquidity < 5000:
                continue

            # Clean IDs
            pool_id = pool["id"].replace("solana_", "")
            token_mint = pool["relationships"]["base_token"]["data"]["id"].replace("solana_", "")
            dex = pool["relationships"]["dex"]["data"]["id"]
            
            # Insert (We set cohort='backfill')
            with get_db_connection() as conn:
                try:
                    conn.execute("""
                        INSERT INTO pools (pool_id, token_mint, dex, created_at, first_seen_at, first_liquidity_usd, cohort)
                        VALUES (?, ?, ?, ?, ?, ?, 'backfill')
                    """, (pool_id, token_mint, dex, created_at_str, datetime.now(timezone.utc).isoformat(), liquidity))
                    conn.commit()
                    total_inserted += 1
                except Exception:
                    pass

        time.sleep(0.5) 
        page += 1

    return total_inserted

if __name__ == "__main__":
    inserted = run_backfill(max_pages=100) # Increased to 100 pages
    print(f"Backfill complete! Inserted {inserted} historical pools.")