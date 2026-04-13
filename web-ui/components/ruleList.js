// 规则列表组件

/**
 * 创建规则列表组件
 * @param {HTMLElement} container - 容器元素
 * @param {Array} rules - 规则数据数组
 * @param {Object} options - 配置选项
 */
function createRuleList(container, rules, options = {}) {
    const defaultOptions = {
        onRuleClick: null,
        filterable: true,
        searchable: true
    };
    const opts = { ...defaultOptions, ...options };

    // 渲染规则项
    function renderRuleItem(rule) {
        return `
            <div class="rule-item" data-rule-id="${rule.rule_id}">
                <div class="rule-header">
                    <span class="rule-id">${rule.rule_id}</span>
                    <span class="rule-type">${getRuleTypeLabel(rule.type)}</span>
                </div>
                <div class="rule-message">${rule.message || rule.description || ''}</div>
                ${rule.condition ? `<div class="rule-condition">条件: ${JSON.stringify(rule.condition)}</div>` : ''}
            </div>
        `;
    }

    // 渲染过滤后的规则列表
    function render(rulesToRender) {
        if (!rulesToRender || rulesToRender.length === 0) {
            container.innerHTML = '<div class="empty-state">未找到规则</div>';
            return;
        }

        container.innerHTML = rulesToRender.map(renderRuleItem).join('');

        // 绑定点击事件
        container.querySelectorAll('.rule-item').forEach(item => {
            item.addEventListener('click', () => {
                const ruleId = item.dataset.ruleId;
                const rule = rulesToRender.find(r => r.rule_id === ruleId);
                if (rule && opts.onRuleClick) {
                    opts.onRuleClick(rule);
                }
            });
        });
    }

    // 获取规则类型标签
    function getRuleTypeLabel(type) {
        const labels = {
            drug_interaction: '抗生素联用',
            test_mutual_exclusion: '检验互斥',
            indication_check: '适应症检查',
            dosage_limit: '剂量限制',
            mutual_exclusion: '项目互斥',
            max_dosage: '最大剂量',
            min_dosage: '最小剂量'
        };
        return labels[type] || type;
    }

    // 导出公共方法
    return {
        render,
        getRuleTypeLabel
    };
}

// 如果是模块环境，导出函数
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { createRuleList };
}