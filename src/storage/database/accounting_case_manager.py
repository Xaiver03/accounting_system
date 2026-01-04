from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from storage.database.shared.model import AccountingCase


class AccountingCaseCreate(BaseModel):
    """创建学习案例的Pydantic模型"""
    session_id: int = Field(..., description="关联的会话ID")
    user_input: Optional[str] = Field(None, description="用户原始输入")
    invoice_image_url: Optional[str] = Field(None, description="发票图片URL")
    dialogue_history: Optional[List[Dict[str, Any]]] = Field(None, description="完整对话历史")
    final_voucher_data: Optional[Dict[str, Any]] = Field(None, description="最终凭证数据")
    user_modifications: Optional[Dict[str, Any]] = Field(None, description="用户修改记录")
    business_type: Optional[str] = Field(None, description="业务类型")


class AccountingCaseUpdate(BaseModel):
    """更新学习案例的Pydantic模型"""
    final_voucher_data: Optional[Dict[str, Any]] = None
    user_modifications: Optional[Dict[str, Any]] = None


class AccountingCaseManager:
    """学习案例管理器：负责学习案例的增删改查"""

    def create_case(self, db: Session, case_in: AccountingCaseCreate) -> AccountingCase:
        """创建新学习案例"""
        case_data = case_in.model_dump(exclude_none=True)
        db_case = AccountingCase(**case_data)
        db.add(db_case)
        try:
            db.commit()
            db.refresh(db_case)
            return db_case
        except Exception as e:
            db.rollback()
            raise Exception(f"创建学习案例失败: {str(e)}")

    def get_case_by_id(self, db: Session, case_id: int) -> Optional[AccountingCase]:
        """根据ID获取学习案例"""
        return db.query(AccountingCase).filter(AccountingCase.id == case_id).first()

    def get_cases_by_session(self, db: Session, session_id: int) -> List[AccountingCase]:
        """获取会话关联的所有学习案例"""
        return db.query(AccountingCase).filter(AccountingCase.session_id == session_id).all()

    def get_cases_by_business_type(self, db: Session, business_type: str, skip: int = 0, limit: int = 100) -> List[AccountingCase]:
        """根据业务类型获取学习案例"""
        return db.query(AccountingCase).filter(
            AccountingCase.business_type == business_type
        ).order_by(AccountingCase.created_at.desc()).offset(skip).limit(limit).all()

    def get_recent_cases(self, db: Session, skip: int = 0, limit: int = 100) -> List[AccountingCase]:
        """获取最近的学习案例"""
        return db.query(AccountingCase).order_by(
            AccountingCase.created_at.desc()
        ).offset(skip).limit(limit).all()

    def update_case(self, db: Session, case_id: int, case_in: AccountingCaseUpdate) -> Optional[AccountingCase]:
        """更新学习案例"""
        db_case = self.get_case_by_id(db, case_id)
        if not db_case:
            return None
        update_data = case_in.model_dump(exclude_none=True)
        for field, value in update_data.items():
            if hasattr(db_case, field):
                setattr(db_case, field, value)
        db.add(db_case)
        try:
            db.commit()
            db.refresh(db_case)
            return db_case
        except Exception as e:
            db.rollback()
            raise Exception(f"更新学习案例失败: {str(e)}")

    def delete_case(self, db: Session, case_id: int) -> bool:
        """删除学习案例"""
        db_case = self.get_case_by_id(db, case_id)
        if not db_case:
            return False
        try:
            db.delete(db_case)
            db.commit()
            return True
        except Exception as e:
            db.rollback()
            raise Exception(f"删除学习案例失败: {str(e)}")

    def search_cases_by_input(self, db: Session, keyword: str, skip: int = 0, limit: int = 100) -> List[AccountingCase]:
        """根据用户输入关键词搜索学习案例"""
        return db.query(AccountingCase).filter(
            AccountingCase.user_input.contains(keyword)
        ).order_by(AccountingCase.created_at.desc()).offset(skip).limit(limit).all()
