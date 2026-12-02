import { useState, type FormEvent } from 'react';
import { api, type User } from './api';

export function Profile({ user }: { user: User }) {
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  async function changePassword(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(''); setSuccess('');
    try { await api.changePassword(oldPassword, newPassword); setSuccess('密码修改成功'); setOldPassword(''); setNewPassword(''); }
    catch (cause) { setError(cause instanceof Error ? cause.message : '修改失败'); }
    finally { setBusy(false); }
  }

  return <div className="profile-page page-inner"><div className="page-heading"><div><span className="eyebrow">ACCOUNT</span><h1>个人设置</h1><p>查看账号信息，维护登录密码。</p></div></div>
    <div className="profile-grid"><section className="panel profile-card"><div className="profile-avatar">{(user.display_name || user.username).slice(0, 1)}</div><h2>{user.display_name || user.username}</h2><p>@{user.username}</p><div className="profile-details"><div><span>账号角色</span><strong>{user.role === 'admin' ? '管理员' : '普通用户'}</strong></div><div><span>联系邮箱</span><strong>{user.email || '未填写'}</strong></div></div></section>
      <section className="panel password-card"><span className="eyebrow">SECURITY</span><h2>修改密码</h2><p className="muted">请使用至少 6 位的新密码。</p>{error && <div className="notice error" role="alert">{error}</div>}{success && <div className="notice success" role="status">{success}</div>}
        <form onSubmit={changePassword}><label className="field">当前密码<input type="password" autoComplete="current-password" value={oldPassword} onChange={event => setOldPassword(event.target.value)} required /></label><label className="field">新密码<input type="password" autoComplete="new-password" minLength={6} value={newPassword} onChange={event => setNewPassword(event.target.value)} required /></label><button className="button primary" disabled={busy}>{busy ? '正在保存…' : '保存新密码'}</button></form>
      </section></div></div>;
}
