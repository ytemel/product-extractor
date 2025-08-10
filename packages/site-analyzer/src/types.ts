export enum SitePlatform {
  SHOPIFY = 'shopify',
  WOOCOMMERCE = 'woocommerce',
  MAGENTO = 'magento',
  BIGCOMMERCE = 'bigcommerce',
  OPENCART = 'opencart',
  PRESTASHOP = 'prestashop',
  CUSTOM = 'custom',
  UNKNOWN = 'unknown'
}

export interface SiteSelectors {
  productLinks?: string;
  categoryLinks?: string;
  paginationLinks?: string;
  title: string[];
  price: string[];
  description: string[];
  availability: string[];
  image: string[];
}

export interface SiteConfig {
  productPatterns: string[];
  excludePatterns: string[];
  selectors: SiteSelectors;
  customHeaders?: Record<string, string>;
  userAgent?: string;
  platform?: SitePlatform;
  confidence?: number;
  performanceProfile?: 'fast' | 'balanced' | 'thorough';
  renderMode?: 'never' | 'fallback' | 'always';
}

export interface PlatformDetectionResult {
  platform: SitePlatform;
  confidence: number;
  indicators: string[];
}

export interface SiteAnalysisResult {
  domain: string;
  platform: PlatformDetectionResult;
  recommendedConfig: SiteConfig;
  performanceMetrics?: {
    avgResponseTime: number;
    successRate: number;
    renderRequired: boolean;
  };
  optimizationSuggestions?: string[];
}

export interface ConfigTemplate {
  name: string;
  platform: SitePlatform;
  config: SiteConfig;
  priority: number;
}

export interface SelectorDiscoveryResult {
  selector: string;
  confidence: number;
  coverage: number;
  specificity: number;
  examples: string[];
}

export interface ConfigOptimization {
  field: string;
  currentValue: any;
  suggestedValue: any;
  reason: string;
  impact: 'high' | 'medium' | 'low';
}