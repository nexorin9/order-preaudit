import { spawn } from 'child_process';
import * as path from 'path';
import { Rule, RuleSet, AuditResult } from '../types';

export class RuleService {
  private pythonPath: string;
  private rulesDir: string;
  private cliPath: string;

  constructor(pythonPath = 'python', rulesDir = '../data/rules') {
    this.pythonPath = pythonPath;
    this.rulesDir = rulesDir;
    // Resolve cli.py relative to the project root
    this.cliPath = path.join(__dirname, '..', '..', '..', 'cli.py');
  }

  async listRules(): Promise<Rule[]> {
    const args = [
      this.cliPath, 'list-rules',
      '--rules', this.rulesDir,
      '--json'
    ];

    const result = await this.runPython(args);
    const parsed = JSON.parse(result);
    return parsed.rules || parsed || [];
  }

  async auditOrder(order: Record<string, unknown>): Promise<AuditResult> {
    const orderJson = JSON.stringify(order);
    const args = [
      this.cliPath, 'check-order',
      '--order-json', orderJson,
      '--rules', this.rulesDir,
      '--json'
    ];

    const result = await this.runPython(args);
    return JSON.parse(result);
  }

  async auditBatch(orders: Record<string, unknown>[], inputFile?: string): Promise<{ results: AuditResult[], summary: any }> {
    // For batch, we use the Python CLI directly
    // In a real scenario, we'd write orders to a temp file
    const args = [
      this.cliPath, 'audit',
      '--input', inputFile || 'temp',
      '--rules', this.rulesDir,
      '--json'
    ];

    const result = await this.runPython(args);
    return JSON.parse(result);
  }

  private runPython(args: string[]): Promise<string> {
    return new Promise((resolve, reject) => {
      const proc = spawn(this.pythonPath, args, { shell: true });
      let stdout = '';
      let stderr = '';

      proc.stdout.on('data', (data) => { stdout += data.toString(); });
      proc.stderr.on('data', (data) => { stderr += data.toString(); });

      proc.on('close', (code) => {
        if (code === 0) {
          resolve(stdout.trim());
        } else {
          reject(new Error(stderr || `Python 进程退出码: ${code}`));
        }
      });

      proc.on('error', (err) => {
        reject(err);
      });
    });
  }
}
