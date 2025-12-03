#!/usr/bin/env python3
"""Fetch HubSpot pipeline stages"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import requests
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("HUBSPOT_API_KEY")

url = "https://api.hubapi.com/crm/v3/pipelines/deals"
headers = {"Authorization": f"Bearer {api_key}"}

response = requests.get(url, headers=headers)
data = response.json()

print("=== HubSpot Deal Pipelines & Stages ===\n")
for pipeline in data.get("results", []):
    print(f"Pipeline: {pipeline['label']} (ID: {pipeline['id']})")
    print("-" * 60)
    for stage in pipeline.get("stages", []):
        print(f"  \"{stage['id']}\": \"{stage['label']}\",")
    print()
