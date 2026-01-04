#!/bin/bash

# 智能记账系统启动脚本

echo "======================================"
echo "   智能记账系统 - 启动脚本"
echo "======================================"
echo ""

# 颜色定义
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# 检查Python环境
if ! command -v python3 &> /dev/null
then
    echo -e "${RED}错误: 未找到Python3，请先安装Python 3.9+${NC}"
    exit 1
fi

echo -e "${GREEN}✓ Python环境检查通过${NC}"

# 检查依赖
echo -e "${BLUE}正在检查依赖包...${NC}"
if ! python3 -c "import streamlit" 2>/dev/null; then
    echo -e "${RED}错误: 缺少必要的依赖包，请先运行: pip install -r requirements.txt${NC}"
    exit 1
fi
echo -e "${GREEN}✓ 依赖包检查通过${NC}"
echo ""

# 启动选项
echo "请选择启动方式："
echo "1) 启动后端服务 (FastAPI)"
echo "2) 启动前端界面 (Streamlit)"
echo "3) 同时启动前后端 (推荐)"
echo "4) 停止所有服务"
echo ""
read -p "请输入选项 [1-4]: " choice

case $choice in
    1)
        echo -e "${BLUE}正在启动后端服务...${NC}"
        echo "后端服务地址: http://localhost:8000"
        echo "API文档地址: http://localhost:8000/docs"
        echo ""
        python3 -m src.main
        ;;
    2)
        echo -e "${BLUE}正在启动前端界面...${NC}"
        echo "前端界面地址: http://localhost:8501"
        echo ""
        streamlit run app.py
        ;;
    3)
        echo -e "${BLUE}正在同时启动前后端服务...${NC}"
        echo ""
        
        # 创建日志目录
        mkdir -p logs
        
        # 启动后端（后台运行）
        echo -e "${GREEN}启动后端服务...${NC}"
        nohup python3 -m src.main > logs/backend.log 2>&1 &
        BACKEND_PID=$!
        echo "后端PID: $BACKEND_PID"
        
        # 等待后端启动
        sleep 5
        
        # 检查后端是否启动成功
        if curl -s http://localhost:8000/health > /dev/null 2>&1; then
            echo -e "${GREEN}✓ 后端服务启动成功${NC}"
        else
            echo -e "${RED}✗ 后端服务启动失败，请查看日志: logs/backend.log${NC}"
            kill $BACKEND_PID
            exit 1
        fi
        
        # 启动前端
        echo -e "${GREEN}启动前端界面...${NC}"
        echo ""
        echo "======================================"
        echo "   服务已启动！"
        echo "======================================"
        echo -e "${GREEN}后端服务: http://localhost:8000${NC}"
        echo -e "${GREEN}前端界面: http://localhost:8501${NC}"
        echo -e "${GREEN}API文档: http://localhost:8000/docs${NC}"
        echo "======================================"
        echo ""
        echo "按 Ctrl+C 停止所有服务"
        echo ""
        
        # 启动前端（前台运行）
        streamlit run app.py
        
        # 前端退出后，停止后端
        echo ""
        echo -e "${BLUE}正在停止后端服务...${NC}"
        kill $BACKEND_PID
        echo -e "${GREEN}✓ 后端服务已停止${NC}"
        ;;
    4)
        echo -e "${BLUE}正在停止所有服务...${NC}"
        
        # 停止FastAPI
        pkill -f "python3 -m src.main" 2>/dev/null
        if [ $? -eq 0 ]; then
            echo -e "${GREEN}✓ 后端服务已停止${NC}"
        else
            echo -e "${BLUE}  后端服务未运行${NC}"
        fi
        
        # 停止Streamlit
        pkill -f "streamlit run" 2>/dev/null
        if [ $? -eq 0 ]; then
            echo -e "${GREEN}✓ 前端服务已停止${NC}"
        else
            echo -e "${BLUE}  前端服务未运行${NC}"
        fi
        
        echo ""
        echo -e "${GREEN}所有服务已停止${NC}"
        ;;
    *)
        echo -e "${RED}无效的选项${NC}"
        exit 1
        ;;
esac
