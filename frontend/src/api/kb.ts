import client from './client';
import type { KBDocument, KBStats, PaginatedResponse } from '../types/kb';

export async function listDocuments(page = 1, size = 20, status?: string, category?: string): Promise<PaginatedResponse<KBDocument>> {
  const res = await client.get('/kb/documents', { params: { page, size, status, category } });
  return res.data;
}

export async function uploadDocuments(files: File[], category: string, tags: string): Promise<unknown> {
  const formData = new FormData();
  files.forEach((f) => formData.append('files', f));
  formData.append('category', category);
  formData.append('tags', tags);
  const res = await client.post('/kb/documents/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return res.data;
}

export async function deleteDocument(id: string): Promise<void> {
  await client.delete(`/kb/documents/${id}`);
}

export async function getKBStats(): Promise<KBStats> {
  const res = await client.get('/kb/stats');
  return res.data;
}
