import { useState } from 'react';
import { Outlet, useNavigate, useLocation } from 'react-router-dom';
import { Layout, Menu, Button, Avatar, Dropdown, Typography, Space, theme } from 'antd';
import {
  MessageOutlined, FileTextOutlined, UserOutlined, SettingOutlined,
  LogoutOutlined, MenuFoldOutlined, MenuUnfoldOutlined, DashboardOutlined,
} from '@ant-design/icons';
import { useAuthStore } from '../../stores/authStore';

const { Header, Sider, Content } = Layout;
const { Text } = Typography;

export default function MainLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const { user, logout } = useAuthStore();
  const navigate = useNavigate();
  const location = useLocation();
  const { token: themeToken } = theme.useToken();

  const isAdmin = user?.role === 'admin';

  const menuItems = [
    { key: '/chat', icon: <MessageOutlined />, label: '智能问答' },
    ...(isAdmin ? [
      { key: '/admin/knowledge', icon: <FileTextOutlined />, label: '知识库管理' },
      { key: '/admin/stats', icon: <DashboardOutlined />, label: '管理后台' },
    ] : []),
  ];

  const userMenuItems = [
    { key: 'profile', icon: <SettingOutlined />, label: '个人中心' },
    { type: 'divider' as const },
    { key: 'logout', icon: <LogoutOutlined />, label: '退出登录', danger: true },
  ];

  const handleMenuClick = ({ key }: { key: string }) => {
    navigate(key);
  };

  const handleUserMenu = ({ key }: { key: string }) => {
    if (key === 'logout') {
      logout();
      navigate('/login');
    } else if (key === 'profile') {
      navigate('/profile');
    }
  };

  const selectedKey = '/' + location.pathname.split('/').slice(1, 3).join('/');

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider
        trigger={null}
        collapsible
        collapsed={collapsed}
        width={240}
        style={{
          background: 'linear-gradient(180deg, #1a1a2e 0%, #16213e 100%)',
        }}
      >
        <div style={{
          height: 64, display: 'flex', alignItems: 'center', justifyContent: 'center',
          borderBottom: '1px solid rgba(255,255,255,0.1)',
        }}>
          {!collapsed && (
            <Text style={{ color: '#fff', fontSize: 16, fontWeight: 600 }}>
              🛒 电商知识库问答
            </Text>
          )}
          {collapsed && <Text style={{ color: '#fff', fontSize: 20 }}>🛒</Text>}
        </div>

        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[selectedKey]}
          items={menuItems}
          onClick={handleMenuClick}
          style={{ background: 'transparent', borderRight: 0, marginTop: 8 }}
        />

        <div style={{ position: 'absolute', bottom: 0, width: '100%', padding: 16, borderTop: '1px solid rgba(255,255,255,0.1)' }}>
          <Dropdown menu={{ items: userMenuItems, onClick: handleUserMenu }} placement="topRight">
            <Space style={{ cursor: 'pointer', color: '#fff', width: '100%' }}>
              <Avatar size="small" icon={<UserOutlined />} style={{ background: themeToken.colorPrimary }} />
              {!collapsed && <Text style={{ color: '#fff', fontSize: 14 }}>{user?.display_name || user?.username}</Text>}
            </Space>
          </Dropdown>
        </div>
      </Sider>

      <Layout>
        <Header style={{
          padding: '0 24px', background: '#fff', display: 'flex',
          alignItems: 'center', justifyContent: 'space-between',
          boxShadow: '0 1px 4px rgba(0,0,0,0.08)', zIndex: 1,
        }}>
          <Button
            type="text"
            icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
            onClick={() => setCollapsed(!collapsed)}
          />
          <Space>
            {isAdmin && <Text type="secondary" style={{ fontSize: 12 }}>管理员</Text>}
          </Space>
        </Header>

        <Content style={{ margin: 0, background: '#f5f5f5', overflow: 'auto' }}>
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  );
}
