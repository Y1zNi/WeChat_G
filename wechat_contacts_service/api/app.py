"""
FastAPI应用主文件
"""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from ..config import get_settings
from ..database import init_db

# 配置日志
logger = logging.getLogger(__name__)

# 获取配置
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理（启动和关闭事件）"""
    # 启动事件
    logger.info("微信联系人信息管理服务启动中...")
    init_db()
    logger.info("微信联系人信息管理服务启动完成")
    
    yield  # 应用运行期间
    
    # 关闭事件
    logger.info("微信联系人信息管理服务关闭中...")


# 创建 FastAPI 应用
app = FastAPI(
    title=settings.app_name,
    description=settings.app_description,
    version=settings.app_version,
    lifespan=lifespan
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins,
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=settings.cors_allow_methods,
    allow_headers=settings.cors_allow_headers,
)

# 全局异常处理器
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc: RequestValidationError):
    """处理请求验证错误"""
    logger.error(f"请求验证失败: {exc.errors()}")
    return JSONResponse(
        status_code=400,
        content={
            "status": "error",
            "message": f"请求验证失败: {str(exc)}",
            "errors": exc.errors()
        }
    )

@app.exception_handler(Exception)
async def global_exception_handler(request, exc: Exception):
    """处理所有未捕获的异常"""
    logger.error(f"未处理的异常: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "message": f"内部错误: {str(exc)}"
        }
    )


# 导入路由（必须在app创建后导入）
from . import contacts, tasks

# 注册路由
app.include_router(contacts.router, prefix="/api/wechat", tags=["联系人信息"])
app.include_router(tasks.router, prefix="/api/tasks", tags=["问候语任务"])


# 根路径和健康检查
@app.get("/")
async def root():
    """根路径"""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running"
    }


@app.get("/api/health")
async def health_check():
    """健康检查"""
    return {
        "status": "ok",
        "service": "wechat-contacts-service"
    }

