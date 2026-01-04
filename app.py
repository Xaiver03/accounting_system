"""
智能记账系统 - Streamlit 前端应用
支持文本输入、图片上传、多轮对话交互和凭证展示
"""

import os
import json
import requests
import base64
import tempfile
from typing import Optional, Dict, Any
import streamlit as st
from streamlit_chat import message

# 配置
API_BASE_URL = "http://localhost:8000"
PAGE_CONFIG = {
    "page_title": "智能记账系统",
    "page_icon": "💰",
    "layout": "wide"
}
st.set_page_config(**PAGE_CONFIG)

# 自定义CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #1f77b4;
        text-align: center;
        padding: 2rem 0;
        margin-bottom: 2rem;
        border-bottom: 3px solid #1f77b4;
    }
    .section-header {
        font-size: 1.5rem;
        color: #2c3e50;
        padding: 1rem 0;
        margin-top: 1.5rem;
        border-bottom: 2px solid #3498db;
    }
    .success-box {
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        border-radius: 0.25rem;
        padding: 1rem;
        margin: 1rem 0;
    }
    .warning-box {
        background-color: #fff3cd;
        border: 1px solid #ffc107;
        border-radius: 0.25rem;
        padding: 1rem;
        margin: 1rem 0;
    }
    .info-box {
        background-color: #d1ecf1;
        border: 1px solid #bee5eb;
        border-radius: 0.25rem;
        padding: 1rem;
        margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)


# ==================== 初始化状态 ====================

def init_session_state():
    """初始化会话状态"""
    if 'dialogue_history' not in st.session_state:
        st.session_state.dialogue_history = []
    if 'session_id' not in st.session_state:
        st.session_state.session_id = None
    if 'current_voucher' not in st.session_state:
        st.session_state.current_voucher = None
    if 'uploaded_file' not in st.session_state:
        st.session_state.uploaded_file = None


# ==================== API调用函数 ====================

def call_graph_api(user_input: str, session_id: Optional[int] = None,
                  invoice_file: Optional[bytes] = None) -> Dict[str, Any]:
    """
    调用工作流API
    """
    payload = {
        "user_input": user_input,
        "session_id": session_id
    }
    
    # 如果有上传的发票图片，先上传到临时目录
    file_url = None
    if invoice_file:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as f:
            f.write(invoice_file)
            temp_path = f.name
        
        # 模拟文件URL（实际场景应该上传到对象存储）
        file_url = temp_path
        payload["invoice_image"] = {
            "url": file_url,
            "file_type": "image"
        }
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/run",
            json=payload,
            timeout=120
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        return {
            "status": "error",
            "message": f"API调用失败: {str(e)}"
        }
    finally:
        # 清理临时文件
        if file_url and os.path.exists(file_url):
            os.unlink(file_url)


def health_check() -> bool:
    """检查后端服务健康状态"""
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=5)
        return response.status_code == 200
    except:
        return False


# ==================== UI组件 ====================

def render_header():
    """渲染页面标题"""
    st.markdown('<h1 class="main-header">💰 智能记账系统</h1>', unsafe_allow_html=True)
    
    # 健康检查
    if health_check():
        st.success("✅ 后端服务运行正常")
    else:
        st.error("❌ 后端服务未启动，请先运行: python -m src.main")


def render_input_section():
    """渲染输入区域"""
    st.markdown('<h2 class="section-header">📝 业务输入</h2>', unsafe_allow_html=True)
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        user_input = st.text_area(
            "请输入业务描述",
            placeholder="例如：报销上周出差高铁票500元，发票已上传",
            height=100,
            key="user_input_text"
        )
    
    with col2:
        uploaded_file = st.file_uploader(
            "上传发票图片（可选）",
            type=['jpg', 'jpeg', 'png', 'pdf'],
            key="invoice_uploader"
        )
        
        # 文件预览
        if uploaded_file:
            st.image(uploaded_file, caption="发票预览", use_column_width=True)
    
    # 提交按钮
    submit_col, _, _ = st.columns([1, 2, 3])
    with submit_col:
        submitted = st.button("🚀 提交处理", type="primary", use_container_width=True)
    
    return user_input, uploaded_file, submitted


def render_dialogue_section():
    """渲染对话历史区域"""
    if st.session_state.dialogue_history:
        st.markdown('<h2 class="section-header">💬 对话历史</h2>', unsafe_allow_html=True)
        
        for i, msg in enumerate(st.session_state.dialogue_history):
            if msg['role'] == 'user':
                message(msg['content'], is_user=True, key=f"user_{i}")
            else:
                message(msg['content'], is_user=False, key=f"assistant_{i}")


