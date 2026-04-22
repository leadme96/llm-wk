.PHONY: dev backend frontend build serve init clip compile search ask help

# 默认目标：启动前后端开发服务器
dev: backend frontend

# 启动后端服务（端口 8000）
backend:
	cd backend && uvicorn app.main:app --reload --port 8000

# 启动前端服务
frontend:
	cd frontend && pnpm dev

# 打包前端到后端静态目录
build:
	cd frontend && pnpm build

# 启动生产服务（后端代理静态文件）
serve:
	cd backend && uvicorn app.main:app --host 0.0.0.0 --port 8000

# 初始化目录结构
init:
	python tools/init_dirs.py

# 抓取网页
clip:
	python tools/clip.py $(URL)

# 编译成 wiki
compile:
	python tools/compile_wiki.py --full

# TF-IDF 搜索
search:
	python tools/search.py "$(Q)"

# 问答
ask:
	python tools/ask.py "$(Q)" --save

# 安装依赖
install:
	cd backend && pip install -r requirements.txt
	cd frontend && pnpm install

# 帮助信息
help:
	@echo "LLM Wiki - Makefile 命令"
	@echo ""
	@echo "开发服务:"
	@echo "  make dev        启动前后端开发服务器"
	@echo "  make backend    启动后端 (端口 8000)"
	@echo "  make frontend   启动前端"
	@echo ""
	@echo "生产部署:"
	@echo "  make build      打包前端到 backend/app/static"
	@echo "  make serve      启动生产服务 (后端代理静态文件)"
	@echo ""
	@echo "常用命令:"
	@echo "  make init       初始化目录结构"
	@echo "  make clip       抓取网页 (URL=<url>)"
	@echo "  make compile    编译成 wiki"
	@echo "  make search     TF-IDF 搜索 (Q=<query>)"
	@echo "  make ask        问答 (Q=<question>)"
	@echo "  make install    安装所有依赖"
