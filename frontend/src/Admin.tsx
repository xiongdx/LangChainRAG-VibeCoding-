import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { api, type RemoteKnowledgeOverview } from './api';

export function Admin() {
  const [overview, setOverview] = useState<RemoteKnowledgeOverview | null>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [category, setCategory] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const reload = useCallback(async () => {
    try {
      setOverview(await api.remoteKnowledge());
      setError('');
    } catch (cause) {
      setOverview(null);
      setError(cause instanceof Error ? cause.message : '无法读取远端知识库');
    }
  }, []);

  useEffect(() => { void reload(); }, [reload]);

  async function upload(event: FormEvent) {
    event.preventDefault();
    if (!files.length) return;
    setBusy(true); setError(''); setSuccess('');
    try {
      const result = await api.uploadDocuments(files, category.trim());
      setSuccess(result.message);
      setFiles([]); setCategory('');
      const input = document.getElementById('knowledge-files') as HTMLInputElement | null;
      if (input) input.value = '';
      await reload();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '上传失败');
    } finally { setBusy(false); }
  }

  return <div className="admin-page page-inner">
    <div className="page-heading">
      <div>
        <span className="eyebrow">REMOTE KNOWLEDGE BASE</span>
        <h1>知识库管理</h1>
        <p>直接查看远端 Chroma 集合中的资料与向量，新增资料也会写入共享集合。</p>
      </div>
      <button className="button subtle" onClick={() => void reload()}>↻ 刷新数据</button>
    </div>
    {error && <div className="notice error" role="alert">{error}</div>}
    {success && <div className="notice success" role="status">{success}</div>}
    <div className="stats-grid">
      <div className="stat-card"><span>远端资料</span><strong>{overview?.total_docs ?? '—'}</strong><small>份来源文件</small></div>
      <div className="stat-card"><span>知识片段</span><strong>{overview?.total_chunks ?? '—'}</strong><small>条可检索内容</small></div>
      <div className="stat-card"><span>向量记录</span><strong>{overview?.total_vectors ?? '—'}</strong><small>条 Chroma 向量</small></div>
      <div className="stat-card collection-stat"><span>当前集合</span><strong>{overview?.collection ?? '—'}</strong><small>远端 Chroma 集合</small></div>
    </div>
    <div className="admin-grid">
      <section className="panel upload-panel">
        <div className="panel-heading"><span className="panel-icon">↥</span><div><h2>添加资料</h2><p>支持 PDF、Word、TXT、Markdown、CSV</p></div></div>
        <form onSubmit={upload}>
          <label className="file-drop" htmlFor="knowledge-files">
            <strong>{files.length ? `已选择 ${files.length} 个文件` : '选择要导入的资料'}</strong>
            <span>{files.length ? files.map(file => file.name).join('、') : '单个文件最大 20 MB；导入后写入共享知识库'}</span>
          </label>
          <input id="knowledge-files" type="file" multiple accept=".pdf,.docx,.txt,.md,.csv" onChange={event => setFiles(Array.from(event.target.files || []))} hidden />
          <label className="field">分类（选填）<input value={category} onChange={event => setCategory(event.target.value)} placeholder="例如：学业奖学金" /></label>
          <button className="button primary wide" disabled={!files.length || busy}>{busy ? '正在导入…' : '开始导入'}</button>
        </form>
      </section>
      <section className="panel documents-panel">
        <div className="panel-heading between"><div><span className="eyebrow">CHROMA SOURCES</span><h2>远端资料列表</h2></div><span className="count-pill">{overview?.total_docs ?? '—'} 份</span></div>
        {!overview ? <div className="documents-empty">{error ? '远端资料暂不可用。' : '正在读取远端资料…'}</div> : overview.items.length === 0 ? <div className="documents-empty">远端集合暂无资料。</div> :
          <div className="document-list">{overview.items.map(doc => <div className="document-row" key={doc.id}>
            <div className="document-icon">{doc.source_type.toUpperCase()}</div>
            <div className="document-info"><strong>{doc.title}</strong><span title={doc.source_file}>{doc.source_file} · {doc.chunk_count} 个片段</span></div>
            <span className="document-status ready">已索引</span>
          </div>)}</div>}
      </section>
    </div>
  </div>;
}
