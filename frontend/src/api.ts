import { createSseParser } from './stream';

export interface User {
  id: string;
  username: string;
  display_name: string | null;
  email: string | null;
  role: 'admin' | 'user';
}
export interface AuthPayload { access_token: string; refresh_token: string; user: User }
export interface Conversation { id: string; title: string; message_count: number; updated_at: string | null }
export interface Citation {
  chunk_id: string; doc_title: string; source_file?: string; section?: string;
  page_start?: number | null; page_end?: number | null; content_snippet: string;
}
export interface ChatMessage {
  id: string; role: 'user' | 'assistant'; content: string; citations: string;
  refused?: boolean; refusal_reason?: string | null;
  action?: 'answer' | 'refuse' | 'clarify'; clarification_question?: string | null;
  missing_fields?: string[];
}
export interface KnowledgeDocument {
  id: string; title: string; file_name: string; file_size: number; file_type: string;
  status: string; chunk_count: number; category: string | null; created_at: string | null;
}
export interface KnowledgeStats { total_docs: number; total_chunks: number; total_chars: number; total_vectors: number }
export interface RemoteKnowledgeDocument {
  id: string; title: string; source_file: string; source_type: string; chunk_count: number;
}
export interface RemoteKnowledgeOverview {
  collection: string; total_docs: number; total_chunks: number; total_vectors: number;
  items: RemoteKnowledgeDocument[];
}
interface Page<T> { items: T[]; total: number }
export interface AnswerDone {
  message_id: string; total_tokens: number; refused?: boolean; refusal_reason?: string | null;
  action?: 'answer' | 'refuse' | 'clarify'; clarification_question?: string | null; missing_fields?: string[];
}
export interface AnswerMetadata {
  refused?: boolean; refusal_reason?: string | null; action?: 'answer' | 'refuse' | 'clarify';
  clarification_question?: string | null; missing_fields?: string[];
}

const BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';
const access = () => localStorage.getItem('access_token');

export function saveAuth(payload: AuthPayload) {
  localStorage.setItem('access_token', payload.access_token);
  localStorage.setItem('refresh_token', payload.refresh_token);
}
export function clearAuth() {
  localStorage.removeItem('access_token');
  localStorage.removeItem('refresh_token');
}

async function refreshAccess(): Promise<boolean> {
  const refresh_token = localStorage.getItem('refresh_token');
  if (!refresh_token) return false;
  const response = await fetch(`${BASE}/auth/refresh`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ refresh_token }),
  });
  if (!response.ok) { clearAuth(); return false; }
  saveAuth(await response.json() as AuthPayload);
  return true;
}

async function authorizedFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  if (access()) headers.set('Authorization', `Bearer ${access()}`);
  let response = await fetch(`${BASE}${path}`, { ...init, headers });
  if (response.status === 401 && await refreshAccess()) {
    headers.set('Authorization', `Bearer ${access()}`);
    response = await fetch(`${BASE}${path}`, { ...init, headers });
  }
  return response;
}

async function errorText(response: Response): Promise<string> {
  try {
    const body = await response.json();
    return typeof body.detail === 'string' ? body.detail : `请求失败 (${response.status})`;
  } catch { return `请求失败 (${response.status})`; }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await authorizedFetch(path, init);
  if (!response.ok) throw new Error(await errorText(response));
  return response.json() as Promise<T>;
}

function json(method: string, body: unknown): RequestInit {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
}

export const api = {
  login: (username: string, password: string) => request<AuthPayload>('/auth/login', json('POST', { username, password })),
  register: (username: string, password: string, display_name: string) =>
    request<AuthPayload>('/auth/register', json('POST', { username, password, display_name })),
  me: () => request<User>('/auth/me'),
  changePassword: (old_password: string, new_password: string) =>
    request<{ message: string }>('/auth/change-password', json('POST', { old_password, new_password })),
  conversations: () => request<Page<Conversation>>('/chat/conversations?size=100'),
  createConversation: () => request<Conversation>('/chat/conversations', json('POST', {})),
  messages: (id: string) => request<Page<ChatMessage>>(`/chat/conversations/${encodeURIComponent(id)}/messages?size=200`),
  deleteConversation: (id: string) => request<{ message: string }>(`/chat/conversations/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  documents: () => request<Page<KnowledgeDocument>>('/kb/documents?size=100'),
  knowledgeStats: () => request<KnowledgeStats>('/kb/stats'),
  remoteKnowledge: () => request<RemoteKnowledgeOverview>('/kb/remote-overview'),
  systemStats: () => request<Record<string, number>>('/admin/stats'),
  deleteDocument: (id: string) => request<{ message: string }>(`/kb/documents/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  async uploadDocuments(files: File[], category: string) {
    const form = new FormData();
    files.forEach((file) => form.append('files', file));
    form.append('category', category);
    form.append('tags', '[]');
    return request<{ message: string }>('/kb/documents/upload', { method: 'POST', body: form });
  },
};

export async function streamAnswer(
  id: string,
  question: string,
  callbacks: {
    onToken: (token: string) => void;
    onCitation: (citation: Citation) => void;
    onMetadata: (metadata: AnswerMetadata) => void;
  },
  signal?: AbortSignal,
): Promise<AnswerDone> {
  const response = await authorizedFetch(`/chat/conversations/${encodeURIComponent(id)}/ask`, {
    ...json('POST', { question }), signal,
  });
  if (!response.ok) throw new Error(await errorText(response));
  if (!response.body) throw new Error('服务器未返回回答数据');

  let done: AnswerDone | null = null;
  let streamError: string | null = null;
  const parser = createSseParser((event, payload) => {
    const data = payload as Record<string, unknown>;
    if (event === 'token') callbacks.onToken(String(data.token || ''));
    if (event === 'citation') callbacks.onCitation(data as unknown as Citation);
    if (event === 'metadata') callbacks.onMetadata(data as AnswerMetadata);
    if (event === 'done') done = data as unknown as AnswerDone;
    if (event === 'error') streamError = String(data.message || '回答失败');
  }, (error) => { streamError = error; });

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  while (true) {
    const { done: ended, value } = await reader.read();
    if (ended) break;
    parser.push(decoder.decode(value, { stream: true }));
  }
  parser.push(decoder.decode());
  parser.finish();
  if (streamError) throw new Error(streamError);
  if (!done) throw new Error('回答中断，请重试');
  return done;
}
