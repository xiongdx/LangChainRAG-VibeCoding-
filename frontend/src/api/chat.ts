import client from './client';
import type { Conversation, Message, PaginatedResponse } from '../types/chat';

export async function listConversations(page = 1, size = 20): Promise<PaginatedResponse<Conversation>> {
  const res = await client.get('/chat/conversations', { params: { page, size } });
  return res.data;
}

export async function createConversation(title?: string): Promise<Conversation> {
  const res = await client.post('/chat/conversations', { title });
  return res.data;
}

export async function updateConversation(id: string, data: { title?: string; status?: string }): Promise<Conversation> {
  const res = await client.patch(`/chat/conversations/${id}`, data);
  return res.data;
}

export async function deleteConversation(id: string): Promise<void> {
  await client.delete(`/chat/conversations/${id}`);
}

export async function getMessages(convId: string, page = 1, size = 50): Promise<PaginatedResponse<Message>> {
  const res = await client.get(`/chat/conversations/${convId}/messages`, { params: { page, size } });
  return res.data;
}

// SSE 流式问答 — 返回 EventSource 对象
export function askQuestionStream(
  convId: string,
  question: string,
  onToken: (token: string) => void,
  onCitation: (citation: unknown) => void,
  onMetadata: (meta: unknown) => void,
  onDone: (data: { message_id: string; total_tokens: number; conversation_id: string }) => void,
  onError: (error: string) => void,
): EventSource {
  const token = localStorage.getItem('access_token');

  // 使用 fetch + ReadableStream 以支持 POST 请求
  const url = `http://localhost:8000/api/v1/chat/conversations/${convId}/ask`;

  fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ question }),
  }).then(async (response) => {
    if (!response.ok) {
      const errorText = await response.text();
      onError(errorText || '请求失败');
      return;
    }

    const reader = response.body?.getReader();
    if (!reader) {
      onError('无法读取响应流');
      return;
    }

    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';

      let eventType = '';
      for (const line of lines) {
        if (line.startsWith('event: ')) {
          eventType = line.slice(7).trim();
        } else if (line.startsWith('data: ')) {
          try {
            const data = JSON.parse(line.slice(6));
            switch (eventType) {
              case 'token':
                onToken(data.token);
                break;
              case 'citation':
                onCitation(data);
                break;
              case 'metadata':
                onMetadata(data);
                break;
              case 'done':
                onDone(data);
                break;
              case 'error':
                onError(data.message);
                break;
            }
          } catch {
            // skip parse errors
          }
        }
      }
    }
  }).catch((err) => {
    onError(err.message || '网络错误');
  });

  // 返回一个模拟的 EventSource 用于取消
  const controller = new AbortController();
  return {
    close: () => controller.abort(),
    onerror: null,
    onmessage: null,
    onopen: null,
    readyState: 0,
    url: '',
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => false,
  } as unknown as EventSource;
}
