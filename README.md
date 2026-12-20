# CloudTask - 简易云端任务管理系统

技术栈：Python Flask + SQLite + Gunicorn

## 本地运行
pip install -r requirements.txt
python app.py
访问 http://127.0.0.1:5000

## IaaS 生产运行
gunicorn -w 2 -b 0.0.0.0:8000 app:app

## PaaS 运行
平台自动读取 Procfile，或手动设置启动命令：
gunicorn app:app --bind 0.0.0.0:$PORT

## 健康检查
GET /health