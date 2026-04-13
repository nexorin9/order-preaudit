import { Violation } from '../types';

const SEVERITY_COLORS = {
  critical: '\x1b[31m',   // 红色
  warning: '\x1b[33m',    // 黄色
  info: '\x1b[36m',       // 青色
  reset: '\x1b[0m'
};

const SEVERITY_NAMES = {
  critical: '严重',
  warning: '警告',
  info: '提示'
};

export function formatViolation(v: Violation, index: number, verbose = false): string {
  const color = SEVERITY_COLORS[v.severity as keyof typeof SEVERITY_COLORS] || SEVERITY_COLORS.info;
  const sevName = SEVERITY_NAMES[v.severity as keyof typeof SEVERITY_NAMES] || v.severity;

  let output = `\n${color}[${sevName}]${SEVERITY_COLORS.reset} #${index} ${v.rule_id}\n`;
  output += `  规则类型: ${v.rule_type}\n`;
  output += `  违规信息: ${v.message}\n`;
  output += `  修改建议: ${v.suggestion}\n`;

  if (v.estimated_reject_amount) {
    output += `  预计拒付: ${SEVERITY_COLORS.critical}${v.estimated_reject_amount.toFixed(2)} 元${SEVERITY_COLORS.reset}\n`;
  }

  if (verbose && v.rule_id) {
    output += `  规则ID: ${v.rule_id}\n`;
  }

  return output;
}

export function formatSummary(summary: {
  total_orders?: number;
  total_violations?: number;
  critical_count?: number;
  warning_count?: number;
  info_count?: number;
  total_estimated_reject?: number;
}): string {
  let output = '\n========== 审核汇总 ==========\n';

  if (summary.total_orders !== undefined) {
    output += `  医嘱总数: ${summary.total_orders}\n`;
  }
  if (summary.total_violations !== undefined) {
    output += `  违规总数: ${summary.total_violations}\n`;
  }

  const counts: string[] = [];
  if (summary.critical_count) counts.push(`${SEVERITY_COLORS.critical}严重 ${summary.critical_count}${SEVERITY_COLORS.reset}`);
  if (summary.warning_count) counts.push(`${SEVERITY_COLORS.warning}警告 ${summary.warning_count}${SEVERITY_COLORS.reset}`);
  if (summary.info_count) counts.push(`${SEVERITY_COLORS.info}提示 ${summary.info_count}${SEVERITY_COLORS.reset}`);

  if (counts.length > 0) {
    output += `  违规分布: ${counts.join(' / ')}\n`;
  }

  if (summary.total_estimated_reject) {
    output += `  ${SEVERITY_COLORS.critical}预计总拒付: ${summary.total_estimated_reject.toFixed(2)} 元${SEVERITY_COLORS.reset}\n`;
  }

  output += '==============================\n';
  return output;
}

export function formatJSON(data: unknown): string {
  return JSON.stringify(data, null, 2);
}
