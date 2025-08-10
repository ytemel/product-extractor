import { SitePlatform, PlatformDetectionResult, SiteAnalysisResult, SiteConfig } from './types.js';

export class SiteAnalyzer {
  private platformDetectors: Map<SitePlatform, RegExp[]> = new Map();

  constructor() {
    this.initializePlatformDetectors();
  }

  private initializePlatformDetectors(): void {
    this.platformDetectors.set(SitePlatform.SHOPIFY, [
      /shopify\.com/i,
      /cdn\.shopify\.com/i,
      /shopifycdn\.com/i,
      /myshopify\.com/i,
      /"theme_store_id"/i,
      /Shopify\.theme/i,
      /window\.ShopifyAnalytics/i,
      /shopify-section/i,
      /\/cart\/add/i
    ]);

    this.platformDetectors.set(SitePlatform.WOOCOMMERCE, [
      /wp-content\/plugins\/woocommerce/i,
      /wc-ajax/i,
      /woocommerce/i,
      /wp-json\/wc\/v/i,
      /"woocommerce"/i,
      /wc_add_to_cart_params/i,
      /\/wp-content\/themes\//i,
      /\.add-to-cart-button/i
    ]);

    this.platformDetectors.set(SitePlatform.MAGENTO, [
      /\/mage\//i,
      /\/magento/i,
      /Mage\.Cookies/i,
      /var FORM_KEY/i,
      /\/checkout\/cart\/add/i,
      /\.magento/i,
      /mage\/cookies/i
    ]);

    this.platformDetectors.set(SitePlatform.BIGCOMMERCE, [
      /bigcommerce\.com/i,
      /mybigcommerce\.com/i,
      /stencil/i,
      /\/api\/storefront/i,
      /"theme_config_id"/i
    ]);

    this.platformDetectors.set(SitePlatform.OPENCART, [
      /index\.php\?route=product/i,
      /opencart/i,
      /\/catalog\/view\/theme\//i,
      /common\.js/i
    ]);

    this.platformDetectors.set(SitePlatform.PRESTASHOP, [
      /prestashop/i,
      /\/modules\/ps_/i,
      /prestashop\.com/i,
      /\/themes\/[^\/]+\/assets/i
    ]);
  }

