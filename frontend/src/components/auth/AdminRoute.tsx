import { Result, Button, Spin } from 'antd';
import { useAuthStore } from '../../stores/authStore';

export default function AdminRoute({ children }: { children: React.ReactNode }) {
  const user = useAuthStore((s) => s.user);

  if (!user) {
    return (
      <div style={{ textAlign: 'center', padding: 100 }}>
        <Spin size="large" />
      </div>
    );
  }

  if (user.role !== 'admin') {
    return (
      <Result
        status="403"
        title="403"
        subTitle="抱歉，您没有管理员权限访问此页面。"
        extra={<Button type="primary" href="/chat">返回首页</Button>}
      />
    );
  }

  return <>{children}</>;
}
