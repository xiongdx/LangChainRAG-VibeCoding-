export interface Conversation {
  id: string;
  title: string;
  status: 'active' | 'archived';
  message_count: number;
  total_tokens: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface Message {
  id: string;
  conversation_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  citations: string; // JSON string
  token_count: number;
  created_at: string | null;
}

export interface Citation {
  chunk_id: string;
  doc_title: string;
  content_snippet: string;
  score: number;
}

export interface AskRequest {
  question: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
}
