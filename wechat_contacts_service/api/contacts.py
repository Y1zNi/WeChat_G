"""
联系人信息API路由
"""

import logging
from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional

from ..database import get_db
from ..schemas import ContactsInfoRequest
from ..services import ContactService

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/sync_contacts")
async def sync_contacts(
    request: ContactsInfoRequest,
    db: Session = Depends(get_db)
):
    """同步联系人信息（批量 Upsert，仅更新变化的数据 + 活跃状态同步）"""
    try:
        sync_type = "RPA全量同步" if request.is_full_sync else "用户手动评分"
        logger.info(f"收到联系人信息同步请求，账号: {request.account_id}，数量: {request.count}，类型: {sync_type}")
        
        result = ContactService.sync_contacts(
            db=db,
            contacts_info=request.contacts_info,
            account_id=request.account_id,
            is_full_sync=request.is_full_sync
        )
        
        logger.info(f"✅ 联系人信息同步完成 ({sync_type}):")
        if request.is_full_sync:
            logger.info(f"   状态重置: {result['reset']} 条")
        logger.info(f"   更新: {result['updated']} 条")
        logger.info(f"   新增: {result['inserted']} 条")
        logger.info(f"   跳过（无变化）: {result['skipped']} 条")
        
        return {
            "status": "success",
            "message": f"成功同步 {request.count} 个联系人信息",
            **result
        }
    except Exception as e:
        logger.error(f"同步联系人信息异常: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/contacts_info")
async def get_contacts_info(
    account_id: str = Query(..., description="账号ID（必需，用于多账号隔离）"),
    wxid: Optional[str] = Query(None, description="微信ID，可选，如果提供则只返回该联系人"),
    score: Optional[int] = Query(None, description="分数，可选，如果提供则只返回该分数的联系人"),
    is_active: Optional[int] = Query(None, description="是否活跃，可选，如果提供则只返回该状态的联系人（1=活跃，0=不活跃）"),
    limit: int = Query(100, description="返回数量限制，默认100。设置为0或-1时返回所有数据"),
    offset: int = Query(0, description="偏移量，默认0"),
    db: Session = Depends(get_db)
):
    """获取联系人信息列表（按账号隔离）"""
    result, error_type = ContactService.get_contacts(
        db=db,
        account_id=account_id,
        wxid=wxid,
        score=score,
        is_active=is_active,
        limit=limit,
        offset=offset
    )
    
    if error_type:
        logger.warning(f"获取联系人信息失败: {error_type}")
        return result
    
    logger.info(f"获取联系人信息: 账号={account_id}, 返回={result['count']}, score={score}, is_active={is_active}")
    return result


@router.get("/contacts_scores")
async def get_contacts_scores(
    account_id: str = Query(..., description="账号ID（必需，用于多账号隔离）"),
    db: Session = Depends(get_db)
):
    """极速查询联系人分数（只返回 wxid 和 score，毫秒级响应，按账号隔离）"""
    try:
        scores_dict = ContactService.get_contacts_scores(db=db, account_id=account_id)
        
        logger.info(f"极速查询联系人分数: 账号={account_id}, 返回 {len(scores_dict)} 条记录")
        
        return {
            "status": "success",
            "data": scores_dict,
            "count": len(scores_dict)
        }
    except Exception as e:
        logger.error(f"查询联系人分数异常: {e}")
        raise HTTPException(status_code=500, detail=str(e))

