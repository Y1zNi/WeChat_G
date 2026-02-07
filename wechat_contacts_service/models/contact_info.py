"""
联系人信息模型
"""

from sqlalchemy import Column, Integer, String, DateTime, UniqueConstraint
from sqlalchemy.sql import func

from ..database import Base


class ContactInfo(Base):
    """联系人信息模型"""
    __tablename__ = "contacts_info"
    
    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String(255), nullable=False, index=True)  # 账号ID（用于多账号隔离）
    remark_name = Column(String(255), nullable=False, index=True)  # 备注名
    wxid = Column(String(255), nullable=False, index=True)  # 微信ID（移除unique，因为不同账号可能有相同的wxid）
    area = Column(String(255))  # 地区（可选）
    score = Column(Integer, default=3, index=True)  # 分数，默认3
    is_active = Column(Integer, default=1, index=True)  # 是否活跃：1=活跃（在微信中），0=不活跃（已删除）
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # 复合唯一索引：同一账号下 wxid 唯一
    __table_args__ = (
        UniqueConstraint('account_id', 'wxid', name='uq_contactinfo_account_wxid'),
    )

