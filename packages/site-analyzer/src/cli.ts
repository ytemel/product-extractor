#!/usr/bin/env node

import { Command } from 'commander';
import { SiteAnalyzer } from './analyzer.js';
import { ConfigManager } from './config-manager.js';
import { SitePlatform } from './types.js';

const program = new Command();

program
  .name('site-analyzer')
  .description('Intelligent site analysis and configuration management')
  .version('1.0.0');

program
  .command('analyze')
  .description('Analyze a website and generate optimal configuration')
  .argument('<url>', 'Website URL to analyze')
  .option('-o, --output <file>', 'Output configuration file')
  .option('-f, --format <format>', 'Output format (yaml|json)', 'yaml')
  .option('-v, --verbose', 'Verbose output')
  .action(async (url: string, options) => {
    try {
      const analyzer = new SiteAnalyzer();
      const configManager = new ConfigManager();

      if (options.verbose) {
        console.log(`🔍 Analyzing ${url}...`);
      }

      const result = await analyzer.analyzeSite(url);

      if (options.verbose) {
        console.log(`\n📊 Analysis Results:`);
        console.log(`   Domain: ${result.domain}`);
        console.log(`   Platform: ${result.platform.platform} (confidence: ${(result.platform.confidence * 100).toFixed(1)}%)`);
        console.log(`   Indicators: ${result.platform.indicators.join(', ')}`);
        
        if (result.performanceMetrics) {
          console.log(`   Performance: ${result.performanceMetrics.avgResponseTime.toFixed(0)}ms avg, ${(result.performanceMetrics.successRate * 100).toFixed(1)}% success`);
          console.log(`   Render Required: ${result.performanceMetrics.renderRequired}`);
        }

        if (result.optimizationSuggestions && result.optimizationSuggestions.length > 0) {
          console.log(`\n💡 Optimization Suggestions:`);
          result.optimizationSuggestions.forEach(suggestion => 
            console.log(`   • ${suggestion}`)
          );
        }
      }

      // Save configuration
      await configManager.saveSiteConfig(result.domain, result.recommendedConfig);

      if (options.output) {
        const { writeFile } = await import('fs/promises');
        const content = options.format === 'json' 
          ? JSON.stringify(result, null, 2)
          : (await import('yaml')).stringify(result.recommendedConfig, { indent: 2 });
        
        await writeFile(options.output, content, 'utf-8');
        console.log(`✅ Configuration saved to ${options.output}`);
      } else {
        console.log(`✅ Configuration saved to configs/sites/${result.domain}.yaml`);
      }

    } catch (error) {
      console.error('❌ Analysis failed:', error);
      process.exit(1);
    }
  });

program
  .command('config')
  .description('Manage site configurations')
  .option('-l, --list', 'List all site configurations')
  .option('-d, --domain <domain>', 'Show configuration for specific domain')
  .option('-t, --templates', 'Show available templates')
  .action(async (options) => {
    const configManager = new ConfigManager();

    try {
      if (options.list) {
        console.log('📁 Site Configurations:');
        const configs = await configManager.getAllSiteConfigs();
        
        if (configs.size === 0) {
          console.log('   No site configurations found');
        } else {
          for (const [domain, config] of configs.entries()) {
            console.log(`   • ${domain} (platform: ${config.platform || 'unknown'})`);
          }
        }
      }

      if (options.domain) {
        console.log(`⚙️  Configuration for ${options.domain}:`);
        const config = await configManager.getConfigWithFallback(options.domain);
        const yaml = await import('yaml');
        console.log(yaml.stringify(config, { indent: 2 }));
      }

      if (options.templates) {
        console.log('📋 Available Templates:');
        const templates = await configManager.getAllTemplates();
        
        if (templates.length === 0) {
          console.log('   No templates found');
        } else {
          for (const template of templates) {
            console.log(`   • ${template.name} (${template.platform}, priority: ${template.priority || 0})`);
          }
        }
      }

      if (!options.list && !options.domain && !options.templates) {
        console.log('Please specify an option. Use --help for available commands.');
      }

    } catch (error) {
      console.error('❌ Configuration command failed:', error);
      process.exit(1);
    }
  });

program
  .command('optimize')
  .description('Optimize configuration based on performance data')
  .argument('<domain>', 'Domain to optimize')
  .option('-d, --data <file>', 'Performance data JSON file')
  .action(async (domain: string, options) => {
    const configManager = new ConfigManager();

    try {
      let performanceData = {};
      
      if (options.data) {
        const { readFile } = await import('fs/promises');
        const dataContent = await readFile(options.data, 'utf-8');
        performanceData = JSON.parse(dataContent);
      }

      console.log(`🔧 Optimizing configuration for ${domain}...`);
      
      const optimizedConfig = await configManager.optimizeConfig(domain, performanceData);
      
      console.log(`✅ Configuration optimized:`);
      console.log(`   Performance Profile: ${optimizedConfig.performanceProfile}`);
      console.log(`   Render Mode: ${optimizedConfig.renderMode}`);
      
    } catch (error) {
      console.error('❌ Optimization failed:', error);
      process.exit(1);
    }
  });

program
  .command('test')
  .description('Test configuration against a URL')
  .argument('<domain>', 'Domain to test')
  .argument('<url>', 'URL to test against')
  .option('-v, --verbose', 'Verbose output')
  .action(async (domain: string, url: string, options) => {
    const configManager = new ConfigManager();

    try {
      console.log(`🧪 Testing configuration for ${domain} against ${url}...`);
      
      const config = await configManager.getConfigWithFallback(domain);
      
      // Test URL patterns
      const matchesProduct = config.productPatterns.some(pattern => 
        url.includes(pattern)
      );
      
      const matchesExclude = config.excludePatterns.some(pattern => 
        url.includes(pattern)
      );

      console.log(`\n📊 Test Results:`);
      console.log(`   Product Pattern Match: ${matchesProduct ? '✅' : '❌'}`);
      console.log(`   Exclude Pattern Match: ${matchesExclude ? '⚠️  (excluded)' : '✅'}`);
      console.log(`   Should Extract: ${matchesProduct && !matchesExclude ? '✅ Yes' : '❌ No'}`);

      if (options.verbose) {
        console.log(`\n⚙️  Configuration Details:`);
        console.log(`   Platform: ${config.platform || 'unknown'}`);
        console.log(`   Performance Profile: ${config.performanceProfile || 'balanced'}`);
        console.log(`   Render Mode: ${config.renderMode || 'fallback'}`);
        console.log(`   Selectors: ${Object.keys(config.selectors).join(', ')}`);
      }

    } catch (error) {
      console.error('❌ Test failed:', error);
      process.exit(1);
    }
  });

// Handle errors gracefully
process.on('unhandledRejection', (error) => {
  console.error('❌ Unhandled error:', error);
  process.exit(1);
});

program.parse();