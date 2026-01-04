import os
import json
from typing import Iterator
from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from langchain_core.messages import SystemMessage, HumanMessage, BaseMessageChunk
from langchain_openai import ChatOpenAI
from jinja2 import Template
from coze_coding_utils.runtime_ctx.context import Context, default_headers

from graphs.state import (
    IntentRecognitionInput,
    IntentRecognitionOutput,
    DialogueGuidanceInput,
    DialogueGuidanceOutput,
    OCRRecognitionInput,
    OCRRecognitionOutput,
    InfoFusionInput,
    InfoFusionOutput,
    VoucherGenerationInput,
    VoucherGenerationOutput,
    ComplianceCheckInput,
    ComplianceCheckOutput,
    UserConfirmationInput,
    UserConfirmationOutput,
    LearningLoopInput,
    LearningLoopOutput
)


def call_llm(ctx: Context, messages: list, config: dict) -> Iterator[BaseMessageChunk]:
    """
    调用大语言模型的通用函数

    Args:
        ctx: 上下文对象
        messages: 消息列表
        config: 模型配置
    """
    api_key: str = os.getenv("COZE_WORKLOAD_IDENTITY_API_KEY")
    base_url: str = os.getenv("COZE_INTEGRATION_MODEL_BASE_URL")
    streaming = True

    llm = ChatOpenAI(
        model=config.get("model", "doubao-seed-1-6-251015"),
        api_key=api_key,
        base_url=base_url,
        streaming=streaming,
        extra_body={
            "thinking": {
                "type": config.get("thinking", "disabled"),
            }
        },
        temperature=config.get("temperature", 0.7),
        max_tokens=config.get("max_tokens", 2000),
        default_headers=default_headers(ctx),
    )

    for chunk in llm.stream(messages):
        yield chunk


# ==================== 意图识别节点 ====================
def intent_recognition_node(
    state: IntentRecognitionInput,
    config: RunnableConfig,
    runtime: Runtime[Context]
) -> IntentRecognitionOutput:
    """
    title: 意图识别
    desc: 识别用户输入的会计业务类型（费用报销/收入收款/成本支付等）
    integrations: 大语言模型
    """
    ctx = runtime.context

    # 读取配置文件
    cfg_file = os.path.join(os.getenv("COZE_WORKSPACE_PATH"), config['metadata']['llm_cfg'])
    with open(cfg_file, 'r') as fd:
        _cfg = json.load(fd)

    llm_config = _cfg.get("config", {})
    sp = _cfg.get("sp", "")
    up = _cfg.get("up", "")

    # 渲染用户提示词
    up_tpl = Template(up)
    user_prompt_content = up_tpl.render({"user_input": state.user_input})

    # 组装消息
    messages = [
        SystemMessage(content=sp),
        HumanMessage(content=user_prompt_content)
    ]

    # 调用大模型
    full_response = ""
    response_chunks: list = []
    try:
        for chunk in call_llm(ctx, messages, llm_config):
            if chunk.content:
                response_chunks.append(chunk.content)
        full_response = "".join(response_chunks)
    except Exception as e:
        raise Exception(f"意图识别失败: {str(e)}")

    # 解析JSON响应
    try:
        # 尝试提取JSON部分（模型可能在JSON前后添加了说明）
        import re
        json_match = re.search(r'\{[\s\S]*\}', full_response)
        if json_match:
            full_response = json_match.group()

        result = json.loads(full_response)
        return IntentRecognitionOutput(
            business_type=result.get("business_type", ""),
            payment_target=result.get("payment_target"),
            has_invoice=result.get("has_invoice"),
            confidence=result.get("confidence", 0.0)
        )
    except Exception as e:
        # 如果JSON解析失败，返回默认值
        return IntentRecognitionOutput(
            business_type="费用报销",
            payment_target=None,
            has_invoice=True,
            confidence=0.5
        )


