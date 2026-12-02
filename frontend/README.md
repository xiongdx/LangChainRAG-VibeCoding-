# 研究生规章问答前端

React + TypeScript + Vite 实现的校规问答界面，覆盖登录注册、流式问答、来源查看、拒答提示、会话历史、管理员知识库管理和个人设置。

## 本地运行

先启动后端，再在 `frontend` 目录执行：

```bash
npm ci
npm run dev
```

开发服务器默认在 `http://127.0.0.1:5173`。前端默认调用 `http://127.0.0.1:8000/api/v1`；其他地址可复制 `.env.example` 为 `.env.local` 并修改 `VITE_API_BASE_URL`。

## 检查

```bash
npm run test
npm run lint
npm run build
```

前端的拒答状态来自问答 SSE 的 `metadata` / `done` 事件；重新打开对话时由历史消息接口返回。没有配置 LLM 或远端检索服务时，完整问答不能运行。
