// 医嘱输入组件

/**
 * 创建医嘱输入组件
 * @param {HTMLElement} container - 容器元素
 * @param {Object} options - 配置选项
 */
function createOrderInput(container, options = {}) {
    const defaultOptions = {
        onSubmit: null,
        orderTypes: [
            { value: 'outpatient_prescription', label: '门诊处方' },
            { value: 'inpatient_order', label: '住院医嘱' },
            { value: 'lab_order', label: '检验申请' },
            { value: 'exam_order', label: '检查申请' }
        ],
        visitTypes: [
            { value: 'inpatient', label: '住院' },
            { value: 'outpatient', label: '门诊' },
            { value: 'emergency', label: '急诊' }
        ]
    };
    const opts = { ...defaultOptions, ...options };

    // 渲染表单
    function render() {
        const orderTypeOptions = opts.orderTypes.map(o =>
            `<option value="${o.value}">${o.label}</option>`
        ).join('');

        const visitTypeOptions = opts.visitTypes.map(v =>
            `<option value="${v.value}">${v.label}</option>`
        ).join('');

        container.innerHTML = `
            <form id="orderInputForm" class="order-form">
                <div class="form-row">
                    <label for="orderId">医嘱编号</label>
                    <input type="text" id="orderId" name="order_id" placeholder="ORD-2024-001" required>
                </div>
                <div class="form-row">
                    <label for="patientId">患者ID</label>
                    <input type="text" id="patientId" name="patient_id" placeholder="P12345" required>
                </div>
                <div class="form-row">
                    <label for="orderType">医嘱类型</label>
                    <select id="orderType" name="order_type">
                        ${orderTypeOptions}
                    </select>
                </div>
                <div class="form-row">
                    <label for="department">科室</label>
                    <input type="text" id="department" name="department" placeholder="呼吸内科" required>
                </div>
                <div class="form-row">
                    <label for="diagnosis">临床诊断</label>
                    <input type="text" id="diagnosis" name="diagnosis" placeholder="肺炎" required>
                </div>
                <div class="form-row">
                    <label for="visitType">就诊类型</label>
                    <select id="visitType" name="visit_type">
                        ${visitTypeOptions}
                    </select>
                </div>
                <div class="form-row full-width">
                    <label for="drugsOrItems">药品/项目（JSON数组）</label>
                    <textarea id="drugsOrItems" name="drugs_or_items" rows="4"
                        placeholder='[{"code":"C0001","name":"头孢曲松","dose":2.0,"unit":"g"}]'></textarea>
                </div>
                <div class="form-actions">
                    <button type="submit" class="btn btn-primary">提交审核</button>
                    <button type="reset" class="btn btn-secondary">重置</button>
                </div>
            </form>
        `;

        // 绑定提交事件
        container.querySelector('#orderInputForm').addEventListener('submit', (e) => {
            e.preventDefault();
            const formData = new FormData(e.target);
            const orderData = {
                order_id: formData.get('order_id'),
                patient_id: formData.get('patient_id'),
                order_type: formData.get('order_type'),
                department: formData.get('department'),
                diagnosis: formData.get('diagnosis'),
                visit_type: formData.get('visit_type'),
                drugs_or_items: parseDrugsOrItems(formData.get('drugs_or_items'))
            };
            if (opts.onSubmit) {
                opts.onSubmit(orderData);
            }
        });
    }

    // 解析药品/项目 JSON
    function parseDrugsOrItems(text) {
        if (!text || !text.trim()) return [];
        try {
            return JSON.parse(text);
        } catch (e) {
            console.error('解析药品/项目JSON失败:', e);
            return [];
        }
    }

    // 获取表单数据
    function getFormData() {
        const form = container.querySelector('#orderInputForm');
        if (!form) return null;
        const formData = new FormData(form);
        return {
            order_id: formData.get('order_id'),
            patient_id: formData.get('patient_id'),
            order_type: formData.get('order_type'),
            department: formData.get('department'),
            diagnosis: formData.get('diagnosis'),
            visit_type: formData.get('visit_type'),
            drugs_or_items: parseDrugsOrItems(formData.get('drugs_or_items'))
        };
    }

    // 重置表单
    function reset() {
        const form = container.querySelector('#orderInputForm');
        if (form) form.reset();
    }

    // 初始化时渲染
    render();

    // 导出公共方法
    return {
        render,
        getFormData,
        reset
    };
}

// 如果是模块环境，导出函数
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { createOrderInput };
}