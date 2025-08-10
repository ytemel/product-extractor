import asyncio
import aiohttp
import json
import re
import time
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup
import yaml
from pathlib import Path

class ProductExtractor:
    def __init__(self, concurrency: int = 2, render_mode: str = 'fallback', overrides_file: Optional[str] = None):
        self.concurrency = concurrency
        self.render_mode = render_mode
        self.overrides = self._load_overrides(overrides_file) if overrides_file else {}
        self.session: Optional[aiohttp.ClientSession] = None
        
        # Turkish currency patterns
        self.turkish_currency_patterns = [
            r'(\d{1,3}(?:\.\d{3})*(?:,\d{2})?)\s*₺',
            r'(\d{1,3}(?:\.\d{3})*(?:,\d{2})?)\s*TL',
            r'(\d{1,3}(?:\.\d{3})*(?:,\d{2})?)\s*tl',
            r'₺\s*(\d{1,3}(?:\.\d{3})*(?:,\d{2})?)',
            r'TL\s*(\d{1,3}(?:\.\d{3})*(?:,\d{2})?)',
        ]
        
        # General currency patterns
        self.currency_patterns = [
            r'\$(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)',
            r'(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)\s*USD',
            r'€(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)',
            r'(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)\s*EUR',
            r'£(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)',
            r'(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)\s*GBP',
        ]

    def _load_overrides(self, overrides_file: str) -> Dict[str, Any]:
        """Load site-specific configuration overrides"""
        try:
            with open(overrides_file, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f) or {}
        except Exception as e:
            print(f"Warning: Could not load overrides file {overrides_file}: {e}")
            return {}

    def _get_domain_config(self, url: str) -> Dict[str, Any]:
        """Get configuration for a specific domain"""
        domain = urlparse(url).netloc.replace('www.', '')
        
        # Try exact domain match first
        if domain in self.overrides:
            return self.overrides[domain]
        
        # Try checking configs/sites/ directory
        config_path = Path(f"configs/sites/{domain}.yaml")
        if config_path.exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    return yaml.safe_load(f) or {}
            except Exception:
                pass
        
        # Fall back to default configuration
        return self.overrides.get('_default', {})

    async def extract_products(self, urls_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Extract product data from URLs"""
        semaphore = asyncio.Semaphore(self.concurrency)
        
        # Create SSL context that allows self-signed certificates
        import ssl
        ssl_context = ssl.create_default_context()
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE
        
        connector = aiohttp.TCPConnector(ssl=ssl_context)
        
        async with aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30),
            connector=connector,
            headers={
                'User-Agent': 'Mozilla/5.0 (compatible; ProductExtractor/1.0)',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.9,tr;q=0.8',
                'Accept-Encoding': 'gzip, deflate',
                'DNT': '1',
                'Connection': 'keep-alive',
            }
        ) as session:
            self.session = session
            
            tasks = []
            for url_data in urls_data:
                task = asyncio.create_task(
                    self._extract_single_product(semaphore, url_data)
                )
                tasks.append(task)
            
            return await asyncio.gather(*tasks, return_exceptions=True)

    async def _extract_single_product(self, semaphore: asyncio.Semaphore, url_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract product data from a single URL"""
        async with semaphore:
            url = url_data.get('url', '')
            if not url:
                return {'status': 'failed', 'error': 'No URL provided', 'url': url}
            
            try:
                start_time = time.time()
                
                # Get domain-specific configuration
                config = self._get_domain_config(url)
                
                # Fetch the page
                html = await self._fetch_page(url, config)
                if not html:
                    return {'status': 'failed', 'error': 'Failed to fetch page', 'url': url}
                
                # Parse HTML
                soup = BeautifulSoup(html, 'html.parser')
                
                # Extract product data
                product_data = {
                    'url': url,
                    'domain': urlparse(url).netloc.replace('www.', ''),
                    'extractedAt': time.strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
                    'status': 'success',
                    'responseTime': round((time.time() - start_time) * 1000, 1),
                }
                
                # Extract each field using configured selectors
                selectors = config.get('selectors', {})
                
                product_data['title'] = self._extract_field(soup, selectors.get('title', []))
                product_data['price'] = self._extract_price(soup, selectors.get('price', []), url)
                product_data['description'] = self._extract_field(soup, selectors.get('description', []))
                product_data['availability'] = self._extract_availability(soup, selectors.get('availability', []))
                product_data['image'] = self._extract_image(soup, selectors.get('image', []), url)
                
                return product_data
                
            except Exception as e:
                return {
                    'status': 'failed',
                    'error': str(e),
                    'url': url,
                    'responseTime': round((time.time() - start_time) * 1000, 1) if 'start_time' in locals() else 0,
                }

    async def _fetch_page(self, url: str, config: Dict[str, Any]) -> Optional[str]:
        """Fetch page content"""
        try:
            headers = config.get('customHeaders', {})
            if 'userAgent' in config:
                headers['User-Agent'] = config['userAgent']
            
            async with self.session.get(url, headers=headers) as response:
                if response.status == 200:
                    return await response.text()
                else:
                    print(f"HTTP {response.status} for {url}")
                    return None
        except Exception as e:
            print(f"Error fetching {url}: {e}")
            return None

    def _extract_field(self, soup: BeautifulSoup, selectors: List[str]) -> str:
        """Extract a field using CSS selectors"""
        for selector in selectors:
            try:
                elements = soup.select(selector)
                for element in elements:
                    text = element.get_text(strip=True)
                    if text and len(text.strip()) > 2:  # Ignore very short texts
                        return text
            except Exception:
                continue
        return ""

    def _extract_price(self, soup: BeautifulSoup, selectors: List[str], url: str) -> str:
        """Extract price with enhanced logic for Turkish sites and fallbacks"""
        # Try extracting from configured selectors first
        price = self._extract_price_by_selectors(soup, selectors)
        if price:
            return price
        
        # Fallback: Try extracting from availability field (works for oolai.com.tr)
        availability_selectors = [
            ".add-to-cart", "[class*='add-to-cart']", ".quantity", 
            "[class*='quantity']", ".purchase", "[class*='purchase']",
            ".buy", ".satin-al"
        ]
        
        for selector in availability_selectors:
            try:
                elements = soup.select(selector)
                for element in elements:
                    text = element.get_text(strip=True)
                    # Try to find price patterns in the availability text
                    price = self._extract_price_from_text(text)
                    if price and not self._is_placeholder_price(price):
                        return price
            except Exception:
                continue
        
        # Try extracting from JSON-LD structured data
        price = self._extract_price_from_json_ld(soup)
        if price:
            return price
        
        # Final fallback: search entire page text
        page_text = soup.get_text()
        return self._extract_price_from_text(page_text)

    def _extract_price_by_selectors(self, soup: BeautifulSoup, selectors: List[str]) -> Optional[str]:
        """Extract price using CSS selectors"""
        for selector in selectors:
            try:
                if selector == "script[type='application/ld+json']":
                    # Special handling for JSON-LD
                    price = self._extract_price_from_json_ld(soup)
                    if price:
                        return price
                    continue
                
                elements = soup.select(selector)
                for element in elements:
                    text = element.get_text(strip=True)
                    price = self._extract_price_from_text(text)
                    if price and not self._is_placeholder_price(price):
                        return price
            except Exception:
                continue
        return None

    def _extract_price_from_text(self, text: str) -> str:
        """Extract price from text using regex patterns"""
        # Try Turkish patterns first
        for pattern in self.turkish_currency_patterns:
            match = re.search(pattern, text)
            if match:
                price = match.group(1)
                # Convert Turkish format (1.234,56) to standard format
                if ',' in price and '.' in price:
                    # Format: 1.234,56
                    price = price.replace('.', '').replace(',', '.')
                elif ',' in price:
                    # Format: 1234,56  
                    price = price.replace(',', '.')
                return f"{price} TRY"
        
        # Try general currency patterns
        for pattern in self.currency_patterns:
            match = re.search(pattern, text)
            if match:
                price = match.group(1)
                if '$' in text:
                    return f"{price} USD"
                elif '€' in text:
                    return f"{price} EUR"
                elif '£' in text:
                    return f"{price} GBP"
                else:
                    return price
        
        return ""

    def _extract_price_from_json_ld(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract price from JSON-LD structured data"""
        try:
            scripts = soup.find_all('script', type='application/ld+json')
            for script in scripts:
                try:
                    data = json.loads(script.string)
                    
                    # Handle single objects or arrays
                    items = [data] if isinstance(data, dict) else data
                    
                    for item in items:
                        if item.get('@type') == 'Product':
                            offers = item.get('offers', {})
                            if isinstance(offers, list):
                                offers = offers[0] if offers else {}
                            
                            price = offers.get('price')
                            currency = offers.get('priceCurrency', 'USD')
                            
                            if price:
                                return f"{price} {currency}"
                                
                except (json.JSONDecodeError, KeyError):
                    continue
        except Exception:
            pass
        
        return None

    def _is_placeholder_price(self, price: str) -> bool:
        """Check if price looks like a placeholder (e.g., 0.00, 000)"""
        # Remove currency info and get just the number
        price_num = re.sub(r'[^\d.,]', '', price)
        price_num = price_num.replace(',', '.')
        
        try:
            value = float(price_num)
            # Consider prices like 0.00, 000, etc. as placeholders
            return value == 0 or price_num in ['000', '0000', '00.00', '000.00']
        except ValueError:
            return True

    def _extract_availability(self, soup: BeautifulSoup, selectors: List[str]) -> str:
        """Extract availability information"""
        for selector in selectors:
            try:
                elements = soup.select(selector)
                for element in elements:
                    text = element.get_text(strip=True)
                    if text:
                        # Check for common availability indicators
                        text_lower = text.lower()
                        if any(indicator in text_lower for indicator in ['out of stock', 'sold out', 'unavailable', 'stokta yok', 'tükendi']):
                            return "Out of Stock"
                        elif any(indicator in text_lower for indicator in ['in stock', 'available', 'add to cart', 'sepete ekle', 'satın al']):
                            return "In Stock"
                        elif len(text) < 100:  # Avoid long descriptions
                            return text
            except Exception:
                continue
        return ""

    def _extract_image(self, soup: BeautifulSoup, selectors: List[str], base_url: str) -> str:
        """Extract main product image"""
        for selector in selectors:
            try:
                elements = soup.select(selector)
                for element in elements:
                    src = element.get('src') or element.get('data-src') or element.get('data-lazy-src')
                    if src:
                        # Convert relative URLs to absolute
                        if src.startswith('//'):
                            src = 'https:' + src
                        elif src.startswith('/'):
                            src = urljoin(base_url, src)
                        
                        # Basic validation
                        if src.startswith('http') and any(ext in src.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp']):
                            return src
            except Exception:
                continue
        return ""