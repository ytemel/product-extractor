export interface CrawlConfig {
  domain: string;
  outputDir: string;
  concurrency?: number;
  renderMode?: 'never' | 'fallback' | 'always';
  validate?: boolean;
  qualityThreshold?: number;
  maxDepth?: number;
  maxUrls?: number;
  respectRobots?: boolean;
  delayMs?: number;
}

export interface PipelineStage {
  name: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  startTime?: Date;
  endTime?: Date;
  duration?: number;
  results?: any;
  error?: string;
}

export interface PipelineResults {
  domain: string;
  startTime: Date;
  endTime?: Date;
  totalDuration?: number;
  stages: Map<string, PipelineStage>;
  finalResults: {
    totalUrls?: number;
    extractedProducts?: number;
    validatedProducts?: number;
    rejectedProducts?: number;
    successRate?: number;
  };
  outputPaths: {
    siteMapper?: string;
    productExtractor?: string;
    validator?: string;
    report?: string;
  };
}

export interface StageExecutor {
  execute(config: CrawlConfig, previousResults?: any): Promise<any>;
  cleanup?(): Promise<void>;
}

export enum LogLevel {
  DEBUG = 'debug',
  INFO = 'info',
  WARN = 'warn',
  ERROR = 'error'
}

export interface LogEntry {
  timestamp: Date;
  level: LogLevel;
  stage: string;
  message: string;
  details?: any;
}