def render_voucher_section(voucher_data: Optional[Dict[str, Any]]):
    """渲染凭证展示区域"""
    if not voucher_data:
        return
    
    st.markdown('<h2 class="section-header">📄 生成的凭证</h2>', unsafe_allow_html=True)
    
    # 状态提示
    if voucher_data.get('compliance_passed', True):
        st.markdown('<div class="success-box">✅ 凭证已通过合规校验</div>', unsafe_allow_html=True)
    else:
        issues = voucher_data.get('compliance_issues', [])
        st.markdown(f'<div class="warning-box">⚠️ 合规问题: {", ".join(issues)}</div>', unsafe_allow_html=True)
    
    # 凭证详情
    with st.expander("查看凭证详情", expanded=True):
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("基本信息")
            if 'voucher_number' in voucher_data:
                st.write(f"**凭证号**: {voucher_data['voucher_number']}")
            if 'voucher_date' in voucher_data:
                st.write(f"**凭证日期**: {voucher_data['voucher_date']}")
            if 'business_type' in voucher_data:
                st.write(f"**业务类型**: {voucher_data['business_type']}")
            if 'amount' in voucher_data:
                st.write(f"**金额**: ¥{voucher_data['amount']}")
        
        with col2:
            st.subheader("摘要信息")
            if 'summary' in voucher_data:
                st.info(voucher_data['summary'])
        
        # 分录信息
        if 'entries' in voucher_data and voucher_data['entries']:
            st.subheader("会计分录")
            
            entries_df = []
            for entry in voucher_data['entries']:
                entries_df.append({
                    '科目': entry.get('account', ''),
                    '借方金额': entry.get('debit', 0),
                    '贷方金额': entry.get('credit', 0),
                    '摘要': entry.get('description', '')
                })
            
            if entries_df:
                import pandas as pd
                df = pd.DataFrame(entries_df)
                st.dataframe(df, use_container_width=True, hide_index=True)
        
        # 原始JSON
        with st.expander("查看原始JSON数据"):
            st.json(voucher_data)


def render_action_section():
    """渲染操作按钮区域"""
    st.markdown('<h2 class="section-header">⚙️ 操作</h2>', unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("🔄 清空对话", use_container_width=True):
            st.session_state.dialogue_history = []
            st.session_state.current_voucher = None
            st.session_state.session_id = None
            st.rerun()
    
    with col2:
        if st.button("📥 导出凭证", use_container_width=True, disabled=not st.session_state.current_voucher):
            if st.session_state.current_voucher:
                voucher_json = json.dumps(st.session_state.current_voucher, ensure_ascii=False, indent=2)
                st.download_button(
                    label="下载JSON",
                    data=voucher_json,
                    file_name="voucher.json",
                    mime="application/json"
                )
    
    with col3:
        if st.button("🆕 新建会话", use_container_width=True):
            st.session_state.session_id = None
            st.session_state.current_voucher = None
            st.rerun()


def render_examples():
    """渲染示例输入"""
    st.markdown('<h2 class="section-header">💡 快速示例</h2>', unsafe_allow_html=True)
    
    examples = [
        {
            "title": "费用报销",
            "description": "报销上周出差的高铁票，金额500元",
            "input": "报销上周出差的高铁票，金额500元"
        },
        {
            "title": "收入收款",
            "description": "收到客户A的货款10000元",
            "input": "收到客户A的货款10000元"
        },
        {
            "title": "成本支付",
            "description": "支付供应商B的原材料款50000元",
            "input": "支付供应商B的原材料款50000元"
        },
        {
            "title": "工资发放",
            "description": "发放本月员工工资，共计30000元",
            "input": "发放本月员工工资，共计30000元"
        }
    ]
    
    cols = st.columns(2)
    for i, example in enumerate(examples):
        with cols[i % 2]:
            with st.container():
                st.subheader(example['title'])
                st.write(example['description'])
                if st.button(f"使用此示例 {i+1}", key=f"example_{i}"):
                    st.session_state.user_input_text = example['input']
                    st.rerun()


# ==================== 主函数 ====================

def main():
    """主函数"""
    init_session_state()
    
    # 渲染页面头部
    render_header()
    
    # 渲染输入区域
    user_input, uploaded_file, submitted = render_input_section()
    
    # 处理用户提交
    if submitted and user_input:
        # 显示处理中提示
        with st.spinner("🤖 智能处理中，请稍候..."):
            # 读取上传的文件
            invoice_bytes = None
            if uploaded_file:
                invoice_bytes = uploaded_file.read()
            
            # 调用API
            result = call_graph_api(
                user_input=user_input,
                session_id=st.session_state.session_id,
                invoice_file=invoice_bytes
            )
            
            # 处理API响应
            if result.get('status') == 'success':
                # 保存会话ID
                if 'session_id' in result:
                    st.session_state.session_id = result['session_id']
                
                # 添加对话消息
                st.session_state.dialogue_history.append({
                    'role': 'user',
                    'content': user_input
                })
                
                # 处理返回消息
                if 'message' in result:
                    st.session_state.dialogue_history.append({
                        'role': 'assistant',
                        'content': result['message']
                    })
                
                # 保存凭证数据
                if 'voucher' in result and result['voucher']:
                    st.session_state.current_voucher = result['voucher']
                
                # 处理对话问题
                if result.get('dialogue_question'):
                    st.markdown(f'<div class="info-box">❓ {result["dialogue_question"]}</div>',
                               unsafe_allow_html=True)
                
                # 成功提示
                st.success("✅ 处理完成！")
                
            else:
                st.error(f"❌ 处理失败: {result.get('message', '未知错误')}")
            
            # 清空输入框
            st.session_state.user_input_text = ""
            st.rerun()
    
    # 渲染对话历史
    render_dialogue_section()
    
    # 渲染凭证展示
    if st.session_state.current_voucher:
        render_voucher_section(st.session_state.current_voucher)
    
    # 渲染操作按钮
    render_action_section()
    
    # 渲染示例
    render_examples()
    
    # 页脚
    st.markdown("---")
    st.markdown("""
    <div style="text-align: center; color: #7f8c8d; padding: 1rem;">
        <p>智能记账系统 v1.0 | 基于LangGraph工作流 | 大模型驱动</p>
    </div>
    """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()
