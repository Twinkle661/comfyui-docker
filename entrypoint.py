"""建好数据目录，写好 Manager 在容器里必需的两项配置，然后启动 ComfyUI。"""

import configparser
import os
import sys
from pathlib import Path

DATA = Path(os.environ.get("COMFYUI_DATA", "/data"))
MAIN = os.environ.get("COMFYUI_MAIN", "/app/ComfyUI/main.py")

# 每次启动都会写回这两项，其他设置不动
REQUIRED = {
    # 容器必须监听 0.0.0.0，Manager 会当成暴露在公网，拒绝安装部分节点
    "network_mode": "personal_cloud",
    # uv 会往系统目录装，普通用户没有权限；pip 才认 PIP_USER
    "use_uv": "False",
}


def prepare_directories():
    for name in ("models", "input", "output", "custom_nodes", "user", "home"):
        path = DATA / name
        path.mkdir(exist_ok=True)
        if not os.access(path, os.W_OK):
            sys.exit(
                f"{path} 不可写（当前用户 {os.getuid()}:{os.getgid()}）。"
                "请在宿主机上把 data/ 的所有者改成 compose 里 user 那一行的用户。"
            )


def configure_manager():
    path = DATA / "user/__manager/config.ini"
    config = configparser.ConfigParser(strict=False, interpolation=None)
    config.read(path)
    if not config.has_section("default"):
        config.add_section("default")
    config["default"].update(REQUIRED)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as file:
        config.write(file)


prepare_directories()
configure_manager()
os.execv(
    sys.executable,
    [sys.executable, MAIN, "--listen", "0.0.0.0", "--port", "8188",
     "--base-directory", str(DATA), "--enable-manager", *sys.argv[1:]],
)
