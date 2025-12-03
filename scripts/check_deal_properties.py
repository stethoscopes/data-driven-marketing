#!/usr/bin/env python3
"""Check available deal properties from HubSpot"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import requests
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("HUBSPOT_API_KEY")

# Get deal properties schema
url = "https://api.hubapi.com/crm/v3/properties/deals"
headers = {"Authorization": f"Bearer {api_key}"}

response = requests.get(url, headers=headers)
data = response.json()

print("=== HubSpot Deal Properties ===\n")
print(f"Total properties: {len(data.get('results', []))}\n")

# Group by groupName
groups = {}
for prop in data.get("results", []):
    group = prop.get("groupName", "ungrouped")
    if group not in groups:
        groups[group] = []
    groups[group].append({
        "name": prop["name"],
        "label": prop["label"],
        "type": prop["type"],
    })

for group, props in sorted(groups.items()):
    print(f"\n## {group} ({len(props)} properties)")
    print("-" * 50)
    for p in sorted(props, key=lambda x: x["name"]):
        print(f"  {p['name']:40} | {p['type']:15} | {p['label']}")
