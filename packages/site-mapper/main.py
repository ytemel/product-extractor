#!/usr/bin/env python3

import asyncio
import aiohttp
import json
import sys
import argparse
import time
import ssl
from pathlib import Path
from typing import List, Dict, Any, Set
from urllib.parse import urlparse, urljoin
from xml.etree import ElementTree as ET
import yaml
import re
from pattern_matcher import PatternMatcher
from pattern_discoverer import PatternDiscoverer
from config_generator import ConfigGenerator

class SiteMapper:
    def __init__(self, domain: str, config_path: str = None, concurrency: int = 5, max_depth: int = 3):
        self.domain = self.normalize_domain(domain)
        self.base_url = f"https://{self.domain}"
        self.concurrency = concurrency
        self.max_depth = max_depth
        self.discovered_urls: Set[str] = set()
        self.product_urls: List[Dict[str, Any]] = []
        self.config = self.load_config(config_path)
        
        # Initialize pattern matcher with loaded configuration
        self.pattern_matcher = PatternMatcher(self.config)
        
        # Initialize pattern discovery components
        self.pattern_discoverer = PatternDiscoverer(self.domain)
        self.config_generator = ConfigGenerator()
        
    def normalize_domain(self, domain: str) -> str:
        """Normalize domain by removing protocol and www"""
        if domain.startswith(('http://', 'https://')):
            domain = urlparse(domain).netloc
        return domain.replace('www.', '')
    
    def load_config(self, config_path: str = None) -> Dict[str, Any]:
        """Load site-specific configuration"""
        if config_path and Path(config_path).exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        
        # Try to load from configs/sites/
        site_config_path = Path(f"configs/sites/{self.domain}.yaml")
        if site_config_path.exists():
            with open(site_config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        
        # Try legacy overrides
        overrides_path = Path("rules/site-overrides.yaml")
        if overrides_path.exists():
            with open(overrides_path, 'r', encoding='utf-8') as f:
                overrides = yaml.safe_load(f)
                if self.domain in overrides:
                    return overrides[self.domain]
                return overrides.get('_default', {})
        
        # Default configuration
        return {
            'productPatterns': ['/products/', '/product/', '/items/', '/item/', '/p/', '/shop/'],
            'excludePatterns': ['/cart', '/checkout', '/search', '/categories/', '/blog/'],
            'selectors': {
                'productLinks': "a[href*='/product']",
                'categoryLinks': ".category a, .menu a",
                'paginationLinks': ".pagination a"
            }
        }

    def should_run_pattern_discovery(self) -> bool:
        """
        Determine if we should run automatic pattern discovery.
        Run discovery if:
        1. No site-specific config exists, OR
        2. Existing config has low confidence, OR  
        3. No product patterns found with current config
        """
        # Check if we have a site-specific config
        site_config_path = Path(f"configs/sites/{self.domain}.yaml")
        
        if not site_config_path.exists():
            print(f"🔍 No site-specific config found for {self.domain} - will run pattern discovery")
            return True
        
        # Check if existing config has low confidence
        if hasattr(self.config, 'get') and self.config.get('confidence', 1.0) < 0.7:
            print(f"🔍 Existing config has low confidence - will run pattern discovery")
            return True
        
        # Check if we found very few products with current patterns
        if len(self.product_urls) == 0:
            print(f"🔍 No products found with existing patterns - will run pattern discovery")
            return True
        
        return False

    async def run_pattern_discovery(self, all_discovered_urls: List[str]) -> None:
        """
        Run automatic pattern discovery and generate site-specific configuration.
        """
        if len(all_discovered_urls) < 10:
            print(f"⚠️  Too few URLs ({len(all_discovered_urls)}) for reliable pattern discovery")
            return
        
        print(f"🧠 Running automatic pattern discovery on {len(all_discovered_urls)} URLs...")
        
        try:
            # Run pattern analysis
            pattern_analysis = self.pattern_discoverer.analyze_urls(all_discovered_urls)
            
            if pattern_analysis['confidence_overall'] < 0.3:
                print(f"⚠️  Pattern discovery confidence too low ({pattern_analysis['confidence_overall']:.2f})")
                return
            
            # Generate configuration
            generated_config = self.config_generator.generate_config(pattern_analysis, save_to_file=True)
            
            print(f"✨ Generated site-specific config with {len(pattern_analysis['product_patterns'])} "
                  f"product patterns (confidence: {pattern_analysis['confidence_overall']:.2f})")
            
            # Update our current config and pattern matcher
            self.config.update(generated_config)
            self.pattern_matcher = PatternMatcher(self.config)
            
            # Re-classify URLs with new patterns
            print(f"🔄 Re-classifying URLs with discovered patterns...")
            self.product_urls.clear()  # Clear existing results
            
            # Re-classify all URLs with new patterns
            sitemap_urls = [url for url in all_discovered_urls if url.startswith('http')]
            if sitemap_urls:
                self.classify_urls(sitemap_urls, source='auto-discovery')
            
            print(f"✅ Found {len(self.product_urls)} products using auto-discovered patterns")
            
        except Exception as e:
            print(f"❌ Pattern discovery failed: {e}")

    async def discover_urls(self) -> Dict[str, Any]:
        """Main URL discovery method with automatic pattern discovery"""
        print(f"🗺️  Starting site mapping for {self.domain}")
        start_time = time.time()
        
        # Strategy 1: Sitemap discovery
        sitemap_urls = await self.discover_from_sitemaps()
        print(f"📄 Found {len(sitemap_urls)} URLs from sitemaps")
        
        # Classify sitemap URLs with current patterns
        if sitemap_urls:
            self.classify_urls(sitemap_urls, source='sitemap')
        
        # Strategy 2: Link crawling (if needed)
        sitemap_product_count = len(self.product_urls)
        crawled_urls = []
        
        if len(sitemap_urls) < 100 or sitemap_product_count == 0:  # If sitemap discovery is limited or no products found
            crawled_urls = await self.discover_from_crawling()
            print(f"🕷️  Found {len(crawled_urls)} additional URLs from crawling")
            
            # Classify crawled URLs separately
            if crawled_urls:
                self.classify_urls(crawled_urls, source='crawling')
        
        # Combine all discovered URLs for pattern analysis
        all_discovered_urls = sitemap_urls + crawled_urls
        total_product_count = len(self.product_urls)
        
        # Strategy 3: Automatic Pattern Discovery (if needed)
        if self.should_run_pattern_discovery() and len(all_discovered_urls) >= 10:
            # Store initial results for comparison
            initial_product_count = total_product_count
            
            # Run pattern discovery
            await self.run_pattern_discovery(all_discovered_urls)
            
            # Update product count after auto-discovery
            total_product_count = len(self.product_urls)
            
            if total_product_count > initial_product_count:
                print(f"📈 Pattern discovery improved results: "
                      f"{initial_product_count} -> {total_product_count} products")
        elif len(all_discovered_urls) < 10:
            print(f"ℹ️  Skipping pattern discovery: insufficient URLs ({len(all_discovered_urls)})")
        else:
            print(f"ℹ️  Using existing patterns: found {total_product_count} products")
        
        end_time = time.time()
        duration = end_time - start_time
        
        # Calculate total URLs discovered from all sources
        total_discovered_urls = len(sitemap_urls)
        if 'crawled_urls' in locals():
            total_discovered_urls += len(crawled_urls)
        
        sitemap_products = len([u for u in self.product_urls if u.get('source') == 'sitemap'])
        crawling_products = len([u for u in self.product_urls if u.get('source') == 'crawling'])
        auto_discovery_products = len([u for u in self.product_urls if u.get('source') == 'auto-discovery'])
        
        results = {
            'domain': self.domain,
            'discoveredAt': time.strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
            'totalUrls': total_discovered_urls,
            'productUrls': len(self.product_urls),
            'processingTime': round(duration, 2),
            'sources': {
                'sitemap': sitemap_products,
                'crawling': crawling_products,
                'auto_discovery': auto_discovery_products
            },
            'urls': self.product_urls,
            'pattern_statistics': self.pattern_matcher.get_pattern_statistics(),
            'auto_discovery_used': auto_discovery_products > 0
        }
        
        print(f"✅ Site mapping completed: {len(self.product_urls)} product URLs discovered")
        return results

    async def discover_from_sitemaps(self) -> List[str]:
        """Discover URLs from XML sitemaps"""
        urls = []
        
        # Common sitemap locations
        sitemap_urls = [
            f"{self.base_url}/sitemap.xml",
            f"{self.base_url}/sitemap_index.xml",
            f"{self.base_url}/product-sitemap.xml",
            f"{self.base_url}/products-sitemap.xml"
        ]
        
        # Check robots.txt for additional sitemaps
        robots_sitemaps = await self.get_sitemaps_from_robots()
        sitemap_urls.extend(robots_sitemaps)
        
        # Create SSL context that allows self-signed certificates
        import ssl
        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE
        
        connector = aiohttp.TCPConnector(ssl=ssl_context)
        
        async with aiohttp.ClientSession(connector=connector) as session:
            for sitemap_url in sitemap_urls:
                try:
                    sitemap_urls_found = await self.parse_sitemap(session, sitemap_url)
                    urls.extend(sitemap_urls_found)
                except Exception as e:
                    print(f"⚠️  Failed to parse sitemap {sitemap_url}: {e}")
                    continue
        
        return urls

    async def get_sitemaps_from_robots(self) -> List[str]:
        """Extract sitemap URLs from robots.txt"""
        try:
            import ssl
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE
            
            connector = aiohttp.TCPConnector(ssl=ssl_context)
            
            async with aiohttp.ClientSession(connector=connector) as session:
                async with session.get(f"{self.base_url}/robots.txt") as response:
                    if response.status == 200:
                        content = await response.text()
                        sitemaps = []
                        for line in content.split('\n'):
                            if line.lower().startswith('sitemap:'):
                                sitemap_url = line.split(':', 1)[1].strip()
                                sitemaps.append(sitemap_url)
                        return sitemaps
        except Exception as e:
            print(f"⚠️  Failed to fetch robots.txt: {e}")
        
        return []

    async def parse_sitemap(self, session: aiohttp.ClientSession, sitemap_url: str) -> List[str]:
        """Parse XML sitemap and extract URLs"""
        try:
            async with session.get(sitemap_url, timeout=aiohttp.ClientTimeout(total=30)) as response:
                if response.status != 200:
                    return []
                
                content = await response.text()
                root = ET.fromstring(content)
                
                urls = []
                
                # Check if this is a sitemap index
                if root.tag.endswith('}sitemapindex'):
                    # Parse sitemap index
                    for sitemap in root.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}sitemap'):
                        loc_element = sitemap.find('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')
                        if loc_element is not None:
                            child_urls = await self.parse_sitemap(session, loc_element.text)
                            urls.extend(child_urls)
                
                elif root.tag.endswith('}urlset'):
                    # Parse regular sitemap
                    for url_elem in root.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}url'):
                        loc_element = url_elem.find('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')
                        if loc_element is not None:
                            urls.append(loc_element.text)
                
                return urls
                
        except Exception as e:
            print(f"⚠️  Error parsing sitemap {sitemap_url}: {e}")
            return []

    async def discover_from_crawling(self) -> List[str]:
        """Discover URLs through link crawling"""
        urls = []
        to_crawl = [self.base_url]
        crawled = set()
        depth = 0
        
        import ssl
        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE
        
        connector = aiohttp.TCPConnector(ssl=ssl_context)
        
        async with aiohttp.ClientSession(connector=connector) as session:
            while to_crawl and depth < self.max_depth:
                current_batch = to_crawl[:self.concurrency]
                to_crawl = to_crawl[self.concurrency:]
                
                tasks = []
                for url in current_batch:
                    if url not in crawled:
                        tasks.append(self.crawl_page_for_links(session, url))
                        crawled.add(url)
                
                batch_results = await asyncio.gather(*tasks, return_exceptions=True)
                
                for result in batch_results:
                    if isinstance(result, list):
                        for link in result:
                            if link not in crawled and len(urls) < 1000:  # Limit discovery
                                urls.append(link)
                                if self.is_category_page(link):
                                    to_crawl.append(link)  # Continue crawling category pages
                
                depth += 1
        
        return urls

    async def crawl_page_for_links(self, session: aiohttp.ClientSession, url: str) -> List[str]:
        """Crawl a single page for product links"""
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as response:
                if response.status != 200:
                    return []
                
                content = await response.text()
                
                # Simple HTML parsing to find links
                links = []
                link_pattern = r'href=["\']([^"\']+)["\']'
                matches = re.findall(link_pattern, content)
                
                for match in matches:
                    # Convert relative URLs to absolute
                    if match.startswith('/'):
                        full_url = urljoin(self.base_url, match)
                    elif match.startswith('http'):
                        full_url = match
                    else:
                        continue
                    
                    # Check if this belongs to our domain
                    if self.domain in full_url:
                        links.append(full_url)
                
                return links
                
        except Exception as e:
            print(f"⚠️  Error crawling {url}: {e}")
            return []

    def classify_urls(self, urls: List[str], source: str = 'crawling') -> None:
        """Classify URLs as products vs non-products using intelligent pattern matching"""
        classified_urls = self.pattern_matcher.classify_urls(urls)
        
        for classification in classified_urls:
            if classification['is_product']:
                self.product_urls.append({
                    'url': classification['url'],
                    'source': source,
                    'confidence': classification['confidence'],
                    'discoveredAt': time.strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
                    'reasoning': classification['reasoning'],
                    'language': classification['language'],
                    'platform': classification['platform']
                })

    def calculate_confidence(self, url: str) -> float:
        """Calculate confidence score for URL being a product page"""
        score = 0.5  # Base score
        
        product_patterns = self.config.get('productPatterns', [])
        
        # Boost score based on pattern matches
        for pattern in product_patterns:
            if pattern in url:
                score += 0.2
        
        # Boost for common product URL indicators
        if any(indicator in url.lower() for indicator in ['product', 'item', 'p/']):
            score += 0.1
        
        # Penalize for non-product indicators
        if any(indicator in url.lower() for indicator in ['category', 'search', 'cart', 'blog']):
            score -= 0.2
        
        return min(1.0, max(0.0, score))

    def is_category_page(self, url: str) -> bool:
        """Check if URL is likely a category page that should be crawled further"""
        category_indicators = ['category', 'collection', 'shop', 'products', 'catalog']
        return any(indicator in url.lower() for indicator in category_indicators)

def main():
    parser = argparse.ArgumentParser(description='Discover product URLs from e-commerce sites')
    parser.add_argument('--domain', required=True, help='Target domain URL')
    parser.add_argument('--output', required=True, help='Output JSON file for discovered URLs')
    parser.add_argument('--config', help='Site-specific configuration file')
    parser.add_argument('--concurrency', type=int, default=5, help='Concurrent requests limit')
    parser.add_argument('--max-depth', type=int, default=3, help='Maximum crawling depth')
    
    args = parser.parse_args()
    
    async def run_discovery():
        mapper = SiteMapper(
            domain=args.domain,
            config_path=args.config,
            concurrency=args.concurrency,
            max_depth=args.max_depth
        )
        
        results = await mapper.discover_urls()
        
        # Save results
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        
        print(f"📁 Results saved to {output_path}")
        print(f"📊 Summary: {results['productUrls']} product URLs discovered in {results['processingTime']}s")
        
        return results
    
    try:
        asyncio.run(run_discovery())
    except KeyboardInterrupt:
        print("\n🛑 Site mapping cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Site mapping failed: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()