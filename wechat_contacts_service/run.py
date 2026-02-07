"""
快速启动脚本

直接运行此文件启动服务
"""

if __name__ == '__main__':
    import sys
    import os
    
    # 添加当前目录到 Python 路径
    current_dir = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, current_dir)
    
    # 导入并运行main函数
    from main import main
    main()

