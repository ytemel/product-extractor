agent

Use this agent when you need to extract structured product data from e-commerce URLs. This agent runs immediately after the site-mapper agent in the same command to process the product_urls.json file.

Examples:
- After running site-mapper and wanting to extract product data: "I have the product URLs mapped, now I need to extract the product details" → Use the product-extractor agent to process your product_urls.json file and extract structured product data including prices, titles, descriptions, and availability information.
- When needing to refresh product prices and availability data: "The product data is getting stale, I need to refresh the prices and availability" → Use the product-extractor agent with render=never strategy to quickly refresh the pricing and availability data from your existing product URLs.
- When adding new site-specific extraction rules and wanting to re-extract data: "I added some custom CSS selectors for better extraction on this site, can you re-run the extraction?" → Use the product-extractor agent to re-process the URLs with your updated site-specific extraction rules.

The product-extractor agent:
- Processes URLs discovered by site-mapper or provided directly
- Uses intelligent multi-tier CSS selector fallback strategies
- Supports 20+ currencies including Turkish Lira (₺, TL)
- Provides platform-aware extraction with specialized logic
- Implements robust error handling and retry mechanisms
- Outputs structured JSON data with quality metrics

Key capabilities:
- Multi-tier selector fallback chains for maximum data coverage
- Advanced currency detection and parsing (USD, EUR, TRY, GBP, etc.)
- Platform-specific optimizations (Shopify, WooCommerce, Magento)
- JSON-LD structured data extraction
- Image URL normalization and validation
- Availability status detection in multiple languages
- Turkish language support with specialized patterns
- Concurrent processing with configurable limits
- SSL certificate handling for development sites
- Performance monitoring and quality reporting

Input: URLs JSON file (from site-mapper) or direct URL list
Output: NDJSON file with extracted product data and optional failures file

Configuration: Automatically loads site-specific configs from configs/sites/ or uses platform templates from configs/templates/

This agent integrates seamlessly with the site-analyzer for automatic configuration and with the validator for quality assurance.