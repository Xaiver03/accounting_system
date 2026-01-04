from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from datetime import datetime

from storage.database.shared.model import Invoice, Voucher


class InvoiceCreate(BaseModel):
    """创建发票的Pydantic模型"""
    session_id: int = Field(..., description="关联的会话ID")
    invoice_type: Optional[str] = Field(None, description="发票类型")
    invoice_number: Optional[str] = Field(None, description="发票号码")
    invoice_date: Optional[datetime] = Field(None, description="开票日期")
    seller_name: Optional[str] = Field(None, description="销售方名称")
    seller_tax_id: Optional[str] = Field(None, description="销售方税号")
    buyer_name: Optional[str] = Field(None, description="购买方名称")
    buyer_tax_id: Optional[str] = Field(None, description="购买方税号")
    amount_excluding_tax: Optional[float] = Field(None, description="不含税金额")
    tax_amount: Optional[float] = Field(None, description="税额")
    total_amount: Optional[float] = Field(None, description="价税合计")
    image_url: Optional[str] = Field(None, description="发票图片URL")
    ocr_data: Optional[Dict[str, Any]] = Field(None, description="OCR识别的原始数据")
    verified: int = Field(0, description="是否已验真")


class VoucherCreate(BaseModel):
    """创建凭证的Pydantic模型"""
    session_id: int = Field(..., description="关联的会话ID")
    invoice_id: Optional[int] = Field(None, description="关联的发票ID")
    voucher_date: Optional[datetime] = Field(None, description="凭证日期")
    summary: Optional[str] = Field(None, description="凭证摘要")
    debit_account: Optional[str] = Field(None, description="借方科目")
    debit_amount: Optional[float] = Field(None, description="借方金额")
    credit_account: Optional[str] = Field(None, description="贷方科目")
    credit_amount: Optional[float] = Field(None, description="贷方金额")
    tax_type: Optional[str] = Field(None, description="税种")
    tax_amount: Optional[float] = Field(None, description="税额")
    status: str = Field("draft", description="状态")
    is_ai_generated: int = Field(1, description="是否AI生成")


class VoucherUpdate(BaseModel):
    """更新凭证的Pydantic模型"""
    voucher_date: Optional[datetime] = None
    summary: Optional[str] = None
    debit_account: Optional[str] = None
    debit_amount: Optional[float] = None
    credit_account: Optional[str] = None
    credit_amount: Optional[float] = None
    tax_type: Optional[str] = None
    tax_amount: Optional[float] = None
    status: Optional[str] = None


class VoucherManager:
    """凭证管理器：负责发票和凭证的增删改查"""

    # ==================== 发票相关操作 ====================

    def create_invoice(self, db: Session, invoice_in: InvoiceCreate) -> Invoice:
        """创建新发票"""
        invoice_data = invoice_in.model_dump(exclude_none=True)
        db_invoice = Invoice(**invoice_data)
        db.add(db_invoice)
        try:
            db.commit()
            db.refresh(db_invoice)
            return db_invoice
        except Exception as e:
            db.rollback()
            raise Exception(f"创建发票失败: {str(e)}")

    def get_invoice_by_id(self, db: Session, invoice_id: int) -> Optional[Invoice]:
        """根据ID获取发票"""
        return db.query(Invoice).filter(Invoice.id == invoice_id).first()

    def get_invoices_by_session(self, db: Session, session_id: int) -> List[Invoice]:
        """获取会话关联的所有发票"""
        return db.query(Invoice).filter(Invoice.session_id == session_id).all()

    def update_invoice(self, db: Session, invoice_id: int, invoice_in: InvoiceCreate) -> Optional[Invoice]:
        """更新发票信息"""
        db_invoice = self.get_invoice_by_id(db, invoice_id)
        if not db_invoice:
            return None
        update_data = invoice_in.model_dump(exclude_none=True)
        for field, value in update_data.items():
            if hasattr(db_invoice, field):
                setattr(db_invoice, field, value)
        db.add(db_invoice)
        try:
            db.commit()
            db.refresh(db_invoice)
            return db_invoice
        except Exception as e:
            db.rollback()
            raise Exception(f"更新发票失败: {str(e)}")

    # ==================== 凭证相关操作 ====================

    def create_voucher(self, db: Session, voucher_in: VoucherCreate) -> Voucher:
        """创建新凭证"""
        voucher_data = voucher_in.model_dump(exclude_none=True)
        db_voucher = Voucher(**voucher_data)
        db.add(db_voucher)
        try:
            db.commit()
            db.refresh(db_voucher)
            return db_voucher
        except Exception as e:
            db.rollback()
            raise Exception(f"创建凭证失败: {str(e)}")

    def get_voucher_by_id(self, db: Session, voucher_id: int) -> Optional[Voucher]:
        """根据ID获取凭证"""
        return db.query(Voucher).filter(Voucher.id == voucher_id).first()

    def get_vouchers_by_session(self, db: Session, session_id: int) -> List[Voucher]:
        """获取会话关联的所有凭证"""
        return db.query(Voucher).filter(Voucher.session_id == session_id).all()

    def get_draft_voucher_by_session(self, db: Session, session_id: int) -> Optional[Voucher]:
        """获取会话的草稿凭证"""
        return db.query(Voucher).filter(
            Voucher.session_id == session_id,
            Voucher.status == "draft"
        ).first()

    def update_voucher(self, db: Session, voucher_id: int, voucher_in: VoucherUpdate) -> Optional[Voucher]:
        """更新凭证信息"""
        db_voucher = self.get_voucher_by_id(db, voucher_id)
        if not db_voucher:
            return None
        update_data = voucher_in.model_dump(exclude_none=True)
        for field, value in update_data.items():
            if hasattr(db_voucher, field):
                setattr(db_voucher, field, value)
        db.add(db_voucher)
        try:
            db.commit()
            db.refresh(db_voucher)
            return db_voucher
        except Exception as e:
            db.rollback()
            raise Exception(f"更新凭证失败: {str(e)}")

    def confirm_voucher(self, db: Session, voucher_id: int) -> Optional[Voucher]:
        """确认凭证（更新状态和确认时间）"""
        db_voucher = self.get_voucher_by_id(db, voucher_id)
        if not db_voucher:
            return None
        db_voucher.status = "confirmed"  # type: ignore
        db_voucher.confirmed_at = datetime.now()  # type: ignore
        db.add(db_voucher)
        try:
            db.commit()
            db.refresh(db_voucher)
            return db_voucher
        except Exception as e:
            db.rollback()
            raise Exception(f"确认凭证失败: {str(e)}")

    def get_recent_vouchers(self, db: Session, skip: int = 0, limit: int = 100, status: Optional[str] = None) -> List[Voucher]:
        """获取最近的凭证列表"""
        query = db.query(Voucher)
        if status:
            query = query.filter(Voucher.status == status)
        return query.order_by(Voucher.created_at.desc()).offset(skip).limit(limit).all()
