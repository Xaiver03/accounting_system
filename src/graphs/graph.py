from langgraph.graph import StateGraph, END
from graphs.state import (
    GlobalState,
    GraphInput,
    GraphOutput
)
from graphs.node import (
    intent_recognition_node,
    dialogue_guidance_node,
    ocr_recognition_node,
    info_fusion_node,
    voucher_generation_node,
    compliance_check_node,
    user_confirmation_node,
    learning_loop_node,
    final_output_node
)


# ==================== 条件判断函数 ====================

def check_has_invoice(state: GlobalState) -> str:
    """
    title: 判断是否有发票
    desc: 根据是否有发票决定执行OCR识别还是对话引导
    """
    # 如果用户上传了发票图片，或者意图识别结果中显示有发票，则走OCR识别路径
    if state.invoice_image is not None:
        return "OCR识别路径"
    else:
        # 根据业务类型和意图判断是否需要发票
        # 某些业务类型（如费用报销、成本支付）通常需要发票
        if state.business_type in ["费用报销", "成本支付"]:
            return "对话引导路径"
        elif state.business_type in ["收入收款", "工资发放"]:
            return "对话引导路径"
        else:
            return "对话引导路径"


def check_dialogue_needed(state: GlobalState) -> str:
    """
    title: 判断是否需要继续对话
    desc: 根据对话引导结果决定是否继续对话还是进入信息融合
    """
    # 如果还需要对话，直接结束并返回问题给用户
    if state.dialogue_needed:
        return "需要用户回答"
    # 如果信息已完整，继续往下执行
    else:
        return "信息已完整，进入融合"


def check_conflict(state: GlobalState) -> str:
    """
    title: 判断是否有信息冲突
    desc: 检查信息融合是否发现冲突
    """
    if state.conflict_detected:
        return "需要用户确认"
    else:
        return "无冲突，继续生成凭证"


def check_compliance(state: GlobalState) -> str:
    """
    title: 判断是否通过合规校验
    desc: 根据合规校验结果决定是否需要修正
    """
    if not state.compliance_passed:
        return "合规未通过，需要修正"
    else:
        return "合规通过，提交确认"


def check_user_confirmed(state: GlobalState) -> str:
    """
    title: 判断用户是否确认凭证
    desc: 根据用户确认结果决定是否保存学习案例
    """
    if state.user_confirmed:
        return "用户已确认，保存案例"
    else:
        return "用户未确认，结束"


# ==================== 主图编排 ====================

# 创建状态图，指定工作流的入参和出参
builder = StateGraph(GlobalState, input_schema=GraphInput, output_schema=GraphOutput)

# 添加节点
builder.add_node("intent_recognition", intent_recognition_node,
                 metadata={"type": "agent", "llm_cfg": "config/intent_recognition_llm_cfg.json"})
builder.add_node("dialogue_guidance", dialogue_guidance_node,
                 metadata={"type": "agent", "llm_cfg": "config/dialogue_guidance_llm_cfg.json"})
builder.add_node("ocr_recognition", ocr_recognition_node,
                 metadata={"type": "agent", "llm_cfg": "config/ocr_recognition_llm_cfg.json"})
builder.add_node("info_fusion", info_fusion_node,
                 metadata={"type": "agent", "llm_cfg": "config/info_fusion_llm_cfg.json"})
builder.add_node("voucher_generation", voucher_generation_node,
                 metadata={"type": "agent", "llm_cfg": "config/voucher_generation_llm_cfg.json"})
builder.add_node("compliance_check", compliance_check_node,
                 metadata={"type": "agent", "llm_cfg": "config/compliance_check_llm_cfg.json"})
builder.add_node("user_confirmation", user_confirmation_node,
                 metadata={"type": "normal"})
builder.add_node("learning_loop", learning_loop_node,
                 metadata={"type": "normal"})
builder.add_node("final_output", final_output_node,
                 metadata={"type": "normal"})

# 设置入口点
builder.set_entry_point("intent_recognition")

# 添加条件分支：判断是否有发票
builder.add_conditional_edges(
    source="intent_recognition",
    path=check_has_invoice,
    path_map={
        "OCR识别路径": "ocr_recognition",
        "对话引导路径": "dialogue_guidance"
    }
)

# OCR识别路径 -> 信息融合
builder.add_edge("ocr_recognition", "info_fusion")

# 对话引导路径：判断是否需要继续对话
builder.add_conditional_edges(
    source="dialogue_guidance",
    path=check_dialogue_needed,
    path_map={
        "需要用户回答": "final_output",  # 需要用户回答，到输出节点
        "信息已完整，进入融合": "info_fusion"
    }
)

# 信息融合 -> 判断是否有冲突
builder.add_conditional_edges(
    source="info_fusion",
    path=check_conflict,
    path_map={
        "需要用户确认": "user_confirmation",  # 有冲突，直接给用户确认
        "无冲突，继续生成凭证": "voucher_generation"
    }
)

# 凭证生成 -> 合规校验
builder.add_edge("voucher_generation", "compliance_check")

# 合规校验 -> 判断是否通过
builder.add_conditional_edges(
    source="compliance_check",
    path=check_compliance,
    path_map={
        "合规未通过，需要修正": "user_confirmation",  # 未通过，给用户看问题
        "合规通过，提交确认": "user_confirmation"
    }
)

# 用户确认 -> 判断是否确认
builder.add_conditional_edges(
    source="user_confirmation",
    path=check_user_confirmed,
    path_map={
        "用户已确认，保存案例": "learning_loop",
        "用户未确认，结束": "final_output"  # 到输出节点
    }
)

# 学习闭环 -> 最终输出
builder.add_edge("learning_loop", "final_output")

# 最终输出 -> 结束
builder.add_edge("final_output", END)

# 编译图
main_graph = builder.compile()
