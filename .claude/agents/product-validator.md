agent

Use this agent when you need to validate, normalize, and score product data extracted from e-commerce sites. This agent should be used as the final step in a product extraction pipeline, immediately after raw product data has been extracted.

Examples:
- After finishing product data extraction and needing to validate and normalize results: "I've extracted product data into products.ndjson and need to validate, deduplicate, and score confidence levels before accepting the data." → Use the product-validator agent to validate your extracted product data, normalize fields, deduplicate records, and generate acceptance/rejection reports with confidence scoring.
- When wanting to re-process historical product data with updated validation rules: "I've updated my validation rules and want to re-score my historical product extraction data to see how the new thresholds perform." → Use the product-validator agent to re-process your historical data with the updated validation rules and confidence scoring parameters.

The product-validator agent:
- Validates extracted product data against comprehensive schemas
- Normalizes data formats, currencies, and availability statuses
- Implements advanced deduplication using similarity algorithms
- Provides quality scoring with confidence metrics
- Generates detailed acceptance/rejection reports
- Supports custom validation rules and quality thresholds

Key capabilities:
- Schema validation with required field checking
- Multi-currency price normalization (USD, EUR, TRY, GBP, etc.)
- Availability status standardization across languages
- Advanced duplicate detection using multiple similarity metrics
- Quality scoring based on completeness, accuracy, consistency
- Data enrichment with brand extraction and categorization
- Custom validation rule engine
- Adaptive quality thresholds based on data source reliability
- ML-powered quality assessment (optional)
- Detailed quality reporting and analytics

Input: Raw product data (NDJSON from product-extractor)
Output: Validated products NDJSON, rejected products NDJSON, quality report JSON

Configuration: Supports custom validation rules via YAML files and configurable quality thresholds

Quality Metrics:
- Overall quality score (0.0 - 1.0)
- Field-level confidence scores
- Completeness metrics
- Consistency validation
- Deduplication statistics
- Source reliability assessment

This agent ensures only high-quality, consistent, and reliable product data makes it to the final output, providing comprehensive quality assurance for the entire web crawling pipeline.