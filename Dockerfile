FROM python:3.13-slim

# git: Manager 用它下载节点；libgl1 / libglib2.0: 很多节点依赖的 OpenCV 要用
RUN apt-get update \
    && apt-get install -y --no-install-recommends git libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

ENV PIP_NO_CACHE_DIR=1 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

# 最新稳定版 PyTorch，PyPI 上的 Linux 版自带 CUDA 支持
RUN pip install torch torchvision torchaudio \
    && pip freeze | grep -E '^(torch|torchvision|torchaudio)==' > /etc/pip-constraints.txt

# ComfyUI 的版本号，由 CI 传入
ARG COMFYUI_VERSION
RUN git clone --depth 1 --branch "${COMFYUI_VERSION:?}" https://github.com/Comfy-Org/ComfyUI /app/ComfyUI \
    && pip install -r /app/ComfyUI/requirements.txt -r /app/ComfyUI/manager_requirements.txt

# 节点的 Python 依赖装进 /data/home，并且不许它们换掉镜像里的 PyTorch。
# 不能用 PIP_USER：它也影响 pip list，Manager 会以为镜像里没装 PyTorch
RUN printf '[install]\nuser = true\nconstraint = /etc/pip-constraints.txt\n' > /etc/pip.conf

COPY entrypoint.py /app/entrypoint.py

# 平时以普通用户运行，只有 /data 可写
RUN useradd --uid 1000 --gid 100 --home-dir /data/home --no-create-home comfyui \
    && install -d -o 1000 -g 100 /data
USER 1000:100
WORKDIR /data

ENV HOME=/data/home \
    PATH=/data/home/.local/bin:$PATH

EXPOSE 8188
ENTRYPOINT ["python", "/app/entrypoint.py"]
