#!/usr/bin/env python3

import json
import sys
import asyncio
import argparse
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse

# Import our extractor
from src.extractor import ProductExtractor

def load_urls(input_file: str) -> List[Dict[str, Any]]:
    """Load URLs from JSON file"""
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
            elif isinstance(data, dict) and 'urls' in data:
                return data['urls']
            else:
                return []
    except Exception as e:
        print(f"Error loading URLs from {input_file}: {e}")
        return []

def save_products(products: List[Dict[str, Any]], output_file: str):
    """Save products to NDJSON file"""
    Path(output_file).parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_file, 'w', encoding='utf-8') as f:
        for product in products:
            f.write(json.dumps(product, ensure_ascii=False) + '\n')

def save_failures(failures: List[Dict[str, Any]], failures_file: str):
    """Save failures to NDJSON file"""
    if not failures:
        return
        
    Path(failures_file).parent.mkdir(parents=True, exist_ok=True)
    
    with open(failures_file, 'w', encoding='utf-8') as f:
        for failure in failures:
            f.write(json.dumps(failure, ensure_ascii=False) + '\n')

async def main():
    parser = argparse.ArgumentParser(description='Extract product data from URLs')
    parser.add_argument('--input', required=True, help='Input JSON file containing URLs')
    parser.add_argument('--output', required=True, help='Output NDJSON file for products')
    parser.add_argument('--failures', help='Output NDJSON file for failures')
    parser.add_argument('--concurrency', type=int, default=2, help='Number of concurrent requests')
    parser.add_argument('--render', choices=['never', 'fallback', 'always'], default='fallback', help='Rendering mode')
    parser.add_argument('--overrides', help='YAML file with site-specific overrides')
    parser.add_argument('--target-domain', help='Target domain for filtering')
    
    args = parser.parse_args()
    
    # Load URLs
    print(f"Loading URLs from {args.input}...")
    urls_data = load_urls(args.input)
    
    if not urls_data:
        print("No URLs found in input file")
        return
        
    # Filter by target domain if specified
    if args.target_domain:
        original_count = len(urls_data)
        urls_data = [url_data for url_data in urls_data if args.target_domain in url_data.get('url', '')]
        print(f"Filtered to {len(urls_data)} URLs for domain {args.target_domain} (from {original_count} total)")
    
    print(f"Processing {len(urls_data)} URLs...")
    
    # Initialize extractor
    extractor = ProductExtractor(
        concurrency=args.concurrency,
        render_mode=args.render,
        overrides_file=args.overrides
    )
    
    # Extract products
    start_time = time.time()
    results = await extractor.extract_products(urls_data)
    end_time = time.time()
    
    # Separate successful extractions from failures
    products = [r for r in results if r.get('status') == 'success']
    failures = [r for r in results if r.get('status') == 'failed']
    
    # Save results
    print(f"Saving {len(products)} products to {args.output}...")
    save_products(products, args.output)
    
    if failures and args.failures:
        print(f"Saving {len(failures)} failures to {args.failures}...")
        save_failures(failures, args.failures)
    
    # Print statistics
    total_time = end_time - start_time
    avg_time = total_time / len(urls_data) if urls_data else 0
    
    print(f"\n✅ Extraction completed:")
    print(f"   Total processed: {len(urls_data)}")
    print(f"   Successful: {len(products)}")
    print(f"   Failed: {len(failures)}")
    print(f"   Total time: {total_time:.1f}s")
    print(f"   Average time per URL: {avg_time:.1f}s")
    
    # Calculate fill rates
    if products:
        fill_rates = {
            'title': sum(1 for p in products if p.get('title', '').strip()) / len(products),
            'price': sum(1 for p in products if p.get('price', '').strip()) / len(products),
            'description': sum(1 for p in products if p.get('description', '').strip()) / len(products),
            'availability': sum(1 for p in products if p.get('availability', '').strip()) / len(products),
        }
        print(f"   Fill rates: Title: {fill_rates['title']:.1%}, Price: {fill_rates['price']:.1%}, Description: {fill_rates['description']:.1%}, Availability: {fill_rates['availability']:.1%}")

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n❌ Extraction cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Extraction failed: {e}")
        sys.exit(1)