import sqlite3
from datetime import datetime, timezone

DB_PATH = "autopsy.db"

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Creates the tables if they don't exist."""
    with get_db_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS pools (
                pool_id TEXT PRIMARY KEY,
                token_mint TEXT,
                dex TEXT,
                created_at TEXT,
                first_seen_at TEXT,
                first_liquidity_usd REAL,
                cohort TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS snapshots (
                pool_id TEXT,
                taken_at TEXT,
                age_hours REAL,
                liquidity_usd REAL,
                volume_24h_usd REAL,
                price_usd REAL,
                fdv_usd REAL,
                PRIMARY KEY (pool_id, taken_at)
            )
        """)
        conn.commit()

def upsert_pool_and_snapshot(pool_data):
    """Inserts a new pool and its first snapshot if it meets the $5k rule."""
    
    attrs = pool_data.get("attributes", {})
    liquidity_str = attrs.get("reserve_in_usd", "0")
    
    try:
        liquidity = float(liquidity_str) if liquidity_str else 0.0
    except ValueError:
        liquidity = 0.0

    if liquidity < 5000:
        return False # Skip dust pools

    # Clean up the IDs by removing the "solana_" prefix
    raw_pool_id = pool_data["id"]
    pool_id = raw_pool_id.replace("solana_", "") 
    
    raw_token_mint = pool_data["relationships"]["base_token"]["data"]["id"]
    token_mint = raw_token_mint.replace("solana_", "") 
    
    dex = pool_data["relationships"]["dex"]["data"]["id"]
    created_at = attrs.get("pool_created_at")
    
    now_utc = datetime.now(timezone.utc).isoformat()
    
    try:
        vol_24h = float(attrs.get("volume_usd", {}).get("h24", "0") or 0)
        price = float(attrs.get("base_token_price_usd", "0") or 0)
        fdv = float(attrs.get("fdv_usd", "0") or 0)
    except ValueError:
        vol_24h, price, fdv = 0.0, 0.0, 0.0
    
    with get_db_connection() as conn:
        try:
            conn.execute("""
                INSERT INTO pools (pool_id, token_mint, dex, created_at, first_seen_at, first_liquidity_usd, cohort)
                VALUES (?, ?, ?, ?, ?, ?, 'forward')
            """, (pool_id, token_mint, dex, created_at, now_utc, liquidity))
            
            conn.execute("""
                INSERT INTO snapshots (pool_id, taken_at, age_hours, liquidity_usd, volume_24h_usd, price_usd, fdv_usd)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                pool_id, now_utc, 0.0, liquidity, vol_24h, price, fdv
            ))
            conn.commit()
            return True
        except sqlite3.IntegrityError as e:
            print(f"IntegrityError for {pool_id}: {e}")
            return False
        except Exception as e:
            print(f"Database error for {pool_id}: {e}")
            return False