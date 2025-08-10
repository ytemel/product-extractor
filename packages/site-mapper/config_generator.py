#!/usr/bin/env python3

import yaml
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime
import logging

class ConfigGenerator:
    """
    Generates site-specific YAML configuration files based on discovered patterns.
    Creates complete configurations with platform-specific selectors and metadata.
    """
    
    def __init__(self, configs_dir: Path = Path("configs/sites")):
        self.configs_dir = Path(configs_dir)
        self.logger = logging.getLogger(__name__)
        
        # Ensure configs directory exists
        self.configs_dir.mkdir(parents=True, exist_ok=True)
        
        # Platform-specific selector templates
        self.platform_selectors = {
            'shopify': {
                'title': [
                    '.product__title',
                    '.product-form__title',
                    'h1.product__title',
                    '[data-product-title]',
                    'h1'
                ],
                'price': [
                    '.price',
                    '.product-form__price',
                    '[data-price]',
                    '.money',
                    '.product__price',
                    '.price__current',
                    '.price-item--regular'
                ],
                'description': [
                    '.product__description',
                    '.product__accordion .rte',
                    '.product-form__text',
                    '[data-product-description]',
                    '.product__text',
                    '.rte'
                ],
                'availability': [
                    '.product-form__buttons',
                    '.btn--add-to-cart',
                    '[data-add-to-cart]',
                    '.product-form__cart-submit',
                    '.shopify-payment-button'
                ],
                'image': [
                    '.product__media img',
                    '.product__photo img',
                    '.product-media img',
                    '.product__modal-opener img',
                    '.product-single__photo img'
                ]
            },
            'woocommerce': {
                'title': [
                    '.product_title',
                    'h1.entry-title',
                    '.summary h1',
                    '.woocommerce-product-details__title',
                    'h1'
                ],
                'price': [
                    '.woocommerce-Price-amount',
                    '.price',
                    '.amount',
                    '.woocommerce-price-amount',
                    'ins .woocommerce-Price-amount',
                    '.current-price'
                ],
                'description': [
                    '.woocommerce-product-details__short-description',
                    '.product_meta',
                    '.woocommerce-Tabs-panel--description',
                    '.single-product-summary'
                ],
                'availability': [
                    '.stock',
                    '.woocommerce-variation-availability',
                    '.single_add_to_cart_button',
                    '.add_to_cart_button',
                    '.out-of-stock'
                ],
                'image': [
                    '.woocommerce-product-gallery__image img',
                    '.product-image img',
                    '.wp-post-image',
                    '.attachment-woocommerce_single img'
                ]
            },
            'magento': {
                'title': [
                    '.page-title-wrapper h1',
                    '.product-item-name',
                    '.product-name',
                    'h1.page-title',
                    'h1'
                ],
                'price': [
                    '.price-box .price',
                    '.regular-price',
                    '.special-price',
                    '.price-wrapper',
                    '[data-price-type="finalPrice"]'
                ],
                'description': [
                    '.product-info-main .product-info-description',
                    '.product-description',
                    '.product-info-detailed'
                ],
                'availability': [
                    '.stock',
                    '.available',
                    '.out-of-stock',
                    '.product-add-form'
                ],
                'image': [
                    '.product-image-main img',
                    '.product-media img',
                    '.gallery-image img'
                ]
            },
            'unknown': {
                'title': [
                    'h1',
                    '.product-title',
                    '.product-name',
                    '[class*="title"]',
                    '[class*="name"]'
                ],
                'price': [
                    '.price',
                    '[class*="price"]',
                    '[class*="cost"]',
                    '.amount'
                ],
                'description': [
                    '.description',
                    '.product-description',
                    '[class*="description"]',
                    '.product-details'
                ],
                'availability': [
                    '.availability',
                    '.stock',
                    '.add-to-cart',
                    '[class*="stock"]'
                ],
                'image': [
                    '.product-image img',
                    '.main-image img',
                    '.gallery img',
                    'img[class*="product"]'
                ]
            }
        }
        
        # Currency configurations by language/region
        self.currency_configs = {
            'turkish': {
                'symbol': '₺',
                'code': 'TRY',
                'name': 'Turkish Lira'
            },
            'english': {
                'symbol': '$',
                'code': 'USD',
                'name': 'US Dollar'
            },
            'auto': {
                'symbol': '$',
                'code': 'USD',
                'name': 'US Dollar'
            }
        }
        
        # Performance profiles by platform
        self.performance_profiles = {
            'shopify': 'fast',
            'woocommerce': 'balanced',
            'magento': 'thorough',
            'unknown': 'balanced'
        }
        
        # Render modes by platform
        self.render_modes = {
            'shopify': 'never',
            'woocommerce': 'fallback',
            'magento': 'always',
            'unknown': 'fallback'
        }
    
    def generate_config(self, pattern_analysis: Dict[str, Any], 
                       save_to_file: bool = True) -> Dict[str, Any]:
        """
        Generate complete YAML configuration from pattern analysis results.
        
        Args:
            pattern_analysis: Results from PatternDiscoverer.analyze_urls()
            save_to_file: Whether to save the config to a file
            
        Returns:
            Generated configuration dictionary
        """
        domain = pattern_analysis['domain']
        platform = pattern_analysis['platform']
        language = pattern_analysis['language']
        
        self.logger.info(f"Generating configuration for {domain} "
                        f"(platform: {platform}, language: {language})")
        
        # Build base configuration
        config = {
            'platform': platform,
            'language': language,
            'confidence': pattern_analysis['confidence_overall'],
            'productPatterns': pattern_analysis['product_patterns'],
            'excludePatterns': pattern_analysis['exclude_patterns'],
            'selectors': self._get_selectors_for_platform(platform),
            'performanceProfile': self.performance_profiles.get(platform, 'balanced'),
            'renderMode': self.render_modes.get(platform, 'fallback'),
        }
        
        # Add currency configuration
        if language in self.currency_configs:
            config['currency'] = self.currency_configs[language]
        
        # Add generation metadata
        config['_metadata'] = {
            'generated_at': datetime.utcnow().isoformat(),
            'generator': 'ConfigGenerator',
            'source': 'automatic_pattern_discovery',
            'urls_analyzed': pattern_analysis['total_urls_analyzed'],
            'pattern_statistics': pattern_analysis['statistics']
        }
        
        # Add detailed pattern information as comments
        if pattern_analysis.get('pattern_details'):
            config['_pattern_details'] = pattern_analysis['pattern_details']
        
        # Save to file if requested
        if save_to_file:
            config_path = self._save_config_file(domain, config)
            config['_metadata']['saved_to'] = str(config_path)
            self.logger.info(f"Configuration saved to {config_path}")
        
        return config
    
    def _get_selectors_for_platform(self, platform: str) -> Dict[str, List[str]]:
        """Get CSS selectors appropriate for the detected platform"""
        return self.platform_selectors.get(platform, self.platform_selectors['unknown'])
    
    def _save_config_file(self, domain: str, config: Dict[str, Any]) -> Path:
        """Save configuration to YAML file"""
        # Clean domain name for filename
        clean_domain = domain.replace('www.', '').replace('https://', '').replace('http://', '')
        config_filename = f"{clean_domain}.yaml"
        config_path = self.configs_dir / config_filename
        
        # Create a clean version without metadata for the actual config file
        clean_config = self._create_clean_config(config)
        
        try:
            with open(config_path, 'w', encoding='utf-8') as f:
                # Add header comment
                f.write(f"# Auto-generated configuration for {domain}\n")
                f.write(f"# Generated: {config['_metadata']['generated_at']}\n")
                f.write(f"# Platform: {config['platform']} | Language: {config['language']}\n")
                f.write(f"# Confidence: {config['confidence']:.2f}\n")
                f.write(f"# URLs analyzed: {config['_metadata']['urls_analyzed']}\n\n")
                
                # Write the actual configuration
                yaml.safe_dump(clean_config, f, default_flow_style=False, 
                             allow_unicode=True, sort_keys=False)
                
                # Add pattern details as comments at the end
                if config.get('_pattern_details'):
                    f.write("\n# Pattern Discovery Details:\n")
                    for pattern_type, patterns in config['_pattern_details'].items():
                        f.write(f"# {pattern_type.title()} Patterns:\n")
                        for pattern_info in patterns:
                            f.write(f"#   {pattern_info['pattern']} "
                                   f"(confidence: {pattern_info['confidence']:.2f}, "
                                   f"frequency: {pattern_info['frequency']})\n")
                            f.write(f"#     Reasoning: {pattern_info['reasoning']}\n")
                
        except Exception as e:
            self.logger.error(f"Failed to save configuration to {config_path}: {e}")
            raise
        
        return config_path
    
    def _create_clean_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Create a clean configuration without metadata for the YAML file"""
        clean_config = {}
        
        # Copy configuration in preferred order
        field_order = [
            'platform', 'language', 'confidence',
            'productPatterns', 'excludePatterns', 
            'selectors', 'currency',
            'performanceProfile', 'renderMode'
        ]
        
        for field in field_order:
            if field in config:
                clean_config[field] = config[field]
        
        # Add any remaining fields (except metadata)
        for key, value in config.items():
            if key not in field_order and not key.startswith('_'):
                clean_config[key] = value
        
        return clean_config
    
    def update_existing_config(self, domain: str, new_patterns: Dict[str, Any]) -> bool:
        """
        Update existing configuration with new patterns if confidence is higher.
        
        Args:
            domain: Domain name
            new_patterns: New pattern analysis results
            
        Returns:
            True if config was updated, False otherwise
        """
        clean_domain = domain.replace('www.', '').replace('https://', '').replace('http://', '')
        config_path = self.configs_dir / f"{clean_domain}.yaml"
        
        if not config_path.exists():
            self.logger.info(f"No existing config for {domain}, creating new one")
            self.generate_config(new_patterns, save_to_file=True)
            return True
        
        try:
            # Load existing config
            with open(config_path, 'r', encoding='utf-8') as f:
                existing_config = yaml.safe_load(f)
            
            existing_confidence = existing_config.get('confidence', 0.0)
            new_confidence = new_patterns['confidence_overall']
            
            # Only update if new patterns have higher confidence
            if new_confidence > existing_confidence + 0.1:  # 0.1 threshold to avoid frequent updates
                self.logger.info(f"Updating config for {domain} "
                               f"(confidence: {existing_confidence:.2f} -> {new_confidence:.2f})")
                
                # Create backup of existing config
                backup_path = config_path.with_suffix('.yaml.backup')
                backup_path.write_text(config_path.read_text())
                
                # Generate new config
                self.generate_config(new_patterns, save_to_file=True)
                return True
            else:
                self.logger.info(f"Keeping existing config for {domain} "
                               f"(confidence: {existing_confidence:.2f} >= {new_confidence:.2f})")
                return False
                
        except Exception as e:
            self.logger.error(f"Error updating config for {domain}: {e}")
            return False
    
    def validate_config(self, config: Dict[str, Any]) -> List[str]:
        """
        Validate generated configuration for completeness and correctness.
        
        Returns:
            List of validation issues (empty if valid)
        """
        issues = []
        
        # Check required fields
        required_fields = ['platform', 'productPatterns', 'selectors']
        for field in required_fields:
            if field not in config:
                issues.append(f"Missing required field: {field}")
        
        # Validate product patterns
        if 'productPatterns' in config:
            if not config['productPatterns']:
                issues.append("No product patterns defined")
            elif len(config['productPatterns']) > 20:
                issues.append(f"Too many product patterns ({len(config['productPatterns'])}), may cause false positives")
        
        # Validate selectors
        if 'selectors' in config:
            required_selectors = ['title', 'price']
            for selector in required_selectors:
                if selector not in config['selectors']:
                    issues.append(f"Missing required selector: {selector}")
        
        # Validate confidence
        if 'confidence' in config:
            if config['confidence'] < 0.5:
                issues.append(f"Low confidence score: {config['confidence']:.2f}")
        
        return issues