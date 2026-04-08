# TaskFlow - 团队任务管理 SaaS

<div align="center">

**简洁高效的任务管理平台**

看板视图 | 团队协作 | 实时同步

[快速开始](#快速开始) | [功能特性](#功能特性)

</div>

---

## 功能特性

### 核心功能
- 📋 **看板视图** - 拖拽式任务管理，直观高效
- 👥 **团队协作** - 多工作区、多项目、多成员
- ⚡ **实时同步** - WebSocket 推送，多人实时协作
- 🏷️ **标签系统** - 自定义标签颜色，快速分类
- 📅 **日程管理** - 截止日期提醒，日历视图
- 💬 **评论讨论** - 任务内评论，@提及通知
- 📎 **附件上传** - 支持图片、文档附件
- 🔔 **通知系统** - 站内通知 + 邮件提醒

### 数据模型
```
Workspace (工作区)
├── Project (项目)
│   ├── Board (看板)
│   │   ├── Column (列)
│   │   │   └── Task (任务卡片)
│   │   │       ├── Comment (评论)
│   │   │       ├── Attachment (附件)
│   │   │       └── Label (标签)
│   │   └── ...
│   └── Member (成员)
└── ...
```

## 技术架构

```
├── backend/           # FastAPI 后端
│   ├── api/          # REST API + WebSocket
│   ├── models/       # SQLAlchemy 模型
│   ├── services/     # 业务逻辑
│   └── core/         # 配置、数据库、安全
├── frontend/          # React 前端
│   ├── components/   # UI 组件
│   ├── pages/        # 页面
│   └── hooks/        # WebSocket Hooks
└── docs/             # API 文档
```

## 快速开始

### 环境要求
- Python 3.11+
- Node.js 18+
- PostgreSQL 15+

### 后端启动

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
# 配置数据库连接
python main.py
```

### 前端启动

```bash
cd frontend
npm install
npm run dev
```

### Docker 部署

```bash
docker-compose up -d
```

## API 端点

| 模块 | 端点 | 说明 |
|------|------|------|
| 认证 | POST /api/auth/login | 用户登录 |
| 认证 | POST /api/auth/register | 用户注册 |
| 工作区 | GET /api/workspaces | 获取工作区列表 |
| 工作区 | POST /api/workspaces | 创建工作区 |
| 项目 | GET /api/projects | 获取项目列表 |
| 看板 | GET /api/boards/{id} | 获取看板详情 |
| 任务 | POST /api/tasks | 创建任务 |
| 任务 | PUT /api/tasks/{id}/move | 移动任务 |
| WebSocket | WS /ws/board/{id} | 看板实时同步 |

## 定价方案

| 免费版 | Pro ¥29/月 | 企业版 ¥99/月 |
|--------|-----------|--------------|
| 3 个项目 | 无限项目 | 无限项目 |
| 5 个成员 | 50 个成员 | 无限成员 |
| 100MB 存储 | 10GB 存储 | 100GB 存储 |
| 基础支持 | 优先支持 | 专属客服 |

## License

MIT
