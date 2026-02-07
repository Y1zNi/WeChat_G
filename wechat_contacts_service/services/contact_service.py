"""
联系人信息服务层
"""

import logging
from typing import List, Dict, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy.exc import OperationalError

from ..models import ContactInfo

logger = logging.getLogger(__name__)


class ContactService:
    """联系人信息服务类"""
    
    @staticmethod
    def sync_contacts(
        db: Session,
        contacts_info: List[Dict],
        account_id: str,
        is_full_sync: bool = False
    ) -> Dict:
        """
        同步联系人信息（批量 Upsert，仅更新变化的数据 + 活跃状态同步）
        
        Returns:
            {
                "updated": int,
                "inserted": int,
                "skipped": int,
                "reset": int
            }
        """
        reset_count = 0
        
        # 全量同步：重置活跃状态
        if is_full_sync:
            reset_count = db.query(ContactInfo).filter(
                ContactInfo.account_id == account_id,
                ContactInfo.is_active == 1
            ).update(
                {"is_active": 0},
                synchronize_session=False
            )
            logger.info(f"🔄 预设离线完成: 将账号 {account_id} 的 {reset_count} 条活跃记录设置为 is_active=0")
        
        # 提取所有有效的wxid
        wxids = [c.get("wxid") for c in contacts_info if c.get("wxid")]
        
        if not wxids:
            if is_full_sync:
                db.commit()
                db.expunge_all()
                return {
                    "updated": 0,
                    "inserted": 0,
                    "skipped": 0,
                    "reset": reset_count
                }
            else:
                db.expunge_all()
                return {
                    "updated": 0,
                    "inserted": 0,
                    "skipped": 0,
                    "reset": 0
                }
        
        # 批量查询已存在的联系人
        existing_contacts = {
            c.wxid: c for c in db.query(ContactInfo).filter(
                ContactInfo.account_id == account_id,
                ContactInfo.wxid.in_(wxids)
            ).all()
        }
        
        # 收集需要更新和插入的记录
        to_update_list = []
        to_insert_list = []
        skipped_count = 0
        
        for contact_info in contacts_info:
            wxid = contact_info.get("wxid", "")
            if not wxid:
                continue
            
            existing_contact = existing_contacts.get(wxid)
            
            if existing_contact:
                # 更新逻辑
                update_dict = {"id": existing_contact.id}
                has_changes = False
                
                if "account_id" in contact_info:
                    logger.warning(f"检测到尝试更新 account_id，已忽略。wxid={wxid}, account_id={account_id}")
                
                # 字段更新检查
                if "remark_name" in contact_info:
                    remark_name = contact_info.get("remark_name", "")
                    if existing_contact.remark_name != remark_name:
                        update_dict["remark_name"] = remark_name
                        has_changes = True
                
                if "area" in contact_info:
                    area = contact_info.get("area")
                    if existing_contact.area != area:
                        update_dict["area"] = area
                        has_changes = True
                
                if "score" in contact_info:
                    score = contact_info.get("score")
                    if existing_contact.score != score:
                        update_dict["score"] = score
                        has_changes = True
                
                # is_active 处理
                if is_full_sync:
                    if existing_contact.is_active != 1:
                        update_dict["is_active"] = 1
                        has_changes = True
                else:
                    if "is_active" in contact_info:
                        is_active = contact_info.get("is_active")
                        if existing_contact.is_active != is_active:
                            update_dict["is_active"] = is_active
                            has_changes = True
                
                if has_changes:
                    to_update_list.append(update_dict)
                else:
                    skipped_count += 1
            else:
                # 插入逻辑
                to_insert_list.append({
                    "account_id": account_id,
                    "remark_name": contact_info.get("remark_name", ""),
                    "wxid": wxid,
                    "area": contact_info.get("area"),
                    "score": contact_info.get("score", 3),
                    "is_active": contact_info.get("is_active", 1)
                })
        
        # 批量操作
        if to_update_list:
            db.bulk_update_mappings(ContactInfo, to_update_list)
            logger.info(f"📝 批量更新 {len(to_update_list)} 条记录")
        
        if to_insert_list:
            db.bulk_insert_mappings(ContactInfo, to_insert_list)
            logger.info(f"➕ 批量插入 {len(to_insert_list)} 条记录")
        
        db.commit()
        db.expunge_all()
        
        return {
            "updated": len(to_update_list),
            "inserted": len(to_insert_list),
            "skipped": skipped_count,
            "reset": reset_count
        }
    
    @staticmethod
    def get_contacts(
        db: Session,
        account_id: str,
        wxid: Optional[str] = None,
        score: Optional[int] = None,
        is_active: Optional[int] = None,
        limit: int = 100,
        offset: int = 0
    ) -> Tuple[Dict, Optional[str]]:
        """
        获取联系人信息列表
        
        Returns:
            (result_dict, error_type)
            result_dict: 成功时返回数据，失败时返回错误信息
            error_type: 错误类型（NO_DATA_AT_ALL, FILTER_NO_MATCH, TABLE_NOT_FOUND, SYSTEM_ERROR）
        """
        try:
            # 检查表是否为空
            total_in_table = db.query(ContactInfo).filter(
                ContactInfo.account_id == account_id
            ).count()
            
            if total_in_table == 0:
                db.expunge_all()
                return {
                    "status": "error",
                    "error_type": "NO_DATA_AT_ALL"
                }, "NO_DATA_AT_ALL"
            
            # 构建查询
            query = db.query(ContactInfo).filter(
                ContactInfo.account_id == account_id
            )
            
            if wxid:
                query = query.filter(ContactInfo.wxid == wxid)
            if score is not None:
                query = query.filter(ContactInfo.score == score)
            if is_active is not None:
                query = query.filter(ContactInfo.is_active == is_active)
            
            has_filter = score is not None or is_active is not None
            total = query.count()
            
            # 检查过滤结果
            if has_filter and total == 0:
                db.expunge_all()
                return {
                    "status": "error",
                    "error_type": "FILTER_NO_MATCH"
                }, "FILTER_NO_MATCH"
            
            if wxid and total == 0:
                db.expunge_all()
                return {
                    "status": "error",
                    "error_type": "FILTER_NO_MATCH"
                }, "FILTER_NO_MATCH"
            
            # 分页查询
            if limit == 0 or limit == -1:
                contacts = query.offset(offset).all()
            else:
                contacts = query.offset(offset).limit(limit).all()
            
            # 转换为字典列表
            contacts_list = [
                {
                    "remark_name": c.remark_name,
                    "wxid": c.wxid,
                    "area": c.area,
                    "score": c.score,
                    "is_active": c.is_active,
                    "created_at": c.created_at.isoformat() if c.created_at else None,
                    "updated_at": c.updated_at.isoformat() if c.updated_at else None
                }
                for c in contacts
            ]
            
            db.expunge_all()
            
            return {
                "status": "success",
                "data": contacts_list,
                "total": total,
                "count": len(contacts_list),
                "offset": offset,
                "limit": limit if limit > 0 else "all"
            }, None
            
        except OperationalError as e:
            error_msg = str(e).lower()
            db.expunge_all()
            
            if 'no such table' in error_msg or "doesn't exist" in error_msg:
                return {
                    "status": "error",
                    "error_type": "TABLE_NOT_FOUND"
                }, "TABLE_NOT_FOUND"
            else:
                return {
                    "status": "error",
                    "error_type": "SYSTEM_ERROR",
                    "detail": str(e)
                }, "SYSTEM_ERROR"
        except Exception as e:
            db.expunge_all()
            return {
                "status": "error",
                "error_type": "SYSTEM_ERROR",
                "detail": str(e)
            }, "SYSTEM_ERROR"
    
    @staticmethod
    def get_contacts_scores(db: Session, account_id: str) -> Dict[str, int]:
        """
        极速查询联系人分数
        
        Returns:
            {wxid: score} 字典
        """
        contacts_tuples = db.query(ContactInfo.wxid, ContactInfo.score).filter(
            ContactInfo.account_id == account_id
        ).all()
        
        scores_dict = {
            wxid: score for wxid, score in contacts_tuples
        }
        
        db.expunge_all()
        
        return scores_dict

