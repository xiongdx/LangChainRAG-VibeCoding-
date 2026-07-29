import client from './client';
import type { LoginRequest, RegisterRequest, TokenResponse, User, ChangePasswordRequest } from '../types/auth';

export async function login(data: LoginRequest): Promise<TokenResponse> {
  const res = await client.post('/auth/login', data);
  return res.data;
}

export async function register(data: RegisterRequest): Promise<TokenResponse> {
  const res = await client.post('/auth/register', data);
  return res.data;
}

export async function refreshToken(refresh_token: string): Promise<TokenResponse> {
  const res = await client.post('/auth/refresh', { refresh_token });
  return res.data;
}

export async function getMe(): Promise<User> {
  const res = await client.get('/auth/me');
  return res.data;
}

export async function changePassword(data: ChangePasswordRequest): Promise<{ message: string }> {
  const res = await client.post('/auth/change-password', data);
  return res.data;
}
