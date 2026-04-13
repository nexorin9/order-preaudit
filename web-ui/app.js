// 医嘱预审拦截系统 - Web UI 前端逻辑

// 导入 API 服务层
const API = require('./services/api.js');

// 状态管理
const state = {
    rules: [],
    auditHistory: [],
    currentStats: {
        totalAudited: 0,
        totalViolations: 0,
        criticalCount: 0,
        warningCount: 0,
        infoCount: 0,
        totalRejectAmount: 0
    }
};

// DOM 元素
const elements = {
    tabButtons: document.querySelectorAll('.tab-btn'),
    tabPanels: document.querySelectorAll('.tab-panel'),
    orderForm: document.getElementById('orderForm'),
    violationPanel: document.getElementById('violationPanel'),
    ruleList: document.getElementById('ruleList'),
    ruleTypeFilter: document.getElementById('ruleTypeFilter'),
    ruleSearchInput: document.getElementById('ruleSearchInput')
};

// Tab 切换
elements.tabButtons.forEach(btn => {
    btn.addEventListener('click', () => {
        const tabId = btn.dataset.tab;
        elements.tabButtons.forEach(b => b.classList.remove('active'));
        elements.tabPanels.forEach(p => p.classList.remove('active'));
        btn.classList.add('active');
        document.getElementById(`tab-${tabId}`).classList.add('active');

        if (tabId === 'rules' && state.rules.length === 0) {
            loadRules();
        }
        if (tabId === 'stats' && window.initStatsPanel) {
            window.initStatsPanel();
        }
    });
});

// 医嘱表单提交
elements.orderForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const formData = new FormData(elements.orderForm);
    const orderData = {
        order_id: formData.get('order_id'),
        patient_id: formData.get('patient_id'),
        order_type: formData.get('order_type'),
        department: formData.get('department'),
        diagnosis: formData.get('diagnosis'),
        visit_type: formData.get('visit_type'),
        drugs_or_items: JSON.parse(formData.get('drugs_or_items') || '[]')
    };

    await auditOrder(orderData);
});

// 审核医嘱
async function auditOrder(orderData) {
    showLoading(elements.violationPanel);
    try {
        // 使用 API 服务层（自动选择 API 或 CLI 模式）
        const result = await API.fetchAuditResult(orderData);
        displayAuditResult(result);
        updateStats(result);
    } catch (error) {
        showError(elements.violationPanel, `审核失败: ${error.message}`);
    }
}

// 显示审核结果
function displayAuditResult(result) {
    if (!result || !result.violations || result.violations.length === 0) {
        elements.violationPanel.innerHTML = `
            <div class="success-card">
                <div class="success-icon">✅</div>
                <div>医嘱审核通过，无违规</div>
            </div>
        `;
        return;
    }

    elements.violationPanel.innerHTML = result.violations.map(v => `
        <div class="violation-item ${v.severity}">
            <div class="violation-header">
                <span class="violation-type ${v.severity}">${getSeverityLabel(v.severity)}</span>
                ${v.estimated_reject_amount ? `<span class="violation-amount">¥${v.estimated_reject_amount.toFixed(2)}</span>` : ''}
            </div>
            <div class="violation-message">${v.message}</div>
            ${v.suggestion ? `<div class="violation-suggestion">建议: ${v.suggestion}</div>` : ''}
            <div class="violation-rule-id">规则ID: ${v.rule_id}</div>
        </div>
    `).join('');
}

// 加载规则列表
async function loadRules() {
    showLoading(elements.ruleList);
    try {
        // 使用 API 服务层（自动选择 API 或 CLI 模式）
        const result = await API.fetchRuleList();
        if (result.rules) {
            state.rules = result.rules;
        } else if (Array.isArray(result)) {
            state.rules = result;
        } else if (result.raw) {
            state.rules = parseRulesFromText(result.raw);
        } else {
            state.rules = [];
        }
        renderRules(state.rules);
    } catch (error) {
        showError(elements.ruleList, `加载规则失败: ${error.message}`);
    }
}

