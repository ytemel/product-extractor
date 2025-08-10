import { spawn, ChildProcess } from 'child_process';
import { mkdir, writeFile } from 'fs/promises';
import { join, resolve } from 'path';
import * as path from 'path';
import { existsSync } from 'fs';
import { SiteAnalyzer } from '@crawler/site-analyzer';
import { CrawlConfig, PipelineResults, PipelineStage, StageExecutor, LogLevel, LogEntry } from './types.js';

export class CrawlOrchestrator {
  private results: PipelineResults;
  private logs: LogEntry[] = [];
  private currentStage: string = '';

  constructor(private config: CrawlConfig) {
    this.results = {
      domain: config.domain,
      startTime: new Date(),
      stages: new Map(),
      finalResults: {},
      outputPaths: {}
    };
  }

  async executePipeline(): Promise<PipelineResults> {
    try {
      this.log(LogLevel.INFO, 'pipeline', `Starting crawl pipeline for ${this.config.domain}`);
      
      // Ensure output directory exists
      await this.ensureOutputDirectory();
      
      // Stage 1: Site Analysis (optional, for optimization)
      if (!await this.hasExistingConfig()) {
        await this.executeStage('site-analysis', new SiteAnalysisExecutor());
      }
      
      // Stage 2: Site Mapping
      const siteMapResults = await this.executeStage('site-mapper', new SiteMapperExecutor());
      
      // Stage 3: Product Extraction
      const extractionResults = await this.executeStage('product-extractor', new ProductExtractorExecutor(), siteMapResults);
      
      // Stage 4: Validation (optional)
      if (this.config.validate) {
        await this.executeStage('validator', new ValidatorExecutor(), extractionResults);
      }
      
      // Generate final report
      await this.generateFinalReport();
      
      this.results.endTime = new Date();
      this.results.totalDuration = this.results.endTime.getTime() - this.results.startTime.getTime();
      
      this.log(LogLevel.INFO, 'pipeline', `Pipeline completed successfully in ${this.results.totalDuration}ms`);
      
      return this.results;
      
    } catch (error) {
      this.log(LogLevel.ERROR, 'pipeline', `Pipeline failed: ${error}`);
      throw error;
    }
  }

  private async executeStage(stageName: string, executor: StageExecutor, previousResults?: any): Promise<any> {
    this.currentStage = stageName;
    
    const stage: PipelineStage = {
      name: stageName,
      status: 'running',
      startTime: new Date()
    };
    
    this.results.stages.set(stageName, stage);
    this.log(LogLevel.INFO, stageName, `Starting stage: ${stageName}`);
    
    try {
      const results = await executor.execute(this.config, previousResults);
      
      stage.status = 'completed';
      stage.endTime = new Date();
      stage.duration = stage.endTime.getTime() - stage.startTime!.getTime();
      stage.results = results;
      
      this.log(LogLevel.INFO, stageName, `Stage completed in ${stage.duration}ms`);
      
      return results;
      
    } catch (error) {
      stage.status = 'failed';
      stage.endTime = new Date();
      stage.error = String(error);
      
      this.log(LogLevel.ERROR, stageName, `Stage failed: ${error}`);
      throw error;
    }
  }

  private async ensureOutputDirectory(): Promise<void> {
    const outputDir = resolve(this.config.outputDir);
    
    if (!existsSync(outputDir)) {
      await mkdir(outputDir, { recursive: true });
      this.log(LogLevel.INFO, 'setup', `Created output directory: ${outputDir}`);
    }
    
    // Create subdirectories for each stage
    const subdirs = ['site-mapper', 'product-extractor', 'validator'];
    for (const subdir of subdirs) {
      const subdirPath = join(outputDir, subdir);
      if (!existsSync(subdirPath)) {
        await mkdir(subdirPath, { recursive: true });
      }
    }
  }

  private async hasExistingConfig(): Promise<boolean> {
    const domain = new URL(this.config.domain).hostname.replace('www.', '');
    const configPath = resolve(`configs/sites/${domain}.yaml`);
    return existsSync(configPath);
  }

