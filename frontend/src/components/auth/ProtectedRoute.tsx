import { Navigate, useLocation } from 'react-router-dom';
import { Spin } from 'antd';
import { useAuthStore } from '../../stores/authStore';
import { useEffect } from 'react';

export default function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading, user, fetchUser } = useAuthStore();
  const location = useLocation();

  useEffect(() => {
    // 已登录但用户信息未加载时才请求
    if (isAuthenticated && !user) {
      fetchUser();
    }
  }, [isAuthenticated, user, fetchUser]);

  // 已登录且有用户信息时直接渲染，不等待 loading
  if (isAuthenticated && user) {
    return <>{children}</>;
  }

  if (isLoading) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '100vh' }}>
        <Spin size="large" tip="加载中..." />
      </div>
    );
  }

  // 未登录
  return <Navigate to="/login" state={{ from: location }} replace />;
}
