#!/usr/bin/env python3

import json
import sys
import argparse
import time
from pathlib import Path
from typing import List, Dict, Any, Optional, Set
import yaml
import re
from urllib.parse import urlparse
import hashlib

class ProductValidator:
    def __init__(self, quality_threshold: float = 0.7, validation_rules_path: str = None):
        self.quality_threshold = quality_threshold
        self.validation_rules = self.load_validation_rules(validation_rules_path)
        self.processed_count = 0
        self.accepted_count = 0
        self.rejected_count = 0
        self.duplicates_removed = 0
        self.seen_hashes: Set[str] = set()
        
    def load_validation_rules(self, rules_path: str = None) -> Dict[str, Any]:
        """Load validation rules from YAML file"""
        if rules_path and Path(rules_path).exists():
            with open(rules_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        
        # Default validation rules
        return {
            'rules': {
                'url': {
                    'required': True,
                    'format': 'uri',
                    'min_length': 10
                },
                'title': {
                    'required': True,
                    'min_length': 3,
                    'max_length': 200,
                    'forbidden_words': ['test', 'sample', 'placeholder', 'lorem', 'ipsum']
                },
                'price': {
                    'required': True,
                    'format': 'currency',
                    'min_value': 0.01,
                    'max_value': 100000.00
                },
                'description': {
                    'required': False,
                    'min_length': 10,
                    'max_length': 2000
                },
                'image': {
                    'required': False,
                    'format': 'uri',
                    'allowed_formats': ['jpg', 'jpeg', 'png', 'webp']
                }
            },
            'quality_thresholds': {
                'minimum_acceptance': 0.6,
                'high_quality': 0.85,
                'auto_approve': 0.95
            },
            'deduplication': {
                'enabled': True,
                'similarity_threshold': 0.85,
                'fields': ['title', 'price', 'domain']
            }
        }

    async def validate_batch(self, products: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Validate a batch of products"""
        print(f"✅ Starting validation of {len(products)} products")
        start_time = time.time()
        
        accepted_products = []
        rejected_products = []
        
        for i, product in enumerate(products):
            self.processed_count += 1
            
            # Validate individual product
            validation_result = self.validate_product(product)
            
            if validation_result['is_valid'] and validation_result['quality_score'] >= self.quality_threshold:
                # Check for duplicates
                if not self.is_duplicate(product):
                    enriched_product = self.enrich_product(product, validation_result)
                    accepted_products.append(enriched_product)
                    self.accepted_count += 1
                else:
                    self.duplicates_removed += 1
            else:
                rejection_record = self.create_rejection_record(product, validation_result)
                rejected_products.append(rejection_record)
                self.rejected_count += 1
            
            # Progress update
            if (i + 1) % 100 == 0:
                progress = (i + 1) / len(products) * 100
                print(f"📊 Progress: {progress:.1f}% ({i + 1}/{len(products)}) - Accepted: {self.accepted_count}, Rejected: {self.rejected_count}")
        
        end_time = time.time()
        duration = end_time - start_time
        
        # Generate quality report
        quality_report = self.generate_quality_report(accepted_products, rejected_products, duration)
        
        results = {
            'accepted': accepted_products,
            'rejected': rejected_products,
            'report': quality_report
        }
        
        print(f"✅ Validation completed in {duration:.2f}s")
        print(f"📊 Results: {self.accepted_count} accepted, {self.rejected_count} rejected, {self.duplicates_removed} duplicates removed")
        
        return results

    def validate_product(self, product: Dict[str, Any]) -> Dict[str, Any]:
        """Validate a single product and return validation result"""
        validation_result = {
            'is_valid': True,
            'quality_score': 0.0,
            'field_scores': {},
            'errors': [],
            'warnings': [],
            'rules_passed': [],
            'rules_failed': []
        }
        
        rules = self.validation_rules['rules']
        field_scores = {}
        
        # Validate each field
        for field_name, field_rules in rules.items():
            field_value = product.get(field_name, '')
            field_result = self.validate_field(field_name, field_value, field_rules)
            
            field_scores[field_name] = field_result['score']
            
            if field_result['valid']:
                validation_result['rules_passed'].extend(field_result['rules_passed'])
            else:
                validation_result['rules_failed'].extend(field_result['rules_failed'])
                validation_result['errors'].extend(field_result['errors'])
                
                # Required field failures make the whole product invalid
                if field_rules.get('required', False):
                    validation_result['is_valid'] = False
            
            validation_result['warnings'].extend(field_result['warnings'])
        
        # Calculate overall quality score
        validation_result['quality_score'] = self.calculate_quality_score(product, field_scores)
        validation_result['field_scores'] = field_scores
        
        return validation_result

    def validate_field(self, field_name: str, field_value: Any, rules: Dict[str, Any]) -> Dict[str, Any]:
        """Validate a single field"""
        result = {
            'valid': True,
            'score': 0.0,
            'errors': [],
            'warnings': [],
            'rules_passed': [],
            'rules_failed': []
        }
        
        # Check required
        if rules.get('required', False) and not field_value:
            result['valid'] = False
            result['errors'].append(f"{field_name}_missing")
            result['rules_failed'].append(f"{field_name}_required")
            return result
        
        # If field is empty and not required, give neutral score
        if not field_value:
            result['score'] = 0.5
            return result
        
        # Convert to string for validation
        value_str = str(field_value).strip()
        
        # Length validation
        if 'min_length' in rules:
            if len(value_str) < rules['min_length']:
                result['valid'] = False
                result['errors'].append(f"{field_name}_too_short")
                result['rules_failed'].append(f"{field_name}_min_length")
            else:
                result['rules_passed'].append(f"{field_name}_min_length")
        
        if 'max_length' in rules:
            if len(value_str) > rules['max_length']:
                result['warnings'].append(f"{field_name}_too_long")
                result['score'] -= 0.1
            else:
                result['rules_passed'].append(f"{field_name}_max_length")
        
        # Format validation
        if rules.get('format') == 'uri':
            if not self.is_valid_url(value_str):
                result['valid'] = False
                result['errors'].append(f"{field_name}_invalid_format")
                result['rules_failed'].append(f"{field_name}_format_uri")
            else:
                result['rules_passed'].append(f"{field_name}_format_uri")
        
        elif rules.get('format') == 'currency':
            if not self.is_valid_currency(value_str):
                result['valid'] = False
                result['errors'].append(f"{field_name}_invalid_currency")
                result['rules_failed'].append(f"{field_name}_format_currency")
            else:
                result['rules_passed'].append(f"{field_name}_format_currency")
        
        # Content validation
        if 'forbidden_words' in rules:
            for word in rules['forbidden_words']:
                if word.lower() in value_str.lower():
                    result['valid'] = False
                    result['errors'].append(f"{field_name}_forbidden_word")
                    result['rules_failed'].append(f"{field_name}_forbidden_words")
                    break
            else:
                result['rules_passed'].append(f"{field_name}_forbidden_words")
        
        # Price range validation
        if field_name == 'price' and result['valid']:
            price_value = self.extract_numeric_price(value_str)
            if price_value is not None:
                min_val = rules.get('min_value', 0)
                max_val = rules.get('max_value', float('inf'))
                
                if price_value < min_val or price_value > max_val:
                    result['valid'] = False
                    result['errors'].append(f"{field_name}_out_of_range")
                    result['rules_failed'].append(f"{field_name}_value_range")
                else:
                    result['rules_passed'].append(f"{field_name}_value_range")
        
        # Calculate field quality score
        if result['valid']:
            result['score'] = self.calculate_field_score(field_name, value_str, rules)
        else:
            result['score'] = 0.0
        
        return result

    def calculate_quality_score(self, product: Dict[str, Any], field_scores: Dict[str, float]) -> float:
        """Calculate overall product quality score"""
        # Field weights
        weights = {
            'url': 0.1,
            'title': 0.25,
            'price': 0.25,
            'description': 0.2,
            'availability': 0.1,
            'image': 0.1
        }
        
        # Completeness score (how many fields are filled)
        filled_fields = sum(1 for field in ['title', 'price', 'description', 'availability', 'image'] 
                          if product.get(field, '').strip())
        completeness_score = filled_fields / 5.0
        
        # Weighted field scores
        weighted_score = 0.0
        total_weight = 0.0
        
        for field, weight in weights.items():
            if field in field_scores:
                weighted_score += field_scores[field] * weight
                total_weight += weight
        
        if total_weight > 0:
            weighted_score /= total_weight
        
        # Combine completeness and quality
        final_score = (weighted_score * 0.7) + (completeness_score * 0.3)
        
        return min(1.0, max(0.0, final_score))

    def calculate_field_score(self, field_name: str, value: str, rules: Dict[str, Any]) -> float:
        """Calculate quality score for a specific field"""
        score = 0.8  # Base score for valid field
        
        # Length bonus/penalty
        if field_name == 'title':
            if 10 <= len(value) <= 100:
                score += 0.2
            elif len(value) > 150:
                score -= 0.1
        
        elif field_name == 'description':
            if 50 <= len(value) <= 500:
                score += 0.2
            elif len(value) < 20:
                score -= 0.2
        
        # Content quality indicators
        if field_name == 'title':
            # Penalize all caps
            if value.isupper():
                score -= 0.3
            
            # Bonus for proper capitalization
            if value.istitle() or value[0].isupper():
                score += 0.1
        
        return min(1.0, max(0.0, score))

    def is_duplicate(self, product: Dict[str, Any]) -> bool:
        """Check if product is a duplicate"""
        if not self.validation_rules['deduplication']['enabled']:
            return False
        
        # Create product hash based on key fields
        hash_fields = self.validation_rules['deduplication']['fields']
        hash_data = {}
        
        for field in hash_fields:
            value = product.get(field, '')
            if field == 'price':
                # Normalize price for comparison
                numeric_price = self.extract_numeric_price(str(value))
                hash_data[field] = str(numeric_price) if numeric_price else value
            else:
                hash_data[field] = str(value).lower().strip()
        
        hash_string = json.dumps(hash_data, sort_keys=True)
        product_hash = hashlib.md5(hash_string.encode()).hexdigest()
        
        if product_hash in self.seen_hashes:
            return True
        
        self.seen_hashes.add(product_hash)
        return False

    def enrich_product(self, product: Dict[str, Any], validation_result: Dict[str, Any]) -> Dict[str, Any]:
        """Enrich product with validation metadata"""
        enriched = product.copy()
        
        # Add validation metadata
        enriched['validation'] = {
            'validatedAt': time.strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
            'quality_score': validation_result['quality_score'],
            'confidence_level': self.get_confidence_level(validation_result['quality_score']),
            'field_scores': validation_result['field_scores'],
            'rules_passed': validation_result['rules_passed'],
            'rules_failed': validation_result['rules_failed'],
            'warnings': validation_result['warnings']
        }
        
        # Normalize fields
        enriched['normalized'] = self.normalize_product_data(product)
        
        return enriched

    def normalize_product_data(self, product: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize product data formats"""
        normalized = {}
        
        # Normalize price
        if 'price' in product:
            normalized['price'] = self.normalize_price(product['price'])
        
        # Normalize availability
        if 'availability' in product:
            normalized['availability'] = self.normalize_availability(product['availability'])
        
        # Extract brand from title (simple heuristic)
        if 'title' in product:
            normalized['brand'] = self.extract_brand(product['title'])
        
        return normalized

    def normalize_price(self, price_str: str) -> Dict[str, Any]:
        """Normalize price format"""
        if not price_str:
            return {}
        
        # Extract numeric value and currency
        numeric_value = self.extract_numeric_price(price_str)
        currency = self.extract_currency(price_str)
        
        result = {
            'original': price_str,
            'amount': numeric_value,
            'currency': currency
        }
        
        # Add formatted price
        if numeric_value and currency:
            if currency == 'USD':
                result['formatted'] = f"${numeric_value:.2f}"
            elif currency == 'EUR':
                result['formatted'] = f"€{numeric_value:.2f}"
            elif currency == 'TRY':
                result['formatted'] = f"₺{numeric_value:.2f}"
            elif currency == 'GBP':
                result['formatted'] = f"£{numeric_value:.2f}"
            else:
                result['formatted'] = f"{numeric_value:.2f} {currency}"
        
        return result

    def normalize_availability(self, availability_str: str) -> str:
        """Normalize availability status"""
        if not availability_str:
            return "Unknown"
        
        status_lower = availability_str.lower()
        
        # In stock indicators
        in_stock_indicators = [
            'in stock', 'available', 'add to cart', 'buy now',
            'stokta var', 'mevcut', 'sepete ekle', 'satın al'
        ]
        
        # Out of stock indicators
        out_of_stock_indicators = [
            'out of stock', 'sold out', 'unavailable', 'not available',
            'stokta yok', 'tükendi', 'mevcut değil', 'satışta değil'
        ]
        
        for indicator in in_stock_indicators:
            if indicator in status_lower:
                return "In Stock"
        
        for indicator in out_of_stock_indicators:
            if indicator in status_lower:
                return "Out of Stock"
        
        return "Unknown"

    def extract_brand(self, title: str) -> str:
        """Extract brand from product title (simple heuristic)"""
        if not title:
            return ""
        
        # Simple heuristic: first word that's capitalized
        words = title.split()
        for word in words[:3]:  # Check first 3 words
            if word[0].isupper() and len(word) > 2:
                return word
        
        return ""

    def create_rejection_record(self, product: Dict[str, Any], validation_result: Dict[str, Any]) -> Dict[str, Any]:
        """Create rejection record for failed products"""
        return {
            'original_product': product,
            'rejection_reason': validation_result['errors'][0] if validation_result['errors'] else 'unknown',
            'all_errors': validation_result['errors'],
            'quality_score': validation_result['quality_score'],
            'rejectedAt': time.strftime('%Y-%m-%dT%H:%M:%S.%fZ')
        }

    def get_confidence_level(self, quality_score: float) -> str:
        """Get confidence level string from quality score"""
        thresholds = self.validation_rules['quality_thresholds']
        
        if quality_score >= thresholds.get('auto_approve', 0.95):
            return 'very_high'
        elif quality_score >= thresholds.get('high_quality', 0.85):
            return 'high'
        elif quality_score >= thresholds.get('minimum_acceptance', 0.6):
            return 'medium'
        else:
            return 'low'

    def generate_quality_report(self, accepted: List[Dict], rejected: List[Dict], duration: float) -> Dict[str, Any]:
        """Generate comprehensive quality report"""
        total = len(accepted) + len(rejected)
        
        if total == 0:
            return {'error': 'No products to analyze'}
        
        # Calculate field fill rates for accepted products
        field_stats = {}
        if accepted:
            for field in ['title', 'price', 'description', 'availability', 'image']:
                filled = sum(1 for p in accepted if p.get(field, '').strip())
                field_stats[field] = {
                    'fill_rate': filled / len(accepted),
                    'average_score': sum(p.get('validation', {}).get('field_scores', {}).get(field, 0) 
                                       for p in accepted) / len(accepted)
                }
        
        # Analyze rejection reasons
        rejection_reasons = {}
        for rejected_product in rejected:
            reason = rejected_product['rejection_reason']
            rejection_reasons[reason] = rejection_reasons.get(reason, 0) + 1
        
        # Quality score distribution
        quality_scores = [p.get('validation', {}).get('quality_score', 0) for p in accepted]
        avg_quality = sum(quality_scores) / len(quality_scores) if quality_scores else 0
        
        high_quality = sum(1 for score in quality_scores if score >= 0.85)
        medium_quality = sum(1 for score in quality_scores if 0.7 <= score < 0.85)
        low_quality = sum(1 for score in quality_scores if score < 0.7)
        
        return {
            'summary': {
                'total_processed': total,
                'accepted': len(accepted),
                'rejected': len(rejected),
                'duplicates_removed': self.duplicates_removed,
                'acceptance_rate': len(accepted) / total,
                'processing_time': duration,
                'average_quality_score': avg_quality
            },
            'quality_distribution': {
                'high_quality': high_quality,
                'medium_quality': medium_quality,
                'low_quality': low_quality
            },
            'field_statistics': field_stats,
            'rejection_reasons': rejection_reasons,
            'performance': {
                'products_per_second': total / duration if duration > 0 else 0,
                'validation_rate': 'products_per_second'
            }
        }

    # Utility methods
    def is_valid_url(self, url: str) -> bool:
        """Check if string is a valid URL"""
        try:
            result = urlparse(url)
            return all([result.scheme, result.netloc])
        except:
            return False

    def is_valid_currency(self, price_str: str) -> bool:
        """Check if string contains valid currency format"""
        if not price_str:
            return False
        
        # Currency patterns
        patterns = [
            r'\d+(?:[.,]\d+)*\s*(?:USD|EUR|GBP|TRY|₺|\$|€|£)',
            r'(?:USD|EUR|GBP|TRY|₺|\$|€|£)\s*\d+(?:[.,]\d+)*',
        ]
        
        return any(re.search(pattern, price_str, re.IGNORECASE) for pattern in patterns)

    def extract_numeric_price(self, price_str: str) -> Optional[float]:
        """Extract numeric price value from string"""
        if not price_str:
            return None
        
        # Remove currency symbols and letters
        cleaned = re.sub(r'[^\d.,]', '', price_str)
        
        # Handle different decimal separators
        if ',' in cleaned and '.' in cleaned:
            # Format like 1.234,56
            cleaned = cleaned.replace('.', '').replace(',', '.')
        elif ',' in cleaned:
            # Could be 1234,56 or 1,234
            if len(cleaned.split(',')[1]) == 2:  # Decimal comma
                cleaned = cleaned.replace(',', '.')
            else:  # Thousands comma
                cleaned = cleaned.replace(',', '')
        
        try:
            return float(cleaned)
        except ValueError:
            return None

    def extract_currency(self, price_str: str) -> str:
        """Extract currency from price string"""
        if not price_str:
            return ""
        
        currency_map = {
            '$': 'USD',
            '€': 'EUR', 
            '£': 'GBP',
            '₺': 'TRY',
        }
        
        # Check for symbol currencies
        for symbol, code in currency_map.items():
            if symbol in price_str:
                return code
        
        # Check for text currencies
        text_currencies = ['USD', 'EUR', 'GBP', 'TRY', 'TL']
        for currency in text_currencies:
            if currency.upper() in price_str.upper():
                return currency.upper()
        
        return "USD"  # Default fallback

def main():
    parser = argparse.ArgumentParser(description='Validate and normalize extracted product data')
    parser.add_argument('--input', required=True, help='Input NDJSON file with raw product data')
    parser.add_argument('--output', required=True, help='Output NDJSON file for validated products')
    parser.add_argument('--rejected', help='Output file for rejected products')
    parser.add_argument('--rules', help='Custom validation rules YAML file')
    parser.add_argument('--quality-threshold', type=float, default=0.7, help='Minimum quality threshold')
    parser.add_argument('--report', help='Output file for quality report')
    
    args = parser.parse_args()
    
    async def run_validation():
        # Load products from NDJSON
        products = []
        try:
            with open(args.input, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line:
                        products.append(json.loads(line))
        except Exception as e:
            print(f"❌ Failed to load products: {e}")
            return
        
        if not products:
            print("❌ No products found in input file")
            return
        
        # Initialize validator
        validator = ProductValidator(
            quality_threshold=args.quality_threshold,
            validation_rules_path=args.rules
        )
        
        # Run validation
        results = await validator.validate_batch(products)
        
        # Save validated products
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            for product in results['accepted']:
                f.write(json.dumps(product, ensure_ascii=False) + '\n')
        
        print(f"💾 Validated products saved to {output_path}")
        
        # Save rejected products
        if args.rejected and results['rejected']:
            rejected_path = Path(args.rejected)
            rejected_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(rejected_path, 'w', encoding='utf-8') as f:
                for product in results['rejected']:
                    f.write(json.dumps(product, ensure_ascii=False) + '\n')
            
            print(f"🗑️  Rejected products saved to {rejected_path}")
        
        # Save quality report
        report_path = Path(args.report) if args.report else output_path.parent / 'quality_report.json'
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(results['report'], f, indent=2, ensure_ascii=False)
        
        print(f"📊 Quality report saved to {report_path}")
        
        # Print summary
        report = results['report']
        print(f"\n📋 Validation Summary:")
        print(f"   Total Processed: {report['summary']['total_processed']}")
        print(f"   Accepted: {report['summary']['accepted']} ({report['summary']['acceptance_rate']:.1%})")
        print(f"   Rejected: {report['summary']['rejected']}")
        print(f"   Average Quality: {report['summary']['average_quality_score']:.3f}")
        print(f"   Processing Time: {report['summary']['processing_time']:.2f}s")
    
    try:
        import asyncio
        asyncio.run(run_validation())
    except KeyboardInterrupt:
        print("\n🛑 Validation cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Validation failed: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()