# ==================== 辅助函数 ====================
def generate_simple_voucher(business_type: str, collected_info: dict) -> dict:
    """
    根据业务类型和已收集信息，生成简单的凭证草稿

    Args:
        business_type: 业务类型
        collected_info: 已收集的信息

    Returns:
        凭证草稿
    """
    # 提取信息
    reimbursement_person = collected_info.get("报销人", "待确认")
    amount = collected_info.get("金额", 0)
    expense_type = collected_info.get("费用类型", "待确认")
    summary_content = collected_info.get("事由", collected_info.get("费用类型", ""))

    # 生成凭证草稿
    voucher_draft = {
        "business_type": business_type,
        "debit_account": "待确认",
        "credit_account": "库存现金" if business_type == "费用报销" else "待确认",
        "amount": amount,
        "summary": f"{reimbursement_person}报销{expense_type}" if business_type == "费用报销" else summary_content,
        "extracted_info": {
            "报销人": reimbursement_person,
            "金额": amount,
            "费用类型": expense_type
        }
    }

    return voucher_draft


# ==================== 对话引导节点 ====================
def dialogue_guidance_node(
    state: DialogueGuidanceInput,
    config: RunnableConfig,
    runtime: Runtime[Context]
) -> DialogueGuidanceOutput:
    """
    title: 对话引导
    desc: 根据业务类型和已收集信息，智能引导用户补充必要信息，并生成部分凭证草稿
    integrations: 大语言模型
    """
    ctx = runtime.context

    # 读取配置文件
    cfg_file = os.path.join(os.getenv("COZE_WORKSPACE_PATH"), config['metadata']['llm_cfg'])
    with open(cfg_file, 'r') as fd:
        _cfg = json.load(fd)

    llm_config = _cfg.get("config", {})
    sp = _cfg.get("sp", "")
    up = _cfg.get("up", "")

    # 渲染用户提示词
    up_tpl = Template(up)
    user_prompt_content = up_tpl.render({
        "user_input": state.user_input,
        "business_type": state.business_type,
        "collected_info": json.dumps(state.collected_info, ensure_ascii=False),
        "dialogue_history": json.dumps(state.dialogue_history, ensure_ascii=False),
        "has_invoice_image": state.has_invoice_image
    })

    # 组装消息
    messages = [
        SystemMessage(content=sp),
        HumanMessage(content=user_prompt_content)
    ]

    # 调用大模型
    full_response = ""
    response_chunks: list = []
    try:
        for chunk in call_llm(ctx, messages, llm_config):
            if chunk.content:
                response_chunks.append(chunk.content)
        full_response = "".join(response_chunks)

        # 添加调试日志
        print(f"[DEBUG] 对话引导节点模型原始响应: {full_response}")
    except Exception as e:
        print(f"[ERROR] 对话引导失败: {str(e)}")
        raise Exception(f"对话引导失败: {str(e)}")

    # 解析响应
    try:
        # 尝试提取JSON
        import re
        json_match = re.search(r'\{[\s\S]*\}', full_response)
        if json_match:
            full_response = json_match.group()

        result = json.loads(full_response)

        # 更新状态
        dialogue_needed = result.get("dialogue_needed", False)
        information_complete = result.get("information_complete", False)

        # 强制逻辑：如果信息不完整，必须继续对话
        key_fields_missing = False
        if state.business_type == "费用报销":
            # 费用报销需要：报销人、费用类型、金额
            if not any(k in str(state.collected_info) for k in ["报销人", "金额"]):
                key_fields_missing = True

        # 强制逻辑：如果对话次数少于3轮且关键信息缺失，强制继续对话
        if len(state.dialogue_history) < 3 and key_fields_missing:
            dialogue_needed = True
            information_complete = False

        # 如果没有返回问题但需要对话，生成一个默认问题
        if dialogue_needed and not result.get("dialogue_question"):
            result["dialogue_question"] = "请提供更多细节信息（如金额、事由等）"

        # 提取部分凭证草稿
        voucher_draft = result.get("partial_voucher")

        # 如果模型没有生成部分凭证草稿，根据 collected_info 生成一个简单的凭证草稿
        if not voucher_draft:
            voucher_draft = generate_simple_voucher(state.business_type, result.get("collected_info", state.collected_info))

        return DialogueGuidanceOutput(
            dialogue_needed=dialogue_needed,
            dialogue_question=result.get("dialogue_question"),
            collected_info=result.get("collected_info", state.collected_info),
            information_complete=information_complete,
            voucher_draft=voucher_draft
        )
    except Exception as e:
        # 如果解析失败，返回默认值，强制继续对话
        voucher_draft = generate_simple_voucher(state.business_type, state.collected_info)
        return DialogueGuidanceOutput(
            dialogue_needed=True,
            dialogue_question="请提供更多细节信息（如金额、事由等）",
            collected_info=state.collected_info,
            information_complete=False,
            voucher_draft=voucher_draft
        )


