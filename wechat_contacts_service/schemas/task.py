"""
任务相关请求/响应模型
"""

from pydantic import BaseModel
from typing import List, Dict, Any, Optional


class GreetingTaskInitRequest(BaseModel):
    """初始化问候语任务请求模型"""
    tasks: List[Dict[str, Any]]  # 联系人任务列表，允许任意类型（字符串、整数等）
    count: Optional[int] = None  # 任务数量（可选，如果没有提供则从 tasks 长度计算）
    account_id: Optional[str] = None  # 微信号ID，用于数据隔离


class GreetingTaskUpdateRequest(BaseModel):
    """更新问候语任务进度请求模型"""
    wxid: str  # 好友的微信号ID
    status: str  # 任务状态：completed 或 failed
    account_id: Optional[str] = None  # 微信号ID，用于数据隔离

