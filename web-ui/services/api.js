// 医嘱预审拦截系统 - API 服务层
// Web 界面与 Python 引擎对接

const API = {
    // 配置
    CONFIG: {
        PYTHON_CLI_PATH: '../cli.py',
        RULES_PATH: '../data/rules/',
        DEFAULT_RULES: '../data/rules/drug_interaction_rules.json',
        API_PORT: 8765,
        API_BASE: `http://localhost:8765`
    },

    // 状态管理
    state: {
        apiAvailable: false,
        useApiMode: false
    },

    /**
     * 检查 API 服务是否可用
     */
    async checkApiStatus() {
        try {
            const response = await fetch(`${this.CONFIG.API_BASE}/health`, {
                method: 'GET',
                headers: { 'Content-Type': 'application/json' }
            });
            this.state.apiAvailable = response.ok;
            this.state.useApiMode = response.ok;
            return response.ok;
        } catch (e) {
            this.state.apiAvailable = false;
            this.state.useApiMode = false;
            return false;
        }
    },

    /**
     * 获取规则列表（优先 API，fallback CLI）
     */
    async fetchRuleList() {
        if (this.state.useApiMode) {
            return this._fetchRulesViaApi();
        }
        return this._fetchRulesViaCli();
    },

    /**
     * 通过 REST API 获取规则列表
     */
    async _fetchRulesViaApi() {
        try {
            const response = await fetch(`${this.CONFIG.API_BASE}/rules`, {
                method: 'GET',
                headers: { 'Content-Type': 'application/json' }
            });
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            return await response.json();
        } catch (error) {
            console.warn('API 模式失败，切换到 CLI 模式:', error.message);
            this.state.useApiMode = false;
            return this._fetchRulesViaCli();
        }
    },

    /**
     * 通过 CLI 获取规则列表
     */
    async _fetchRulesViaCli() {
        return new Promise((resolve, reject) => {
            const cmd = `python "${this.CONFIG.PYTHON_CLI_PATH}" list-rules --json`;
            this._execCommand(cmd, (error, stdout) => {
                if (error) {
                    reject(new Error(error.message || 'CLI 执行失败'));
                    return;
                }
                try {
                    const lines = stdout.trim().split('\n');
                    const jsonLine = lines.find(l => l.trim().startsWith('{') || l.trim().startsWith('['));
                    if (jsonLine) {
                        resolve(JSON.parse(jsonLine));
                    } else {
                        // 尝试解析文本格式
                        resolve(this._parseRulesText(stdout));
                    }
                } catch (e) {
                    resolve({ rules: [], raw: stdout });
                }
            });
        });
    },

    /**
     * 审核单条医嘱（优先 API，fallback CLI）
     */
    async fetchAuditResult(order) {
        if (this.state.useApiMode) {
            return this._auditViaApi(order);
        }
        return this._auditViaCli(order);
    },

    /**
     * 通过 REST API 审核医嘱
     */
    async _auditViaApi(order) {
        try {
            const response = await fetch(`${this.CONFIG.API_BASE}/audit`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ order })
            });
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            return await response.json();
        } catch (error) {
            console.warn('API 模式失败，切换到 CLI 模式:', error.message);
            this.state.useApiMode = false;
            return this._auditViaCli(order);
        }
    },

    /**
     * 通过 CLI 审核医嘱
     */
    async _auditViaCli(order) {
        return new Promise((resolve, reject) => {
            const orderJson = JSON.stringify(order).replace(/'/g, "'\"'\"'");
            const cmd = `python "${this.CONFIG.PYTHON_CLI_PATH}" check-order --order-json '${orderJson}' --json`;
            this._execCommand(cmd, (error, stdout) => {
                if (error) {
                    reject(new Error(error.message || 'CLI 执行失败'));
                    return;
                }
                try {
                    const lines = stdout.trim().split('\n');
                    const jsonLine = lines.find(l => {
                        const trimmed = l.trim();
                        return trimmed.startsWith('{') || trimmed.startsWith('[');
                    });
                    if (jsonLine) {
                        resolve(JSON.parse(jsonLine));
                    } else {
                        // 尝试解析文本格式的违规
                        resolve(this._parseAuditText(stdout));
                    }
                } catch (e) {
                    reject(new Error(`JSON 解析失败: ${e.message}`));
                }
            });
        });
    },

    /**
     * 批量审核医嘱（优先 API，fallback CLI）
     */
    async fetchBatchAuditResults(orders, rulesPath = null) {
        if (this.state.useApiMode) {
            return this._batchAuditViaApi(orders);
        }
        return this._batchAuditViaCli(orders, rulesPath);
    },

    /**
     * 通过 REST API 批量审核
     */
    async _batchAuditViaApi(orders) {
        try {
            const response = await fetch(`${this.CONFIG.API_BASE}/audit/batch`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ orders })
            });
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            return await response.json();
        } catch (error) {
            console.warn('API 模式失败，切换到 CLI 模式:', error.message);
            this.state.useApiMode = false;
            return this._batchAuditViaCli(orders);
        }
    },

    /**
     * 通过 CLI 批量审核
     */
    async _batchAuditViaCli(orders, rulesPath) {
        return new Promise((resolve, reject) => {
            const inputFile = '.audit_temp_input.json';
            const fs = require('fs');
            const path = require('path');

            // 写入临时文件
            const inputPath = path.join(__dirname, '..', inputFile);
            fs.writeFileSync(inputPath, JSON.stringify(orders, null, 2));

            let cmd = `python "${this.CONFIG.PYTHON_CLI_PATH}" audit --input "${inputPath}" --json`;
            if (rulesPath) cmd += ` --rules "${rulesPath}"`;

            this._execCommand(cmd, (error, stdout) => {
                // 清理临时文件
                try { fs.unlinkSync(inputPath); } catch (e) {}
                if (error) {
                    reject(new Error(error.message || 'CLI 执行失败'));
                    return;
                }
                try {
                    const lines = stdout.trim().split('\n');
                    const jsonLine = lines.find(l => {
                        const trimmed = l.trim();
                        return trimmed.startsWith('{') || trimmed.startsWith('[');
                    });
                    if (jsonLine) {
                        resolve(JSON.parse(jsonLine));
                    } else {
                        resolve({ results: [], raw: stdout });
                    }
                } catch (e) {
                    reject(new Error(`JSON 解析失败: ${e.message}`));
                }
            });
        });
    },

    /**
     * 获取规则详情
     */
    async fetchRuleDetail(ruleId) {
        if (this.state.useApiMode) {
            try {
                const response = await fetch(`${this.CONFIG.API_BASE}/rules/${ruleId}`, {
                    method: 'GET',
                    headers: { 'Content-Type': 'application/json' }
                });
                if (!response.ok) throw new Error(`HTTP ${response.status}`);
                return await response.json();
            } catch (error) {
                console.warn('API 模式失败，切换到 CLI 模式:', error.message);
                this.state.useApiMode = false;
            }
        }
        // CLI 模式不支持获取单条规则详情
        const rules = await this.fetchRuleList();
        const allRules = rules.rules || rules || [];
        return allRules.find(r => r.rule_id === ruleId) || null;
    },

    /**
     * 执行系统命令
     */
    _execCommand(cmd, callback) {
        const { exec } = require('child_process');
        exec(cmd, { maxBuffer: 1024 * 1024 * 10 }, callback);
    },

    /**
     * 解析 CLI 文本输出为规则列表
     */
    _parseRulesText(text) {
        const rules = [];
        const blocks = text.split(/(?:Rule ID:|^\[|^---)/gm).filter(b => b.trim());
        for (const block of blocks) {
            const lines = block.trim().split('\n');
            const rule = { rule_id: '', type: '', message: '', severity: '' };
            for (const line of lines) {
                const trimmed = line.trim();
                if (trimmed.startsWith('Rule ID:')) rule.rule_id = trimmed.replace('Rule ID:', '').trim();
                if (trimmed.startsWith('Type:')) rule.type = trimmed.replace('Type:', '').trim();
                if (trimmed.startsWith('Severity:')) rule.severity = trimmed.replace('Severity:', '').trim();
                if (trimmed.startsWith('Message:')) rule.message = trimmed.replace('Message:', '').trim();
            }
            if (rule.rule_id) rules.push(rule);
        }
        return { rules, total: rules.length };
    },

    /**
     * 解析 CLI 文本输出为审核结果
     */
    _parseAuditText(text) {
        const result = { violations: [], order_id: '', audit_time: new Date().toISOString() };
        const lines = text.split('\n');

        for (const line of lines) {
            const trimmed = line.trim();
            if (trimmed.includes('违规') || trimmed.includes('违规')) {
                // 尝试提取违规信息
                const violation = this._parseViolationLine(trimmed);
                if (violation) result.violations.push(violation);
            }
            if (trimmed.startsWith('医嘱ID:') || trimmed.includes('order_id')) {
                result.order_id = trimmed.split(':').pop().trim();
            }
        }

        // 如果解析失败，返回原始文本
        if (result.violations.length === 0 && text.includes('无违规')) {
            // 正常医嘱
        } else if (result.violations.length === 0 && text.trim()) {
            result.raw = text;
        }

        return result;
    },

    /**
     * 解析违规行
     */
    _parseViolationLine(line) {
        // 简单实现：尝试提取规则 ID 和消息
        const ruleIdMatch = line.match(/规则[ID码]?[\s:]*([A-Z0-9_-]+)/i);
        const messageMatch = line.match(/[违规问题]告[类型]?[\s:]*([^\[]+)/);
        const severityMatch = line.match(/(严重|警告|提示|critical|warning|info)/i);

        if (ruleIdMatch || messageMatch) {
            return {
                rule_id: ruleIdMatch ? ruleIdMatch[1] : 'UNKNOWN',
                message: messageMatch ? messageMatch[1].trim() : line,
                severity: severityMatch ? this._normalizeSeverity(severityMatch[1]) : 'warning',
                estimated_reject_amount: null
            };
        }
        return null;
    },

    /**
     * 标准化严重程度
     */
    _normalizeSeverity(severity) {
        const map = {
            '严重': 'critical',
            'critical': 'critical',
            '警告': 'warning',
            'warning': 'warning',
            '提示': 'info',
            'info': 'info'
        };
        return map[severity.toLowerCase()] || 'warning';
    }
};

// 导出为全局对象
if (typeof window !== 'undefined') {
    window.API = API;
}

module.exports = API;