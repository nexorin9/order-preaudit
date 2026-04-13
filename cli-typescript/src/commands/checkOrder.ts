import { Command } from 'commander';
import { spawn } from 'child_process';
import * as path from 'path';
import { formatViolation } from '../utils/reportFormatter';

export const checkOrderCommand = new Command('check-order')
  .description('审核单条医嘱')
  .requiredOption('-o, --order-json <json>', '医嘱 JSON 数据')
  .option('--python-path <path>', 'Python 引擎路径', 'python')
  .option('--rules-dir <path>', '规则文件目录', '../data/rules')
  .option('--json', '输出原始 JSON 格式')
  .option('--verbose', '显示详细信息')
  .action(async (options) => {
    try {
      const rulesDir = path.resolve(options.rulesDir);
      const pythonPath = options.pythonPath;

      const cliPath = path.join(__dirname, '..', '..', '..', 'cli.py');
      const args = [
        cliPath, 'check-order',
        '--order-json', options.orderJson,
        '--rules', rulesDir,
        '--json'
      ];

      if (options.verbose) {
        args.push('--verbose');
      }

      const result = await runPython(pythonPath, args);

      if (options.json) {
        console.log(result);
      } else {
        const parsed = JSON.parse(result);
        displayCheckResult(parsed, options.verbose);
      }
    } catch (error) {
      console.error('审核失败:', error instanceof Error ? error.message : error);
      process.exit(1);
    }
  });

function runPython(pythonPath: string, args: string[]): Promise<string> {
  return new Promise((resolve, reject) => {
    const proc = spawn(pythonPath, args, { shell: true });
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

function displayCheckResult(result: { order_id?: string, violations: any[], timestamp?: string }, verbose: boolean) {
  console.log(`\n医嘱 ${result.order_id} 审核结果:`);

  if (result.violations && result.violations.length > 0) {
    console.log(`发现 ${result.violations.length} 条违规:\n`);
    result.violations.forEach((v: any, i: number) => {
      console.log(formatViolation(v, i + 1, verbose));
    });
  } else {
    console.log('未发现违规.');
  }
}
