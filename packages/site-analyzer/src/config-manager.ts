import { readFile, writeFile, readdir, stat } from 'fs/promises';
import { join, resolve } from 'path';
import { parse as parseYaml, stringify as stringifyYaml } from 'yaml';
import { SiteConfig, SitePlatform, ConfigTemplate } from './types.js';

export class ConfigManager {
  private configsDir: string;
  private templatesDir: string;
  private sitesDir: string;
  private overridesFile: string;

  constructor(baseDir: string = process.cwd()) {
    this.configsDir = resolve(baseDir, 'configs');
    this.templatesDir = join(this.configsDir, 'templates');
    this.sitesDir = join(this.configsDir, 'sites');
    this.overridesFile = resolve(baseDir, 'rules', 'site-overrides.yaml');
  }

  async getConfigWithFallback(domain: string, platform?: SitePlatform): Promise<SiteConfig> {
    // 1. Try site-specific configuration
    const siteConfig = await this.loadSiteConfig(domain);
    if (siteConfig) {
      return siteConfig;
    }

    // 2. Try overrides file (legacy support)
    const overrideConfig = await this.loadOverrideConfig(domain);
    if (overrideConfig) {
      return overrideConfig;
    }

    // 3. Try platform template if platform is known
    if (platform && platform !== SitePlatform.UNKNOWN) {
      const templateConfig = await this.loadTemplateConfig(platform);
      if (templateConfig) {
        return templateConfig;
      }
    }

    // 4. Fall back to default configuration
    return this.getDefaultConfig();
  }

  async loadSiteConfig(domain: string): Promise<SiteConfig | null> {
    try {
      const configPath = join(this.sitesDir, `${domain}.yaml`);
      const content = await readFile(configPath, 'utf-8');
      return parseYaml(content) as SiteConfig;
    } catch (error) {
      // Config file doesn't exist or can't be read
      return null;
    }
  }

  async saveSiteConfig(domain: string, config: SiteConfig): Promise<void> {
    const configPath = join(this.sitesDir, `${domain}.yaml`);
    const yamlContent = stringifyYaml(config, { 
      indent: 2,
      lineWidth: 0,
      minContentWidth: 0 
    });
    
    await this.ensureDirectoryExists(this.sitesDir);
    await writeFile(configPath, yamlContent, 'utf-8');
  }

  async loadTemplateConfig(platform: SitePlatform): Promise<SiteConfig | null> {
    try {
      const templatePath = join(this.templatesDir, `${platform}.template.yaml`);
      const content = await readFile(templatePath, 'utf-8');
      const template = parseYaml(content) as ConfigTemplate;
      return template.config;
    } catch (error) {
      return null;
    }
  }

  async loadOverrideConfig(domain: string): Promise<SiteConfig | null> {
    try {
      const content = await readFile(this.overridesFile, 'utf-8');
      const overrides = parseYaml(content);
      
      if (overrides[domain]) {
        return overrides[domain] as SiteConfig;
      }
      
      return overrides._default as SiteConfig || null;
    } catch (error) {
      return null;
    }
  }

  async getAllTemplates(): Promise<ConfigTemplate[]> {
    try {
      const files = await readdir(this.templatesDir);
      const templates: ConfigTemplate[] = [];

      for (const file of files) {
        if (file.endsWith('.template.yaml')) {
          try {
            const content = await readFile(join(this.templatesDir, file), 'utf-8');
            const template = parseYaml(content) as ConfigTemplate;
            templates.push(template);
          } catch (error) {
            console.warn(`Failed to load template ${file}:`, error);
          }
        }
      }

      return templates.sort((a, b) => (b.priority || 0) - (a.priority || 0));
    } catch (error) {
      return [];
    }
  }

