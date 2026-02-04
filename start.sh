#!/bin/bash

# SRT字幕翻译工具启动脚本

echo "========================================="
echo "SRT字幕翻译工具启动脚本"
echo "========================================="

# 检查Python是否安装
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到Python3。请先安装Python 3.9或更高版本。"
    exit 1
fi

# 检查Python版本
PYTHON_VERSION=$(python3 --version | awk '{print $2}')
PYTHON_MAJOR=$(echo $PYTHON_VERSION | cut -d. -f1)
PYTHON_MINOR=$(echo $PYTHON_VERSION | cut -d. -f2)

if [ "$PYTHON_MAJOR" -lt 3 ] || ([ "$PYTHON_MAJOR" -eq 3 ] && [ "$PYTHON_MINOR" -lt 9 ]); then
    echo "错误: Python版本过低。请使用Python 3.9或更高版本。"
    echo "当前版本: $PYTHON_VERSION"
    exit 1
fi

echo "Python版本检查通过: $PYTHON_VERSION"

# 检查pip是否安装
if ! command -v pip3 &> /dev/null; then
    echo "错误: 未找到pip3。请先安装pip。"
    exit 1
fi

echo "pip检查通过"

# 检查Ollama是否安装
if ! command -v ollama &> /dev/null; then
    echo "警告: 未找到Ollama。请确保Ollama已安装并正在运行。"
    echo "请访问 https://ollama.ai 下载并安装Ollama，然后运行 'ollama pull deepseek-r1:8b' 下载模型。"
    read -p "是否继续？(y/n): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
else
    echo "Ollama检查通过"
    
    # 检查deepseek-r1:8b模型是否已下载
    if ! ollama list | grep -q "deepseek-r1:8b"; then
        echo "警告: 未找到deepseek-r1:8b模型。"
        read -p "是否下载deepseek-r1:8b模型？(y/n): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            echo "正在下载deepseek-r1:8b模型..."
            ollama pull deepseek-r1:8b
            if [ $? -ne 0 ]; then
                echo "错误: 模型下载失败。请手动运行 'ollama pull deepseek-r1:8b'。"
                exit 1
            fi
            echo "模型下载成功"
        else
            echo "请手动运行 'ollama pull deepseek-r1:8b' 下载模型。"
            exit 1
        fi
    else
        echo "deepseek-r1:8b模型检查通过"
    fi
fi

# 安装依赖
echo "正在安装Python依赖..."
pip3 install -r requirements.txt
if [ $? -ne 0 ]; then
    echo "错误: 依赖安装失败。"
    exit 1
fi
echo "依赖安装成功"

# 启动后端服务
echo "正在启动后端服务..."
nohup uvicorn src.presentation.api.main:app --host 0.0.0.0 --port 8000 > backend.log 2>&1 &
BACKEND_PID=$!

# 等待服务启动
echo "正在等待服务启动..."
sleep 5

# 检查服务是否启动成功
if ! ps -p $BACKEND_PID > /dev/null; then
    echo "错误: 后端服务启动失败。"
    echo "请查看 backend.log 获取详细错误信息。"
    exit 1
fi

echo "后端服务启动成功 (PID: $BACKEND_PID)"

# 打开前端页面
echo "========================================="
echo "SRT字幕翻译工具已启动！"
echo "========================================="
echo "后端API地址: http://localhost:8000"
echo "前端页面地址: http://localhost:8000/docs (API文档)"
echo "或直接打开 frontend/index.html 文件"
echo "========================================="
echo "提示: 要停止服务，请运行 'kill $BACKEND_PID'"
echo "========================================="

# 在默认浏览器中打开前端页面
if command -v xdg-open &> /dev/null; then
    xdg-open frontend/index.html
elif command -v open &> /dev/null; then
    open frontend/index.html
elif command -v start &> /dev/null; then
    start frontend/index.html
else
    echo "请手动打开 frontend/index.html 文件"
fi

# 保持脚本运行，显示日志
echo "正在显示后端日志 (按 Ctrl+C 退出但不停止服务):"
echo "========================================="
tail -f backend.log