export interface KBDocument {
  id: string;
  title: string;
  file_name: string;
  file_type: string;
  file_size: number;
  status: 'pending' | 'processing' | 'ready' | 'error';
  chunk_count: number;
  char_count: number;
  category: string | null;
  tags: string;
  created_at: string | null;
}

export interface KBStats {
  total_docs: number;
  total_chunks: number;
  total_chars: number;
  by_status: Record<string, number>;
  by_category: Record<string, number>;
  total_vectors: number;
}

export interface ChunkResult {
  chunk_id: string;
  doc_title: string;
  content: string;
  score: number;
  metadata: Record<string, unknown>;
}