# ==================== OCR识别节点 ====================
def ocr_recognition_node(
    state: OCRRecognitionInput,
    config: RunnableConfig,
    runtime: Runtime[Context]
) -> OCRRecognitionOutput:
    """
    title: OCR识别
    desc: 使用大模型识别发票中的关键信息（支持图片和PDF）
    integrations: 大语言模型
    """
    from utils.file.file import FileOps

    ctx = runtime.context

    # 读取配置文件
    cfg_file = os.path.join(os.getenv("COZE_WORKSPACE_PATH"), config['metadata']['llm_cfg'])
    with open(cfg_file, 'r') as fd:
        _cfg = json.load(fd)

    llm_config = _cfg.get("config", {})
    sp = _cfg.get("sp", "")
    up = _cfg.get("up", "")

    # 渲染用户提示词
    up_tpl = Template(up)
    user_prompt_content = up_tpl.render({})

    # 判断文件类型并处理
    # 根据URL或file_type判断
    file_url_lower = state.invoice_image.url.lower()
    is_pdf = file_url_lower.endswith('.pdf') or state.invoice_image.file_type == "document"

    messages = []

    if is_pdf:
        # PDF文档：先提取文本内容，然后传给大模型分析
        try:
            # 提取PDF文本内容
            pdf_content = FileOps.extract_text(state.invoice_image)
            if not pdf_content or pdf_content.startswith("[FileOps Error]"):
                return OCRRecognitionOutput(
                    invoice_data={},
                    success=False,
                    error_message=f"PDF内容提取失败: {pdf_content[:200] if pdf_content else '未知错误'}"
                )

            # 组装消息（文本模式）
            messages = [
                SystemMessage(content=sp),
                HumanMessage(content=f"{user_prompt_content}\n\nPDF发票内容：\n{pdf_content}")
            ]
        except Exception as e:
            return OCRRecognitionOutput(
                invoice_data={},
                success=False,
                error_message=f"PDF处理失败: {str(e)}"
            )
    else:
        # 图片文件：使用多模态模型
        messages = [
            SystemMessage(content=sp),
            HumanMessage(content=[
                {
                    "type": "text",
                    "text": user_prompt_content
                },
                {
                    "type": "image_url",
                    "image_url": {
                        "url": state.invoice_image.url
                    }
                }
            ])
        ]

    # 调用大模型
    full_response = ""
    response_chunks: list = []
    try:
        for chunk in call_llm(ctx, messages, llm_config):
            if chunk.content:
                response_chunks.append(chunk.content)
        full_response = "".join(response_chunks)
    except Exception as e:
        return OCRRecognitionOutput(
            invoice_data={},
            success=False,
            error_message=f"OCR识别失败: {str(e)}"
        )

    # 解析响应
    try:
        invoice_data = json.loads(full_response)
        return OCRRecognitionOutput(
            invoice_data=invoice_data,
            success=True,
            error_message=None
        )
    except Exception as e:
        return OCRRecognitionOutput(
            invoice_data={},
            success=False,
            error_message=f"解析OCR结果失败: {str(e)}"
        )


