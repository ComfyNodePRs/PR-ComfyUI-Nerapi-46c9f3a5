# ComfyUI-Nerapi

一个 ComfyUI 节点包，通过 [nerapi.com](https://nerapi.com/) 网关生图。包含两个独立节点：

- **Nerapi gpt-image-2** — 调用 gpt-image-2
- **Nerapi nano-banana** — 调用 nano-banana-pro

两个节点底层共用同一套异步调用逻辑（`nerapi_client.py`）。

## 安装

把整个 `ComfyUI-Nerapi` 文件夹放到 ComfyUI 的 `custom_nodes/` 目录，安装依赖后重启：

```bash
cd ComfyUI/custom_nodes/ComfyUI-Nerapi
pip install -r requirements.txt
```

## 使用

节点分类都在 **`Nerapi`** 下，搜索名字即可添加。输出 `image` 直接接 Preview / Save Image。

比例两个节点共用一套（按文档）：`auto、1:1、16:9、9:16、4:3、3:4、3:2、2:3、5:4、4:5、21:9`。

### Nerapi gpt-image-2

固定 1K 分辨率（非 vip 版本本身即 1K，无 imageSize 字段）。

- `api_key`：nerapi API key（必填）
- `prompt`：提示词（必填）
- `aspect_ratio`：比例，默认 `1:1`
- 可选：`image1`~`image8`（最多 8 张参考图，谁接了传谁）、`base_url`、`poll_interval`、`timeout`

### Nerapi nano-banana

- `api_key` / `prompt`：同上
- `model`：下拉选择 `nano-banana-pro` / `nano-banana-2`，默认 `nano-banana-pro`
- `aspect_ratio`：比例，默认 `1:1`。`1:4 / 4:1 / 1:8 / 8:1` **仅 `nano-banana-2` 支持**——前端会自动过滤：选 `nano-banana-pro` 时这四个比例不出现在下拉里，选 `nano-banana-2` 时才加回来（由 `web/nerapi.js` 实现）
- `image_size`：`1K` / `2K` / `4K`
- 可选：`image1`~`image8`（最多 8 张参考图，谁接了传谁）、`base_url`、`poll_interval`、`timeout`

## 工作原理

nerapi 图片接口是异步任务制，两个模型都走同一端点：

1. `POST /v1/api/generate` 提交，返回 `id`
2. 每隔几秒 `GET /v1/api/result?id=...` 轮询
3. `status = succeeded` 时从 `results[0].url` 下载图片并转成 ComfyUI 张量

## 参考图（图生图）走图床

`images` 数组**不接受 base64**，只接受公网可访问的图片 URL。所以接了 `image` 输入时，节点会自动走官方图床三步流程：

1. `POST /v1/api/upload-token` 拿一次性凭证（`token` / `key` / `url` / `downloadUrl`）
2. 把图片以 multipart 直传到返回的 `url`（表单字段 token / key / file）
3. 把返回的 `downloadUrl` 放进生图请求的 `images`

注意：图床上传**需账户余额大于 0**；`downloadUrl` 有效期约 6 小时、图床文件 1 天后清理，仅供「上传后立即生图」。若你已有公网图片链接，也可以直接改代码把 URL 放进 `images`。

## 发布到 ComfyUI Registry（让别人在管理器里搜到）

已备好 `pyproject.toml`（注册清单）和 `.github/workflows/publish.yml`（自动发布）。你需要手动做的：

1. 把这个文件夹推到一个**公开的 GitHub 仓库**。
2. 去 [registry.comfy.org](https://registry.comfy.org) 登录，创建一个 **Publisher**，拿到 Publisher ID 和一个 **API Key**。
3. 改 `pyproject.toml` 两处占位：
   - `[project.urls]` 的 `Repository` → 你的仓库地址
   - `[tool.comfy]` 的 `PublisherId` → 你的 Publisher ID
   - 顺便把 `.github/workflows/publish.yml` 里两处 `your-name` 换成你的 GitHub 用户名
4. 在 GitHub 仓库 Settings → Secrets and variables → Actions，新增一个密钥 **`REGISTRY_ACCESS_TOKEN`**，值填第 2 步的 API Key。
5. 每次改 `pyproject.toml` 的 `version` 再 push，Action 会自动发布到 Registry。也可以本地 `pip install comfy-cli` 后跑 `comfy node publish` 手动发。

发布后，用户在 ComfyUI-Manager 搜 `nerapi` / `banana` / `gpt-image` 就能找到并一键安装。

> `name = "comfyui-nerapi"` 在整个 Registry 必须唯一，若发布时提示重名，改个名字再发。

## 备注

各模型支持的 `aspect_ratio` / `image_size` 组合以 nerapi 后台为准，遇到不被接受的组合请换文档中的取值。
