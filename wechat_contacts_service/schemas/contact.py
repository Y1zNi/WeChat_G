"""
联系人相关请求/响应模型
"""

from pydantic import BaseModel
from typing import List, Dict, Optional


class ContactsInfoRequest(BaseModel):
    """联系人信息请求"""
    contacts_info: List[Dict[str, Optional[str]]]
    count: int
    account_id: str  # 账号ID（用于多账号隔离）
    is_full_sync: bool = False  # 是否为全量同步（RPA自动梳理=True，前端用户手动评分=False）

