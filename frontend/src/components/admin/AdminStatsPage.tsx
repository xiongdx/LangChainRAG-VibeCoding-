import { useEffect, useState } from 'react';
import { Card, Row, Col, Statistic, Spin, message } from 'antd';
import { UserOutlined, MessageOutlined, FileTextOutlined, CommentOutlined } from '@ant-design/icons';
import client from '../../api/client';

interface AdminStats {
  total_users: number;
  total_conversations: number;
  total_messages: number;
  total_documents: number;
}

export default function AdminStatsPage() {
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const fetchStats = async () => {
      try {
        const { data } = await client.get('/admin/stats');
        if (!cancelled) setStats(data);
      } catch { if (!cancelled) message.error('加载统计数据失败'); }
      finally { if (!cancelled) setLoading(false); }
    };
    fetchStats();
    return () => { cancelled = true; };
  }, []);

  if (loading || !stats) {
    return <div style={{ textAlign: 'center', padding: 100 }}><Spin size="large" /></div>;
  }

  return (
    <div style={{ padding: 24 }}>
      <h2 style={{ marginBottom: 24 }}>系统概览</h2>
      <Row gutter={24}>
        <Col span={6}>
          <Card><Statistic title="注册用户" value={stats?.total_users || 0} prefix={<UserOutlined />} /></Card>
        </Col>
        <Col span={6}>
          <Card><Statistic title="总会话数" value={stats?.total_conversations || 0} prefix={<CommentOutlined />} /></Card>
        </Col>
        <Col span={6}>
          <Card><Statistic title="总消息数" value={stats?.total_messages || 0} prefix={<MessageOutlined />} /></Card>
        </Col>
        <Col span={6}>
          <Card><Statistic title="文档总数" value={stats?.total_documents || 0} prefix={<FileTextOutlined />} /></Card>
        </Col>
      </Row>
    </div>
  );
}
