#!/usr/bin/env python3

import re
import yaml
from pathlib import Path
from typing import List, Dict, Any, Set, Tuple
from urllib.parse import urlparse
import logging

class PatternMatcher:
    """
    Intelligent multi-language URL pattern matching for e-commerce product detection.
    Supports dynamic configuration-driven pattern loading without hardcoded logic.
    """
    
    def __init__(self, site_config: Dict[str, Any] = None):
        self.site_config = site_config or {}
        self.language = self._detect_language()
        self.platform = self._detect_platform()
        
        # Load pattern configurations
        self.product_patterns = self._load_product_patterns()
        self.exclude_patterns = self._load_exclude_patterns()
        
        # Compile regex patterns for performance
        self._compiled_regexes = self._compile_regex_patterns()
        
        self.logger = logging.getLogger(__name__)
    
    def _detect_language(self) -> str:
        """Detect language from site configuration or default to 'auto'"""
        return self.site_config.get('language', 'auto')
    
    def _detect_platform(self) -> str:
        """Detect platform from site configuration"""
        return self.site_config.get('platform', 'unknown')
    
    def _load_product_patterns(self) -> Dict[str, Any]:
        """Load product patterns from central configuration"""
        patterns_path = Path("configs/patterns/product-patterns.yaml")
        
        if not patterns_path.exists():
            self.logger.warning(f"Product patterns file not found: {patterns_path}")
            return self._get_default_product_patterns()
        
        try:
            with open(patterns_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            self.logger.error(f"Error loading product patterns: {e}")
            return self._get_default_product_patterns()
    
    def _load_exclude_patterns(self) -> Dict[str, Any]:
        """Load exclude patterns from central configuration"""
        patterns_path = Path("configs/patterns/exclude-patterns.yaml")
        
        if not patterns_path.exists():
            self.logger.warning(f"Exclude patterns file not found: {patterns_path}")
            return self._get_default_exclude_patterns()
        
        try:
            with open(patterns_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            self.logger.error(f"Error loading exclude patterns: {e}")
            return self._get_default_exclude_patterns()
    
    def _get_default_product_patterns(self) -> Dict[str, Any]:
        """Fallback default product patterns"""
        return {
            'universal': ['/p/', '/item/', '/product/'],
            'english': {'primary': ['/products/', '/shop/', '/store/']},
            'confidence_rules': {'exact_match': 1.0, 'fallback': 0.5}
        }
    
    def _get_default_exclude_patterns(self) -> Dict[str, Any]:
        """Fallback default exclude patterns"""
        return {
            'universal': ['/cart', '/checkout', '/login', '/search'],
            'english': ['/about', '/contact', '/blog', '/category'],
            'exclusion_priority': {'exact_match': 100}
        }
    
    def _compile_regex_patterns(self) -> List[Dict[str, Any]]:
        """Compile regex patterns for performance"""
        compiled_patterns = []
        
        regex_patterns = self.product_patterns.get('regex_patterns', [])
        
        for pattern_config in regex_patterns:
            try:
                compiled_regex = re.compile(pattern_config['pattern'], re.IGNORECASE)
                compiled_patterns.append({
                    'regex': compiled_regex,
                    'confidence': pattern_config.get('confidence', 0.7),
                    'description': pattern_config.get('description', '')
                })
            except re.error as e:
                self.logger.error(f"Invalid regex pattern {pattern_config['pattern']}: {e}")
        
        return compiled_patterns
    
    def get_active_product_patterns(self) -> List[str]:
        """
        Get active product patterns based on language, platform, and site configuration.
        Applies priority: site-specific > platform > language > universal
        """
        patterns = []
        
        # 1. Site-specific patterns (highest priority)
        site_patterns = self.site_config.get('productPatterns', [])
        if site_patterns:
            patterns.extend(site_patterns)
            return patterns
        
        # 2. Platform-specific patterns
        platform_patterns = self.product_patterns.get('platforms', {}).get(self.platform, [])
        patterns.extend(platform_patterns)
        
        # 3. Language-specific patterns
        if self.language in self.product_patterns:
            lang_config = self.product_patterns[self.language]
            if isinstance(lang_config, dict):
                patterns.extend(lang_config.get('primary', []))
                patterns.extend(lang_config.get('secondary', []))
                patterns.extend(lang_config.get('brand_specific', []))
            elif isinstance(lang_config, list):
                patterns.extend(lang_config)
        
        # 4. Universal patterns (lowest priority)
        universal_patterns = self.product_patterns.get('universal', [])
        patterns.extend(universal_patterns)
        
        # Remove duplicates while preserving order
        seen = set()
        unique_patterns = []
        for pattern in patterns:
            if pattern not in seen:
                seen.add(pattern)
                unique_patterns.append(pattern)
        
        return unique_patterns
    
    def get_active_exclude_patterns(self) -> List[str]:
        """
        Get active exclude patterns based on language, platform, and site configuration.
        """
        patterns = []
        
        # 1. Site-specific exclusions
        site_exclusions = self.site_config.get('excludePatterns', [])
        patterns.extend(site_exclusions)
        
        # 2. Platform-specific exclusions
        platform_exclusions = self.exclude_patterns.get('platforms', {}).get(self.platform, [])
        patterns.extend(platform_exclusions)
        
        # 3. Language-specific exclusions
        if self.language in self.exclude_patterns:
            patterns.extend(self.exclude_patterns[self.language])
        
        # 4. Universal exclusions
        universal_exclusions = self.exclude_patterns.get('universal', [])
        patterns.extend(universal_exclusions)
        
        # Remove duplicates
        return list(set(patterns))
    
    def is_product_url(self, url: str) -> Tuple[bool, float, str]:
        """
        Determine if a URL is a product URL with confidence score and reasoning.
        
        Returns:
            Tuple[bool, float, str]: (is_product, confidence_score, reasoning)
        """
        parsed_url = urlparse(url)
        path = parsed_url.path.lower()
        
        # First check exclusions (higher priority)
        exclude_patterns = self.get_active_exclude_patterns()
        for pattern in exclude_patterns:
            # Handle regex patterns (patterns ending with $ or containing special regex chars)
            if '$' in pattern or '^' in pattern or '[' in pattern:
                try:
                    if re.search(pattern, path):
                        return False, 0.0, f"Excluded by regex pattern: {pattern}"
                except re.error:
                    continue
            # Handle simple containment patterns
            elif pattern in path:
                return False, 0.0, f"Excluded by pattern: {pattern}"
        
        # Check regex exclusions
        regex_exclusions = self.exclude_patterns.get('regex_exclusions', [])
        for exclusion_config in regex_exclusions:
            try:
                if re.search(exclusion_config['pattern'], path, re.IGNORECASE):
                    return False, 0.0, f"Excluded by regex: {exclusion_config['description']}"
            except re.error:
                continue
        
        # Check product patterns
        product_patterns = self.get_active_product_patterns()
        best_confidence = 0.0
        best_reason = ""
        
        # Pattern matching (including wildcard patterns)
        for pattern in product_patterns:
            if self._matches_pattern(path, pattern):
                confidence = self.product_patterns.get('confidence_rules', {}).get('exact_match', 1.0)
                if confidence > best_confidence:
                    best_confidence = confidence
                    best_reason = f"Matched pattern: {pattern}"
        
        # Regex pattern matching
        for regex_config in self._compiled_regexes:
            if regex_config['regex'].search(path):
                confidence = regex_config['confidence']
                if confidence > best_confidence:
                    best_confidence = confidence
                    best_reason = f"Matched regex: {regex_config['description']}"
        
        is_product = best_confidence > 0.0
        return is_product, best_confidence, best_reason
    
    def classify_urls(self, urls: List[str]) -> List[Dict[str, Any]]:
        """
        Classify a list of URLs as products with confidence scores.
        
        Returns:
            List of dictionaries with url, is_product, confidence, and reasoning
        """
        classified_urls = []
        
        for url in urls:
            is_product, confidence, reasoning = self.is_product_url(url)
            
            classified_urls.append({
                'url': url,
                'is_product': is_product,
                'confidence': confidence,
                'reasoning': reasoning,
                'language': self.language,
                'platform': self.platform
            })
        
        return classified_urls
    
    def get_pattern_statistics(self) -> Dict[str, Any]:
        """Get statistics about loaded patterns for debugging"""
        product_patterns = self.get_active_product_patterns()
        exclude_patterns = self.get_active_exclude_patterns()
        
        return {
            'language': self.language,
            'platform': self.platform,
            'active_product_patterns': len(product_patterns),
            'active_exclude_patterns': len(exclude_patterns),
            'regex_patterns': len(self._compiled_regexes),
            'product_patterns': product_patterns,
            'exclude_patterns': exclude_patterns
        }
    
    def _matches_pattern(self, path: str, pattern: str) -> bool:
        """
        Check if a path matches a pattern, including wildcard patterns.
        Supports patterns like /collections/*/products/ and ikas root-level patterns
        """
        # Handle special ikas root-level patterns
        if pattern == "/[brand-product-name]" or pattern == "/[product-name]":
            return self._matches_ikas_root_pattern(path)
        
        # Handle regex patterns (starting with ^ or containing special chars)
        if pattern.startswith('^') or '[' in pattern or '$' in pattern:
            try:
                return bool(re.match(pattern, path))
            except re.error:
                return False
        
        # Simple exact match first
        if pattern in path:
            return True
        
        # Handle wildcard patterns
        if '*' in pattern:
            # Convert wildcard pattern to regex
            regex_pattern = pattern.replace('*', '[^/]+')
            try:
                return bool(re.search(regex_pattern, path))
            except re.error:
                return False
        
        return False
    
    def _matches_ikas_root_pattern(self, path: str) -> bool:
        """
        Check if a path matches ikas root-level product pattern.
        Pattern: /brand-product-name (hyphenated, root-level)
        """
        # Must be root-level (starts with / and has only one segment)
        if not path.startswith('/'):
            return False
        
        # Remove leading slash and check if it's a single segment
        segment = path[1:]  # Remove leading '/'
        
        # Skip if it contains additional slashes (not root-level)
        if '/' in segment:
            return False
        
        # Must contain hyphens (brand-product-name pattern)
        if '-' not in segment:
            return False
        
        # Must be at least 2 parts when split by hyphen
        parts = segment.split('-')
        if len(parts) < 2:
            return False
        
        # Skip obvious non-product pages
        non_product_indicators = {
            'about', 'contact', 'help', 'support', 'login', 'register',
            'cart', 'checkout', 'search', 'blog', 'news', 'terms',
            'privacy', 'policy', 'faq', 'sitemap'
        }
        
        if segment.lower() in non_product_indicators:
            return False
        
        # Check for product-like indicators in the path
        product_indicators = {
            # Fashion brands
            'birkenstock', 'nike', 'adidas', 'miista', 'baserange',
            # Jewelry and accessories (celebi-style)
            'brooch', 'necklace', 'earrings', 'bracelet', 'ring',
            'gloves', 'headband', 'turban', 'cap', 
            # Clothing items
            'dress', 'shoe', 'sandal', 'boot', 'sneaker', 'shirt',
            'jacket', 'coat', 'bag', 'hat', 'scarf', 'jean', 'trouser',
            'skirt', 'blouse', 'sweater', 'cardigan', 'pants',
            # Colors and materials
            'black', 'white', 'brown', 'blue', 'red', 'green', 'grey',
            'pearl', 'gold', 'silver', 'rhinestone', 'tulle',
            'cotton', 'leather', 'denim', 'wool', 'silk', 'eva'
        }
        
        segment_lower = segment.lower()
        
        # Remove trailing numbers and hyphens for better matching (brooch-9 -> brooch)
        clean_segment = ''.join(char for char in segment_lower if not char.isdigit()).rstrip('-')
        
        # Check if the segment or its cleaned version contains product indicators
        return any(indicator in segment_lower or indicator in clean_segment for indicator in product_indicators)