// 统计面板组件 - 历史审核数据统计

// 状态管理
const statsState = {
    history: [],  // 历史审核记录
    filteredHistory: [],  // 过滤后的历史记录
    timeRange: '7days',  // 默认近7天
    customStartDate: null,
    customEndDate: null
};

// 初始化统计面板
function initStatsPanel() {
    // 时间范围选择器事件
    const timeRangeSelect = document.getElementById('timeRangeSelect');
    if (timeRangeSelect) {
        timeRangeSelect.addEventListener('change', handleTimeRangeChange);
    }

    const customDateStart = document.getElementById('customDateStart');
    const customDateEnd = document.getElementById('customDateEnd');
    if (customDateStart) {
        customDateStart.addEventListener('change', handleCustomDateChange);
    }
    if (customDateEnd) {
        customDateEnd.addEventListener('change', handleCustomDateChange);
    }

    // 加载历史数据
    loadStats();
}

// 处理时间范围变化
function handleTimeRangeChange(e) {
    const value = e.target.value;
    statsState.timeRange = value;

    // 显示/隐藏自定义日期选择器
    const customDateRange = document.getElementById('customDateRange');
    if (customDateRange) {
        customDateRange.style.display = value === 'custom' ? 'flex' : 'none';
    }

    applyTimeRangeFilter();
}

// 处理自定义日期变化
function handleCustomDateChange() {
    const startInput = document.getElementById('customDateStart');
    const endInput = document.getElementById('customDateEnd');
    if (startInput && endInput) {
        statsState.customStartDate = startInput.value ? new Date(startInput.value) : null;
        statsState.customEndDate = endInput.value ? new Date(endInput.value) : null;
        applyTimeRangeFilter();
    }
}

// 加载统计数据
async function loadStats() {
    // 从 localStorage 加载历史记录
    const savedHistory = localStorage.getItem('auditHistory');
    if (savedHistory) {
        try {
            statsState.history = JSON.parse(savedHistory);
        } catch (e) {
            statsState.history = [];
        }
    }

    // 如果没有历史数据，使用示例数据
    if (statsState.history.length === 0) {
        statsState.history = generateSampleHistory();
    }

    applyTimeRangeFilter();
}

// 生成示例历史数据（用于演示）
function generateSampleHistory() {
    const history = [];
    const now = new Date();
    const departments = ['呼吸内科', '心内科', '消化内科', '神经内科', '骨科'];
    const ruleTypes = ['drug_interaction', 'test_mutual_exclusion', 'indication_check', 'dosage_limit'];
    const severities = ['critical', 'warning', 'info'];
    const weights = [0.3, 0.4, 0.3]; // 权重分布

    for (let i = 0; i < 100; i++) {
        const daysAgo = Math.floor(Math.random() * 30);
        const date = new Date(now);
        date.setDate(date.getDate() - daysAgo);

        const violationCount = Math.random() < 0.6 ? Math.floor(Math.random() * 3) + 1 : 0;
        const violations = [];

        for (let j = 0; j < violationCount; j++) {
            const severity = weightedRandom(severities, weights);
            violations.push({
                rule_id: `RULE-${Math.floor(Math.random() * 19) + 1}`,
                type: ruleTypes[Math.floor(Math.random() * ruleTypes.length)],
                severity: severity,
                estimated_reject_amount: severity === 'critical' ? Math.random() * 3000 + 500 :
                                        severity === 'warning' ? Math.random() * 1000 + 200 : Math.random() * 300
            });
        }

        history.push({
            order_id: `ORD-${String(i + 1).padStart(4, '0')}`,
            patient_id: `P${Math.floor(Math.random() * 9000) + 1000}`,
            department: departments[Math.floor(Math.random() * departments.length)],
            audit_time: date.toISOString(),
            violations: violations
        });
    }

    return history.sort((a, b) => new Date(b.audit_time) - new Date(a.audit_time));
}

// 加权随机选择
function weightedRandom(items, weights) {
    const totalWeight = weights.reduce((a, b) => a + b, 0);
    let random = Math.random() * totalWeight;
    for (let i = 0; i < items.length; i++) {
        random -= weights[i];
        if (random <= 0) return items[i];
    }
    return items[items.length - 1];
}

