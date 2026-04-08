"""
TaskFlow - 团队任务管理 SaaS 后端
FastAPI + SQLAlchemy + WebSocket
"""
from fastapi import FastAPI, HTTPException, Depends, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, date
from enum import Enum
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Date, Text, Boolean, ForeignKey, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship, Session
import json
import asyncio
from collections import defaultdict

# 配置
DATABASE_URL = "sqlite:///./taskflow.db"

# 数据库
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# ============ 数据模型 ============

class User(Base):
    """用户"""
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String(100), unique=True, nullable=False, index=True)
    name = Column(String(50), nullable=False)
    password_hash = Column(String(255))
    avatar = Column(String(500))
    created_at = Column(DateTime, default=datetime.utcnow)
    
    workspaces = relationship("WorkspaceMember", back_populates="user")
    tasks = relationship("Task", back_populates="assignee")

class Workspace(Base):
    """工作区"""
    __tablename__ = "workspaces"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    description = Column(Text)
    owner_id = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    
    members = relationship("WorkspaceMember", back_populates="workspace")
    projects = relationship("Project", back_populates="workspace")

class WorkspaceMember(Base):
    """工作区成员"""
    __tablename__ = "workspace_members"
    id = Column(Integer, primary_key=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"))
    user_id = Column(Integer, ForeignKey("users.id"))
    role = Column(String(20), default="member")  # owner/admin/member
    
    workspace = relationship("Workspace", back_populates="members")
    user = relationship("User", back_populates="workspaces")

class Project(Base):
    """项目"""
    __tablename__ = "projects"
    id = Column(Integer, primary_key=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"))
    name = Column(String(100), nullable=False)
    description = Column(Text)
    color = Column(String(7), default="#3B82F6")
    is_archived = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    workspace = relationship("Workspace", back_populates="projects")
    boards = relationship("Board", back_populates="project")

class Board(Base):
    """看板"""
    __tablename__ = "boards"
    id = Column(Integer, primary_key=True)
    project_id = Column(Integer, ForeignKey("projects.id"))
    name = Column(String(100), nullable=False)
    position = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    project = relationship("Project", back_populates="boards")
    columns = relationship("Column", back_populates="board")

class Column(Base):
    """列（待办/进行中/已完成）"""
    __tablename__ = "columns"
    id = Column(Integer, primary_key=True)
    board_id = Column(Integer, ForeignKey("boards.id"))
    name = Column(String(50), nullable=False)
    color = Column(String(7), default="#6B7280")
    position = Column(Integer, default=0)
    limit = Column(Integer)  # WIP 限制
    
    board = relationship("Board", back_populates="columns")
    tasks = relationship("Task", back_populates="column", order_by="Task.position")

class Task(Base):
    """任务卡片"""
    __tablename__ = "tasks"
    id = Column(Integer, primary_key=True)
    column_id = Column(Integer, ForeignKey("columns.id"))
    title = Column(String(200), nullable=False)
    description = Column(Text)
    assignee_id = Column(Integer, ForeignKey("users.id"))
    priority = Column(String(10), default="medium")  # low/medium/high/urgent
    due_date = Column(Date)
    position = Column(Integer, default=0)
    labels = Column(JSON, default=list)
    is_completed = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    column = relationship("Column", back_populates="tasks")
    assignee = relationship("User", back_populates="tasks")
    comments = relationship("Comment", back_populates="task")
    attachments = relationship("Attachment", back_populates="task")

class Comment(Base):
    """评论"""
    __tablename__ = "comments"
    id = Column(Integer, primary_key=True)
    task_id = Column(Integer, ForeignKey("tasks.id"))
    user_id = Column(Integer, ForeignKey("users.id"))
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    task = relationship("Task", back_populates="comments")

class Attachment(Base):
    """附件"""
    __tablename__ = "attachments"
    id = Column(Integer, primary_key=True)
    task_id = Column(Integer, ForeignKey("tasks.id"))
    filename = Column(String(255), nullable=False)
    url = Column(String(500), nullable=False)
    size = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    task = relationship("Task", back_populates="attachments")

class Label(Base):
    """标签模板"""
    __tablename__ = "labels"
    id = Column(Integer, primary_key=True)
    name = Column(String(30), nullable=False)
    color = Column(String(7), default="#3B82F6")

# 创建表
Base.metadata.create_all(bind=engine)

# ============ Pydantic 模型 ============

class TaskCreate(BaseModel):
    column_id: int
    title: str
    description: Optional[str] = None
    assignee_id: Optional[int] = None
    priority: Optional[str] = "medium"
    due_date: Optional[date] = None
    labels: Optional[List[Dict[str, str]]] = None

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    assignee_id: Optional[int] = None
    priority: Optional[str] = None
    due_date: Optional[date] = None
    labels: Optional[List[Dict[str, str]]] = None
    is_completed: Optional[bool] = None

class TaskMove(BaseModel):
    column_id: int
    position: int

class TaskResponse(BaseModel):
    id: int
    column_id: int
    title: str
    description: Optional[str]
    assignee_id: Optional[int]
    assignee_name: Optional[str] = None
    priority: str
    due_date: Optional[date]
    position: int
    labels: List[Dict[str, str]] = []
    is_completed: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

class ColumnCreate(BaseModel):
    board_id: int
    name: str
    color: Optional[str] = "#6B7280"

class ColumnResponse(BaseModel):
    id: int
    board_id: int
    name: str
    color: str
    position: int
    limit: Optional[int]
    tasks: List[TaskResponse] = []
    
    class Config:
        from_attributes = True

class BoardResponse(BaseModel):
    id: int
    project_id: int
    name: str
    columns: List[ColumnResponse]
    
    class Config:
        from_attributes = True

class CommentCreate(BaseModel):
    content: str

class CommentResponse(BaseModel):
    id: int
    task_id: int
    user_id: int
    user_name: Optional[str]
    content: str
    created_at: datetime
    
    class Config:
        from_attributes = True

class UserResponse(BaseModel):
    id: int
    email: str
    name: str
    avatar: Optional[str]
    
    class Config:
        from_attributes = True

class ProjectCreate(BaseModel):
    workspace_id: int
    name: str
    description: Optional[str] = None
    color: Optional[str] = "#3B82F6"

class ProjectResponse(BaseModel):
    id: int
    workspace_id: int
    name: str
    description: Optional[str]
    color: str
    boards_count: int = 0
    
    class Config:
        from_attributes = True

class WorkspaceCreate(BaseModel):
    name: str
    description: Optional[str] = None

class WorkspaceResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    members_count: int = 0
    projects_count: int = 0
    
    class Config:
        from_attributes = True

# ============ FastAPI 应用 ============

app = FastAPI(title="TaskFlow", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ============ WebSocket 连接管理 ============

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[int, List[WebSocket]] = defaultdict(list)
    
    async def connect(self, websocket: WebSocket, board_id: int):
        await websocket.accept()
        self.active_connections[board_id].append(websocket)
    
    def disconnect(self, websocket: WebSocket, board_id: int):
        if websocket in self.active_connections[board_id]:
            self.active_connections[board_id].remove(websocket)
    
    async def broadcast(self, board_id: int, message: dict):
        for connection in self.active_connections[board_id]:
            try:
                await connection.send_json(message)
            except:
                pass

manager = ConnectionManager()

@app.websocket("/ws/board/{board_id}")
async def websocket_endpoint(websocket: WebSocket, board_id: int):
    await manager.connect(websocket, board_id)
    try:
        while True:
            data = await websocket.receive_text()
            # 广播给同一看板的所有连接
            await manager.broadcast(board_id, json.loads(data))
    except WebSocketDisconnect:
        manager.disconnect(websocket, board_id)

# ============ API 端点 ============

@app.get("/")
async def root():
    return {"message": "TaskFlow API", "docs": "/docs"}

# --- 用户 ---

@app.post("/api/users", response_model=UserResponse)
async def create_user(email: str, name: str, db: Session = Depends(get_db)):
    user = User(email=email, name=name)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

@app.get("/api/users/{id}", response_model=UserResponse)
async def get_user(id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == id).first()
    if not user:
        raise HTTPException(404, "用户不存在")
    return user

# --- 工作区 ---

@app.post("/api/workspaces", response_model=WorkspaceResponse)
async def create_workspace(data: WorkspaceCreate, owner_id: int = 1, db: Session = Depends(get_db)):
    workspace = Workspace(name=data.name, description=data.description, owner_id=owner_id)
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    
    # 添加所有者为成员
    member = WorkspaceMember(workspace_id=workspace.id, user_id=owner_id, role="owner")
    db.add(member)
    db.commit()
    
    return workspace

@app.get("/api/workspaces", response_model=List[WorkspaceResponse])
async def list_workspaces(user_id: int = 1, db: Session = Depends(get_db)):
    workspaces = db.query(Workspace).join(WorkspaceMember).filter(
        WorkspaceMember.user_id == user_id
    ).all()
    
    result = []
    for ws in workspaces:
        ws_dict = {
            "id": ws.id,
            "name": ws.name,
            "description": ws.description,
            "members_count": len(ws.members),
            "projects_count": len(ws.projects)
        }
        result.append(ws_dict)
    return result

# --- 项目 ---

@app.post("/api/projects", response_model=ProjectResponse)
async def create_project(data: ProjectCreate, db: Session = Depends(get_db)):
    project = Project(**data.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    
    # 创建默认看板
    board = Board(project_id=project.id, name="主看板")
    db.add(board)
    db.commit()
    db.refresh(board)
    
    # 创建默认列
    default_columns = [
        {"name": "待办", "color": "#6B7280"},
        {"name": "进行中", "color": "#3B82F6"},
        {"name": "审核中", "color": "#F59E0B"},
        {"name": "已完成", "color": "#10B981"}
    ]
    for i, col in enumerate(default_columns):
        column = Column(board_id=board.id, name=col["name"], color=col["color"], position=i)
        db.add(column)
    db.commit()
    
    return {**project.__dict__, "boards_count": 1}

@app.get("/api/projects", response_model=List[ProjectResponse])
async def list_projects(workspace_id: Optional[int] = None, db: Session = Depends(get_db)):
    query = db.query(Project).filter(Project.is_archived == False)
    if workspace_id:
        query = query.filter(Project.workspace_id == workspace_id)
    projects = query.all()
    
    result = []
    for p in projects:
        p_dict = {**p.__dict__, "boards_count": len(p.boards)}
        result.append(p_dict)
    return result

# --- 看板 ---

@app.get("/api/boards/{id}", response_model=BoardResponse)
async def get_board(id: int, db: Session = Depends(get_db)):
    board = db.query(Board).filter(Board.id == id).first()
    if not board:
        raise HTTPException(404, "看板不存在")
    
    # 构建响应，包含所有列和任务
    columns_data = []
    for col in sorted(board.columns, key=lambda x: x.position):
        tasks_data = []
        for task in sorted(col.tasks, key=lambda x: x.position):
            task_dict = {
                **task.__dict__,
                "assignee_name": task.assignee.name if task.assignee else None,
                "labels": task.labels or []
            }
            tasks_data.append(task_dict)
        
        col_dict = {**col.__dict__, "tasks": tasks_data}
        columns_data.append(col_dict)
    
    return {**board.__dict__, "columns": columns_data}

# --- 列 ---

@app.post("/api/columns", response_model=ColumnResponse)
async def create_column(data: ColumnCreate, db: Session = Depends(get_db)):
    # 获取最大 position
    max_pos = db.query(Column).filter(Column.board_id == data.board_id).count()
    column = Column(**data.model_dump(), position=max_pos)
    db.add(column)
    db.commit()
    db.refresh(column)
    return {**column.__dict__, "tasks": []}

@app.put("/api/columns/{id}")
async def update_column(id: int, name: Optional[str] = None, color: Optional[str] = None, db: Session = Depends(get_db)):
    column = db.query(Column).filter(Column.id == id).first()
    if not column:
        raise HTTPException(404, "列不存在")
    if name:
        column.name = name
    if color:
        column.color = color
    db.commit()
    return {"message": "更新成功"}

@app.delete("/api/columns/{id}")
async def delete_column(id: int, db: Session = Depends(get_db)):
    column = db.query(Column).filter(Column.id == id).first()
    if not column:
        raise HTTPException(404, "列不存在")
    db.delete(column)
    db.commit()
    return {"message": "删除成功"}

# --- 任务 ---

@app.post("/api/tasks", response_model=TaskResponse)
async def create_task(data: TaskCreate, db: Session = Depends(get_db)):
    # 获取最大 position
    max_pos = db.query(Task).filter(Task.column_id == data.column_id).count()
    task = Task(**data.model_dump(), position=max_pos)
    db.add(task)
    db.commit()
    db.refresh(task)
    
    # 广播更新
    await manager.broadcast(task.column.board_id, {
        "type": "task_created",
        "task": {**task.__dict__, "assignee_name": None}
    })
    
    return {**task.__dict__, "assignee_name": None}

@app.put("/api/tasks/{id}", response_model=TaskResponse)
async def update_task(id: int, data: TaskUpdate, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == id).first()
    if not task:
        raise HTTPException(404, "任务不存在")
    
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(task, key, value)
    task.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(task)
    
    # 广播更新
    board_id = task.column.board_id
    await manager.broadcast(board_id, {
        "type": "task_updated",
        "task": {**task.__dict__, "assignee_name": task.assignee.name if task.assignee else None}
    })
    
    return {**task.__dict__, "assignee_name": task.assignee.name if task.assignee else None}

@app.put("/api/tasks/{id}/move")
async def move_task(id: int, data: TaskMove, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == id).first()
    if not task:
        raise HTTPException(404, "任务不存在")
    
    old_column_id = task.column_id
    board_id = task.column.board_id
    
    # 更新列和位置
    task.column_id = data.column_id
    task.position = data.position
    task.updated_at = datetime.utcnow()
    
    # 重新排序同列其他任务
    same_column_tasks = db.query(Task).filter(
        Task.column_id == data.column_id,
        Task.id != id
    ).order_by(Task.position).all()
    
    for i, t in enumerate(same_column_tasks):
        if i >= data.position:
            t.position = i + 1
        else:
            t.position = i
    
    db.commit()
    
    # 广播更新
    await manager.broadcast(board_id, {
        "type": "task_moved",
        "task_id": id,
        "old_column_id": old_column_id,
        "new_column_id": data.column_id,
        "position": data.position
    })
    
    return {"message": "移动成功"}

@app.delete("/api/tasks/{id}")
async def delete_task(id: int, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == id).first()
    if not task:
        raise HTTPException(404, "任务不存在")
    
    board_id = task.column.board_id
    db.delete(task)
    db.commit()
    
    # 广播更新
    await manager.broadcast(board_id, {
        "type": "task_deleted",
        "task_id": id
    })
    
    return {"message": "删除成功"}

# --- 评论 ---

@app.post("/api/tasks/{task_id}/comments", response_model=CommentResponse)
async def create_comment(task_id: int, data: CommentCreate, user_id: int = 1, db: Session = Depends(get_db)):
    comment = Comment(task_id=task_id, user_id=user_id, content=data.content)
    db.add(comment)
    db.commit()
    db.refresh(comment)
    
    user = db.query(User).filter(User.id == user_id).first()
    
    # 广播更新
    task = db.query(Task).filter(Task.id == task_id).first()
    if task:
        await manager.broadcast(task.column.board_id, {
            "type": "comment_added",
            "comment": {**comment.__dict__, "user_name": user.name if user else None}
        })
    
    return {**comment.__dict__, "user_name": user.name if user else None}

@app.get("/api/tasks/{task_id}/comments", response_model=List[CommentResponse])
async def list_comments(task_id: int, db: Session = Depends(get_db)):
    comments = db.query(Comment).filter(Comment.task_id == task_id).all()
    
    result = []
    for c in comments:
        user = db.query(User).filter(User.id == c.user_id).first()
        result.append({**c.__dict__, "user_name": user.name if user else None})
    return result

# --- 统计 ---

@app.get("/api/stats")
async def get_stats(db: Session = Depends(get_db)):
    return {
        "total_users": db.query(User).count(),
        "total_workspaces": db.query(Workspace).count(),
        "total_projects": db.query(Project).filter(Project.is_archived == False).count(),
        "total_tasks": db.query(Task).count(),
        "completed_tasks": db.query(Task).filter(Task.is_completed == True).count(),
        "priority_breakdown": {
            "urgent": db.query(Task).filter(Task.priority == "urgent").count(),
            "high": db.query(Task).filter(Task.priority == "high").count(),
            "medium": db.query(Task).filter(Task.priority == "medium").count(),
            "low": db.query(Task).filter(Task.priority == "low").count(),
        }
    }

# --- 测试数据 ---

@app.post("/api/seed")
async def seed_test_data(db: Session = Depends(get_db)):
    # 创建测试用户
    users = []
    for name, email in [("张三", "zhang@example.com"), ("李四", "li@example.com"), ("王五", "wang@example.com")]:
        if not db.query(User).filter(User.email == email).first():
            user = User(email=email, name=name)
            db.add(user)
            users.append(user)
    db.commit()
    
    # 刷新以获取 ID
    for u in users:
        db.refresh(u)
    
    # 创建工作区
    if not db.query(Workspace).first():
        ws = Workspace(name="研发团队", description="产品研发工作区", owner_id=1)
        db.add(ws)
        db.commit()
        db.refresh(ws)
        
        # 创建项目
        project = Project(workspace_id=ws.id, name="TaskFlow 开发", description="任务管理平台开发", color="#3B82F6")
        db.add(project)
        db.commit()
        db.refresh(project)
        
        # 获取看板和列
        board = db.query(Board).filter(Board.project_id == project.id).first()
        if board:
            columns = db.query(Column).filter(Column.board_id == board.id).order_by(Column.position).all()
            
            # 添加测试任务
            test_tasks = [
                {"column_idx": 0, "title": "设计数据库架构", "priority": "high", "labels": [{"name": "设计", "color": "#8B5CF6"}]},
                {"column_idx": 0, "title": "实现用户认证模块", "priority": "medium"},
                {"column_idx": 1, "title": "开发看板拖拽功能", "priority": "high", "labels": [{"name": "前端", "color": "#10B981"}]},
                {"column_idx": 1, "title": "WebSocket 实时同步", "priority": "high"},
                {"column_idx": 2, "title": "编写 API 文档", "priority": "low", "assignee_id": users[0].id if users else None},
                {"column_idx": 3, "title": "项目初始化", "priority": "medium", "is_completed": True},
            ]
            
            for task_data in test_tasks:
                col_idx = task_data.pop("column_idx")
                if col_idx < len(columns):
                    task = Task(column_id=columns[col_idx].id, **task_data, position=0)
                    db.add(task)
            db.commit()
    
    return {"message": "测试数据已填充"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8020)
