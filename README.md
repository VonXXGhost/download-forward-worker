# download-forward-worker

Cloudflare Worker — 下载转发代理，支持文件重命名和可选 XOR 混淆。

## 快速部署

```bash
npm install
npx wrangler deploy
```

## 使用方式

### 浏览器下载

| 参数 | 必填 | 说明 |
|------|------|------|
| `forward` | 是 | 目标 URL 的 URL-safe base64 编码 |
| `name` | 是 | 下载文件名 |
| `key` | 否 | XOR 混淆密钥（传入即启用混淆） |

```bash
# 编码 URL
python -c "import base64; print(base64.urlsafe_b64encode(b'https://example.com/file.zip').decode().rstrip('='))"

# 直接下载（浏览器打开即可触发下载）
https://worker.example.com/?forward=aHR0cHM6Ly9leGFtcGxlLmNvbS9maWxlLnppcA&name=file.zip

# 混淆下载（需配合 Python 反混淆）
https://worker.example.com/?forward=aHR0cHM6Ly9leGFtcGxlLmNvbS9maWxlLnppcA&name=file.zip&key=mysecret
```

### Python 客户端

```bash
# 直接下载
python client/deobfuscate.py https://worker.example.com https://example.com/file.zip output.zip

# 混淆下载 + 自动反混淆
python client/deobfuscate.py https://worker.example.com https://example.com/file.zip output.zip mysecret
```

## XOR 混淆说明

- 通过 `?key=` 参数控制：不带 key 时正常转发，带 key 时对文件逐字节 XOR
- 流式处理 (`TransformStream`)，不缓冲整文件，内存开销恒定
- 混淆后文件魔数被破坏，可绕过基于内容类型的简单网关检测
- 不改变文件大小

## 本地测试

```bash
# 终端 1：启动 Worker
npx wrangler dev --port 8787 --ip 127.0.0.1

# 终端 1：启动测试文件服务
python -m http.server 8765 --bind 127.0.0.1 -d test-files

# 终端 2：运行测试
python test_local.py
```

或一键运行：

```powershell
.\run-test.ps1
```

## 项目结构

```
├── src/index.ts              # Worker
├── client/deobfuscate.py     # Python 反混淆客户端
├── test_local.py             # 测试脚本
├── run-test.ps1              # 一键测试
├── wrangler.toml             # 部署配置
└── test-files/               # 本地测试文件
```
