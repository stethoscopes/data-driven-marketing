#!/usr/bin/env python3
"""Check property options from HubSpot"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import requests
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("HUBSPOT_API_KEY")

property_name = sys.argv[1] if len(sys.argv) > 1 else "confirmation_of_sales_secured"

url = f"https://api.hubapi.com/crm/v3/properties/deals/{property_name}"
headers = {"Authorization": f"Bearer {api_key}"}

response = requests.get(url, headers=headers)
data = response.json()

print(f"Property: {data.get('label')}")
print(f"Type: {data.get('type')}")
print(f"\nOptions:")
for opt in data.get("options", []):
    print(f"  {opt['value']:30} -> {opt['label']}")
