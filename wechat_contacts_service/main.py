"""
微信联系人信息管理服务启动脚本

独立服务：提供联系人信息同步、查询和问候语任务管理功能
"""

import argparse
import logging
import sys
import os
import uvicorn

# 添加当前目录到 Python 路径，确保可以导入 server 模块
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """主函数"""
    # 先加载配置，获取默认值
    try:
        from .config import get_settings
    except ImportError:
        from config import get_settings
    
    settings = get_settings()
    
    parser = argparse.ArgumentParser(description='微信联系人信息管理服务')
    parser.add_argument('--port', type=int, default=settings.server_port, help=f'服务器端口（默认{settings.server_port}，可从config.yaml读取）')
    parser.add_argument('--host', type=str, default=settings.server_host, help=f'服务器地址（默认{settings.server_host}，可从config.yaml读取）')
    
    args = parser.parse_args()
    
    logger.info(f"启动微信联系人信息管理服务...")
    logger.info(f"监听地址: http://{args.host}:{args.port}")
    
    # 启动 FastAPI 应用
    try:
        # 导入 app 模块（支持相对导入和绝对导入）
        try:
            from .api import app
        except ImportError:
            from api import app
        
        # 启动应用
        uvicorn.run(
            app,
            host=args.host,
            port=args.port,
            log_level="info"
        )
    except KeyboardInterrupt:
        logger.info("收到中断信号，正在停止服务器...")
    except Exception as e:
        logger.error(f"服务器运行错误: {e}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()

