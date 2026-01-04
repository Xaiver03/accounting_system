from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from storage.database.shared.model import DialogueSession


class DialogueSessionCreate(BaseModel):
    """创建会话的Pydantic模型"""
    user_id: Optional[str] = Field(None, description="用户ID")
    user_input: Optional[str] = Field(None, description="用户原始输入")
    session_state: str = Field("start", description="当前对话状态")
    collected_info: Optional[Dict[str, Any]] = Field(None, description="已收集的信息")
    dialogue_history: Optional[List[Dict[str, Any]]] = Field(None, description="对话历史")


class DialogueSessionUpdate(BaseModel):
    """更新会话的Pydantic模型"""
    session_state: Optional[str] = None
    collected_info: Optional[Dict[str, Any]] = None
    dialogue_history: Optional[List[Dict[str, Any]]] = None


class DialogueSessionManager:
    """会话管理器：负责对话会话的增删改查"""

    def create_session(self, db: Session, session_in: DialogueSessionCreate) -> DialogueSession:
        """创建新会话"""
        session_data = session_in.model_dump(exclude_none=True)
        db_session = DialogueSession(**session_data)
        db.add(db_session)
        try:
            db.commit()
            db.refresh(db_session)
            return db_session
        except Exception as e:
            db.rollback()
            raise Exception(f"创建会话失败: {str(e)}")

    def get_session_by_id(self, db: Session, session_id: int) -> Optional[DialogueSession]:
        """根据ID获取会话"""
        return db.query(DialogueSession).filter(DialogueSession.id == session_id).first()

    def get_sessions_by_user(self, db: Session, user_id: str, skip: int = 0, limit: int = 100) -> List[DialogueSession]:
        """获取指定用户的所有会话"""
        return db.query(DialogueSession).filter(
            DialogueSession.user_id == user_id
        ).order_by(DialogueSession.created_at.desc()).offset(skip).limit(limit).all()

    def update_session(self, db: Session, session_id: int, session_in: DialogueSessionUpdate) -> Optional[DialogueSession]:
        """更新会话"""
        db_session = self.get_session_by_id(db, session_id)
        if not db_session:
            return None
        update_data = session_in.model_dump(exclude_none=True)
        for field, value in update_data.items():
            if hasattr(db_session, field):
                setattr(db_session, field, value)
        db.add(db_session)
        try:
            db.commit()
            db.refresh(db_session)
            return db_session
        except Exception as e:
            db.rollback()
            raise Exception(f"更新会话失败: {str(e)}")

    def update_collected_info(self, db: Session, session_id: int, info: Dict[str, Any]) -> Optional[DialogueSession]:
        """更新已收集的信息（合并方式）"""
        db_session = self.get_session_by_id(db, session_id)
        if not db_session:
            return None
        current_info = db_session.collected_info if db_session.collected_info else {}
        current_info.update(info)
        db_session.collected_info = current_info  # type: ignore
        db.add(db_session)
        try:
            db.commit()
            db.refresh(db_session)
            return db_session
        except Exception as e:
            db.rollback()
            raise Exception(f"更新已收集信息失败: {str(e)}")

    def append_dialogue_history(self, db: Session, session_id: int, dialogue_item: Dict[str, Any]) -> Optional[DialogueSession]:
        """追加对话历史"""
        db_session = self.get_session_by_id(db, session_id)
        if not db_session:
            return None
        current_history = db_session.dialogue_history if db_session.dialogue_history else []
        current_history.append(dialogue_item)
        db_session.dialogue_history = current_history  # type: ignore
        db.add(db_session)
        try:
            db.commit()
            db.refresh(db_session)
            return db_session
        except Exception as e:
            db.rollback()
            raise Exception(f"追加对话历史失败: {str(e)}")

    def delete_session(self, db: Session, session_id: int) -> bool:
        """删除会话"""
        db_session = self.get_session_by_id(db, session_id)
        if not db_session:
            return False
        try:
            db.delete(db_session)
            db.commit()
            return True
        except Exception as e:
            db.rollback()
            raise Exception(f"删除会话失败: {str(e)}")
