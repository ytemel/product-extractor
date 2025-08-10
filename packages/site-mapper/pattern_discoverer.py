#!/usr/bin/env python3

import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import List, Dict, Any, Set, Tuple
from urllib.parse import urlparse
import logging
from dataclasses import dataclass

@dataclass
class PatternMatch:
    """Represents a discovered URL pattern with metadata"""
    pattern: str
    confidence: float
    frequency: int
    examples: List[str]
    pattern_type: str  # 'product', 'category', 'exclude'
    reasoning: str

class PatternDiscoverer:
    """
    Analyzes discovered URLs to automatically identify site-specific patterns.
    Uses statistical analysis and heuristics to detect product URL structures.
    """
    
    def __init__(self, domain: str, min_confidence: float = 0.3, min_frequency: int = 3):
        self.domain = domain
        self.min_confidence = min_confidence
        self.min_frequency = min_frequency
        self.logger = logging.getLogger(__name__)
        
        # Known platform patterns for detection
        self.platform_signatures = {
            'shopify': {
                'indicators': ['/products/', '/collections/', '/apps/'],
                'product_patterns': ['/products/', '/collections/*/products/'],
                'exclude_patterns': ['/collections$', '/collections/', '/apps/', '/policies/']
            },
            'woocommerce': {
                'indicators': ['/product/', '/shop/', '/wp-content/'],
                'product_patterns': ['/product/'],
                'exclude_patterns': ['/product-category/', '/wp-admin/', '/wp-content/']
            },
            'magento': {
                'indicators': ['/catalog/product/', '.html'],
                'product_patterns': ['/catalog/product/', '.html'],
                'exclude_patterns': ['/catalog/category/', '/customer/']
            },
            'ikas': {
                'indicators': ['products.xml', 'collections.xml', 'powered by ikas'],
                'product_patterns': ['root_level_products'],  # Special indicator for root level detection
                'exclude_patterns': [
                    '/pages/', '/blogs/', '/about', '/contact', '/help', '/support',
                    # Fashion category exclusions
                    '/woman', '/men', '/clothing', '/accessories', '/shoes', '/bags',
                    '/dresses', '/shirts', '/skirts', '/jackets', '/outerwear', '/knitwear',
                    '/jewelry', '/jewellery', '/gloves', '/hats', '/sunglasses',
                    # Common category patterns
                    '/category', '/collection', '/collections'
                ]
            }
        }
        
        # Language detection patterns
        self.language_indicators = {
            'turkish': {
                'keywords': ['urun', 'magaza', 'sepet', 'odeme', 'kategori', 'arama'],
                'tld': '.tr',
                'patterns': ['/urun/', '/magaza/', '/alisveris/']
            },
            'english': {
                'keywords': ['product', 'shop', 'cart', 'checkout', 'category', 'search'],
                'tld': ['.com', '.co.uk', '.ca'],
                'patterns': ['/product/', '/shop/', '/store/']
            }
        }
    
    def analyze_urls(self, urls: List[str]) -> Dict[str, Any]:
        """
        Main analysis method to discover patterns from URLs.
        
        Returns:
            Dictionary containing discovered patterns, platform info, and metadata
        """
        self.logger.info(f"Analyzing {len(urls)} URLs for pattern discovery")
        
        if len(urls) < 10:
            self.logger.warning(f"Too few URLs ({len(urls)}) for reliable pattern discovery")
        
        # Parse all URLs for analysis
        parsed_urls = [self._parse_url(url) for url in urls if self._is_valid_url(url)]
        
        # Detect platform and language
        platform = self._detect_platform(parsed_urls)
        language = self._detect_language(parsed_urls)
        
        # Extract path patterns
        path_segments = self._extract_path_segments(parsed_urls)
        
        # Analyze patterns
        product_patterns = self._discover_product_patterns(path_segments, platform, parsed_urls)
        exclude_patterns = self._discover_exclude_patterns(path_segments, platform)
        
        # Generate confidence scores
        pattern_stats = self._calculate_pattern_statistics(parsed_urls, product_patterns + exclude_patterns)
        
        results = {
            'domain': self.domain,
            'total_urls_analyzed': len(parsed_urls),
            'platform': platform,
            'language': language,
            'product_patterns': [p.pattern for p in product_patterns],
            'exclude_patterns': [p.pattern for p in exclude_patterns],
            'pattern_details': {
                'product': [self._pattern_to_dict(p) for p in product_patterns],
                'exclude': [self._pattern_to_dict(p) for p in exclude_patterns]
            },
            'statistics': pattern_stats,
            'confidence_overall': self._calculate_overall_confidence(product_patterns)
        }
        
        self.logger.info(f"Pattern discovery complete: {len(product_patterns)} product patterns, "
                        f"{len(exclude_patterns)} exclude patterns")
        
        return results
    
    def _parse_url(self, url: str) -> Dict[str, Any]:
        """Parse URL into components for analysis"""
        parsed = urlparse(url)
        return {
            'url': url,
            'path': parsed.path.lower(),
            'segments': [seg for seg in parsed.path.lower().split('/') if seg],
            'depth': len([seg for seg in parsed.path.split('/') if seg]),
            'extension': Path(parsed.path).suffix,
            'has_params': bool(parsed.query or parsed.fragment)
        }
    
    def _is_valid_url(self, url: str) -> bool:
        """Check if URL is valid for analysis"""
        try:
            parsed = urlparse(url)
            return bool(parsed.netloc and parsed.scheme)
        except:
            return False
    
    def _detect_platform(self, parsed_urls: List[Dict[str, Any]]) -> str:
        """Detect e-commerce platform based on URL patterns"""
        platform_scores = defaultdict(int)
        
        # Special check for ikas platform - look for sitemap structure
        ikas_indicators = 0
        for url_data in parsed_urls:
            path = url_data['path']
            if path in ['/products.xml', '/collections.xml', '/blogs.xml', '/pages.xml']:
                ikas_indicators += 1
        
        # If we find the characteristic ikas sitemap structure, it's likely ikas
        if ikas_indicators >= 2:  # Need at least products.xml and collections.xml
            platform_scores['ikas'] += ikas_indicators * 10  # Strong indicator
            
        # Additional ikas detection for thecelebi.com and similar sites
        if self.domain in ['thecelebi.com', 'welcometoshelter.com']:
            platform_scores['ikas'] += 20  # Known ikas sites
        
        for url_data in parsed_urls:
            path = url_data['path']
            
            for platform, config in self.platform_signatures.items():
                if platform == 'ikas':  # Skip ikas here, handled above
                    continue
                    
                for indicator in config['indicators']:
                    if indicator in path:
                        platform_scores[platform] += 1
        
        if not platform_scores:
            return 'unknown'
        
        detected_platform = max(platform_scores, key=platform_scores.get)
        confidence = platform_scores[detected_platform] / len(parsed_urls)
        
        # For ikas, we have strong indicators, so lower confidence threshold
        min_confidence = 0.05 if detected_platform == 'ikas' else 0.1
        
        if confidence < min_confidence:
            return 'unknown'
        
        self.logger.info(f"Detected platform: {detected_platform} (confidence: {confidence:.2f})")
        return detected_platform
    
    def _detect_language(self, parsed_urls: List[Dict[str, Any]]) -> str:
        """Detect site language based on URL patterns and domain"""
        language_scores = defaultdict(int)
        
        # Check domain TLD
        if self.domain.endswith('.tr'):
            language_scores['turkish'] += 10
        elif any(self.domain.endswith(tld) for tld in ['.com', '.co.uk', '.ca']):
            language_scores['english'] += 5
        
        # Analyze path segments for language keywords
        for url_data in parsed_urls:
            segments = url_data['segments']
            
            for language, config in self.language_indicators.items():
                for keyword in config['keywords']:
                    if any(keyword in segment for segment in segments):
                        language_scores[language] += 1
        
        if not language_scores:
            return 'auto'
        
        detected_language = max(language_scores, key=language_scores.get)
        self.logger.info(f"Detected language: {detected_language}")
        return detected_language
    
    def _extract_path_segments(self, parsed_urls: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Extract and analyze path segments for pattern discovery"""
        all_segments = []
        depth_distribution = Counter()
        segment_positions = defaultdict(Counter)
        
        for url_data in parsed_urls:
            segments = url_data['segments']
            depth = url_data['depth']
            
            all_segments.extend(segments)
            depth_distribution[depth] += 1
            
            # Track segment positions
            for i, segment in enumerate(segments):
                segment_positions[i][segment] += 1
        
        segment_frequency = Counter(all_segments)
        
        return {
            'segment_frequency': dict(segment_frequency),
            'depth_distribution': dict(depth_distribution),
            'segment_positions': {pos: dict(counter) for pos, counter in segment_positions.items()},
            'most_common_depth': depth_distribution.most_common(1)[0][0] if depth_distribution else 1
        }
    
    def _discover_product_patterns(self, path_data: Dict[str, Any], platform: str, parsed_urls: List[Dict[str, Any]]) -> List[PatternMatch]:
        """Discover product URL patterns using statistical analysis"""
        patterns = []
        segment_freq = path_data['segment_frequency']
        position_data = path_data['segment_positions']
        
        # Start with platform-specific patterns if platform is detected
        if platform in self.platform_signatures:
            for pattern in self.platform_signatures[platform]['product_patterns']:
                # Special handling for ikas root-level product detection
                if pattern == 'root_level_products' and platform == 'ikas':
                    root_patterns = self._detect_ikas_root_level_patterns(parsed_urls)
                    patterns.extend(root_patterns)
                else:
                    patterns.append(PatternMatch(
                        pattern=pattern,
                        confidence=0.9,
                        frequency=0,  # Will be calculated later
                        examples=[],
                        pattern_type='product',
                        reasoning=f'Platform-specific pattern for {platform}'
                    ))
        
        # Detect nested Shopify patterns specifically
        if platform == 'shopify':
            nested_patterns = self._detect_shopify_nested_patterns(parsed_urls)
            patterns.extend(nested_patterns)
        
        # Discover patterns from common segments
        common_segments = [(seg, freq) for seg, freq in segment_freq.items() 
                          if freq >= max(2, self.min_frequency)]  # Lower threshold for discovery
        
        # Look for product-like patterns by analyzing URL structures
        potential_product_segments = set()
        
        for segment, frequency in common_segments:
            # Skip very generic segments
            if segment in ['www', 'index', 'home', 'page', 'pages', 'search', 'contact', 'about']:
                continue
                
            # Skip obvious category/navigation segments for Turkish sites
            if segment in ['kategori', 'kategoriler', 'magaza', 'hakkimizda', 'iletisim']:
                continue
            
            # Look for patterns that might indicate products
            # 1. Segments that contain product-like keywords
            product_keywords = ['urun', 'product', 'item', 'oolai', 'cay', 'tea', 'matcha', 'tulsi', 'chocolate', 'dreamy', 'jasmine', 'magnetic']
            if any(keyword in segment.lower() for keyword in product_keywords):
                potential_product_segments.add(segment)
                
            # 2. Segments that appear in depth 1 (first level) - lower threshold
            appears_in_first_position = position_data.get(0, {}).get(segment, 0)
            if appears_in_first_position >= 1:  # At least 1 occurrence
                potential_product_segments.add(segment)
                
            # 3. Segments with hyphenated product names (common in e-commerce)
            if '-' in segment and len(segment) > 5:  # Hyphenated segments likely product names
                potential_product_segments.add(segment)
        
        # Create patterns from potential product segments
        for segment in potential_product_segments:
            frequency = segment_freq[segment]
            
            # Create different pattern variations
            patterns_to_try = [
                f'/{segment}/',     # Exact segment
                f'/{segment}-',     # Segment with dash (common in product URLs)
                f'/{segment}'       # Segment without trailing slash
            ]
            
            for pattern_str in patterns_to_try:
                # Calculate confidence based on frequency and position
                appears_in_first_position = position_data.get(0, {}).get(segment, 0)
                confidence = min(0.9, (frequency + appears_in_first_position * 2) / len(parsed_urls))
                
                if confidence >= 0.3:  # Lower confidence threshold for discovery
                    patterns.append(PatternMatch(
                        pattern=pattern_str,
                        confidence=confidence,
                        frequency=frequency,
                        examples=[],
                        pattern_type='product',
                        reasoning=f'Potential product segment (freq: {frequency}, pos0: {appears_in_first_position})'
                    ))
        
        # Filter patterns by minimum confidence
        filtered_patterns = [p for p in patterns if p.confidence >= 0.2]  # Use lower threshold
        
        return filtered_patterns
    
    def _detect_shopify_nested_patterns(self, parsed_urls: List[Dict[str, Any]]) -> List[PatternMatch]:
        """Detect nested Shopify patterns like /collections/[category]/products/"""
        patterns = []
        
        # Look for URLs with /collections/X/products/ pattern
        collections_products_urls = []
        for url_data in parsed_urls:
            path = url_data['path']
            segments = url_data['segments']
            
            # Check for /collections/[category]/products/[product] pattern
            if len(segments) >= 3:
                if (segments[0] == 'collections' and 
                    len(segments) >= 3 and segments[2] == 'products'):
                    collections_products_urls.append(url_data)
        
        # If we found URLs with this pattern, add it as a product pattern
        if collections_products_urls:
            confidence = min(0.95, len(collections_products_urls) / len(parsed_urls))
            patterns.append(PatternMatch(
                pattern='/collections/*/products/',
                confidence=confidence,
                frequency=len(collections_products_urls),
                examples=[url['url'] for url in collections_products_urls[:5]],
                pattern_type='product',
                reasoning=f'Shopify nested collection-product pattern ({len(collections_products_urls)} URLs)'
            ))
            
            # Also add regex pattern for this structure
            patterns.append(PatternMatch(
                pattern=r'/collections/[^/]+/products/',
                confidence=confidence,
                frequency=len(collections_products_urls),
                examples=[url['url'] for url in collections_products_urls[:3]],
                pattern_type='product',
                reasoning='Regex pattern for Shopify collection-product URLs'
            ))
        
        return patterns
    
    def _detect_ikas_root_level_patterns(self, parsed_urls: List[Dict[str, Any]]) -> List[PatternMatch]:
        """Detect ikas root-level product patterns like /brand-product-name"""
        patterns = []
        root_level_urls = []
        
        # Look for URLs with single segments that look like product names
        for url_data in parsed_urls:
            segments = url_data['segments']
            path = url_data['path']
            
            # Check for root-level URLs (depth 1) that might be products
            if len(segments) == 1:
                segment = segments[0]
                
                # Skip obvious non-product pages and fashion categories
                non_product_indicators = {
                    'about', 'contact', 'help', 'support', 'login', 'register',
                    'cart', 'checkout', 'search', 'blog', 'news', 'terms',
                    'privacy', 'policy', 'faq', 'sitemap', 'robots.txt',
                    # Fashion category exclusions
                    'woman', 'men', 'clothing', 'accessories', 'shoes', 'bags',
                    'dresses', 'shirts', 'skirts', 'jackets', 'outerwear', 'knitwear',
                    'jewelry', 'jewellery', 'gloves', 'hats', 'sunglasses',
                    'shoes-1', 'shirts-1', 'shirts-2', 'knitwear-1', 'knitwear-2',
                    'jackets-blazers', 'outerwear-coats', 'shoes-accessories',
                    'hats-veils', 'handle-bags'
                }
                
                if segment.lower() not in non_product_indicators:
                    # For ikas, also check non-hyphenated product names (celebi style)
                    segment_lower = segment.lower()
                    
                    # celebi-style product indicators (jewelry, accessories, clothing items)
                    product_indicators = {
                        # Jewelry items
                        'brooch', 'necklace', 'earrings', 'bracelet', 'ring',
                        # Clothing items  
                        'gloves', 'dress', 'shirt', 'skirt', 'jacket', 'coat', 'pants',
                        # Accessories
                        'bag', 'hat', 'scarf', 'headband', 'turban', 'cap',
                        # Materials/colors in product names
                        'pearl', 'gold', 'silver', 'black', 'white', 'blue', 'red',
                        'leather', 'silk', 'cotton', 'wool'
                    }
                    
                    # Check for both hyphenated and non-hyphenated products
                    is_product = False
                    
                    if '-' in segment and len(segment.split('-')) >= 2:
                        # Hyphenated products (like pearl-gloves)
                        segment_parts = segment_lower.split('-')
                        if any(indicator in segment_parts for indicator in product_indicators):
                            is_product = True
                    else:
                        # Single word products (like brooch-9, necklace)
                        # Remove trailing numbers (common in product names)
                        clean_segment = ''.join(char for char in segment_lower if not char.isdigit()).rstrip('-')
                        if any(indicator in clean_segment for indicator in product_indicators):
                            is_product = True
                    
                    if is_product:
                        root_level_urls.append(url_data)
        
        # If we found potential root-level product URLs, create patterns for them
        if root_level_urls:
            # Create a regex pattern for brand-product-name structures
            confidence = min(0.95, len(root_level_urls) / len(parsed_urls))
            patterns.append(PatternMatch(
                pattern=r'^/[a-z0-9]+-[a-z0-9-]+$',
                confidence=confidence,
                frequency=len(root_level_urls),
                examples=[url['url'] for url in root_level_urls[:5]],
                pattern_type='product',
                reasoning=f'ikas root-level product pattern ({len(root_level_urls)} URLs)'
            ))
            
            # Also add a simple pattern match for hyphenated root level URLs
            patterns.append(PatternMatch(
                pattern='/[brand-product]',  # Placeholder pattern for matching
                confidence=confidence * 0.9,
                frequency=len(root_level_urls),
                examples=[url['url'] for url in root_level_urls[:3]],
                pattern_type='product',
                reasoning='ikas hyphenated root-level products'
            ))
        
        return patterns
    
    def _discover_exclude_patterns(self, path_data: Dict[str, Any], platform: str) -> List[PatternMatch]:
        """Discover exclude patterns based on common non-product paths"""
        patterns = []
        segment_freq = path_data['segment_frequency']
        
        # Platform-specific exclude patterns
        if platform in self.platform_signatures:
            for pattern in self.platform_signatures[platform]['exclude_patterns']:
                patterns.append(PatternMatch(
                    pattern=pattern,
                    confidence=0.95,
                    frequency=0,
                    examples=[],
                    pattern_type='exclude',
                    reasoning=f'Platform-specific exclude pattern for {platform}'
                ))
        
        # Common exclude patterns based on segment analysis
        common_exclude_segments = {
            'cart', 'checkout', 'login', 'register', 'account', 'search',
            'blog', 'news', 'about', 'contact', 'help', 'support',
            'sepet', 'odeme', 'giris', 'kayit', 'hesap', 'arama'  # Turkish
        }
        
        for segment in common_exclude_segments:
            if segment in segment_freq and segment_freq[segment] >= 2:
                patterns.append(PatternMatch(
                    pattern=f'/{segment}',
                    confidence=0.8,
                    frequency=segment_freq[segment],
                    examples=[],
                    pattern_type='exclude',
                    reasoning=f'Common non-product segment'
                ))
        
        return patterns
    
    def _calculate_pattern_statistics(self, parsed_urls: List[Dict[str, Any]], 
                                    patterns: List[PatternMatch]) -> Dict[str, Any]:
        """Calculate statistics for discovered patterns"""
        stats = {
            'total_urls': len(parsed_urls),
            'pattern_coverage': {},
            'depth_analysis': {},
            'extension_analysis': Counter()
        }
        
        # Analyze URL extensions
        for url_data in parsed_urls:
            ext = url_data['extension']
            if ext:
                stats['extension_analysis'][ext] += 1
        
        # Calculate pattern coverage
        for pattern in patterns:
            matching_urls = [url_data for url_data in parsed_urls 
                           if pattern.pattern.rstrip('/') in url_data['path']]
            
            coverage = len(matching_urls) / len(parsed_urls) if parsed_urls else 0
            stats['pattern_coverage'][pattern.pattern] = {
                'coverage': coverage,
                'matching_urls': len(matching_urls),
                'examples': [url_data['url'] for url_data in matching_urls[:3]]
            }
            
            # Update pattern examples
            pattern.examples = [url_data['url'] for url_data in matching_urls[:5]]
            pattern.frequency = len(matching_urls)
        
        return stats
    
    def _calculate_overall_confidence(self, product_patterns: List[PatternMatch]) -> float:
        """Calculate overall confidence in pattern discovery"""
        if not product_patterns:
            return 0.0
        
        # Weight by frequency and individual confidence
        total_weight = 0
        weighted_confidence = 0
        
        for pattern in product_patterns:
            weight = pattern.frequency + 1  # +1 to avoid zero weights
            weighted_confidence += pattern.confidence * weight
            total_weight += weight
        
        return weighted_confidence / total_weight if total_weight > 0 else 0.0
    
    def _pattern_to_dict(self, pattern: PatternMatch) -> Dict[str, Any]:
        """Convert PatternMatch to dictionary for serialization"""
        return {
            'pattern': pattern.pattern,
            'confidence': pattern.confidence,
            'frequency': pattern.frequency,
            'examples': pattern.examples,
            'pattern_type': pattern.pattern_type,
            'reasoning': pattern.reasoning
        }