import { useEffect, useRef, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Layout, Input, Button, List, Typography, Space, Spin, Empty, Dropdown, message, Tag, Avatar } from 'antd';
import {
  PlusOutlined, SendOutlined, DeleteOutlined, MoreOutlined,
  RobotOutlined, UserOutlined, FileTextOutlined,
} from '@ant-design/icons';
import { useChatStore } from '../../stores/chatStore';
import type { Citation } from '../../types/chat';
import ReactMarkdown from 'react-markdown';

const { Sider, Content } = Layout;
const { TextArea } = Input;
const { Text } = Typography;

export default function ChatPage() {
  const { conversationId } = useParams();
  const navigate = useNavigate();
  const [inputValue, setInputValue] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const {
    conversations, activeConversationId, messages,
    isLoadingConversations, isLoadingMessages, isStreaming, streamingContent,
    loadConversations, createConversation, selectConversation,
    deleteConversation, sendMessage,
  } = useChatStore();

  useEffect(() => {
    loadConversations();
  }, []);

  useEffect(() => {
    if (conversationId && conversationId !== activeConversationId) {
      selectConversation(conversationId);
    }
  }, [conversationId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, streamingContent]);

  const handleSend = async () => {
    const trimmed = inputValue.trim();
    if (!trimmed || isStreaming) return;
    setInputValue('');
    await sendMessage(trimmed);
  };

  const handleNewChat = async () => {
    try {
      const id = await createConversation();
      navigate(`/chat/${id}`);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } } };
      message.error(e?.response?.data?.detail || '创建失败');
    }
  };

  const handleSelectConv = async (id: string) => {
    navigate(`/chat/${id}`);
  };

  const handleDeleteConv = async (id: string) => {
    try {
      await deleteConversation(id);
      if (activeConversationId === id) navigate('/chat');
      message.success('已删除');
    } catch {
      message.error('删除失败');
    }
  };

  const parseCitations = (citationsJson: string): Citation[] => {
    try { return JSON.parse(citationsJson); } catch { return []; }
  };

  return (
    <Layout style={{ height: 'calc(100vh - 64px)', background: '#f5f5f5' }}>
      {/* 左侧会话列表 */}
      <Sider
        width={280}
        style={{ background: '#fff', borderRight: '1px solid #f0f0f0', overflow: 'auto' }}
      >
        <div style={{ padding: 16 }}>
          <Button type="primary" icon={<PlusOutlined />} block onClick={handleNewChat}>
            新建对话
          </Button>
        </div>
        {isLoadingConversations ? (
          <div style={{ textAlign: 'center', padding: 20 }}><Spin /></div>
        ) : (
          <List
            dataSource={conversations}
            renderItem={(conv) => (
              <List.Item
                onClick={() => handleSelectConv(conv.id)}
                style={{
                  cursor: 'pointer', padding: '12px 16px',
                  background: conv.id === activeConversationId ? '#e6f4ff' : 'transparent',
                  borderBottom: '1px solid #f5f5f5',
                }}
              >
                <div style={{ flex: 1, overflow: 'hidden' }}>
                  <Text ellipsis style={{ display: 'block', fontWeight: conv.id === activeConversationId ? 600 : 400 }}>
                    {conv.title}
                  </Text>
                  <Text type="secondary" style={{ fontSize: 12 }}>
                    {conv.message_count} 条消息
                  </Text>
                </div>
                <Dropdown
                  menu={{
                    items: [
                      { key: 'delete', icon: <DeleteOutlined />, label: '删除', danger: true },
                    ],
                    onClick: ({ key }) => { if (key === 'delete') handleDeleteConv(conv.id); },
                  }}
                  trigger={['click']}
                >
                  <Button type="text" size="small" icon={<MoreOutlined />} />
                </Dropdown>
              </List.Item>
            )}
            locale={{ emptyText: <Empty description="暂无会话" /> }}
          />
        )}
      </Sider>

      {/* 右侧对话区 */}
      <Content style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
        {/* 消息列表 */}
        <div style={{ flex: 1, overflow: 'auto', padding: 24 }}>
          {messages.length === 0 && !isStreaming ? (
            <div style={{
              display: 'flex', flexDirection: 'column', alignItems: 'center',
              justifyContent: 'center', height: '100%',
            }}>
              <RobotOutlined style={{ fontSize: 64, color: '#d9d9d9', marginBottom: 16 }} />
              <Text type="secondary" style={{ fontSize: 18 }}>开始提问吧</Text>
              <Text type="secondary">基于电商知识库，为您解答商品相关问题</Text>
            </div>
          ) : (
            <>
              {messages.map((msg) => (
                <div key={msg.id} style={{
                  display: 'flex', justifyContent: msg.role === 'user' ? 'flex-end' : 'flex-start',
                  marginBottom: 20,
                }}>
                  <div style={{
                    maxWidth: '75%', display: 'flex', gap: 10, alignItems: 'flex-start',
                  }}>
                    {msg.role === 'assistant' && (
                      <Avatar icon={<RobotOutlined />} style={{ background: '#1677ff', flexShrink: 0 }} />
                    )}
                    <div>
                      <div style={{
                        background: msg.role === 'user' ? '#1677ff' : '#fff',
                        color: msg.role === 'user' ? '#fff' : '#000',
                        padding: '12px 16px', borderRadius: 12,
                        boxShadow: msg.role === 'assistant' ? '0 1px 4px rgba(0,0,0,0.08)' : 'none',
                      }}>
                        {msg.role === 'assistant' ? (
                          <ReactMarkdown>{msg.content}</ReactMarkdown>
                        ) : (
                          <Text style={{ color: '#fff', whiteSpace: 'pre-wrap' }}>{msg.content}</Text>
                        )}
                      </div>

                      {/* 引用来源 */}
                      {msg.role === 'assistant' && parseCitations(msg.citations).length > 0 && (
                        <div style={{ marginTop: 8 }}>
                          <Space wrap>
                            {parseCitations(msg.citations).map((c, i) => (
                              <Tag key={i} icon={<FileTextOutlined />} color="blue" style={{ cursor: 'pointer' }}
                                onClick={() => message.info(`${c.doc_title}\n\n${c.content_snippet}\n\n相关度: ${(c.score * 100).toFixed(0)}%`)}
                              >
                                来源 [{i + 1}]: {c.doc_title}
                              </Tag>
                            ))}
                          </Space>
                        </div>
                      )}
                    </div>
                    {msg.role === 'user' && (
                      <Avatar icon={<UserOutlined />} style={{ background: '#52c41a', flexShrink: 0 }} />
                    )}
                  </div>
                </div>
              ))}

              {/* 流式输出中的消息 */}
              {isStreaming && (
                <div style={{ display: 'flex', justifyContent: 'flex-start', marginBottom: 20 }}>
                  <div style={{ maxWidth: '75%', display: 'flex', gap: 10, alignItems: 'flex-start' }}>
                    <Avatar icon={<RobotOutlined />} style={{ background: '#1677ff', flexShrink: 0 }} />
                    <div style={{
                      background: '#fff', padding: '12px 16px', borderRadius: 12,
                      boxShadow: '0 1px 4px rgba(0,0,0,0.08)',
                    }}>
                      {streamingContent ? (
                        <ReactMarkdown>{streamingContent}</ReactMarkdown>
                      ) : (
                        <Text type="secondary">思考中...</Text>
                      )}
                      {isStreaming && <span className="cursor-blink">▌</span>}
                    </div>
                  </div>
                </div>
              )}
            </>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* 输入区 */}
        <div style={{ padding: '16px 24px', background: '#fff', borderTop: '1px solid #f0f0f0' }}>
          <div style={{ maxWidth: 800, margin: '0 auto', display: 'flex', gap: 12 }}>
            <TextArea
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onPressEnter={(e) => { if (!e.shiftKey) { e.preventDefault(); handleSend(); } }}
              placeholder="输入问题，Enter 发送，Shift+Enter 换行"
              autoSize={{ minRows: 1, maxRows: 4 }}
              disabled={isStreaming}
              style={{ flex: 1, borderRadius: 8 }}
            />
            <Button
              type="primary"
              icon={<SendOutlined />}
              onClick={handleSend}
              loading={isStreaming}
              disabled={!inputValue.trim()}
              style={{ height: 'auto', borderRadius: 8 }}
            >
              发送
            </Button>
          </div>
          <div style={{ textAlign: 'center', marginTop: 8 }}>
            <Text type="secondary" style={{ fontSize: 12 }}>
              回答基于知识库内容生成，请以实际商品信息为准
            </Text>
          </div>
        </div>
      </Content>

      <style>{`
        .cursor-blink {
          animation: blink 1s step-end infinite;
        }
        @keyframes blink {
          50% { opacity: 0; }
        }
      `}</style>
    </Layout>
  );
}
