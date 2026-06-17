# Docker 部署说明

> 内网**不能联网**时：在有网的机器上 `docker build` + `docker save` 成 tar，U 盘拷到 221 再 `docker load`。  
> 桌面客户端**不能**用 Docker，仍用 [OFFLINE_DEPLOY.md](./OFFLINE_DEPLOY.md) 中的 exe。

---

## 1. 能不能用 Docker？结论

| 组件 | 是否适合 Docker | 说明 |
|------|-----------------|------|
| **FastAPI 后端** | ✅ 可以 | 依赖打进镜像，221 只需 Docker 引擎 |
| **MySQL（网关 + 19 库）** | ❌ 不建议 | 现场已在 221 本机，数据量大、已在用 |
| **PySide6 桌面客户端** | ❌ 不行 | 办公电脑仍是 exe，与 Docker 无关 |

**与离线 venv 方案对比**

| | Docker 镜像 | offline venv（现有方案） |
|---|-------------|-------------------------|
| 221 前置条件 | 需离线安装 Docker Engine | 仅需解压 venv 或离线 Python |
| 依赖更新 | 重新 build + save tar | 重新跑 `prepare_offline_bundle.bat` |
| **客户端 IP → 院区** | ⚠️ 见下文 | ✅ 直连，无 NAT 问题 |
| Windows 221 | 可用但 IP 问题更常见 | **更推荐** |

---

## 2. 关键限制：IP 绑定

本系统依赖 **办公电脑真实 IP**：

1. `tenant_client_bind` 识别院区  
2. `API_IP_WHITELIST_ENABLED` 限制谁能访问 API  

Docker 使用 `-p 8000:8000` 端口映射时，容器里 `request.client.host` 往往是 **Docker 网关 IP**，不是医院办公 IP，会导致：

- 登录页 bootstrap 提示「未绑定院区」  
- 或所有请求被当成同一 IP  

**可行做法（三选一）**

| 方案 | 适用 |
|------|------|
| **A. 不用 Docker，用 offline venv** | 221 Windows，**最简单可靠**（推荐） |
| **B. Linux 221 + `network_mode: host`** | 容器与宿主机共用网络，客户端 IP 正确 |
| **C. 宿主机 Nginx/IIS 反代 + `X-Forwarded-For`** | 代码已优先读该头（见 `request_util.get_client_ip`），需运维正确配置 |

221 若是 **Windows + Docker Desktop/Engine**，没有 Linux 的 host 网络模式，**优先选 A 或 C**。

---

## 3. 架构（仅用 Docker 跑 API）

```text
办公电脑 ──HTTP:8000──► 221 宿主机
                              │
                    ┌─────────┴─────────┐
                    │  Docker 容器       │
                    │  looksearch-api    │
                    └─────────┬─────────┘
                              │ host.docker.internal:3306
                    ┌─────────▼─────────┐
                    │ 221 本机 MySQL     │
                    │ db_gateway + 19库  │
                    └───────────────────┘
```

`.env` 中 `GATEWAY_HOST`、`MYSQL_HOST` 在容器内应设为 **`host.docker.internal`**（或 221 宿主机内网 IP，不要用 `127.0.0.1`，那是容器自身）。

---

## 4. 有网打包机：构建并导出镜像

在项目根目录：

```bash
docker build -f deploy/Dockerfile -t looksearch-api:0.1 .
docker save looksearch-api:0.1 -o looksearch-api-0.1.tar
```

一并准备（221 若尚未装 Docker）：

- Windows：Docker Engine 离线安装包（与 221 系统版本匹配）  
- 或 Linux：docker.tgz 离线包  

拷入内网：

```text
looksearch-api-0.1.tar
backend/.env          （在 221 上填写，勿泄露）
deploy/docker-compose.example.yml
```

---

## 5. 221 内网：加载并运行

```bash
docker load -i looksearch-api-0.1.tar
```

**方式一：docker run**

```bash
docker run -d --name looksearch-api \
  -p 8000:8000 \
  --env-file /path/to/backend/.env \
  -e GATEWAY_HOST=host.docker.internal \
  -e MYSQL_HOST=host.docker.internal \
  --add-host=host.docker.internal:host-gateway \
  --restart unless-stopped \
  looksearch-api:0.1
```

**方式二：compose**

```bash
cd deploy
copy docker-compose.example.yml docker-compose.yml
# 编辑 env_file、environment
docker compose up -d
```

验证：

```bash
curl http://127.0.0.1:8000/health
```

在**真实办公 IP 的电脑**上测 bootstrap / 登录（确认 IP 识别正确；若不对，改用 venv 或加反代）。

---

## 6. 不建议的做法

| 做法 | 原因 |
|------|------|
| MySQL 也 docker 化并迁数据 | 现场 19 库已在 221，迁移风险大、无必要 |
| 办公电脑跑客户端容器 | PySide6 桌面 GUI 不适合；且无意义 |
| 221 无 Docker 仍强行用 | 离线装 Docker 比 venv 更重，收益有限 |
| 容器内 `MYSQL_HOST=127.0.0.1` | 连的是容器自己，不是 221 上的 MySQL |

---

## 7. 推荐选择

| 场景 | 建议 |
|------|------|
| 221 Windows、依赖 IP 认院区 | **`deploy/start_production_offline.bat` + offline venv** |
| 221 Linux、熟悉 Docker、可 host 网络 | Docker + `network_mode: host` |
| 已有统一容器平台、有反代团队 | Docker + Nginx 写 `X-Forwarded-For` |
| 19 台办公电脑 | 始终 **PyInstaller exe**（与是否 Docker 无关） |

---

## 8. 相关文件

| 文件 | 说明 |
|------|------|
| `deploy/Dockerfile` | API 镜像 |
| `deploy/docker-compose.example.yml` | 示例 compose |
| [OFFLINE_DEPLOY.md](./OFFLINE_DEPLOY.md) | 无 Docker 的离线 venv + exe 方案 |
| [DEPLOY.md](./DEPLOY.md) | 现场端口、防火墙、验收 |
