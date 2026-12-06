# 机械夹具说明书生成 · 后端

FastAPI + SQLite(WAL) + Chroma + 阿里云百炼（OpenAI 兼容）。启动：

```bash
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

配置见 `.env.example`。测试：`python -m pytest`。

## 阶段 3：上线部署（火山引擎 veFaaS）

- **登录**：`POST /api/v1/auth/login` 邀请码换签名 token（HttpOnly Cookie + Bearer 均可）；所有数据接口按 `owner_id` 隔离，越权 403；登录/上传/删除/导出/越权写 `audit_logs` 审计表。
- **trace**：每个请求生成 `trace_id`（响应头 `X-Trace-Id`，错误体带 `requestId`），日志统一含 trace_id。
- **监控**：`SENTRY_DSN` 配置后自动上报未处理异常。
- **存储**：`STORAGE_PROVIDER=local|s3`（s3=火山 TOS）。上传/导出产物本地落盘同时上传 TOS，读取时自动拉回。
- **备份**：`STORAGE_PROVIDER=s3` 时每 `BACKUP_INTERVAL_SECONDS`（默认 300）秒把 app.db（SQLite 在线备份）与 Chroma 快照传 TOS `db_backup/`；启动时本地缺失自动恢复——实例重建数据不丢。
- **veFaaS 部署**：环境变量见 `.env.example` 阶段 3 段；`DATABASE_URL=sqlite:////tmp/data/app.db`（4 斜杠）；启动命令 `python -m uvicorn app.main:app --host 0.0.0.0 --port 8000`；`.vefaasignore` 已排除 `.venv/`、`data/`、`.env` 等。
- **线上环境实测要点**：veFaaS 内置运行时 sqlite3 过旧，靠 `pysqlite3-binary` 顶替（`app/core/sqlite_compat.py` 自动 patch）；fastembed 国内走 hf-mirror；`OMP_NUM_THREADS=1` 限制 onnxruntime 线程；实例规格内存 4096MB、超时 600s、min/max=1（SQLite 单实例，避免多实例 /tmp 数据不一致）；预置知识源入库在独立子进程（`python -m app.seed_cli`），即使被 OOM 杀掉也会自动重试、不影响主服务。

### 线上地址（2026-11-30 上线）

- 前端入口：https://sovlo5gpmhpoaed7co6gj.apigateway-cn-beijing.volceapi.com/
- 后端 API：https://sc6r22gdh692k4mb6v8mk.apigateway-cn-beijing.volceapi.com/
- 网关：`fixture-manual-agent`（Serverless，华北2）
- TOS 桶：`fixture-manual-agent-8635`（db_backup/ 每 60 秒备份 app.db + Chroma 快照；上传/导出文件同步上云，实例重建自动恢复——已实测）

### 开关机（省钱模式）

后端平时 min=0（不花实例费），首次访问冷启动约 1-2 分钟：

```bash
vefaas fn scale --id h2aj8kep --min 1 --max 1 --yes   # 开机（上课/验收期间常驻）
vefaas fn scale --id h2aj8kep --min 0 --max 1 --yes   # 关机（省钱，数据靠 TOS 备份不丢）
```

前端（函数 `ix894cw9`）本来就是 min=0 按量计费，无需管理。内存规格 4096MB（embedding 实测峰值 ~1.5GB，勿降到 2048）。

### 状态自查与测试（终端指令）

```bash
# 1. 看开关机状态：Min instances 1=开机 0=关机
vefaas fn scale --id h2aj8kep

# 2. 看有没有实例在花钱：type=reserved 在计费；type=elastic 临时几分钱会自动消失；Instances (0)=彻底停机
vefaas fn instances --id h2aj8kep

# 3. 后端健康检查（返回 {"ok":true} 即正常）
curl https://sc6r22gdh692k4mb6v8mk.apigateway-cn-beijing.volceapi.com/api/v1/health

# 4. 测试邀请码登录（把 zOv59Bid 换成任意邀请码；返回含 token 即登录链路正常）
curl -X POST https://sc6r22gdh692k4mb6v8mk.apigateway-cn-beijing.volceapi.com/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"invite_code":"zOv59Bid"}'
```

> 说明：关机状态下第一次请求会冷启动（约 1-2 分钟），curl/网页可能超时，等一会儿重试即可。

### 邀请码（10 个，分发给学生用）

```
zOv59Bid  lHsgoRqO  WSsuOMG5  dFQ5xIDq  qlqSWGXv
cMFcnZaY  PGizRe85  QkoWBVQx  xLHI23np  a5ld4zLM
```

同一邀请码固定对应同一账号（ username=邀请码，角色 student）；换设备登录数据一致。线上环境变量 `INVITE_CODES` 同步配置。

### 环境变量（生产最小集）

`ENV=prod`、`DATABASE_URL=sqlite:////tmp/data/app.db`、`INVITE_CODES`（逗号分隔）、`TOKEN_SECRET`（`openssl rand -hex 32`）、`LLM_API_KEY`、`STORAGE_PROVIDER=s3` + `S3_ENDPOINT/S3_REGION/S3_BUCKET/S3_ACCESS_KEY/S3_SECRET_KEY`、可选 `SENTRY_DSN`。
