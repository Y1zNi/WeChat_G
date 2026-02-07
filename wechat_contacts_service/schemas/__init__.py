"""
请求/响应模型模块
"""

from .contact import ContactsInfoRequest
from .task import GreetingTaskInitRequest, GreetingTaskUpdateRequest

__all__ = [
    'ContactsInfoRequest',
    'GreetingTaskInitRequest',
    'GreetingTaskUpdateRequest',
]

