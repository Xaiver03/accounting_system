"""
对话循环子图 - 实现多轮对话引导，边对话边生成凭证
"""
import os
import json
from typing import Dict, Any, Optional
from langgraph.graph import StateGraph, END
from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from langchain_core.messages import SystemMessage, HumanMessage, BaseMessageChunk
from langchain_openai import ChatOpenAI
from jinja2 import Template
from coze_coding_utils.runtime_ctx.context import Context, default_headers
from graphs.state import GlobalState


def call_llm(ctx: Context, messages: list, config: dict):
    """调用大语言模型的通用函数"""
    api_key: str = os.getenv("COZE_WORKLOAD_IDENTITY_API_KEY")
    base_url: str = os.getenv("COZE_INTEGRATION_MODEL_BASE_URL")

    llm = ChatOpenAI(
        model=config.get("model", "doubao-seed-1-6-251015"),
        api_key=api_key,
        base_url=base_url,
        streaming=False,
        extra_body={
            "thinking": {
                "type": config.get("thinking", "disabled"),
            }
        },
        temperature=config.get("temperature", 0.7),
        max_tokens=config.get("max_tokens", 2000),
        default_headers=default_headers(ctx),
    )

    response = llm.invoke(messages)
    return response.content


def dialogue_step_node(state: GlobalState, config: RunnableConfig, runtime: Runtime[Context]) -> GlobalState:
    """
    title: 对话引导步骤
    desc: 根据当前已收集信息，生成引导问题，并尝试生成部分凭证草稿
    integrations: 大语言模型
    """
    ctx = runtime.context

    # 读取配置文件
    cfg_file = os.path.join(os.getenv("COZE_WORKSPACE_PATH"), "config/dialogue_guidance_llm_cfg.json")
    with open(cfg_file, 'r') as fd:
        _cfg = json.load(fd)

    llm_config = _cfg.get("config", {})
    sp = _cfg.get("sp", "")
    up = _cfg.get("up", "")

    # 渲染用户提示词
    up_tpl = Template(up)
    user_prompt_content = up_tpl.render({
        "business_type": state.business_type,
        "collected_info": json.dumps(state.collected_info, ensure_ascii=False),
        "has_invoice_image": state.invoice_image is not None,
        "dialogue_count": len(state.dialogue_history)
    })

    # 组装消息
    messages = [
        SystemMessage(content=sp),
        HumanMessage(content=user_prompt_content)
    ]

    # 调用大模型
    try:
        full_response = call_llm(ctx, messages, llm_config)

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
        # 检查关键字段是否存在
        key_fields_missing = False
        if state.business_type == "费用报销":
            # 费用报销需要：报销人、费用类型、金额
            if not any(k in str(state.collected_info) for k in ["报销人", "金额"]):
                key_fields_missing = True

        # 强制逻辑：如果对话次数少于3轮且关键信息缺失，强制继续对话
        if len(state.dialogue_history) < 3 and key_fields_missing:
            dialogue_needed = True
            information_complete = False

        state.dialogue_question = result.get("dialogue_question")
        state.collected_info = result.get("collected_info", state.collected_info)
        state.information_complete = information_complete
        state.dialogue_needed = dialogue_needed

        # 如果信息完整或对话次数达到阈值，生成部分凭证草稿
        if state.information_complete or len(state.dialogue_history) >= 5:
            voucher_draft = result.get("partial_voucher", {})
            if voucher_draft:
                state.voucher_draft = voucher_draft
                state.collected_info.update(voucher_draft.get("extracted_info", {}))

        # 记录对话历史
        state.dialogue_history.append({
            "role": "assistant",
            "content": state.dialogue_question or "信息已收集完整"
        })

    except Exception as e:
        # 如果解析失败，记录错误但继续执行
        print(f"[ERROR] 对话步骤失败: {str(e)}")
        import traceback
        traceback.print_exc()
        state.dialogue_question = "请提供更多细节信息（如金额、事由等）"
        state.dialogue_needed = True
        state.information_complete = False

    return state


def check_continue_dialogue(state: GlobalState) -> str:
    """
    title: 判断是否继续对话
    desc: 根据信息完整度和对话次数判断是否继续对话
    """
    # 如果信息已完整，结束对话循环
    if state.information_complete:
        return "对话完成"

    # 如果对话次数过多（超过5轮），也结束对话，避免无限循环
    if len(state.dialogue_history) >= 10:
        return "对话完成（达到上限）"

    # 如果没有问题问用户，也结束对话
    if not state.dialogue_question:
        return "对话完成"

    # 否则继续对话
    return "继续对话"


# 创建对话循环子图
def create_dialogue_loop_subgraph():
    """创建对话循环子图"""
    builder = StateGraph(GlobalState)

    # 添加节点
    builder.add_node("dialogue_step", dialogue_step_node)

    # 设置入口点
    builder.set_entry_point("dialogue_step")

    # 添加条件边：判断是否继续对话
    builder.add_conditional_edges(
        source="dialogue_step",
        path=check_continue_dialogue,
        path_map={
            "继续对话": "dialogue_step",  # 循环回到对话节点
            "对话完成": END,  # 退出循环
            "对话完成（达到上限）": END
        }
    )

    # 编译子图
    return builder.compile()


# 创建子图实例
try:
    dialogue_loop_subgraph = create_dialogue_loop_subgraph()
    print(f"[DEBUG] 对话循环子图编译成功")
except Exception as e:
    print(f"[ERROR] 对话循环子图编译失败: {str(e)}")
    import traceback
    traceback.print_exc()
    dialogue_loop_subgraph = None


def invoke_dialogue_loop(initial_state: GlobalState, config: RunnableConfig, runtime: Runtime[Context]) -> GlobalState:
    """
    调用对话循环子图

    Args:
        initial_state: 初始状态
        config: 运行配置
        runtime: 运行时上下文

    Returns:
        更新后的状态
    """
    try:
        print(f"[DEBUG] invoke_dialogue_loop 开始调用子图")
        print(f"[DEBUG] 初始状态: dialogue_needed={initial_state.dialogue_needed}, information_complete={initial_state.information_complete}")

        # 调用子图
        result = dialogue_loop_subgraph.invoke(initial_state, config)

        print(f"[DEBUG] 子图返回结果类型: {type(result)}")

        # 确保返回的是 GlobalState 对象
        if isinstance(result, dict):
            # 如果返回的是dict，构造GlobalState
            print(f"[DEBUG] 子图返回dict，转换中...")
            result_state = GlobalState(**result)
        else:
            print(f"[DEBUG] 子图返回对象，类型: {type(result)}")
            result_state = result

        print(f"[DEBUG] 最终状态: dialogue_needed={result_state.dialogue_needed}, information_complete={result_state.information_complete}")
        print(f"[DEBUG] dialogue_question: {result_state.dialogue_question}")

        return result_state
    except Exception as e:
        # 如果子图调用失败，返回原始状态
        print(f"[ERROR] invoke_dialogue_loop 失败: {str(e)}")
        import traceback
        traceback.print_exc()
        initial_state.dialogue_needed = False
        initial_state.information_complete = True
        return initial_state
