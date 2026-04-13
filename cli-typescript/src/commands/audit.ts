import { Command } from 'commander';
import { spawn } from 'child_process';
import * as path from 'path';
import * as fs from 'fs';
import { formatViolation, formatSummary } from '../utils/reportFormatter';

export const auditCommand = new Command('audit')
  .description('批量审核医嘱数据')
  .requiredOption('-i, --input <file>', '医嘱数据文件路径 (CSV/JSON)', 'data/sample_orders.csv')
  .option('-r, --rules <glob>', '规则文件 glob 模式', '*.json')
  .option('--python-path <path>', 'Python 引擎路径', 'python')
  .option('--rules-dir <path>', '规则文件目录', 'data/rules')
  .option('--json', '输出原始 JSON 格式')
  .option('--verbose', '显示详细信息')
  .option('-o, --output <file>', '输出到文件')
  .option('-e, --export <file>', '导出报告文件路径（支持 .csv/.json/.html 格式，自动识别扩展名）')
  .option('-f, --format <type>', '导出格式（csv/json/html），与 --export 配合使用')
  .action(async (options) => {
    try {
      // 计算项目根目录（order-preaudit/）
      // 使用 require.resolve('../index.js') 从 dist/ 向上推导，避免 __dirname 不稳定问题
      let projectRoot: string;
      if (process.env.PROJECT_ROOT) {
        projectRoot = process.env.PROJECT_ROOT.replace(/\\/g, '/');
      } else {
        const distRoot = path.dirname(require.resolve('../index.js', { paths: [__dirname] }));
        projectRoot = path.resolve(distRoot, '..', '..').replace(/\\/g, '/');
      }

      const inputFile = path.join(projectRoot, options.input).replace(/\\/g, '/');
      const rulesDir = path.join(projectRoot, options.rulesDir).replace(/\\/g, '/');
      const pythonPath = options.pythonPath;
      const cliPath = path.join(projectRoot, 'cli.py').replace(/\\/g, '/');

      // 构建 Python CLI 命令
      const args = [
        cliPath, 'audit',
        '--input', inputFile,
        '--rules', rulesDir,
        '--json'
      ];

      if (options.verbose) {
        args.push('--verbose');
      }

      // 如果指定了 --export 参数，传递给 Python CLI
      if (options.export) {
        args.push('--export', options.export);
      }

      const result = await runPython(pythonPath, args, projectRoot);

      if (options.json) {
        console.log(result);
      } else {
        const parsed = JSON.parse(result);
        // Python CLI --json 输出违规数组而非 {violations: [...]} 对象
        const violations = Array.isArray(parsed) ? parsed : (parsed.violations || []);
        displayAuditResults({ violations }, options.verbose);
      }

      // 本地文件保存（当 Python CLI 未直接导出时使用）
      if (options.output && !options.export) {
        fs.writeFileSync(options.output, options.json ? result : JSON.stringify(JSON.parse(result), null, 2));
        console.log(`\n结果已保存到: ${options.output}`);
      }

      // 格式化导出（CSV/JSON/HTML）
      if (options.export) {
        const exportFormat = options.format || path.extname(options.export).slice(1).toLowerCase();
        const exportResult = await runExportFormat(result, exportFormat, options.export);
        if (exportResult) {
          console.log(`\n${exportFormat.toUpperCase()} 报告已导出到: ${options.export}`);
        }
      }
    } catch (error) {
      console.error('审核失败:', error instanceof Error ? error.message : error);
      process.exit(1);
    }
  });

async function runExportFormat(auditResultJson: string, format: string, outputPath: string): Promise<boolean> {
  try {
    const parsed = JSON.parse(auditResultJson);
    const violations = Array.isArray(parsed) ? parsed : (parsed.violations || []);

    switch (format) {
      case 'csv': {
        const header = 'order_id,patient_id,rule_id,rule_name,severity,estimated_reject_amount,message\n';
        const rows = violations.map((v: any) =>
          `"${v.order_id || ''}","${v.patient_id || ''}","${v.rule_id || ''}","${v.rule_name || ''}","${v.severity || ''}","${v.estimated_reject_amount || 0}","${(v.message || '').replace(/"/g, '""')}"`
        ).join('\n');
        fs.writeFileSync(outputPath, header + rows, 'utf-8');
        break;
      }
      case 'html': {
        const html = generateHtmlReport(parsed);
        fs.writeFileSync(outputPath, html, 'utf-8');
        break;
      }
      case 'json':
      default: {
        if (outputPath) {
          fs.writeFileSync(outputPath, JSON.stringify(parsed, null, 2), 'utf-8');
        }
        break;
      }
    }
    return true;
  } catch (error) {
    console.error('导出格式失败:', error instanceof Error ? error.message : error);
    return false;
  }
}

