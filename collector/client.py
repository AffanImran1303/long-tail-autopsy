import httpx
import os
import time
from tenacity import retry, stop_after_attempt, wait_exponential

BASE_URL = "https://pro-api.coingecko.com/api/v3"
API_KEY = os.environ.get("COINGECKO_API_KEY")

if not API_KEY:
    raise ValueError("COINGECKO_API_KEY environment variable is missing.")

@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=10))
def fetch_new_pools(page=1):
    """Fetches new pools from the megafilter endpoint."""
    # Sleep to respect the ~300 RPM rate limit (0.2s per request)
    time.sleep(0.2) 
    
    headers = {"x-cg-pro-api-key": API_KEY}
    params = {
        "networks": "solana",
        "page": page,
        # Note: Check your megafilter_page1.json sample to see if you need 
        # to add a sort parameter like 'sort=pool_created_at_desc'
    }
    
    response = httpx.get(
        f"{BASE_URL}/onchain/pools/megafilter", 
        params=params, 
        headers=headers, 
        timeout=30.0
    )
    response.raise_for_status()
    return response.json()