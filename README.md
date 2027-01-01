# comfyui-docker

把官方 [ComfyUI](https://github.com/Comfy-Org/ComfyUI) 打包成 Docker 镜像，给 NVIDIA 显卡用。以普通用户运行，自带 ComfyUI-Manager。

## 使用

需要 NVIDIA 驱动和 NVIDIA Container Toolkit（CDI）。NixOS 上是 `hardware.nvidia-container-toolkit.enable = true;`。

```bash
cp compose.example.yaml compose.yaml
mkdir -p data/{models,input,output,custom_nodes,user,home}
docker compose up -d
```

镜像下载约 4.5 GB，解压后约 13 GB。

打开 <http://localhost:8188>。不用时 `docker compose down`，数据都在 `data/`。

文件夹要自己先建，否则 Docker 会建成 root 的，容器写不进去。用户不是 `1000:100` 的话，改 compose 里的 `user`，并让 `data/` 归这个用户。

## 数据

| 文件夹 | 内容 |
|---|---|
| `models` `input` `output` | 模型、输入图、生成的图 |
| `custom_nodes` | 节点的代码 |
| `home` | 节点的 Python 依赖，以及节点自动下载的模型 |
| `user` | 设置、工作流、Manager 配置 |

`custom_nodes` 和 `home` 要一起保留，少一个节点就用不了。

## 安装节点

在网页里用 Manager 装，装完重启：`docker compose restart`。

节点库标记为可疑的版本会被 Manager 拦下。确认信得过的话，可以换一个没被标记的版本，或者把节点 ID 加进 `data/user/__manager/nodepack-whitelist.list`。

不要把 ComfyUI-Manager 放进 `custom_nodes`，它已经在镜像里了，放进去的那份会被屏蔽。

每次启动时，`entrypoint.py` 会写回 Manager 的两项配置，否则在容器里装不了节点：

- `network_mode = personal_cloud`：容器必须监听 `0.0.0.0`，默认设置下 Manager 会拒绝安装部分节点。
- `use_uv = False`：uv 会往系统目录装，普通用户没有权限。

这放宽了 Manager 的安装限制，而 ComfyUI 本身没有登录保护，所以端口要保持 `127.0.0.1`。

## 更新

```bash
docker compose pull && docker compose up -d
```

每个镜像还有一个和 ComfyUI 版本号相同的标签。`latest` 有问题时，把 `image` 改成之前的版本号即可退回。

镜像换了 Python 大版本（比如 3.13 到 3.14）之后，节点依赖要在 Manager 里重装。

## 构建

`build.yaml` 在合并到 `main` 时构建，每周一也会检查 ComfyUI 有没有新的正式版。

发布前会先跑 `test.py`：用 Manager 装两个节点，重建容器，确认节点和依赖还在，再出一张图。没通过就不发布。测试用的是 CPU，显卡要在自己的机器上试。
