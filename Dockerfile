# 基底系統：鎖定官方 Python 3.12 Slim 鏡像
FROM python:3.12-slim

# 核心工具鏈：安裝系統工具 unzip，並使用 pip 安裝 uv
RUN apt-get update && apt-get install -y --no-install-recommends unzip \
 && apt-get clean && rm -rf /var/lib/apt/lists/* \
 && pip install uv==0.4.7

# 工作空間設定
WORKDIR /app

# 依賴安裝：複製清單後利用 Docker 層快取
COPY requirements.txt .
RUN uv pip install -r requirements.txt --system

# 複製源碼
COPY . .

# 預設指令
CMD ["make", "-j8"]