  async analyzeSite(url: string): Promise<SiteAnalysisResult> {
    const domain = this.extractDomain(url);
    
    try {
      // Fetch the site content
      const response = await fetch(url, {
        headers: {
          'User-Agent': 'Mozilla/5.0 (compatible; SiteAnalyzer/1.0)',
          'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
        }
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const html = await response.text();
      const platform = this.detectPlatform(html, url);
      const recommendedConfig = this.generateConfig(platform, domain);

      return {
        domain,
        platform,
        recommendedConfig,
        performanceMetrics: {
          avgResponseTime: response.headers.get('x-response-time') ? 
            parseFloat(response.headers.get('x-response-time')!) : 0,
          successRate: 1.0,
          renderRequired: this.requiresRendering(html)
        },
        optimizationSuggestions: this.generateOptimizationSuggestions(platform, html)
      };
    } catch (error) {
      // Fallback analysis based on URL patterns
      const platform = this.detectPlatformFromUrl(url);
      
      return {
        domain,
        platform,
        recommendedConfig: this.generateConfig(platform, domain),
        optimizationSuggestions: ['Unable to analyze site content - using URL-based detection']
      };
    }
  }

  private extractDomain(url: string): string {
    try {
      const urlObj = new URL(url.startsWith('http') ? url : `https://${url}`);
      return urlObj.hostname.replace(/^www\./, '');
    } catch {
      return url.replace(/^https?:\/\/(www\.)?/, '').split('/')[0];
    }
  }

  private detectPlatform(html: string, url: string): PlatformDetectionResult {
    const results: Array<{platform: SitePlatform, confidence: number, indicators: string[]}> = [];

    for (const [platform, patterns] of this.platformDetectors.entries()) {
      const indicators: string[] = [];
      let matches = 0;

      for (const pattern of patterns) {
        if (pattern.test(html) || pattern.test(url)) {
          matches++;
          indicators.push(pattern.source);
        }
      }

      if (matches > 0) {
        const confidence = Math.min(matches / patterns.length, 1.0);
        results.push({ platform, confidence, indicators });
      }
    }

    // Sort by confidence and return the best match
    results.sort((a, b) => b.confidence - a.confidence);
    
    if (results.length > 0 && results[0].confidence > 0.3) {
      return results[0];
    }

    return {
      platform: SitePlatform.UNKNOWN,
      confidence: 0,
      indicators: []
    };
  }

  private detectPlatformFromUrl(url: string): PlatformDetectionResult {
    // Simple URL-based detection as fallback
    if (url.includes('shopify') || url.includes('myshopify')) {
      return {
        platform: SitePlatform.SHOPIFY,
        confidence: 0.8,
        indicators: ['URL contains shopify']
      };
    }

    return {
      platform: SitePlatform.UNKNOWN,
      confidence: 0,
      indicators: []
    };
  }

  private generateConfig(platform: PlatformDetectionResult, domain: string): SiteConfig {
    const baseConfig: SiteConfig = {
      productPatterns: ['/products/', '/product/', '/p/', '/shop/'],
      excludePatterns: ['/cart', '/checkout', '/account', '/login'],
      selectors: {
        title: ['h1', '.product-title', '[class*="title"]'],
        price: ['[class*="price"]', '.cost', '[data-price]'],
        description: ['[class*="description"]', '.product-desc'],
        availability: ['[class*="stock"]', '[class*="availability"]'],
        image: ['.product-image img', '[class*="hero"] img']
      },
      platform: platform.platform,
      confidence: platform.confidence
    };

    // Platform-specific optimizations
    switch (platform.platform) {
      case SitePlatform.SHOPIFY:
        return {
          ...baseConfig,
          productPatterns: ['/products/', '/collections/*/products/'],
          selectors: {
            ...baseConfig.selectors,
            title: ['.product__title', '.product-form__title', 'h1'],
            price: ['.price', '.product-form__price', '[data-price]'],
            description: ['.product__description', '.rte'],
            availability: ['.product-form__buttons', '.btn--add-to-cart'],
            image: ['.product__media img', '.product__photo img']
          },
          performanceProfile: 'fast',
          renderMode: 'never'
        };

      case SitePlatform.WOOCOMMERCE:
        return {
          ...baseConfig,
          productPatterns: ['/product/', '/shop/'],
          selectors: {
            ...baseConfig.selectors,
            title: ['.product_title', 'h1.entry-title'],
            price: ['.woocommerce-Price-amount', '.price'],
            description: ['.woocommerce-product-details__short-description', '.product_meta'],
            availability: ['.stock', '.woocommerce-variation-availability'],
            image: ['.woocommerce-product-gallery__image img']
          },
          performanceProfile: 'balanced',
          renderMode: 'fallback'
        };

      default:
        return {
          ...baseConfig,
          performanceProfile: 'thorough',
          renderMode: 'fallback'
        };
    }
  }

  private requiresRendering(html: string): boolean {
    // Check for signs that content is loaded dynamically
    const renderIndicators = [
      /React\./i,
      /Vue\./i,
      /Angular/i,
      /data-react/i,
      /ng-app/i,
      /"__NEXT_DATA__"/i,
      /nuxt/i,
      /<div id="root">/i,
      /<div id="app">/i
    ];

    return renderIndicators.some(pattern => pattern.test(html));
  }

  private generateOptimizationSuggestions(platform: PlatformDetectionResult, html: string): string[] {
    const suggestions: string[] = [];

    if (platform.confidence < 0.5) {
      suggestions.push('Low platform detection confidence - consider manual configuration');
    }

    if (this.requiresRendering(html)) {
      suggestions.push('Site uses dynamic content loading - enable JavaScript rendering');
    }

    if (platform.platform === SitePlatform.UNKNOWN) {
      suggestions.push('Platform unknown - use generic selectors and thorough extraction');
    }

    if (html.length < 10000) {
      suggestions.push('Small page size detected - may require pagination handling');
    }

    return suggestions;
  }
}