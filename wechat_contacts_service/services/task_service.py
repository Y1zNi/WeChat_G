"""
问候语任务服务层
"""

import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session

from ..models import GreetingTask

logger = logging.getLogger(__name__)


class TaskService:
    """问候语任务服务类"""
    
    @staticmethod
    def init_tasks(
        db: Session,
        tasks: List[Dict[str, Any]],
        account_id: str
    ) -> Dict:
        """
        初始化问候语任务表
        
        Returns:
            {
                "created": int,
                "updated": int,
                "deleted": int,
                "skipped": int,
                "total": int
            }
        """
        if not account_id:
            raise ValueError("account_id 不能为空")
        
        # 如果任务列表为空，只清空 pending 任务
        if not tasks:
            deleted_count = db.query(GreetingTask).filter(
                GreetingTask.account_id == account_id,
                GreetingTask.status == "pending"
            ).delete(synchronize_session=False)
            db.commit()
            return {
                "created": 0,
                "updated": 0,
                "deleted": deleted_count,
                "skipped": 0,
                "total": 0
            }
        
        # 步骤1：清空该账号下所有 pending 任务
        deleted_count = db.query(GreetingTask).filter(
            GreetingTask.account_id == account_id,
            GreetingTask.status == "pending"
        ).delete(synchronize_session=False)
        
        # 步骤2：提取所有有效的 wxid，批量查询已存在的任务
        valid_wxids = []
        for task_data in tasks:
            wxid = task_data.get("wxid")
            if wxid:
                valid_wxids.append(wxid)
        
        existing_tasks_map = {}
        if valid_wxids:
            existing_tasks = db.query(GreetingTask).filter(
                GreetingTask.account_id == account_id,
                GreetingTask.wxid.in_(valid_wxids)
            ).all()
            for task in existing_tasks:
                existing_tasks_map[task.wxid] = task
        
        # 步骤3：分别处理更新和插入
        updated_count = 0
        created_count = 0
        skipped_count = 0
        tasks_to_insert = []
        
        for task_data in tasks:
            wxid = task_data.get("wxid")
            if not wxid:
                skipped_count += 1
                continue
            
            remark_name = task_data.get("remark_name", "")
            area = task_data.get("area", "")
            action = task_data.get("action", "send")
            msg = task_data.get("msg", "")
            
            # 验证 action 值
            if action not in ["send", "delete"]:
                action = "send"
            
            if wxid in existing_tasks_map:
                # 更新已存在的任务
                existing_task = existing_tasks_map[wxid]
                existing_task.status = "pending"
                existing_task.remark_name = remark_name
                existing_task.area = area
                existing_task.action = action
                existing_task.msg = msg
                updated_count += 1
            else:
                # 插入新任务
                tasks_to_insert.append({
                    "account_id": account_id,
                    "wxid": wxid,
                    "remark_name": remark_name,
                    "area": area,
                    "action": action,
                    "msg": msg,
                    "status": "pending"
                })
                created_count += 1
        
        # 步骤4：批量插入新任务
        if tasks_to_insert:
            db.bulk_insert_mappings(GreetingTask, tasks_to_insert)
        
        db.commit()
        
        return {
            "created": created_count,
            "updated": updated_count,
            "deleted": deleted_count,
            "skipped": skipped_count,
            "total": len(tasks)
        }
    
    @staticmethod
    def get_pending_tasks(db: Session, account_id: str) -> List[Dict]:
        """
        获取待完成任务列表
        
        Returns:
            任务列表
        """
        pending_tasks = db.query(GreetingTask).filter(
            GreetingTask.account_id == account_id,
            GreetingTask.status == "pending"
        ).order_by(GreetingTask.created_at.asc()).all()
        
        task_list = []
        for task in pending_tasks:
            task_list.append({
                "wxid": task.wxid,
                "remark_name": task.remark_name or "",
                "area": task.area or "",
                "action": task.action or "send",
                "msg": task.msg or "",
                "status": task.status,
                "id": task.id,
                "created_at": task.created_at.isoformat() if task.created_at else None
            })
        
        return task_list
    
    @staticmethod
    def update_task_status(
        db: Session,
        account_id: str,
        wxid: str,
        status: str
    ) -> Optional[Dict]:
        """
        更新任务状态
        
        Returns:
            更新后的任务信息，如果未找到则返回 None
        """
        if not account_id:
            raise ValueError("account_id 不能为空")
        
        status = status.lower()
        if status not in ["completed", "failed"]:
            raise ValueError(f"无效的状态值: {status}，必须是 'completed' 或 'failed'")
        
        # 查找任务（优先查找 pending 状态的任务）
        task = db.query(GreetingTask).filter(
            GreetingTask.account_id == account_id,
            GreetingTask.wxid == wxid,
            GreetingTask.status == "pending"
        ).first()
        
        if not task:
            # 如果没有 pending 任务，尝试查找任何状态的任务
            task = db.query(GreetingTask).filter(
                GreetingTask.account_id == account_id,
                GreetingTask.wxid == wxid
            ).order_by(GreetingTask.created_at.desc()).first()
        
        if not task:
            return None
        
        # 更新任务状态
        task.status = status
        db.commit()
        
        return {
            "task_id": task.id,
            "wxid": wxid,
            "new_status": status
        }

