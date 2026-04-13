#!/usr/bin/env node

import { Command } from 'commander';
import { auditCommand } from './commands/audit';
import { listRulesCommand } from './commands/listRules';
import { checkOrderCommand } from './commands/checkOrder';

const program = new Command();

program
  .name('order-audit')
  .description('医嘱预审拦截系统 CLI - 对医保审核规则做实时预审')
  .version('1.0.0');

program
  .option('-p, --python-path <path>', 'Python 引擎路径', 'python')
  .option('-r, --rules-path <path>', '规则文件目录路径', '../data/rules');

program.addCommand(auditCommand);
program.addCommand(listRulesCommand);
program.addCommand(checkOrderCommand);

program.parse(process.argv);
