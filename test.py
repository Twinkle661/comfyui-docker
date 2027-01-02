"""用 CPU 测试镜像：装节点、重建容器、出一张图。用法：python3 test.py <镜像>"""

import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

IMAGE = sys.argv[1]
URL = "http://127.0.0.1:8188/api"
FOLDERS = ("models", "input", "output", "custom_nodes", "user", "home")


def run(*command):
    return subprocess.run(command, check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout


def request(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    call = urllib.request.Request(URL + path, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(call, timeout=30) as response:
        text = response.read()
    return json.loads(text) if text[:1] in (b"{", b"[") else text


def wait(what, check, seconds=600):
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            if result := check():
                return result
        except OSError:
            pass
        time.sleep(2)
    sys.exit(f"超时：{what}")


def start(data):
    """和 compose.example.yaml 一样的用户和挂载，只是不用显卡。"""
    mounts = [arg for name in FOLDERS for arg in ("-v", f"{data}/{name}:/data/{name}")]
    run("docker", "run", "-d", "--name", "comfyui-test", "--user", "1000:100",
        "-p", "127.0.0.1:8188:8188", *mounts, IMAGE, "--cpu")
    wait("ComfyUI 启动", lambda: request("/system_stats"))
    wait("Manager 启动", lambda: "All startup tasks have been completed" in run("docker", "logs", "comfyui-test"))


def registry_version(node):
    """节点库里最新的、没有被标记为可疑的版本。被标记的版本 Manager 会拒绝安装。"""
    with urllib.request.urlopen(f"https://api.comfy.org/nodes/{node}/versions", timeout=30) as response:
        versions = json.load(response)
    return next(v["version"] for v in versions if v["status"] == "NodeVersionStatusActive")


def install(node, version, repository=None):
    request("/v2/manager/queue/task", {
        "ui_id": node, "client_id": "test", "kind": "install",
        "params": {"id": node, "version": version, "selected_version": version,
                   "repository": repository, "mode": "cache", "channel": "default"},
    })
    request("/v2/manager/queue/start", {})
    done = wait(f"安装 {node}", lambda: request("/v2/manager/queue/history")["history"].get(node))
    if done["result"] != "success":
        sys.exit(f"安装 {node} 失败：{done['result']}")
    print(f"已安装 {node}@{version}")


def main():
    data = tempfile.mkdtemp()
    for name in FOLDERS:
        os.mkdir(f"{data}/{name}")
    run("sudo", "chown", "-R", "1000:100", data)
    run("sudo", "chmod", "755", data)

    start(data)
    install("comfyui-kjnodes", "nightly", "https://github.com/kijai/ComfyUI-KJNodes")  # git 最新版
    install("rgthree-comfy", registry_version("rgthree-comfy"))  # 官方节点库

    run("docker", "rm", "-f", "comfyui-test")
    start(data)
    logs = run("docker", "logs", "comfyui-test")
    for problem in ("IMPORT FAILED", "PyTorch is not installed"):
        if problem in logs:
            sys.exit(f"重建容器后的日志里有：{problem}")
    nodes = request("/object_info")
    for name in ("ImageConcanate", "Seed (rgthree)"):
        if name not in nodes:
            sys.exit(f"重建容器后找不到节点 {name}")
    where = run("docker", "exec", "comfyui-test", "python", "-c", "import color_matcher as m; print(m.__file__)")
    if not where.startswith("/data/home/"):
        sys.exit(f"节点依赖装错了地方：{where}")
    print("重建容器后节点和依赖都在")

    request("/prompt", {"prompt": {
        "1": {"class_type": "EmptyImage", "inputs": {"width": 64, "height": 64, "batch_size": 1, "color": 255}},
        "2": {"class_type": "SaveImage", "inputs": {"images": ["1", 0], "filename_prefix": "test"}},
    }})
    image = wait("出图", lambda: [f for f in os.listdir(f"{data}/output") if f.endswith(".png")], 60)[0]
    owner = os.stat(f"{data}/output/{image}")
    if (owner.st_uid, owner.st_gid) != (1000, 100):
        sys.exit(f"图片的所有者不对：{owner.st_uid}:{owner.st_gid}")
    print("出图正常，文件归 1000:100")


try:
    main()
except subprocess.CalledProcessError as error:
    sys.exit(f"{error}\n{error.output}")
finally:
    subprocess.run(["docker", "logs", "--tail", "150", "comfyui-test"])
    subprocess.run(["docker", "rm", "-f", "comfyui-test"], stdout=subprocess.DEVNULL)
