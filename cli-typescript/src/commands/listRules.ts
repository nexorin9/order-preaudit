import { Command } from 'commander';
import { spawn } from 'child_process';
import * as path from 'path';
import { Rule } from '../types';

export const listRulesCommand = new Command('list-rules')
  .description('列出所有医保审核规则')
  .option('--python-path <path>', 'Python 引擎路径', 'python')
  .option('--rules-dir <path>', '规则文件目录', '../data/rules')
  .option('--json', '输出原始 JSON 格式')
  .option('--verbose', '显示规则详情')
  .action(async (options) => {
    try {
      const rulesDir = path.resolve(options.rulesDir);
      const pythonPath = options.pythonPath;

      const cliPath = path.join(__dirname, '..', '..', '..', 'cli.py');
      const args = [
        cliPath, 'list-rules',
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
        displayRules(parsed, options.verbose);
      }
    } catch (error) {
      console.error('获取规则列表失败:', error instanceof Error ? error.message : error);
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

function displayRules(rules: Rule[] | { rules: Rule[] }, verbose: boolean) {
  const ruleList = Array.isArray(rules) ? rules : rules.rules || [];

  const typeGroups: Record<string, Rule[]> = {};
  for (const rule of ruleList) {
    if (!typeGroups[rule.type]) {
      typeGroups[rule.type] = [];
    }
    typeGroups[rule.type].push(rule);
  }

  const typeNames: Record<string, string> = {
    drug_interaction: '抗生素联用',
    test_mutual_exclusion: '检验项目互斥',
    indication_check: '适应症检查',
    dosage_limit: '剂量限制'
  };

  console.log(`\n共 ${ruleList.length} 条规则:\n`);

  for (const [type, typeRules] of Object.entries(typeGroups)) {
    const displayName = typeNames[type] || type;
    console.log(`【${displayName}】(${typeRules.length} 条)`);

    for (const rule of typeRules as Rule[]) {
      console.log(`  - ${rule.rule_id}: ${rule.violation_msg}`);
      if (verbose && rule.condition) {
        console.log(`    条件: ${JSON.stringify(rule.condition)}`);
      }
      if (verbose && rule.suggestion) {
        console.log(`    建议: ${rule.suggestion}`);
      }
    }
    console.log('');
  }
}
