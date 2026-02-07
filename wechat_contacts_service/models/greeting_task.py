"""
问候语任务模型
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, UniqueConstraint
from sqlalchemy.sql import func

from ..database import Base


class GreetingTask(Base):
    """微信问候语任务模型"""
    __tablename__ = "greeting_tasks"
    
    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(String(255), nullable=False, index=True)  # 当前登录的微信号ID，用于数据隔离
    remark_name = Column(String(255), nullable=True)  # 好友备注名
    wxid = Column(String(255), nullable=False, index=True)  # 好友的微信号ID
    area = Column(String(255), nullable=True)  # 地区（可选）
    action = Column(String(50), nullable=False, default="send")  # 动作类型：send/delete，默认send
    msg = Column(Text, nullable=True)  # 要发送的消息内容
    status = Column(String(50), default="pending", index=True)  # 状态：pending/completed/failed，默认为pending
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())  # 自动更新时间
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)  # 创建时间
    
    # 唯一性约束：account_id + wxid 建立联合唯一索引，确保同一个微信号对同一个好友在同一批任务中不重复
    __table_args__ = (
        UniqueConstraint('account_id', 'wxid', name='uq_greeting_task_account_wxid'),
    )

