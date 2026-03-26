import { api, setToken, removeToken, getToken } from "./api";

export interface User {
  id: string;
  email: string;
  username: string;
  full_name: string;
  is_active: boolean;
  role_name: string;
  last_login_at: string | null;
  created_at: string;
}

interface LoginResponse {
  access_token: string;
  token_type: string;
}

export async function login(email: string, password: string): Promise<User> {
  const data = await api.post<LoginResponse>("/auth/login", {
    email,
    password,
  });
  setToken(data.access_token);
  return getMe();
}

export async function getMe(): Promise<User> {
  return api.get<User>("/auth/me");
}

export function logout(): void {
  removeToken();
  window.location.href = "/login";
}

export function isAuthenticated(): boolean {
  return !!getToken();
}
