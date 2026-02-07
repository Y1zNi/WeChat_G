# 微信联系人信息管理服务

独立服务：提供联系人信息同步、查询和问候语任务管理功能

## 项目结构（分层架构）

```
wechat_contacts_service/
├── api/                    # API路由层（接口定义）
│   ├── __init__.py
│   ├── app.py             # FastAPI应用主文件
│   ├── contacts.py        # 联系人信息API路由
│   └── tasks.py           # 问候语任务API路由
│
├── services/               # 业务逻辑层（服务层）
│   ├── __init__.py
│   ├── contact_service.py # 联系人信息服务
│   └── task_service.py    # 问候语任务服务
│
├── models/                 # 数据模型层（数据库模型）
│   ├── __init__.py
│   ├── contact_info.py    # 联系人信息模型
│   └── greeting_task.py   # 问候语任务模型
│
├── database/              # 数据库层（连接和初始化）
│   ├── __init__.py
│   └── connection.py     # 数据库连接管理
│
├── schemas/               # 请求/响应模型层（Pydantic模型）
│   ├── __init__.py
│   ├── contact.py        # 联系人相关请求模型
│   └── task.py           # 任务相关请求模型
│
├── config/                # 配置层
│   ├── __init__.py
│   └── settings.py       # 应用配置
│
├── main.py               # 服务启动脚本
├── run.py                # 快速启动脚本
├── config.yaml           # 配置文件
├── requirements.txt      # Python依赖
└── README.md             # 说明文档
```

## 分层说明

### 1. API层 (`api/`)
- **职责**：定义HTTP接口路由，处理请求和响应
- **文件**：
  - `app.py`: FastAPI应用初始化、中间件配置、异常处理
  - `contacts.py`: 联系人信息相关的API路由
  - `tasks.py`: 问候语任务相关的API路由

### 2. 服务层 (`services/`)
- **职责**：业务逻辑处理，数据操作封装
- **文件**：
  - `contact_service.py`: 联系人信息的业务逻辑（同步、查询、分数查询）
  - `task_service.py`: 问候语任务的业务逻辑（初始化、查询、更新）

### 3. 模型层 (`models/`)
- **职责**：数据库ORM模型定义
- **文件**：
  - `contact_info.py`: ContactInfo模型
  - `greeting_task.py`: GreetingTask模型

### 4. 数据库层 (`database/`)
- **职责**：数据库连接、会话管理、初始化
- **文件**：
  - `connection.py`: 数据库引擎、会话工厂、初始化函数

### 5. 模式层 (`schemas/`)
- **职责**：请求/响应数据验证和序列化（Pydantic模型）
- **文件**：
  - `contact.py`: 联系人相关的请求模型
  - `task.py`: 任务相关的请求模型

### 6. 配置层 (`config/`)
- **职责**：应用配置管理
- **文件**：
  - `settings.py`: 配置类，从config.yaml加载配置

## 功能说明

本服务提供以下6个API接口：

### 联系人信息管理接口

1. **POST /api/wechat/sync_contacts** - 同步联系人信息
   - 支持RPA全量同步和用户手动评分两种模式
   - 批量Upsert操作，仅更新变化的数据
   - 支持活跃状态同步

2. **GET /api/wechat/contacts_info** - 获取联系人信息列表
   - 支持按账号隔离查询
   - 支持按wxid、score、is_active过滤
   - 支持分页查询

3. **GET /api/wechat/contacts_scores** - 极速查询联系人分数
   - 只返回wxid和score，毫秒级响应
   - 按账号隔离

### 问候语任务管理接口

4. **POST /api/tasks/init** - 初始化问候语任务表
   - 覆盖式初始化：先清空pending任务，再批量插入新任务
   - 支持更新已存在的任务

5. **GET /api/tasks/pending** - 获取待完成任务列表
   - 查询指定账号下所有pending状态的任务
   - 按创建时间升序排列

6. **POST /api/tasks/update** - 更新任务进度
   - 更新任务状态为completed或failed
   - 支持按account_id和wxid查找任务

## 安装和运行

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置数据库

编辑 `config.yaml` 文件，配置数据库连接：

```yaml
database:
  url: sqlite:///./wechat_contacts_service.db
```

### 3. 启动服务

```bash
# 方式1：使用run.py（最简单）
python run.py --port 3001

# 方式2：使用main.py（默认端口3001）
python main.py

# 方式3：作为模块运行
python -m wechat_contacts_service.main --port 3001
```

## API文档

启动服务后，访问以下地址查看API文档：

- Swagger UI: http://127.0.0.1:3001/docs
- ReDoc: http://127.0.0.1:3001/redoc

## 数据库

服务使用SQLite数据库（默认），数据库文件为 `wechat_contacts_service.db`。

数据库表结构：

- **contacts_info**: 联系人信息表
  - account_id: 账号ID（用于多账号隔离）
  - wxid: 微信ID
  - remark_name: 备注名
  - area: 地区
  - score: 分数（默认3）
  - is_active: 是否活跃（1=活跃，0=不活跃）

- **greeting_tasks**: 问候语任务表
  - account_id: 账号ID（用于数据隔离）
  - wxid: 好友的微信号ID
  - remark_name: 好友备注名
  - area: 地区
  - action: 动作类型（send/delete）
  - msg: 消息内容
  - status: 任务状态（pending/completed/failed）

## 代码特点

- **分层架构**：清晰的职责分离，易于维护和扩展
- **使用FastAPI框架**：支持异步操作，高性能
- **使用SQLAlchemy ORM**：进行数据库操作
- **支持批量操作**：提升性能
- **完善的错误处理**：统一的异常处理和日志记录
- **支持CORS跨域访问**：方便前端调用

## 注意事项

1. 所有接口都支持多账号隔离，必须提供 `account_id` 参数
2. 数据库会在服务启动时自动初始化
3. 服务使用独立的数据库，不会影响其他服务的数据
4. 代码采用分层架构，便于后续扩展和维护

## 开发说明

### 添加新功能

1. **添加新的API接口**：
   - 在 `api/` 目录下创建或修改路由文件
   - 在 `api/app.py` 中注册路由

2. **添加新的业务逻辑**：
   - 在 `services/` 目录下创建或修改服务文件
   - 在API路由中调用服务层方法

3. **添加新的数据模型**：
   - 在 `models/` 目录下创建模型文件
   - 在 `database/connection.py` 中确保模型被导入

4. **添加新的请求模型**：
   - 在 `schemas/` 目录下创建Pydantic模型文件

### 代码规范

- API层只负责请求处理和响应返回
- 业务逻辑全部放在服务层
- 数据库操作通过ORM模型进行
- 使用Pydantic模型进行数据验证
- 统一的错误处理和日志记录