# ==================== 信息融合节点 ====================
def info_fusion_node(
    state: InfoFusionInput,
    config: RunnableConfig,
    runtime: Runtime[Context]
) -> InfoFusionOutput:
    """
    title: 信息融合
    desc: 融合用户输入和OCR识别数据，交叉校验并检测冲突
    integrations: 大语言模型
    """
    ctx = runtime.context

    # 读取配置文件
    cfg_file = os.path.join(os.getenv("COZE_WORKSPACE_PATH"), config['metadata']['llm_cfg'])
    with open(cfg_file, 'r') as fd:
        _cfg = json.load(fd)

    llm_config = _cfg.get("config", {})
    sp = _cfg.get("sp", "")
    up = _cfg.get("up", "")

    # 渲染用户提示词
    up_tpl = Template(up)
    user_prompt_content = up_tpl.render({
        "user_input": state.user_input,
        "invoice_data": json.dumps(state.invoice_data, ensure_ascii=False) if state.invoice_data else "无",
        "collected_info": json.dumps(state.collected_info, ensure_ascii=False)
    })

    # 组装消息
    messages = [
        SystemMessage(content=sp),
        HumanMessage(content=user_prompt_content)
    ]

    # 调用大模型
    full_response = ""
    response_chunks: list = []
    try:
        for chunk in call_llm(ctx, messages, llm_config):
            if chunk.content:
                response_chunks.append(chunk.content)
        full_response = "".join(response_chunks)
    except Exception as e:
        raise Exception(f"信息融合失败: {str(e)}")

    # 解析响应
    try:
        result = json.loads(full_response)
        return InfoFusionOutput(
            fused_info=result.get("fused_info", {}),
            conflict_detected=result.get("conflict_detected", False),
            conflict_message=result.get("conflict_message")
        )
    except Exception as e:
        return InfoFusionOutput(
            fused_info=state.collected_info,
            conflict_detected=False,
            conflict_message=None
        )


# ==================== 凭证生成节点 ====================
def voucher_generation_node(
    state: VoucherGenerationInput,
    config: RunnableConfig,
    runtime: Runtime[Context]
) -> VoucherGenerationOutput:
    """
    title: 凭证生成
    desc: 根据业务类型和融合信息，生成标准会计分录草案
    integrations: 大语言模型
    """
    ctx = runtime.context

    # 读取配置文件
    cfg_file = os.path.join(os.getenv("COZE_WORKSPACE_PATH"), config['metadata']['llm_cfg'])
    with open(cfg_file, 'r') as fd:
        _cfg = json.load(fd)

    llm_config = _cfg.get("config", {})
    sp = _cfg.get("sp", "")
    up = _cfg.get("up", "")

    # 渲染用户提示词
    up_tpl = Template(up)
    user_prompt_content = up_tpl.render({
        "business_type": state.business_type,
        "fused_info": json.dumps(state.fused_info, ensure_ascii=False),
        "invoice_data": json.dumps(state.invoice_data, ensure_ascii=False) if state.invoice_data else "无"
    })

    # 组装消息
    messages = [
        SystemMessage(content=sp),
        HumanMessage(content=user_prompt_content)
    ]

    # 调用大模型
    full_response = ""
    response_chunks: list = []
    try:
        for chunk in call_llm(ctx, messages, llm_config):
            if chunk.content:
                response_chunks.append(chunk.content)
        full_response = "".join(response_chunks)
    except Exception as e:
        raise Exception(f"凭证生成失败: {str(e)}")

    # 解析响应
    try:
        result = json.loads(full_response)
        return VoucherGenerationOutput(
            voucher_draft=result,
            debit_account=result.get("debit_account", ""),
            credit_account=result.get("credit_account", ""),
            amount=result.get("amount", 0.0),
            tax_type=result.get("tax_type"),
            tax_amount=result.get("tax_amount"),
            summary=result.get("summary", "")
        )
    except Exception as e:
        raise Exception(f"解析凭证生成结果失败: {str(e)}")


