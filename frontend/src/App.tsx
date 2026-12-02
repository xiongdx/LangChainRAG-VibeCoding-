import { useEffect, useState } from 'react';
import { api, clearAuth, saveAuth, type AuthPayload, type User } from './api';
import { Auth } from './Auth';
import { Chat } from './Chat';
import { Admin } from './Admin';
import { Profile } from './Profile';

type View = 'chat' | 'knowledge' | 'profile';

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [checking, setChecking] = useState(true);
  const [view, setView] = useState<View>('chat');

  useEffect(() => {
    if (!localStorage.getItem('access_token')) { setChecking(false); return; }
    api.me().then(setUser).catch(() => clearAuth()).finally(() => setChecking(false));
  }, []);

  function signedIn(payload: AuthPayload) { saveAuth(payload); setUser(payload.user); setView('chat'); }
  function signOut() { clearAuth(); setUser(null); setView('chat'); }

  if (checking) return <div className="startup"><div className="brand-mark">知</div><p>正在连接规章助手…</p></div>;
  if (!user) return <Auth onSuccess={signedIn} />;

  return <div className="app-shell"><header className="topbar"><div className="topbar-brand"><div className="brand-mark small">知</div><div><strong>西电杭研 · 规章问答</strong><span>GRADUATE REGULATIONS</span></div></div>
    <nav className="topbar-nav" aria-label="主导航"><button className={view === 'chat' ? 'selected' : ''} onClick={() => setView('chat')}>问答</button>{user.role === 'admin' && <button className={view === 'knowledge' ? 'selected' : ''} onClick={() => setView('knowledge')}>知识库</button>}<button className={view === 'profile' ? 'selected' : ''} onClick={() => setView('profile')}>个人设置</button></nav>
    <div className="topbar-user"><div className="user-avatar">{(user.display_name || user.username).slice(0, 1)}</div><span>{user.display_name || user.username}</span><button className="signout" onClick={signOut}>退出</button></div>
  </header><main className="app-content" key={view}>{view === 'chat' ? <Chat /> : view === 'knowledge' && user.role === 'admin' ? <Admin /> : <Profile user={user} />}</main></div>;
}