// 应用时间范围过滤
function applyTimeRangeFilter() {
    const now = new Date();
    let startDate = null;

    switch (statsState.timeRange) {
        case '7days':
            startDate = new Date(now);
            startDate.setDate(startDate.getDate() - 7);
            break;
        case '30days':
            startDate = new Date(now);
            startDate.setDate(startDate.getDate() - 30);
            break;
        case 'custom':
            startDate = statsState.customStartDate;
            break;
        default:
            startDate = new Date(now);
            startDate.setDate(startDate.getDate() - 7);
    }

    if (startDate) {
        statsState.filteredHistory = statsState.history.filter(record => {
            const recordDate = new Date(record.audit_time);
            return recordDate >= startDate;
        });
    } else {
        statsState.filteredHistory = [...statsState.history];
    }

    renderStatsPanel();
}

// 渲染统计面板
function renderStatsPanel() {
    const stats = calculateStats(statsState.filteredHistory);

    // 更新统计卡片
    updateStatCard('stats-totalAudited', stats.totalAudited);
    updateStatCard('stats-totalViolations', stats.totalViolations);
    updateStatCard('stats-criticalCount', stats.criticalCount);
    updateStatCard('stats-warningCount', stats.warningCount);
    updateStatCard('stats-infoCount', stats.infoCount);
    updateStatCard('stats-totalRejectAmount', `¥${stats.totalRejectAmount.toFixed(2)}`);

    // 渲染柱状图
    renderBarChart(stats);

    // 渲染折线图
    renderLineChart(stats);

    // 渲染科室分布
    renderDepartmentChart(stats);

    // 渲染规则类型分布
    renderRuleTypeChart(stats);
}

// 计算统计数据
function calculateStats(history) {
    const stats = {
        totalAudited: history.length,
        totalViolations: 0,
        criticalCount: 0,
        warningCount: 0,
        infoCount: 0,
        totalRejectAmount: 0,
        byDepartment: {},
        byRuleType: {},
        dailyTrend: {}
    };

    history.forEach(record => {
        record.violations.forEach(v => {
            stats.totalViolations++;
            if (v.severity === 'critical') stats.criticalCount++;
            else if (v.severity === 'warning') stats.warningCount++;
            else if (v.severity === 'info') stats.infoCount++;

            if (v.estimated_reject_amount) {
                stats.totalRejectAmount += v.estimated_reject_amount;
            }

            // 按科室统计
            if (!stats.byDepartment[record.department]) {
                stats.byDepartment[record.department] = { count: 0, amount: 0 };
            }
            stats.byDepartment[record.department].count++;
            stats.byDepartment[record.department].amount += v.estimated_reject_amount || 0;

            // 按规则类型统计
            if (!stats.byRuleType[v.type]) {
                stats.byRuleType[v.type] = { count: 0, amount: 0 };
            }
            stats.byRuleType[v.type].count++;
            stats.byRuleType[v.type].amount += v.estimated_reject_amount || 0;

            // 按日趋势统计
            const dateKey = new Date(record.audit_time).toISOString().split('T')[0];
            if (!stats.dailyTrend[dateKey]) {
                stats.dailyTrend[dateKey] = { violations: 0, amount: 0 };
            }
            stats.dailyTrend[dateKey].violations++;
            stats.dailyTrend[dateKey].amount += v.estimated_reject_amount || 0;
        });
    });

    return stats;
}

// 更新统计卡片
function updateStatCard(id, value) {
    const element = document.getElementById(id);
    if (element) {
        element.textContent = value;
    }
}

// 渲染柱状图（违规类型分布）
function renderBarChart(stats) {
    const chart = document.getElementById('stats-violationChart');
    if (!chart) return;

    const data = [
        { label: '严重', value: stats.criticalCount, color: '#ff4d4f' },
        { label: '警告', value: stats.warningCount, color: '#faad14' },
        { label: '提示', value: stats.infoCount, color: '#13c2c2' }
    ];

    const maxValue = Math.max(...data.map(d => d.value), 1);

    chart.innerHTML = data.map(d => `
        <div class="chart-bar">
            <div class="bar-value">${d.value}</div>
            <div class="bar" style="height: ${Math.max((d.value / maxValue) * 150, 4)}px; background: ${d.color};"></div>
            <div class="bar-label">${d.label}</div>
        </div>
    `).join('');
}