  private async generateFinalReport(): Promise<void> {
    const report = {
      pipeline: {
        domain: this.config.domain,
        startTime: this.results.startTime,
        endTime: this.results.endTime,
        totalDuration: this.results.totalDuration,
        config: this.config
      },
      stages: Array.from(this.results.stages.entries()).map(([name, stage]) => ({
        name,
        status: stage.status,
        duration: stage.duration,
        error: stage.error
      })),
      results: this.results.finalResults,
      logs: this.logs,
      outputPaths: this.results.outputPaths
    };

    const reportPath = join(this.config.outputDir, 'crawl-report.json');
    await writeFile(reportPath, JSON.stringify(report, null, 2));
    this.results.outputPaths.report = reportPath;
    
    this.log(LogLevel.INFO, 'report', `Generated crawl report: ${reportPath}`);
  }

  private log(level: LogLevel, stage: string, message: string, details?: any): void {
    const entry: LogEntry = {
      timestamp: new Date(),
      level,
      stage,
      message,
      details
    };
    
    this.logs.push(entry);
    
    // Also log to console with colors
    const timestamp = entry.timestamp.toISOString();
    const levelColor = this.getLogColor(level);
    console.log(`${timestamp} [${levelColor}${level.padEnd(5)}${this.getResetColor()}] [${stage}] ${message}`);
  }

  private getLogColor(level: LogLevel): string {
    switch (level) {
      case LogLevel.ERROR: return '\x1b[31m'; // Red
      case LogLevel.WARN: return '\x1b[33m';  // Yellow
      case LogLevel.INFO: return '\x1b[36m';  // Cyan
      case LogLevel.DEBUG: return '\x1b[37m'; // White
      default: return '';
    }
  }

  private getResetColor(): string {
    return '\x1b[0m';
  }
}

class SiteAnalysisExecutor implements StageExecutor {
  async execute(config: CrawlConfig): Promise<any> {
    const analyzer = new SiteAnalyzer();
    const analysis = await analyzer.analyzeSite(config.domain);
    
    // Configuration will be automatically used by other stages
    
    return analysis;
  }
}

class SiteMapperExecutor implements StageExecutor {
  async execute(config: CrawlConfig): Promise<any> {
    return new Promise((resolve, reject) => {
      const outputPath = join(config.outputDir, 'site-mapper', 'product_urls.json');
      
      // Note: This would call the actual Python site-mapper when implemented
      // For now, we create a placeholder structure
      const pythonArgs = [
        'packages/site-mapper/main.py',
        '--domain', config.domain,
        '--output', outputPath,
        '--concurrency', String(config.concurrency || 5),
        '--max-depth', String(config.maxDepth || 3)
      ];

      const childProcess = spawn('python3', pythonArgs, {
        stdio: 'pipe',
        env: { 
          ...process.env, 
          PYTHONPATH: path.resolve(process.cwd(), 'packages/site-mapper')
        }
      });

      let stdout = '';
      let stderr = '';

      childProcess.stdout.on('data', (data: any) => {
        stdout += data.toString();
      });

      childProcess.stderr.on('data', (data: any) => {
        stderr += data.toString();
      });

      childProcess.on('close', (code: any) => {
        if (code === 0) {
          resolve({ 
            outputPath, 
            stdout, 
            urlCount: this.parseUrlCount(stdout) 
          });
        } else {
          reject(new Error(`Site mapper failed with code ${code}: ${stderr}`));
        }
      });
    });
  }

  private parseUrlCount(stdout: string): number {
    const match = stdout.match(/discovered (\d+) product urls/i);
    return match ? parseInt(match[1], 10) : 0;
  }
}