  async getAllSiteConfigs(): Promise<Map<string, SiteConfig>> {
    const configs = new Map<string, SiteConfig>();

    try {
      const files = await readdir(this.sitesDir);

      for (const file of files) {
        if (file.endsWith('.yaml') || file.endsWith('.yml')) {
          try {
            const domain = file.replace(/\.(yaml|yml)$/, '');
            const content = await readFile(join(this.sitesDir, file), 'utf-8');
            const config = parseYaml(content) as SiteConfig;
            configs.set(domain, config);
          } catch (error) {
            console.warn(`Failed to load site config ${file}:`, error);
          }
        }
      }
    } catch (error) {
      // Sites directory doesn't exist or can't be read
    }

    return configs;
  }

  async updateSiteConfigSelectors(domain: string, selectors: Partial<SiteConfig['selectors']>): Promise<void> {
    const currentConfig = await this.getConfigWithFallback(domain);
    const updatedConfig: SiteConfig = {
      ...currentConfig,
      selectors: {
        ...currentConfig.selectors,
        ...selectors
      }
    };

    await this.saveSiteConfig(domain, updatedConfig);
  }

  async optimizeConfig(domain: string, performanceData: any): Promise<SiteConfig> {
    const currentConfig = await this.getConfigWithFallback(domain);
    
    // Performance-based optimizations
    const optimizedConfig = { ...currentConfig };

    if (performanceData.avgResponseTime > 5000) {
      optimizedConfig.performanceProfile = 'fast';
      optimizedConfig.renderMode = 'never';
    } else if (performanceData.avgResponseTime > 2000) {
      optimizedConfig.performanceProfile = 'balanced';
      optimizedConfig.renderMode = 'fallback';
    } else {
      optimizedConfig.performanceProfile = 'thorough';
      optimizedConfig.renderMode = 'always';
    }

    // Success rate optimizations
    if (performanceData.successRate < 0.8) {
      // Add more fallback selectors
      optimizedConfig.selectors = {
        ...optimizedConfig.selectors,
        title: [...(optimizedConfig.selectors.title || []), 'h2', 'h3', '[class*="name"]'],
        price: [...(optimizedConfig.selectors.price || []), '[class*="amount"]', '[class*="cost"]'],
      };
    }

    await this.saveSiteConfig(domain, optimizedConfig);
    return optimizedConfig;
  }

  private getDefaultConfig(): SiteConfig {
    return {
      productPatterns: ['/products/', '/product/', '/items/', '/item/', '/p/', '/shop/', '/buy/'],
      excludePatterns: [
        '/categories/', '/category/', '/search/', '/cart/', '/checkout/', 
        '/account/', '/login/', '/register/', '/privacy', '/terms', '/about', '/contact'
      ],
      selectors: {
        title: ['h1', '[data-testid*="title"]', '.product-title', '[class*="title"]', '.product-name'],
        price: [
          '[class*="price"]:not([class*="original"]):not([class*="was"])', 
          '[data-testid*="price"]', '[id*="price"]', '.cost', '[class*="cost"]'
        ],
        description: [
          '[class*="description"]', '[data-testid*="description"]', 
          '.product-desc', '.desc', '[class*="detail"]', '.product-details'
        ],
        availability: [
          '[class*="stock"]', '[class*="availability"]', 
          '[data-testid*="stock"]', '.inventory', '[class*="inventory"]'
        ],
        image: [
          '[class*="product-image"] img', '[class*="main-image"] img', 
          '[data-testid*="image"] img', '.product-photo img', '[class*="hero"] img'
        ]
      },
      customHeaders: {
        'Accept-Language': 'en-US,en;q=0.9'
      },
      userAgent: 'Mozilla/5.0 (compatible; WebCrawler/1.0)',
      performanceProfile: 'balanced',
      renderMode: 'fallback'
    };
  }

  private async ensureDirectoryExists(dir: string): Promise<void> {
    try {
      const stats = await stat(dir);
      if (!stats.isDirectory()) {
        throw new Error(`${dir} exists but is not a directory`);
      }
    } catch (error: any) {
      if (error.code === 'ENOENT') {
        const { mkdir } = await import('fs/promises');
        await mkdir(dir, { recursive: true });
      } else {
        throw error;
      }
    }
  }
}