// 渲染折线图（拒付趋势）
function renderLineChart(stats) {
    const chart = document.getElementById('stats-trendChart');
    if (!chart) return;

    // 按日期排序
    const sortedDates = Object.keys(stats.dailyTrend).sort();
    if (sortedDates.length === 0) {
        chart.innerHTML = '<div class="empty-state">暂无趋势数据</div>';
        return;
    }

    const values = sortedDates.map(date => stats.dailyTrend[date].amount);
    const maxValue = Math.max(...values, 1);
    const width = 100 / Math.max(sortedDates.length, 1);

    chart.innerHTML = `
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" class="trend-svg">
            <polyline
                fill="none"
                stroke="#1890ff"
                stroke-width="2"
                points="${sortedDates.map((date, i) => {
                    const x = i * width;
                    const y = 100 - (values[i] / maxValue) * 90 - 5;
                    return `${x},${y}`;
                }).join(' ')}"
            />
            ${sortedDates.map((date, i) => {
                const x = i * width;
                const y = 100 - (values[i] / maxValue) * 90 - 5;
                return `<circle cx="${x}" cy="${y}" r="2" fill="#1890ff"/>`;
            }).join('')}
        </svg>
        <div class="trend-labels">
            ${sortedDates.length <= 7 ? sortedDates.map(date => {
                const d = new Date(date);
                return `<span class="trend-label">${d.getMonth() + 1}/${d.getDate()}</span>`;
            }).join('') : `<span class="trend-label">${sortedDates[0]}</span><span class="trend-label">${sortedDates[sortedDates.length - 1]}</span>`}
        </div>
    `;
}

// 渲染科室分布
function renderDepartmentChart(stats) {
    const chart = document.getElementById('stats-departmentChart');
    if (!chart) return;

    const departments = Object.entries(stats.byDepartment)
        .sort((a, b) => b[1].count - a[1].count)
        .slice(0, 5);

    if (departments.length === 0) {
        chart.innerHTML = '<div class="empty-state">暂无数据</div>';
        return;
    }

    const maxValue = Math.max(...departments.map(d => d[1].count), 1);

    chart.innerHTML = departments.map(([dept, data]) => `
        <div class="dept-item">
            <div class="dept-info">
                <span class="dept-name">${dept}</span>
                <span class="dept-count">${data.count}次</span>
            </div>
            <div class="dept-bar-container">
                <div class="dept-bar" style="width: ${(data.count / maxValue) * 100}%"></div>
            </div>
            <span class="dept-amount">¥${data.amount.toFixed(0)}</span>
        </div>
    `).join('');
}

// 渲染规则类型分布
function renderRuleTypeChart(stats) {
    const chart = document.getElementById('stats-ruleTypeChart');
    if (!chart) return;

    const ruleTypes = Object.entries(stats.byRuleType);
    if (ruleTypes.length === 0) {
        chart.innerHTML = '<div class="empty-state">暂无数据</div>';
        return;
    }

    const typeLabels = {
        drug_interaction: '抗生素联用',
        test_mutual_exclusion: '检验互斥',
        indication_check: '适应症检查',
        dosage_limit: '剂量限制'
    };

    chart.innerHTML = ruleTypes.map(([type, data]) => `
        <div class="rule-type-item">
            <span class="rule-type-label">${typeLabels[type] || type}</span>
            <span class="rule-type-count">${data.count}次</span>
            <div class="rule-type-bar-container">
                <div class="rule-type-bar" style="width: ${(data.count / stats.totalViolations) * 100}%"></div>
            </div>
        </div>
    `).join('');
}

// 导出统计面板初始化函数
window.initStatsPanel = initStatsPanel;
window.loadStats = loadStats;
window.handleTimeRangeChange = handleTimeRangeChange;
window.handleCustomDateChange = handleCustomDateChange;
window.applyTimeRangeFilter = applyTimeRangeFilter;
window.renderStatsPanel = renderStatsPanel;