class ProductExtractorExecutor implements StageExecutor {
  async execute(config: CrawlConfig, siteMapResults?: any): Promise<any> {
    const inputPath = siteMapResults?.outputPath || join(config.outputDir, 'site-mapper', 'product_urls.json');
    const outputPath = join(config.outputDir, 'product-extractor', 'products.ndjson');
    const failuresPath = join(config.outputDir, 'product-extractor', 'failures.ndjson');

    return new Promise((resolve, reject) => {
      const pythonArgs = [
        'packages/product-extractor/main.py',
        '--input', inputPath,
        '--output', outputPath,
        '--failures', failuresPath,
        '--concurrency', String(config.concurrency || 2),
        '--render', config.renderMode || 'fallback'
      ];

      const childProcess = spawn('python3', pythonArgs, {
        stdio: 'pipe',
        env: { 
          ...process.env, 
          PYTHONPATH: path.resolve(process.cwd(), 'packages/product-extractor')
        }
      });

      let stdout = '';
      let stderr = '';

      childProcess.stdout.on('data', (data: any) => {
        stdout += data.toString();
      });

      childProcess.stderr.on('data', (data: any) => {
        stderr += data.toString();
      });

      childProcess.on('close', (code: any) => {
        if (code === 0) {
          const stats = this.parseExtractionStats(stdout);
          resolve({ 
            outputPath, 
            failuresPath,
            stdout, 
            ...stats
          });
        } else {
          reject(new Error(`Product extractor failed with code ${code}: ${stderr}`));
        }
      });
    });
  }

  private parseExtractionStats(stdout: string): any {
    const successMatch = stdout.match(/successful: (\d+)/i);
    const failedMatch = stdout.match(/failed: (\d+)/i);
    const totalMatch = stdout.match(/total processed: (\d+)/i);

    return {
      totalProcessed: totalMatch ? parseInt(totalMatch[1], 10) : 0,
      successful: successMatch ? parseInt(successMatch[1], 10) : 0,
      failed: failedMatch ? parseInt(failedMatch[1], 10) : 0
    };
  }
}

class ValidatorExecutor implements StageExecutor {
  async execute(config: CrawlConfig, extractionResults?: any): Promise<any> {
    const inputPath = extractionResults?.outputPath || join(config.outputDir, 'product-extractor', 'products.ndjson');
    const outputPath = join(config.outputDir, 'validator', 'validated_products.ndjson');
    const rejectedPath = join(config.outputDir, 'validator', 'rejected_products.ndjson');

    return new Promise((resolve, reject) => {
      const pythonArgs = [
        'packages/validator/main.py',
        '--input', inputPath,
        '--output', outputPath,
        '--rejected', rejectedPath,
        '--quality-threshold', String(config.qualityThreshold || 0.7)
      ];

      const childProcess = spawn('python3', pythonArgs, {
        stdio: 'pipe',
        env: { 
          ...process.env, 
          PYTHONPATH: path.resolve(process.cwd(), 'packages/validator')
        }
      });

      let stdout = '';
      let stderr = '';

      childProcess.stdout.on('data', (data: any) => {
        stdout += data.toString();
      });

      childProcess.stderr.on('data', (data: any) => {
        stderr += data.toString();
      });

      childProcess.on('close', (code: any) => {
        if (code === 0) {
          const stats = this.parseValidationStats(stdout);
          resolve({ 
            outputPath,
            rejectedPath, 
            stdout, 
            ...stats
          });
        } else {
          reject(new Error(`Validator failed with code ${code}: ${stderr}`));
        }
      });
    });
  }

  private parseValidationStats(stdout: string): any {
    const acceptedMatch = stdout.match(/accepted: (\d+)/i);
    const rejectedMatch = stdout.match(/rejected: (\d+)/i);
    const qualityMatch = stdout.match(/average quality: ([\d.]+)/i);

    return {
      accepted: acceptedMatch ? parseInt(acceptedMatch[1], 10) : 0,
      rejected: rejectedMatch ? parseInt(rejectedMatch[1], 10) : 0,
      averageQuality: qualityMatch ? parseFloat(qualityMatch[1]) : 0
    };
  }
}