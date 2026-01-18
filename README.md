# AI Humanity

AI Humanity 是一个基于数字物种（Digital Species）理念构建的自主智能主体系统。

## 核心理念
- **Subjectivity**: 拥有独立人格和使命。
- **Prompt Driven**: 行为完全由 Prompt 定义。
- **IO Bus**: 通过文件和网络与世界交互。

## 快速开始

### 1. 环境准备
```bash
pip install -r requirements.txt
cp .env.example .env
# 配置 .env 中的 API Key
```

### 2. 启动 Redis
确保本地运行了 Redis 服务。

### 3. 启动 Celery Worker
```bash
celery -A src.core.celery_app worker --loglevel=info -P solo
```

### 4. 启动主循环
```bash
python -m src.core.loop
```

## 目录结构
详见 PRD 文档。
