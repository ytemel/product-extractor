#!/usr/bin/env python3

import sys
sys.path.append('packages/site-mapper')

from pattern_discoverer import PatternDiscoverer

# Test URLs from oolai.com.tr
test_urls = [
    "https://oolai.com.tr/oolai-ceremonial-matcha-25-gr/",
    "https://oolai.com.tr/oolai-tea-duygusal-dayaniklilik-serisi/", 
    "https://oolai.com.tr/chocolate-adore/",
    "https://oolai.com.tr/dreamy-tulsi/",
    "https://oolai.com.tr/jasmine-pearls/",
    "https://oolai.com.tr/magnetic-mint/",
    "https://oolai.com.tr/oolai-tea-yesil-seramik-bardak/",
    "https://oolai.com.tr/contact/",
    "https://oolai.com.tr/about/", 
    "https://oolai.com.tr/cart/",
    "https://oolai.com.tr/checkout/",
    "https://oolai.com.tr/yesil-cay/",
    "https://oolai.com.tr/beyaz-cay/",
    "https://oolai.com.tr/oolong/",
    "https://oolai.com.tr/magaza/",
]

discoverer = PatternDiscoverer("oolai.com.tr")

# Debug: check URL parsing
parsed_urls = [discoverer._parse_url(url) for url in test_urls]
print("Parsed URLs:")
for i, parsed in enumerate(parsed_urls[:5]):
    print(f"  {test_urls[i]} -> {parsed}")

# Extract path segments
path_segments = discoverer._extract_path_segments(parsed_urls)
print(f"\nSegment frequency: {path_segments['segment_frequency']}")
print(f"Segment positions: {path_segments['segment_positions']}")

results = discoverer.analyze_urls(test_urls)

print("Pattern Discovery Results:")
print(f"Domain: {results['domain']}")  
print(f"Platform: {results['platform']}")
print(f"Language: {results['language']}")
print(f"Overall Confidence: {results['confidence_overall']}")
print(f"Product Patterns: {results['product_patterns']}")
print(f"Exclude Patterns: {results['exclude_patterns']}")

print("\nPattern Details:")
for pattern_type, patterns in results['pattern_details'].items():
    print(f"{pattern_type.title()} Patterns:")
    for pattern in patterns:
        print(f"  {pattern['pattern']} (conf: {pattern['confidence']:.2f}, freq: {pattern['frequency']}) - {pattern['reasoning']}")