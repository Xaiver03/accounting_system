from typing import List, Optional, Literal, Dict, Any
from pydantic import BaseModel, Field
from utils.file.file import File


# ==================== 全局状态 ====================
class GlobalState(BaseModel):
    """全局状态定义"""
    # 用户输入
    user_input: str = Field(default="", description="用户原始输入（文本描述）")
    invoice_image: Optional[File] = Field(default=None, description="用户上传的发票图片（可选）")
    
    # 意图识别结果
    business_type: Optional[str] = Field(default=None, description="业务类型（费用报销/收入收款/成本支付/工资发放/对外支付）")
    payment_target: Optional[str] = Field(default=None, description="收款方类型（公司/个人）")
    has_invoice: Optional[bool] = Field(default=None, description="是否有发票")
    
    # 对话状态
    dialogue_needed: bool = Field(default=False, description="是否需要继续对话收集信息")
    dialogue_question: Optional[str] = Field(default=None, description="当前需要问用户的问题")
    dialogue_history: List[Dict[str, Any]] = Field(default_factory=list, description="对话历史")
    information_complete: bool = Field(default=False, description="信息是否已收集完整")
    
    # 会话信息
    session_id: Optional[int] = Field(default=None, description="会话ID")
    collected_info: Dict[str, Any] = Field(default_factory=dict, description="已收集的业务信息")
    
    # OCR识别结果
    invoice_data: Optional[Dict[str, Any]] = Field(default=None, description="OCR识别的发票数据")
    
    # 信息融合结果
    conflict_detected: bool = Field(default=False, description="是否检测到冲突（金额不符等）")
    conflict_message: Optional[str] = Field(default=None, description="冲突提示信息")
    
    # 凭证相关
    voucher_draft: Optional[Dict[str, Any]] = Field(default=None, description="生成的凭证草稿")
    compliance_issues: List[str] = Field(default_factory=list, description="合规问题列表")
    compliance_passed: bool = Field(default=False, description="是否通过合规校验")
    
    # 最终结果
    final_voucher: Optional[Dict[str, Any]] = Field(default=None, description="最终确认的凭证")
    user_confirmed: bool = Field(default=False, description="用户是否已确认")
    user_modifications: Optional[Dict[str, Any]] = Field(default=None, description="用户修改记录")
    
    # 学习案例
    case_saved: bool = Field(default=False, description="是否已保存学习案例")


# ==================== 图输入输出 ====================
class GraphInput(BaseModel):
    """工作流的输入"""
    user_input: str = Field(..., description="用户输入的业务描述（如：报销上周出差高铁票）")
    invoice_image: Optional[File] = Field(default=None, description="用户上传的发票图片（可选）")
    session_id: Optional[int] = Field(default=None, description="会话ID（如果是继续对话，传入已有会话ID）")


class GraphOutput(BaseModel):
    """工作流的输出"""
    status: str = Field(..., description="执行状态（success/need_dialogue/error）")
    message: str = Field(..., description="返回给用户的消息")
    dialogue_question: Optional[str] = Field(default=None, description="如果需要对话，提供问题")
    voucher: Optional[Dict[str, Any]] = Field(default=None, description="生成的凭证（如果已确认）")
    session_id: Optional[int] = Field(default=None, description="会话ID（用于继续对话）")


# ==================== 节点输入输出定义 ====================

# 意图识别节点
class IntentRecognitionInput(BaseModel):
    """意图识别节点的输入"""
    user_input: str = Field(..., description="用户输入的文本")


class IntentRecognitionOutput(BaseModel):
    """意图识别节点的输出"""
    business_type: str = Field(..., description="识别的业务类型")
    payment_target: Optional[str] = Field(default=None, description="收款方类型（如果涉及支付）")
    has_invoice: Optional[bool] = Field(default=None, description="是否有发票（从输入推断）")
    confidence: float = Field(..., description="识别置信度")


# 对话引导节点
class DialogueGuidanceInput(BaseModel):
    """对话引导节点的输入"""
    user_input: str = Field(..., description="用户原始输入")
    business_type: str = Field(..., description="已识别的业务类型")
    collected_info: Dict[str, Any] = Field(default_factory=dict, description="已收集的信息")
    dialogue_history: List[Dict[str, Any]] = Field(default_factory=list, description="对话历史")
    has_invoice_image: bool = Field(default=False, description="是否已有发票图片")


class DialogueGuidanceOutput(BaseModel):
    """对话引导节点的输出"""
    dialogue_needed: bool = Field(..., description="是否需要继续对话")
    dialogue_question: Optional[str] = Field(default=None, description="需要问用户的问题")
    collected_info: Dict[str, Any] = Field(default_factory=dict, description="更新后的已收集信息")
    information_complete: bool = Field(default=False, description="信息是否已收集完整")


# OCR识别节点
class OCRRecognitionInput(BaseModel):
    """OCR识别节点的输入"""
    invoice_image: File = Field(..., description="发票图片")


class OCRRecognitionOutput(BaseModel):
    """OCR识别节点的输出"""
    invoice_data: Dict[str, Any] = Field(..., description="识别的发票数据")
    success: bool = Field(..., description="识别是否成功")
    error_message: Optional[str] = Field(default=None, description="错误信息（如果失败）")


