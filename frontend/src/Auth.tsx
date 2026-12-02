import { useState, type FormEvent } from 'react';
import { api, type AuthPayload } from './api';

export function Auth({ onSuccess }: { onSuccess: (payload: AuthPayload) => void }) {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [username, setUsername] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError('');
    setBusy(true);
    try {
      const payload = mode === 'login'
        ? await api.login(username.trim(), password)
        : await api.register(username.trim(), password, displayName.trim() || username.trim());
      onSuccess(payload);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '操作失败，请稍后重试');
    } finally { setBusy(false); }
  }

  return <div className="auth-page">
    <div className="auth-intro">
      <div className="brand-mark">知</div>
      <span className="eyebrow">XIDIAN · HANGZHOU</span>
      <h1>让每一条规章<br />都有据可查。</h1>
      <p>奖学金、学位申请、培养环节与报销规定，在这里找到清晰的答案和原文出处。</p>
      <div className="auth-quote"><span>规章问答</span><span>·</span><span>来源可追溯</span><span>·</span><span>证据不足时明确说明</span></div>
    </div>
    <div className="auth-card">
      <div className="auth-card-top"><span className="eyebrow">研究生规章助手</span><span className="auth-step">{mode === 'login' ? '01 / 登录' : '02 / 注册'}</span></div>
      <h2>{mode === 'login' ? '欢迎回来' : '创建账号'}</h2>
      <p className="muted">{mode === 'login' ? '登录后继续你的规章查询。' : '注册后即可提问并保存对话记录。'}</p>
      <form onSubmit={submit} className="auth-form">
        <label>用户名<input autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} minLength={2} required placeholder="请输入用户名" /></label>
        {mode === 'register' && <label>显示名称<input value={displayName} onChange={e => setDisplayName(e.target.value)} placeholder="选填" /></label>}
        <label>密码<input type="password" autoComplete={mode === 'login' ? 'current-password' : 'new-password'} value={password} onChange={e => setPassword(e.target.value)} minLength={mode === 'register' ? 6 : undefined} required placeholder={mode === 'register' ? '至少 6 位' : '请输入密码'} /></label>
        {error && <div className="notice error" role="alert">{error}</div>}
        <button className="button primary wide" disabled={busy}>{busy ? '请稍候…' : mode === 'login' ? '登录并开始提问' : '注册并开始提问'}<span aria-hidden="true">→</span></button>
      </form>
      <div className="auth-switch">{mode === 'login' ? '还没有账号？' : '已有账号？'} <button type="button" onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError(''); }}>{mode === 'login' ? '立即注册' : '返回登录'}</button></div>
    </div>
  </div>;
}
