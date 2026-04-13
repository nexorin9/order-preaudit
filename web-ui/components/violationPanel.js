// 违规结果面板组件

/**
 * 创建违规结果面板组件
 * @param {HTMLElement} container - 容器元素
 * @param {Object} options - 配置选项
 */
function createViolationPanel(container, options = {}) {
    const defaultOptions = {
        onViolationClick: null
    };
    const opts = { ...defaultOptions, ...options };

    // 渲染违规项
    function renderViolationItem(violation) {
        const severityClass = violation.severity || 'info';
        const severityLabel = getSeverityLabel(severityClass);
        const estimatedAmount = violation.estimated_reject_amount
            ? `¥${violation.estimated_reject_amount.toFixed(2)}`
            : '';

        return `
            <div class="violation-item ${severityClass}" data-rule-id="${violation.rule_id}">
                <div class="violation-header">
                    <span class="violation-type ${severityClass}">${severityLabel}</span>
                    ${estimatedAmount ? `<span class="violation-amount">${estimatedAmount}</span>` : ''}
                </div>
                <div class="violation-message">${violation.message || violation.violation_msg || ''}</div>
                ${violation.suggestion ? `<div class="violation-suggestion">建议: ${violation.suggestion}</div>` : ''}
                ${violation.rule_id ? `<div class="violation-rule-id">规则ID: ${violation.rule_id}</div>` : ''}
            </div>
        `;
    }

    // 显示空状态
    function renderEmpty(message) {
        container.innerHTML = `<div class="empty-state">${message || '请录入医嘱并提交审核'}</div>`;
    }

    // 显示加载状态
    function renderLoading() {
        container.innerHTML = '<div class="empty-state"><span class="loading"></span> 审核中...</div>';
    }

    // 显示成功状态
    function renderSuccess(message) {
        container.innerHTML = `
            <div class="success-card">
                <div class="success-icon">✅</div>
                <div>${message || '医嘱审核通过，无违规'}</div>
            </div>
        `;
    }

    // 显示错误状态
    function renderError(message) {
        container.innerHTML = `<div class="empty-state" style="color: #ff4d4f;">${message}</div>`;
    }

    // 渲染违规列表
    function render(violations) {
        if (!violations || violations.length === 0) {
            renderSuccess();
            return;
        }

        container.innerHTML = violations.map(renderViolationItem).join('');

        // 绑定点击事件
        container.querySelectorAll('.violation-item').forEach(item => {
            item.addEventListener('click', () => {
                const ruleId = item.dataset.ruleId;
                const violation = violations.find(v => v.rule_id === ruleId);
                if (violation && opts.onViolationClick) {
                    opts.onViolationClick(violation);
                }
            });
        });
    }

    // 获取严重程度标签
    function getSeverityLabel(severity) {
        const labels = {
            critical: '严重',
            warning: '警告',
            info: '提示'
        };
        return labels[severity] || severity;
    }

    // 导出公共方法
    return {
        render,
        renderEmpty,
        renderLoading,
        renderSuccess,
        renderError,
        getSeverityLabel
    };
}

// 如果是模块环境，导出函数
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { createViolationPanel };
}