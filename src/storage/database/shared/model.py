from sqlalchemy import MetaData, Column, Integer, String, DateTime, Text, JSON, Float, BigInteger, ForeignKey, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from typing import Optional

metadata = MetaData()

class Base(DeclarativeBase):
    pass

class DialogueSession(Base):
    """会话表：记录用户与系统的对话状态"""
    __tablename__ = "dialogue_sessions"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(String(255), nullable=True, comment="用户ID")
    user_input = Column(Text, nullable=True, comment="用户原始输入")
    session_state = Column(String(50), default="start", nullable=False, comment="当前对话状态")
    collected_info = Column(JSON, nullable=True, comment="已收集的信息（JSON格式）")
    dialogue_history = Column(JSON, nullable=True, comment="对话历史")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, comment="创建时间")
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True, comment="更新时间")

    # 关系
    invoices = relationship("Invoice", back_populates="session", cascade="all, delete-orphan")
    vouchers = relationship("Voucher", back_populates="session", cascade="all, delete-orphan")
    cases = relationship("AccountingCase", back_populates="session", cascade="all, delete-orphan")

class Invoice(Base):
    """发票表：存储发票信息和OCR识别数据"""
    __tablename__ = "invoices"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    session_id = Column(BigInteger, ForeignKey("dialogue_sessions.id"), nullable=False, comment="关联的会话ID")
    invoice_type = Column(String(50), nullable=True, comment="发票类型（增值税专票/普票/电子发票等）")
    invoice_number = Column(String(100), nullable=True, comment="发票号码")
    invoice_date = Column(DateTime, nullable=True, comment="开票日期")
    seller_name = Column(String(255), nullable=True, comment="销售方名称")
    seller_tax_id = Column(String(50), nullable=True, comment="销售方税号")
    buyer_name = Column(String(255), nullable=True, comment="购买方名称")
    buyer_tax_id = Column(String(50), nullable=True, comment="购买方税号")
    amount_excluding_tax = Column(Float, nullable=True, comment="不含税金额")
    tax_amount = Column(Float, nullable=True, comment="税额")
    total_amount = Column(Float, nullable=True, comment="价税合计")
    image_url = Column(Text, nullable=True, comment="发票图片URL")
    ocr_data = Column(JSON, nullable=True, comment="OCR识别的原始数据")
    verified = Column(Integer, default=0, nullable=False, comment="是否已验真（0未验真/1已验真）")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, comment="创建时间")

    # 关系
    session = relationship("DialogueSession", back_populates="invoices")
    vouchers = relationship("Voucher", back_populates="invoice", cascade="all, delete-orphan")

class Voucher(Base):
    """凭证表：存储生成的会计凭证"""
    __tablename__ = "vouchers"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    session_id = Column(BigInteger, ForeignKey("dialogue_sessions.id"), nullable=False, comment="关联的会话ID")
    invoice_id = Column(BigInteger, ForeignKey("invoices.id"), nullable=True, comment="关联的发票ID")
    voucher_date = Column(DateTime, nullable=True, comment="凭证日期")
    summary = Column(Text, nullable=True, comment="凭证摘要")
    debit_account = Column(String(100), nullable=True, comment="借方科目")
    debit_amount = Column(Float, nullable=True, comment="借方金额")
    credit_account = Column(String(100), nullable=True, comment="贷方科目")
    credit_amount = Column(Float, nullable=True, comment="贷方金额")
    tax_type = Column(String(50), nullable=True, comment="税种（增值税进项/增值税销项/个税等）")
    tax_amount = Column(Float, nullable=True, comment="税额")
    status = Column(String(20), default="draft", nullable=False, comment="状态（draft草稿/confirmed已确认）")
    is_ai_generated = Column(Integer, default=1, nullable=False, comment="是否AI生成（0否/1是）")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, comment="创建时间")
    confirmed_at = Column(DateTime(timezone=True), nullable=True, comment="确认时间")

    # 关系
    session = relationship("DialogueSession", back_populates="vouchers")
    invoice = relationship("Invoice", back_populates="vouchers")

class AccountingCase(Base):
    """学习案例表：存储确认后的完整案例用于后续学习"""
    __tablename__ = "accounting_cases"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    session_id = Column(BigInteger, ForeignKey("dialogue_sessions.id"), nullable=False, comment="关联的会话ID")
    user_input = Column(Text, nullable=True, comment="用户原始输入（文本）")
    invoice_image_url = Column(Text, nullable=True, comment="发票图片URL")
    dialogue_history = Column(JSON, nullable=True, comment="完整对话历史")
    final_voucher_data = Column(JSON, nullable=True, comment="最终凭证数据")
    user_modifications = Column(JSON, nullable=True, comment="用户修改记录")
    business_type = Column(String(50), nullable=True, comment="业务类型（费用报销/收入收款/成本支付等）")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, comment="创建时间")

    # 关系
    session = relationship("DialogueSession", back_populates="cases")

