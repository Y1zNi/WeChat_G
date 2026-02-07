"""
应用配置
"""

import yaml
from pathlib import Path
from typing import Optional


class Settings:
    """应用配置类"""
    
    def __init__(self):
        # 加载配置文件
        config_path = Path(__file__).parent.parent / "config.yaml"
        config = {}
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
        
        # 数据库配置
        self.database_url: str = config.get('database', {}).get('url', 'sqlite:///./wechat_contacts_service.db')
        
        # 服务配置
        self.app_name: str = "微信联系人信息管理服务"
        self.app_version: str = "1.0.0"
        self.app_description: str = "提供联系人信息同步、查询和问候语任务管理功能"
        
        # 服务器配置（可从config.yaml读取，命令行参数优先）
        self.server_host: str = config.get('server', {}).get('host', '127.0.0.1')
        self.server_port: int = config.get('server', {}).get('port', 3001)
        
        # CORS配置
        self.cors_allow_origins: list = ["*"]
        self.cors_allow_credentials: bool = True
        self.cors_allow_methods: list = ["*"]
        self.cors_allow_headers: list = ["*"]


_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """获取配置实例（单例模式）"""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings

