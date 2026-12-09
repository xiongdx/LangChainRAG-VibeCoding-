import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import ReactMarkdown from 'react-markdown';
import { api, streamAnswer, type AnswerMetadata, type ChatMessage, type Citation, type Conversation } from './api';

const suggestions = [
  '学业奖学金的评审条件是什么？',
  '申请学位需要满足哪些成果要求？',
  '财务报销需要准备哪些材料？',
  '研究生综合测评如何计分？',
];

function citationsOf(message: ChatMessage): Citation[] {
  try {
    const parsed: unknown = JSON.parse(message.citations || '[]');
    return Array.isArray(parsed) ? parsed as Citation[] : [];
  } catch { return []; }
}

function SourceList({ citations }: { citations: Citation[] }) {
  if (!citations.length) return null;
  return <div className="sources"><div className="sources-heading">参考来源 <span>{citations.length} 条</span></div>
    {citations.map((item, index) => <details className="source" key={`${item.chunk_id}-${index}`}>
      <summary><span className="source-number">{String(index + 1).padStart(2, '0')}</span><span className="source-name">{item.doc_title || item.source_file || '未知来源'}</span><span className="source-chevron">⌄</span></summary>
      <div className="source-detail">
        {(item.section || item.page_start) && <div className="source-location">{item.section}{item.page_start ? ` · 第 ${item.page_start}${item.page_end && item.page_end !== item.page_start ? `–${item.page_end}` : ''} 页` : ''}</div>}
        <p>{item.content_snippet}</p>
      </div>
    </details>)}
  </div>;
}

export function Chat() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState('');
  const [streaming, setStreaming] = useState('');
  const [sending, setSending] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const sendingRef = useRef(false);
  const endRef = useRef<HTMLDivElement>(null);
  const composerRef = useRef<HTMLTextAreaElement>(null);

  const loadConversations = useCallback(async () => {
    try { setConversations((await api.conversations()).items); }
    catch (cause) { setError(cause instanceof Error ? cause.message : '无法加载对话'); }
  }, []);

  useEffect(() => { void loadConversations(); }, [loadConversations]);
  useEffect(() => {
    if (!activeId || sendingRef.current) return;
    let current = true;
    setLoading(true);
    api.messages(activeId).then(result => { if (current) setMessages(result.items); })
      .catch(cause => { if (current) setError(cause instanceof Error ? cause.message : '无法加载消息'); })
      .finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [activeId]);
  useEffect(() => {
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    endRef.current?.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth' });
  }, [messages, streaming]);

  function newChat() {
    if (sending) return;
    setActiveId(null); setMessages([]); setDraft(''); setError(''); setSidebarOpen(false);
  }

  async function removeConversation(id: string) {
    if (sending || !window.confirm('确定删除这段对话吗？')) return;
    try {
      await api.deleteConversation(id);
      setConversations(items => items.filter(item => item.id !== id));
      if (activeId === id) newChat();
    } catch (cause) { setError(cause instanceof Error ? cause.message : '删除失败'); }
  }

  async function send(event?: FormEvent) {
    event?.preventDefault();
    const question = draft.trim();
    if (!question || sending) return;
    setSending(true); sendingRef.current = true; setError(''); setDraft(''); setStreaming('');
    let id = activeId;
    try {
      if (!id) {
        id = (await api.createConversation()).id;
        setActiveId(id);
      }
      const optimistic: ChatMessage = { id: `local-${Date.now()}`, role: 'user', content: question, citations: '[]' };
      setMessages(items => [...items, optimistic]);
      const citations: Citation[] = [];
      let metadata: AnswerMetadata = {};
      let answer = '';
      const done = await streamAnswer(id, question, {
        onToken(token) { answer += token; setStreaming(answer); },
        onCitation(citation) { citations.push(citation); },
        onMetadata(value) { metadata = value; },
      });
      setMessages(items => [...items, {
        id: done.message_id, role: 'assistant', content: answer,
        citations: JSON.stringify(citations),
        refused: done.refused ?? metadata.refused ?? false,
        refusal_reason: done.refusal_reason ?? metadata.refusal_reason ?? null,
        action: done.action ?? metadata.action ?? 'answer',
        clarification_question: done.clarification_question ?? metadata.clarification_question ?? null,
        missing_fields: done.missing_fields ?? metadata.missing_fields ?? [],
      }]);
      setStreaming('');
      await loadConversations();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '回答失败，请重试');
      setDraft(question);
      if (id) {
        try { setMessages((await api.messages(id)).items); }
        catch { setMessages(items => items.filter(item => !item.id.startsWith('local-'))); }
      }
      setStreaming('');
    } finally { setSending(false); sendingRef.current = false; }
  }

  return <div className="chat-layout">
    <aside className={`conversation-sidebar ${sidebarOpen ? 'open' : ''}`}>
      <div className="sidebar-head"><div><span className="eyebrow">WORKSPACE</span><h2>我的对话</h2></div><button className="icon-button sidebar-close" onClick={() => setSidebarOpen(false)} aria-label="关闭对话列表">×</button></div>
      <button className="button new-chat" onClick={newChat}><span>＋</span> 新建对话</button>
      <div className="sidebar-label">最近记录</div>
      <div className="conversation-list">
        {!conversations.length && <p className="sidebar-empty">还没有对话，提出第一个问题吧。</p>}
        {conversations.map(item => <div className={`conversation-item ${activeId === item.id ? 'active' : ''}`} key={item.id}>
          <button disabled={sending} onClick={() => { setActiveId(item.id); setSidebarOpen(false); setError(''); }} title={item.title}>
            <span className="conversation-icon">≡</span><span className="conversation-title">{item.title}</span>
          </button><button className="delete-conversation" disabled={sending} onClick={() => void removeConversation(item.id)} aria-label={`删除对话：${item.title}`}>×</button>
        </div>)}
      </div>
      <div className="sidebar-foot"><span className="status-dot" /> 基于校内资料回答 · 来源可查</div>
    </aside>
    {sidebarOpen && <button className="sidebar-scrim" aria-label="关闭对话列表" onClick={() => setSidebarOpen(false)} />}

    <section className="chat-main">
      <div className="chat-heading"><button className="icon-button mobile-menu" onClick={() => setSidebarOpen(true)} aria-label="打开对话列表">☰</button><div><span className="eyebrow">REGULATIONS ASSISTANT</span><h1>{activeId ? conversations.find(item => item.id === activeId)?.title || '规章问答' : '规章问答'}</h1></div><div className="chat-heading-badge">● 在线问答</div></div>
      <div className="chat-scroll">
        {loading ? <div className="empty-state">正在加载对话…</div> : messages.length === 0 && !sending ? <div className="welcome">
          <div className="welcome-icon">✦</div><span className="eyebrow">从问题出发，找到依据</span><h2>你好，今天想了解什么？</h2>
          <p>关于奖学金、学位、综合测评和办事流程，试着直接提问。回答会附上可查阅的资料片段。</p>
          <div className="suggestions">{suggestions.map(question => <button key={question} onClick={() => setDraft(question)}>{question}<span>↗</span></button>)}</div>
        </div> : <div className="message-list">{messages.map(message => <article className={`message ${message.role}`} key={message.id}>
          <div className="message-avatar">{message.role === 'assistant' ? '知' : '我'}</div>
          <div className="message-body"><div className="message-author">{message.role === 'assistant' ? '规章助手' : '你'}</div>
            <div className="message-text">{message.role === 'assistant' ? <ReactMarkdown>{message.content}</ReactMarkdown> : message.content}</div>
            {message.refused && <div className="refusal-note"><strong>证据不足</strong><span>{message.refusal_reason || '当前资料不足以可靠回答，请补充条件后重试。'}</span></div>}
            {message.action === 'clarify' && <div className="clarification-note"><div><strong>需要补充信息</strong><span>{message.clarification_question || message.content}</span>{message.missing_fields?.length ? <small>待确认：{message.missing_fields.join('、')}</small> : null}</div><button type="button" onClick={() => composerRef.current?.focus()}>补充条件</button></div>}
            {message.role === 'assistant' && !message.refused && message.action !== 'clarify' && <SourceList citations={citationsOf(message)} />}
          </div>
        </article>)}
          {sending && <article className="message assistant"><div className="message-avatar">知</div><div className="message-body"><div className="message-author">规章助手</div><div className="message-text">{streaming ? <ReactMarkdown>{streaming}</ReactMarkdown> : <span className="thinking">正在查找相关资料<span>…</span></span>}</div></div></article>}
          <div ref={endRef} />
        </div>}
      </div>
      <div className="composer-wrap">{error && <div className="notice error" role="alert">{error}</div>}
        <form className="composer" onSubmit={send}><textarea ref={composerRef} value={draft} onChange={event => setDraft(event.target.value)} onKeyDown={event => { if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); void send(); } }} placeholder="输入你的问题，例如：学业奖学金如何评审？" rows={2} maxLength={4096} disabled={sending} aria-label="输入问题" /><button className="send-button" disabled={!draft.trim() || sending} aria-label="发送问题">{sending ? '…' : '↑'}</button></form>
        <p className="composer-tip">仅根据已收录的资料作答。涉及个人办理，请以学校最新正式文件为准。</p>
      </div>
    </section>
  </div>;
}
