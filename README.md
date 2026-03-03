# FileBox

简单、快速的文件分享服务。

## 功能特性

- **文件上传**: 支持拖拽上传、点击选择上传
- **分片上传**: 大文件自动分片上传（>5MB），支持断点续传
- **文件码下载**: 上传完成生成唯一文件码，通过文件码下载文件
- **实时进度**: 显示上传进度、速度、剩余时间
- **多种存储**: 支持本地存储、S3、WebDAV 等多种后端
- **后台管理**: SimpleUI 管理界面

## 技术栈

### 前端
- Vue 3
- Vite
- Axios

### 后端
- Django 6.0
- Django Ninja (API 框架)
- SQLite
- SimpleUI (后台管理)

## 项目结构

```
file_box/
├── frontend/           # 前端项目
│   ├── src/
│   │   ├── App.vue     # 主组件
│   │   ├── api.js      # API 接口
│   │   └── main.js
│   └── package.json
│
├── backend/            # 后端项目
│   ├── config/         # Django 配置
│   ├── files/          # 文件管理模块
│   │   ├── models.py   # 数据模型
│   │   ├── api.py      # API 接口
│   │   └── storage/    # 存储后端
│   ├── media/          # 媒体文件目录
│   └── manage.py
│
└── README.md
```

## 快速开始

### 环境要求
- Python >= 3.12
- Node.js >= 18
- pnpm (推荐)

### 后端启动

```bash
cd backend

# 安装依赖
uv sync

# 数据库迁移
uv run python manage.py migrate

# 创建管理员
uv run python manage.py createsuperuser

# 启动服务
uv run python manage.py runserver
```

后端服务运行在 http://localhost:8000

### 前端启动

```bash
cd frontend

# 安装依赖
pnpm install

# 启动开发服务
pnpm dev
```

前端服务运行在 http://localhost:5173

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/files/upload` | 上传文件 |
| POST | `/api/files/chunk/init` | 初始化分片上传 |
| POST | `/api/files/chunk/{upload_id}/part` | 上传分片 |
| POST | `/api/files/chunk/{upload_id}/complete` | 完成分片上传 |
| GET | `/api/files/{code}/download` | 下载文件 |
| GET | `/api/files/` | 文件列表（需登录） |
| DELETE | `/api/files/{code}` | 删除文件（需登录） |

## 存储配置

在 `backend/config/settings.py` 中配置存储后端：

```python
# 本地存储（默认）
FILE_STORAGE = {
    'BACKEND': 'local',
}

# S3 存储
FILE_STORAGE = {
    'BACKEND': 's3',
    'BUCKET_NAME': 'your-bucket',
    'ENDPOINT_URL': 'https://s3.amazonaws.com',
    'ACCESS_KEY': 'your-access-key',
    'SECRET_KEY': 'your-secret-key',
    'REGION': 'us-east-1',
}

# WebDAV 存储
FILE_STORAGE = {
    'BACKEND': 'webdav',
    'WEBDAV_URL': 'https://your-webdav-server',
    'USERNAME': 'your-username',
    'PASSWORD': 'your-password',
}
```

## 后台管理

访问 http://localhost:8000/admin 进入 SimpleUI 管理后台。

## License

MIT