// 解析规则从文本输出
function parseRulesFromText(text) {
    const rules = [];
    const ruleBlocks = text.split(/Rule ID:|^\[|^---/gm).filter(b => b.trim());
    for (const block of ruleBlocks) {
        const lines = block.trim().split('\n');
        const rule = { rule_id: '', type: '', message: '', severity: '' };
        for (const line of lines) {
            if (line.startsWith('Rule ID:')) rule.rule_id = line.replace('Rule ID:', '').trim();
            if (line.startsWith('Type:')) rule.type = line.replace('Type:', '').trim();
            if (line.startsWith('Severity:')) rule.severity = line.replace('Severity:', '').trim();
            if (line.startsWith('Message:')) rule.message = line.replace('Message:', '').trim();
        }
        if (rule.rule_id) rules.push(rule);
    }
    return rules;
}

// 渲染规则列表
function renderRules(rules) {
    const filtered = rules.filter(r => {
        const typeMatch = !elements.ruleTypeFilter.value || r.type === elements.ruleTypeFilter.value;
        const searchMatch = !elements.ruleSearchInput.value ||
            r.message?.includes(elements.ruleSearchInput.value) ||
            r.rule_id?.includes(elements.ruleSearchInput.value);
        return typeMatch && searchMatch;
    });

    if (filtered.length === 0) {
        elements.ruleList.innerHTML = '<div class="empty-state">未找到匹配的规则</div>';
        return;
    }

    elements.ruleList.innerHTML = filtered.map(r => `
        <div class="rule-item" data-rule-id="${r.rule_id}">
            <div class="rule-header">
                <span class="rule-id">${r.rule_id}</span>
                <span class="rule-type">${getRuleTypeLabel(r.type)}</span>
            </div>
            <div class="rule-message">${r.message || r.description || ''}</div>
        </div>
    `).join('');
}

// 规则类型过滤器事件
elements.ruleTypeFilter.addEventListener('change', () => renderRules(state.rules));
elements.ruleSearchInput.addEventListener('input', () => renderRules(state.rules));

// 更新统计数据
function updateStats(result) {
    if (!result || !result.violations) return;

    state.currentStats.totalAudited++;
    state.auditHistory.push(result);

    result.violations.forEach(v => {
        state.currentStats.totalViolations++;
        if (v.severity === 'critical') state.currentStats.criticalCount++;
        else if (v.severity === 'warning') state.currentStats.warningCount++;
        else state.currentStats.infoCount++;
        if (v.estimated_reject_amount) {
            state.currentStats.totalRejectAmount += v.estimated_reject_amount;
        }
    });

    renderStats();
}

// 渲染统计数据
function renderStats() {
    document.getElementById('totalAudited').textContent = state.currentStats.totalAudited;
    document.getElementById('totalViolations').textContent = state.currentStats.totalViolations;
    document.getElementById('criticalCount').textContent = state.currentStats.criticalCount;
    document.getElementById('warningCount').textContent = state.currentStats.warningCount;
    document.getElementById('infoCount').textContent = state.currentStats.infoCount;
    document.getElementById('totalRejectAmount').textContent = `¥${state.currentStats.totalRejectAmount.toFixed(2)}`;

    renderViolationChart();
}

// 渲染违规图表
function renderViolationChart() {
    const chart = document.getElementById('violationChart');
    const data = [
        { label: '严重', value: state.currentStats.criticalCount, color: '#ff4d4f' },
        { label: '警告', value: state.currentStats.warningCount, color: '#faad14' },
        { label: '提示', value: state.currentStats.infoCount, color: '#13c2c2' }
    ];

    const maxValue = Math.max(...data.map(d => d.value), 1);

    chart.innerHTML = data.map(d => `
        <div class="chart-bar">
            <div class="bar-value">${d.value}</div>
            <div class="bar" style="height: ${(d.value / maxValue) * 150}px; background: ${d.color};"></div>
            <div class="bar-label">${d.label}</div>
        </div>
    `).join('');
}

// 辅助函数
function getSeverityLabel(severity) {
    const labels = { critical: '严重', warning: '警告', info: '提示' };
    return labels[severity] || severity;
}

function getRuleTypeLabel(type) {
    const labels = {
        drug_interaction: '抗生素联用',
        test_mutual_exclusion: '检验互斥',
        indication_check: '适应症检查',
        dosage_limit: '剂量限制'
    };
    return labels[type] || type;
}

function showLoading(element) {
    element.innerHTML = '<div class="empty-state"><span class="loading"></span> 加载中...</div>';
}

function showError(element, message) {
    element.innerHTML = `<div class="empty-state" style="color: #ff4d4f;">${message}</div>`;
}

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', () => {
    console.log('医嘱预审拦截系统 Web UI 已加载');
});