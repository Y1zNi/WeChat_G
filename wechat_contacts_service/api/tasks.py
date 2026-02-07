"""
问候语任务API路由
"""

import logging
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas import GreetingTaskInitRequest, GreetingTaskUpdateRequest
from ..services import TaskService

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/init")
async def init_greeting_tasks(
    request: GreetingTaskInitRequest,
    db: Session = Depends(get_db)
):
    """初始化后端任务表（对应 Robot 关键字：初始化后端任务表）"""
    try:
        account_id = request.account_id
        
        if not account_id:
            return {
                "status": 0,
                "message": "account_id 不能为空",
                "data": None
            }
        
        logger.info(f"初始化问候语任务表，账号: {account_id}，任务数量: {len(request.tasks)}")
        
        result = TaskService.init_tasks(
            db=db,
            tasks=request.tasks,
            account_id=account_id
        )
        
        logger.info(f"问候语任务初始化完成: 清空 {result['deleted']} 个，更新 {result['updated']} 个，创建 {result['created']} 个，跳过 {result['skipped']} 个")
        
        return {
            "status": 1,
            "message": "任务初始化完成",
            "data": result
        }
    except Exception as e:
        db.rollback()
        logger.error(f"初始化问候语任务表异常: {e}", exc_info=True)
        return {
            "status": 0,
            "message": f"初始化任务表失败: {str(e)}",
            "data": None
        }


@router.get("/pending")
async def get_pending_greeting_tasks(
    account_id: str = Query(..., description="微信号ID"),
    db: Session = Depends(get_db)
):
    """从后端获取待完成任务列表（对应 Robot 关键字：从后端获取待完成任务列表）"""
    try:
        logger.info(f"获取待完成问候语任务列表，账号: {account_id}")
        
        task_list = TaskService.get_pending_tasks(db=db, account_id=account_id)
        
        logger.info(f"找到 {len(task_list)} 个待完成问候语任务")
        
        return {
            "status": 1,
            "message": "获取成功",
            "data": task_list
        }
    except Exception as e:
        logger.error(f"获取待完成问候语任务列表异常: {e}", exc_info=True)
        return {
            "status": 0,
            "message": f"获取待完成任务列表失败: {str(e)}",
            "data": []
        }


@router.post("/update")
async def update_greeting_task_status(
    request: GreetingTaskUpdateRequest,
    db: Session = Depends(get_db)
):
    """更新任务进度到后端（对应 Robot 关键字：更新任务进度到后端）"""
    try:
        account_id = request.account_id
        
        if not account_id:
            return {
                "status": 0,
                "message": "account_id 不能为空",
                "data": None
            }
        
        logger.info(f"更新问候语任务状态: account_id={account_id}, wxid={request.wxid}, status={request.status}")
        
        result = TaskService.update_task_status(
            db=db,
            account_id=account_id,
            wxid=request.wxid,
            status=request.status
        )
        
        if not result:
            logger.warning(f"未找到问候语任务: account_id={account_id}, wxid={request.wxid}")
            return {
                "status": 0,
                "message": f"未找到对应的任务: account_id={account_id}, wxid={request.wxid}",
                "data": None
            }
        
        logger.info(f"问候语任务状态更新成功: task_id={result['task_id']}, status={result['new_status']}")
        
        return {
            "status": 1,
            "message": f"任务状态已更新为 {result['new_status']}",
            "data": result
        }
    except ValueError as e:
        db.rollback()
        logger.error(f"更新问候语任务状态异常: {e}")
        return {
            "status": 0,
            "message": str(e),
            "data": None
        }
    except Exception as e:
        db.rollback()
        logger.error(f"更新问候语任务状态异常: {e}", exc_info=True)
        return {
            "status": 0,
            "message": f"更新任务状态失败: {str(e)}",
            "data": None
        }

