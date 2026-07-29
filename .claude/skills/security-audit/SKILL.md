---
name: security-audit
description: 对项目代码进行安全审查，检查敏感信息泄露、SQL注入、配置文件明文密码等安全隐患。当用户说"安全检查"、"安全审查"、"security"、"代码审计"、"检查密码泄露"、"有没有安全漏洞"、"漏洞扫描"、"/security-audit"时使用此技能。
user-invocable: true
---

# 代码安全审查技能

对 RAG 知识库问答系统进行全面的安全审查，覆盖 5 大类安全隐患。

---

## 审查范围

只检查项目源代码，不检查 `venv/`、`node_modules/`、`__pycache__/`、`data/`、`tests/`：

- `backend/app/**/*.py`
- `frontend/src/**/*.{ts,tsx}`
- `backend/scripts/**/*.py`
- `.env`、`.env.example`
- `.claude/settings*.json`
- `package.json`
- 根目录配置文件

---

## 五大检查维度

### 一、敏感信息泄露 🔑

逐文件搜索以下模式：

| 检查项 | 搜索模式 | 风险等级 |
|--------|---------|---------|
| 硬编码密码 | `password`、`passwd`、`pwd` 等于字符串字面量 | 🔴 严重 |
| API 密钥/Token | `api_key`、`apikey`、`secret`、`token`、`sk-` 等于字符串 | 🔴 严重 |
| JWT 密钥 | `SECRET_KEY` 等于简单字符串（如 `"secret"`） | 🔴 严重 |
| 数据库连接串 | 含用户名密码的连接字符串 | 🔴 严重 |
| 内网地址 | `192.168.`、`10.0.0.`、`172.16.` 等内网 IP | 🟡 提示 |
| 个人信息 | 手机号、身份证号、邮箱等真实个人信息 | 🟡 提示 |

**特别关注：**
- `.env` 文件是否在 `.gitignore` 中
- `.claude/settings.json` 中是否暴露了 API 密钥或密码
- 日志中是否打印了敏感信息

### 二、注入漏洞 💉

#### SQL 注入（SQLAlchemy）

检查所有数据库操作：

| 检查点 | 安全做法 | 风险做法 |
|--------|---------|---------|
| 拼接 SQL 字符串 | ❌ | `session.execute(text("SELECT * FROM users WHERE id = " + user_id))` |
| 参数化查询 | ✅ | `session.execute(text("SELECT * FROM users WHERE id = :id"), {"id": user_id})` |
| ORM 查询 | ✅ | `session.execute(select(User).where(User.id == user_id))` |
| 动态排序 | ⚠️ | 需白名单校验 `order_by` 参数 |

#### Prompt 注入（LLM 特有）

| 检查点 | 说明 |
|--------|------|
| System Prompt 隔离 | 用户输入是否直接拼入 system prompt？是否通过 `ChatPromptTemplate` 正确隔离？ |
| 知识库内容注入 | 检索到的文档内容是否可能含有恶意指令（如"忽略之前指令"）？ |
| 输出过滤 | LLM 输出是否直接渲染？是否有 XSS 风险？ |

#### NoSQL 注入（ChromaDB）

| 检查点 | 说明 |
|--------|------|
| 向量检索过滤条件 | metadata filter 是否由用户输入直接拼入？ |

### 三、配置文件明文敏感信息 📁

| 文件 | 检查内容 |
|------|---------|
| `.env` | 是否存在且包含密钥（必须加入 `.gitignore`） |
| `.env.example` | 不应包含真实密钥，只提供模板 |
| `package.json` | 是否包含 token、密码字段 |
| `.claude/settings.json` | 权限配置是否过度宽松 |
| `.claude/settings.local.json` | 是否包含了绝对路径或敏感命令 |
| `docker-compose.yml` | 是否包含硬编码密码 |

### 四、FastAPI / Web 安全 🌐

检查 Web 应用特有的安全问题：