function generateHtmlReport(result: any): string {
  const violations = Array.isArray(result) ? result : (result.violations || []);
  const summary = Array.isArray(result) ? {} : (result.summary || {});

  const severityColors: Record<string, string> = {
    critical: '#dc3545',
    warning: '#ffc107',
    info: '#17a2b8'
  };

  const violationRows = violations.map((v: any) => {
    const color = severityColors[v.severity] || '#6c757d';
    return `
    <tr>
      <td>${v.order_id || ''}</td>
      <td>${v.patient_id || ''}</td>
      <td style="color: ${color}; font-weight: bold;">${v.severity || ''}</td>
      <td>${v.rule_name || ''}</td>
      <td>${v.message || ''}</td>
      <td>${v.estimated_reject_amount ? '¥' + v.estimated_reject_amount.toFixed(2) : '-'}</td>
    </tr>`;
  }).join('');

  return `<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>医嘱审核报告</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin: 20px; background: #f5f5f5; }
    .container { max-width: 1200px; margin: 0 auto; background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
    h1 { color: #333; border-bottom: 2px solid #007bff; padding-bottom: 10px; }
    .summary { display: flex; gap: 20px; margin: 20px 0; }
    .summary-card { flex: 1; padding: 15px; border-radius: 6px; background: #f8f9fa; }
    .summary-card.critical { border-left: 4px solid #dc3545; }
    .summary-card.warning { border-left: 4px solid #ffc107; }
    .summary-card.info { border-left: 4px solid #17a2b8; }
    .summary-card .number { font-size: 2em; font-weight: bold; color: #333; }
    .summary-card .label { color: #666; font-size: 0.9em; }
    table { width: 100%; border-collapse: collapse; margin-top: 20px; }
    th { background: #007bff; color: white; padding: 12px; text-align: left; }
    td { padding: 10px; border-bottom: 1px solid #dee2e6; }
    tr:hover { background: #f8f9fa; }
  </style>
</head>
<body>
  <div class="container">
    <h1>医嘱预审拦截报告</h1>
    <div class="summary">
      <div class="summary-card critical">
        <div class="number">${summary.critical_count || 0}</div>
        <div class="label">严重违规</div>
      </div>
      <div class="summary-card warning">
        <div class="number">${summary.warning_count || 0}</div>
        <div class="label">警告</div>
      </div>
      <div class="summary-card info">
        <div class="number">${summary.info_count || 0}</div>
        <div class="label">提示</div>
      </div>
    </div>
    ${violations.length > 0 ? `
    <table>
      <thead>
        <tr>
          <th>医嘱ID</th>
          <th>患者ID</th>
          <th>严重程度</th>
          <th>规则名称</th>
          <th>违规信息</th>
          <th>预计拒付</th>
        </tr>
      </thead>
      <tbody>
        ${violationRows}
      </tbody>
    </table>` : '<p>未发现违规医嘱</p>'}
  </div>
</body>
</html>`;
}

function runPython(pythonPath: string, args: string[], cwd?: string): Promise<string> {
  return new Promise((resolve, reject) => {
    const proc = spawn(pythonPath, args, { shell: false, cwd });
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

function displayAuditResults(result: { orders?: any[], violations?: any[], summary?: any }, verbose: boolean) {
  if (result.summary) {
    console.log('\n' + formatSummary(result.summary));
  }

  if (result.violations && result.violations.length > 0) {
    console.log('\n--- 违规详情 ---');
    result.violations.forEach((v: any, i: number) => {
      console.log(formatViolation(v, i + 1, verbose));
    });
  } else {
    console.log('\n未发现违规医嘱.');
  }
}