# ==================== 合规校验节点 ====================
def compliance_check_node(
    state: ComplianceCheckInput,
    config: RunnableConfig,
    runtime: Runtime[Context]
) -> ComplianceCheckOutput:
    """
    title: 合规校验
    desc: 对生成的凭证进行合规性检查（发票验真、个税计算等）
    integrations: 大语言模型
    """
    ctx = runtime.context

    # 读取配置文件
    cfg_file = os.path.join(os.getenv("COZE_WORKSPACE_PATH"), config['metadata']['llm_cfg'])
    with open(cfg_file, 'r') as fd:
        _cfg = json.load(fd)

    llm_config = _cfg.get("config", {})
    sp = _cfg.get("sp", "")
    up = _cfg.get("up", "")

    # 渲染用户提示词
    up_tpl = Template(up)
    user_prompt_content = up_tpl.render({
        "voucher_draft": json.dumps(state.voucher_draft, ensure_ascii=False),
        "business_type": state.business_type,
        "invoice_data": json.dumps(state.invoice_data, ensure_ascii=False) if state.invoice_data else "无"
    })

    # 组装消息
    messages = [
        SystemMessage(content=sp),
        HumanMessage(content=user_prompt_content)
    ]

    # 调用大模型
    full_response = ""
    response_chunks: list = []
    try:
        for chunk in call_llm(ctx, messages, llm_config):
            if chunk.content:
                response_chunks.append(chunk.content)
        full_response = "".join(response_chunks)
    except Exception as e:
        raise Exception(f"合规校验失败: {str(e)}")

    # 解析响应
    try:
        result = json.loads(full_response)
        return ComplianceCheckOutput(
            compliance_passed=result.get("compliance_passed", True),
            compliance_issues=result.get("compliance_issues", []),
            warnings=result.get("warnings", [])
        )
    except Exception as e:
        # 如果解析失败，默认通过
        return ComplianceCheckOutput(
            compliance_passed=True,
            compliance_issues=[],
            warnings=[]
        )


# ==================== 用户确认节点 ====================
def user_confirmation_node(
    state: UserConfirmationInput,
    config: RunnableConfig,
    runtime: Runtime[Context]
) -> UserConfirmationOutput:
    """
    title: 用户确认
    desc: 展示凭证草案，等待用户确认或修改
    integrations: 
    """
    # 这个节点主要是向用户展示凭证，实际确认需要前端交互
    # 在工作流中，我们假设用户默认确认
    voucher_summary = f"""
    借方科目：{state.voucher_draft.get('debit_account', '')}
    借方金额：{state.voucher_draft.get('amount', 0)}
    贷方科目：{state.voucher_draft.get('credit_account', '')}
    贷方金额：{state.voucher_draft.get('amount', 0)}
    凭证摘要：{state.voucher_draft.get('summary', '')}
    """

    if state.compliance_issues:
        voucher_summary += f"\n\n合规问题：\n" + "\n".join(state.compliance_issues)

    return UserConfirmationOutput(
        user_confirmed=True,
        final_voucher=state.voucher_draft,
        user_modifications=None,
        message=voucher_summary
    )


# ==================== 学习闭环节点 ====================
def learning_loop_node(
    state: LearningLoopInput,
    config: RunnableConfig,
    runtime: Runtime[Context]
) -> LearningLoopOutput:
    """
    title: 学习闭环
    desc: 保存确认后的案例到学习库，用于后续模型优化
    integrations: 数据库
    """
    # 如果没有session_id，跳过保存
    if state.session_id is None:
        return LearningLoopOutput(
            case_saved=False,
            message="无会话ID，跳过学习案例保存"
        )

    from storage.database.db import get_session
    from storage.database.accounting_case_manager import AccountingCaseManager, AccountingCaseCreate

    db = get_session()
    try:
        mgr = AccountingCaseManager()

        # 查询会话信息
        from storage.database.dialogue_session_manager import DialogueSessionManager
        session_mgr = DialogueSessionManager()
        session = session_mgr.get_session_by_id(db, state.session_id)

        # 创建学习案例
        case_in = AccountingCaseCreate(
            session_id=state.session_id,
            user_input=session.user_input if session else "",
            invoice_image_url=None,  # 可以从关联的发票获取
            dialogue_history=session.dialogue_history if session else None,
            final_voucher_data=state.final_voucher,
            user_modifications=state.user_modifications,
            business_type=state.final_voucher.get("business_type")
        )

        case = mgr.create_case(db, case_in)

        return LearningLoopOutput(
            case_saved=True,
            message=f"学习案例已保存，案例ID: {case.id}"
        )
    except Exception as e:
        return LearningLoopOutput(
            case_saved=False,
            message=f"保存学习案例失败: {str(e)}"
        )
    finally:
        db.close()