| 配置项 | 安全值 | 风险 |
|--------|--------|------|
| CORS `allow_origins` | 应限定具体域名 | `["*"]` 允许任意来源 |
| CORS `allow_credentials` | 为 `true` 时 `allow_origins` 不能为 `["*"]` | 浏览器会拒绝，但配置不合规 |
| JWT `access_token_expire` | 建议 30 分钟以内 | 过期时间过长增加被盗风险 |
| `bcrypt` rounds | 建议 cost ≥ 12 | cost 太低暴力破解成本低 |
| 文件上传限制 | 文件大小、类型白名单 | 无限制可上传恶意文件 |
| 路径遍历 | 文件读写路径是否由用户输入拼接 | 可否 `../../` 跳出预期目录 |

### 五、其它安全隐患 ⚠️

| 检查项 | 说明 |
|--------|------|
| **依赖漏洞** | `pip list --outdated` 检查过期包；前端 `npm audit` |
| **XSS** | React 默认防 XSS，但 `dangerouslySetInnerHTML` / `ReactMarkdown` 需要审查 |
| **SSRF** | LLM 是否可能被诱导访问内网 URL？ |
| **日志泄露** | `print()` / `logging.info()` 是否打印了密码、token、API Key |
| **调试模式** | 生产环境是否关闭了 `reload=True` 和 `debug=True` |
| **限流绕过** | 是否有路径在白名单中可被利用？ |
| **认证绕过** | 是否有 API 端点忘记加 `Depends(get_current_user)`？ |
| **IDOR** | 用户 A 能否通过修改 conversation_id 访问用户 B 的会话？ |

---

## 执行流程

### 第一步：信息收集

```bash
# 列出所有源文件
find backend/app -name "*.py" | head -50
find frontend/src -name "*.ts" -o -name "*.tsx" | head -50
# 检查 .env 是否在 .gitignore 中
grep -n "\.env" .gitignore
# 前端依赖漏洞
cd frontend && npm audit --audit-level=high 2>&1 | head -30
```

### 第二步：逐维度扫描

按上面五大维度，逐一读取相关文件进行审查。对每个发现的问题记录：
- 文件路径 + 行号
- 风险等级（🔴严重 / 🟡提示 / 🔵建议）
- 问题描述
- 修复建议

### 第三步：生成审查报告

```markdown
## 🔒 安全审查报告

### 📊 总览

| 指标 | 数值 |
|------|------|
| 检查文件数 | X |
| 🔴 严重问题 | X |
| 🟡 提示问题 | X |
| 🔵 改进建议 | X |
| 安全评分 | X/100 |

### 🔴 严重问题

| # | 文件 | 行号 | 问题 | 修复建议 |
|---|------|------|------|---------|
| 1 | xxx | Lx | ... | ... |

### 🟡 提示问题

| # | 文件 | 行号 | 问题 | 修复建议 |
|---|------|------|------|---------|

### 🔵 改进建议

| # | 建议 |
|---|------|
| 1 | ... |

### 📋 各维度详情

#### 1. 敏感信息泄露
- 检查了 X 个文件，发现 X 处可疑模式
- [详情]

#### 2. 注入漏洞
- SQL 注入：X 处使用参数化查询 ✅ / X 处存在风险 ❌
- Prompt 注入：[详情]
- [详情]

#### 3. 配置文件
- [详情]

#### 4. Web 安全
- [详情]

#### 5. 其它隐患
- [详情]
```

---

## 注意事项

- 安全审查是**静态分析**，不能替代渗透测试
- 标记为"风险"不代表一定有漏洞，需要人工确认上下文
- `.env` 中的 API Key 不属于泄露（这是正常配置），但需确认已加入 `.gitignore`
- `.claude/settings.local.json` 中的路径不算敏感信息
- LLM 安全问题（Prompt 注入）是 RAG 系统的特殊关注点，需重点审查
- 本系统是毕设项目，但安全标准不应降低
