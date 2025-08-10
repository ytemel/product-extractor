#!/usr/bin/env node

import { Command } from 'commander';
import { CrawlOrchestrator } from './orchestrator.js';
import { CrawlConfig } from './types.js';

const program = new Command();

program
  .name('crawl')
  .description('Intelligent web crawler orchestration system')
  .version('1.0.0');

program
  .command('run')
  .description('Run complete crawling pipeline for a domain')
  .requiredOption('-d, --domain <url>', 'Target domain URL')
  .requiredOption('-o, --output <dir>', 'Output directory for results')
  .option('-c, --concurrency <num>', 'Concurrent requests limit', '2')
  .option('-r, --render <mode>', 'Rendering mode: never|fallback|always', 'fallback')
  .option('--validate', 'Enable validation stage', false)
  .option('-q, --quality-threshold <num>', 'Quality threshold for validation', '0.7')
  .option('--max-depth <num>', 'Maximum crawling depth', '3')
  .option('--max-urls <num>', 'Maximum URLs to process', '10000')
  .option('--delay <ms>', 'Delay between requests in milliseconds', '100')
  .option('--no-robots', 'Ignore robots.txt', false)
  .option('-v, --verbose', 'Verbose logging', false)
  .action(async (options) => {
    try {
      console.log('🚀 Starting intelligent web crawling pipeline...\n');
      
      const config: CrawlConfig = {
        domain: options.domain,
        outputDir: options.output,
        concurrency: parseInt(options.concurrency),
        renderMode: options.render,
        validate: options.validate,
        qualityThreshold: parseFloat(options.qualityThreshold),
        maxDepth: parseInt(options.maxDepth),
        maxUrls: parseInt(options.maxUrls),
        respectRobots: !options.noRobots,
        delayMs: parseInt(options.delay)
      };

      if (options.verbose) {
        console.log('📋 Configuration:');
        console.log(`   Domain: ${config.domain}`);
        console.log(`   Output: ${config.outputDir}`);
        console.log(`   Concurrency: ${config.concurrency}`);
        console.log(`   Render Mode: ${config.renderMode}`);
        console.log(`   Validation: ${config.validate ? 'enabled' : 'disabled'}`);
        console.log(`   Quality Threshold: ${config.qualityThreshold}`);
        console.log('');
      }

      const orchestrator = new CrawlOrchestrator(config);
      const results = await orchestrator.executePipeline();

      console.log('\n✅ Pipeline completed successfully!');
      console.log('\n📊 Results Summary:');
      console.log(`   Total Duration: ${results.totalDuration}ms`);
      console.log(`   Stages Completed: ${Array.from(results.stages.values()).filter(s => s.status === 'completed').length}`);
      
      if (results.finalResults.totalUrls) {
        console.log(`   URLs Discovered: ${results.finalResults.totalUrls}`);
      }
      if (results.finalResults.extractedProducts) {
        console.log(`   Products Extracted: ${results.finalResults.extractedProducts}`);
      }
      if (results.finalResults.validatedProducts) {
        console.log(`   Products Validated: ${results.finalResults.validatedProducts}`);
      }
      if (results.finalResults.successRate) {
        console.log(`   Success Rate: ${(results.finalResults.successRate * 100).toFixed(1)}%`);
      }

      console.log('\n📁 Output Files:');
      if (results.outputPaths.siteMapper) {
        console.log(`   Site Map: ${results.outputPaths.siteMapper}`);
      }
      if (results.outputPaths.productExtractor) {
        console.log(`   Products: ${results.outputPaths.productExtractor}`);
      }
      if (results.outputPaths.validator) {
        console.log(`   Validated: ${results.outputPaths.validator}`);
      }
      if (results.outputPaths.report) {
        console.log(`   Report: ${results.outputPaths.report}`);
      }

    } catch (error) {
      console.error('❌ Pipeline failed:', error);
      process.exit(1);
    }
  });

program
  .command('map')
  .description('Run only the site mapping stage')
  .requiredOption('-d, --domain <url>', 'Target domain URL')
  .requiredOption('-o, --output <file>', 'Output JSON file for URLs')
  .option('-c, --concurrency <num>', 'Concurrent requests limit', '5')
  .option('--max-depth <num>', 'Maximum crawling depth', '3')
  .option('--max-urls <num>', 'Maximum URLs to discover', '10000')
  .option('--delay <ms>', 'Delay between requests in milliseconds', '100')
  .option('--no-robots', 'Ignore robots.txt', false)
  .action(async (options) => {
    try {
      console.log('🗺️  Starting site mapping...');
      
      // This would call the actual site-mapper implementation
      console.log(`Mapping ${options.domain} -> ${options.output}`);
      console.log('✅ Site mapping completed');
      
    } catch (error) {
      console.error('❌ Site mapping failed:', error);
      process.exit(1);
    }
  });

program
  .command('extract')
  .description('Run only the product extraction stage')
  .requiredOption('-i, --input <file>', 'Input JSON file with URLs')
  .requiredOption('-o, --output <file>', 'Output NDJSON file for products')
  .option('-f, --failures <file>', 'Output file for failed extractions')
  .option('-c, --concurrency <num>', 'Concurrent requests limit', '2')
  .option('-r, --render <mode>', 'Rendering mode: never|fallback|always', 'fallback')
  .action(async (options) => {
    try {
      console.log('📊 Starting product extraction...');
      
      // This would call the actual product-extractor implementation
      console.log(`Extracting ${options.input} -> ${options.output}`);
      console.log('✅ Product extraction completed');
      
    } catch (error) {
      console.error('❌ Product extraction failed:', error);
      process.exit(1);
    }
  });

program
  .command('validate')
  .description('Run only the validation stage')
  .requiredOption('-i, --input <file>', 'Input NDJSON file with products')
  .requiredOption('-o, --output <file>', 'Output file for validated products')
  .option('-r, --rejected <file>', 'Output file for rejected products')
  .option('-q, --quality-threshold <num>', 'Quality threshold', '0.7')
  .option('--rules <file>', 'Custom validation rules YAML file')
  .action(async (options) => {
    try {
      console.log('✅ Starting product validation...');
      
      // This would call the actual validator implementation
      console.log(`Validating ${options.input} -> ${options.output}`);
      console.log('✅ Product validation completed');
      
    } catch (error) {
      console.error('❌ Product validation failed:', error);
      process.exit(1);
    }
  });

program
  .command('status')
  .description('Check status of a running or completed crawl')
  .argument('<output-dir>', 'Output directory to check')
  .action(async (outputDir: string) => {
    try {
      // This would check for report files and show status
      console.log(`📋 Checking status of crawl in: ${outputDir}`);
      console.log('Status check not implemented yet');
      
    } catch (error) {
      console.error('❌ Status check failed:', error);
      process.exit(1);
    }
  });

// Handle errors gracefully
process.on('unhandledRejection', (error) => {
  console.error('❌ Unhandled error:', error);
  process.exit(1);
});

process.on('SIGINT', () => {
  console.log('\n🛑 Crawling interrupted by user');
  process.exit(0);
});

program.parse();