# 信息融合节点
class InfoFusionInput(BaseModel):
    """信息融合节点的输入"""
    user_input: str = Field(..., description="用户输入的文本描述")
    invoice_data: Optional[Dict[str, Any]] = Field(default=None, description="OCR识别的发票数据")
    collected_info: Dict[str, Any] = Field(default_factory=dict, description="已收集的信息")


class InfoFusionOutput(BaseModel):
    """信息融合节点的输出"""
    fused_info: Dict[str, Any] = Field(..., description="融合后的信息")
    conflict_detected: bool = Field(default=False, description="是否检测到冲突")
    conflict_message: Optional[str] = Field(default=None, description="冲突提示信息")


# 凭证生成节点
class VoucherGenerationInput(BaseModel):
    """凭证生成节点的输入"""
    business_type: str = Field(..., description="业务类型")
    fused_info: Dict[str, Any] = Field(..., description="融合后的信息")
    invoice_data: Optional[Dict[str, Any]] = Field(default=None, description="发票数据")


class VoucherGenerationOutput(BaseModel):
    """凭证生成节点的输出"""
    voucher_draft: Dict[str, Any] = Field(..., description="生成的凭证草稿")
    debit_account: str = Field(..., description="借方科目")
    credit_account: str = Field(..., description="贷方科目")
    amount: float = Field(..., description="金额")
    tax_type: Optional[str] = Field(default=None, description="税种")
    tax_amount: Optional[float] = Field(default=None, description="税额")
    summary: str = Field(..., description="凭证摘要")


# 合规校验节点
class ComplianceCheckInput(BaseModel):
    """合规校验节点的输入"""
    voucher_draft: Dict[str, Any] = Field(..., description="凭证草稿")
    business_type: str = Field(..., description="业务类型")
    invoice_data: Optional[Dict[str, Any]] = Field(default=None, description="发票数据")


class ComplianceCheckOutput(BaseModel):
    """合规校验节点的输出"""
    compliance_passed: bool = Field(..., description="是否通过合规校验")
    compliance_issues: List[str] = Field(default_factory=list, description="合规问题列表")
    warnings: List[str] = Field(default_factory=list, description="警告信息列表")


# 用户确认节点
class UserConfirmationInput(BaseModel):
    """用户确认节点的输入"""
    voucher_draft: Dict[str, Any] = Field(..., description="凭证草稿")
    compliance_issues: List[str] = Field(default_factory=list, description="合规问题列表")


class UserConfirmationOutput(BaseModel):
    """用户确认节点的输出"""
    user_confirmed: bool = Field(..., description="用户是否确认")
    final_voucher: Optional[Dict[str, Any]] = Field(default=None, description="最终凭证（如果确认）")
    user_modifications: Optional[Dict[str, Any]] = Field(default=None, description="用户修改记录")
    message: str = Field(..., description="返回给用户的消息")


# 学习闭环节点
class CaseLearningInput(BaseModel):
    """学习闭环节点的输入"""
    session_id: Optional[int] = Field(default=None, description="会话ID")
    final_voucher: Dict[str, Any] = Field(..., description="最终凭证")
    user_modifications: Optional[Dict[str, Any]] = Field(default=None, description="用户修改记录")


class CaseLearningOutput(BaseModel):
    """学习闭环节点的输出"""
    case_saved: bool = Field(..., description="是否成功保存案例")
    message: str = Field(..., description="操作结果消息")


# 最终输出节点
class FinalOutputInput(BaseModel):
    """最终输出节点的输入"""
    user_confirmed: bool = Field(default=False, description="用户是否已确认凭证")
    dialogue_needed: bool = Field(default=False, description="是否需要继续对话")
    dialogue_question: Optional[str] = Field(default=None, description="需要问用户的问题")
    final_voucher: Optional[Dict[str, Any]] = Field(default=None, description="最终凭证")
    compliance_issues: List[str] = Field(default_factory=list, description="合规问题")


class FinalOutputOutput(BaseModel):
    """最终输出节点的输出"""
    status: str = Field(..., description="执行状态（success/need_dialogue/error）")
    message: str = Field(..., description="返回给用户的消息")
    dialogue_question: Optional[str] = Field(default=None, description="如果需要对话，提供问题")
    voucher: Optional[Dict[str, Any]] = Field(default=None, description="生成的凭证（如果已确认）")


# ==================== 条件判断函数的输入类型 ====================
class CheckHasInvoiceInput(BaseModel):
    """检查是否有发票的输入"""
    invoice_image: Optional[File] = Field(default=None, description="用户上传的发票图片")
    business_type: Optional[str] = Field(default=None, description="业务类型")


class CheckDialogueNeededInput(BaseModel):
    """检查是否需要对话的输入"""
    dialogue_needed: bool = Field(default=False, description="是否需要继续对话")


class CheckConflictInput(BaseModel):
    """检查是否有冲突的输入"""
    conflict_detected: bool = Field(default=False, description="是否检测到冲突")


class CheckUserConfirmedInput(BaseModel):
    """检查用户是否确认的输入"""
    user_confirmed: bool = Field(default=False, description="用户是否已确认")
