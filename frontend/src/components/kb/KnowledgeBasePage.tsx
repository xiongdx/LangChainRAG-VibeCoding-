import { useEffect, useState } from 'react';
import {
  Card, Table, Button, Upload, Modal, Form, Input, Select, Tag, Space, message,
  Statistic, Row, Col, Popconfirm,
} from 'antd';
import { UploadOutlined, DeleteOutlined, ReloadOutlined, InboxOutlined } from '@ant-design/icons';
import type { ColumnsType } from 'antd/es/table';
import * as kbApi from '../../api/kb';
import type { KBDocument, KBStats } from '../../types/kb';

const { Dragger } = Upload;

export default function KnowledgeBasePage() {
  const [docs, setDocs] = useState<KBDocument[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [stats, setStats] = useState<KBStats | null>(null);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState('');

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await kbApi.listDocuments(page, 20, statusFilter);
      setDocs(res.items);
      setTotal(res.total);
      const s = await kbApi.getKBStats();
      setStats(s);
    } catch {
      message.error('加载数据失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, [page, statusFilter]);

  const handleUpload = async (values: { category?: string; tags?: string }) => {
    // 文件通过 Dragger 组件收集
    message.info('请选择文件后点击上传');
  };

  const handleDelete = async (id: string) => {
    try {
      await kbApi.deleteDocument(id);
      message.success('已删除');
      fetchData();
    } catch { message.error('删除失败'); }
  };

  const columns: ColumnsType<KBDocument> = [
    { title: '标题', dataIndex: 'title', key: 'title', ellipsis: true, width: 200 },
    { title: '类型', dataIndex: 'file_type', key: 'file_type', width: 80,
      render: (t: string) => <Tag>{t.toUpperCase()}</Tag> },
    { title: '大小', dataIndex: 'file_size', key: 'file_size', width: 100,
      render: (s: number) => `${(s / 1024).toFixed(1)} KB` },
    { title: '状态', dataIndex: 'status', key: 'status', width: 100,
      render: (s: string) => {
        const colors: Record<string, string> = { ready: 'green', processing: 'blue', pending: 'orange', error: 'red' };
        const labels: Record<string, string> = { ready: '就绪', processing: '处理中', pending: '待处理', error: '失败' };
        return <Tag color={colors[s] || 'default'}>{labels[s] || s}</Tag>;
      } },
    { title: '分块数', dataIndex: 'chunk_count', key: 'chunk_count', width: 80 },
    { title: '分类', dataIndex: 'category', key: 'category', width: 120,
      render: (c: string) => c ? <Tag>{c}</Tag> : '-' },
    { title: '上传时间', dataIndex: 'created_at', key: 'created_at', width: 180,
      render: (t: string) => t ? new Date(t).toLocaleString() : '-' },
    {
      title: '操作', key: 'actions', width: 120,
      render: (_, record) => (
        <Space>
          <Popconfirm title="确认删除此文档？" onConfirm={() => handleDelete(record.id)}>
            <Button type="text" danger icon={<DeleteOutlined />} size="small" />
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div style={{ padding: 24 }}>
      <Row gutter={24} style={{ marginBottom: 24 }}>
        <Col span={6}><Card><Statistic title="文档总数" value={stats?.total_docs || 0} /></Card></Col>
        <Col span={6}><Card><Statistic title="知识块总数" value={stats?.total_chunks || 0} /></Card></Col>
        <Col span={6}><Card><Statistic title="总字符数" value={stats?.total_chars || 0} /></Card></Col>
        <Col span={6}><Card><Statistic title="向量总数" value={stats?.total_vectors || 0} /></Card></Col>
      </Row>

      <Card
        title="知识库文档"
        extra={
          <Space>
            <Select
              allowClear placeholder="筛选状态" style={{ width: 120 }}
              onChange={(v) => { setStatusFilter(v || ''); setPage(1); }}
              options={[
                { label: '就绪', value: 'ready' }, { label: '处理中', value: 'processing' },
                { label: '待处理', value: 'pending' }, { label: '失败', value: 'error' },
              ]}
            />
            <Button icon={<ReloadOutlined />} onClick={fetchData}>刷新</Button>
            <Button type="primary" icon={<UploadOutlined />} onClick={() => setUploadOpen(true)}>
              上传文档
            </Button>
          </Space>
        }
      >
        <Table
          columns={columns}
          dataSource={docs}
          rowKey="id"
          loading={loading}
          pagination={{ current: page, total, pageSize: 20, onChange: setPage, showTotal: (t) => `共 ${t} 个文档` }}
          locale={{ emptyText: '暂无文档，请上传' }}
        />
      </Card>

      {/* 上传弹窗 */}
      <Modal
        title="上传文档"
        open={uploadOpen}
        onCancel={() => setUploadOpen(false)}
        footer={null}
        width={560}
      >
        <UploadModalContent
          onSuccess={() => { setUploadOpen(false); fetchData(); }}
          onCancel={() => setUploadOpen(false)}
        />
      </Modal>
    </div>
  );
}

function UploadModalContent({ onSuccess, onCancel }: { onSuccess: () => void; onCancel: () => void }) {
  const [files, setFiles] = useState<File[]>([]);
  const [uploading, setUploading] = useState(false);
  const [category, setCategory] = useState('');
  const [tags, setTags] = useState('');

  const handleUpload = async () => {
    if (!files.length) { message.warning('请选择文件'); return; }
    setUploading(true);
    try {
      await kbApi.uploadDocuments(files, category, tags);
      message.success('上传成功');
      onSuccess();
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } } };
      message.error(e?.response?.data?.detail || '上传失败');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div>
      <Dragger
        multiple
        beforeUpload={(file) => { setFiles((prev) => [...prev, file]); return false; }}
        onRemove={(file) => setFiles((prev) => prev.filter((f) => f.name !== file.name))}
        accept=".pdf,.docx,.txt,.md,.csv"
        style={{ marginBottom: 16 }}
      >
        <p className="ant-upload-drag-icon"><InboxOutlined /></p>
        <p>点击或拖拽文件到此区域上传</p>
        <p style={{ color: '#999' }}>支持 PDF、DOCX、TXT、Markdown、CSV</p>
      </Dragger>

      <Form layout="vertical">
        <Form.Item label="分类">
          <Input placeholder="如: 产品手册、售后政策" value={category} onChange={(e) => setCategory(e.target.value)} />
        </Form.Item>
        <Form.Item label="标签">
          <Input placeholder="如: e-commerce, faq" value={tags} onChange={(e) => setTags(e.target.value)} />
        </Form.Item>
      </Form>

      <div style={{ textAlign: 'right' }}>
        <Space>
          <Button onClick={onCancel}>取消</Button>
          <Button type="primary" onClick={handleUpload} loading={uploading}>
            开始上传
          </Button>
        </Space>
      </div>
    </div>
  );
}
