import type { User } from 'firebase/auth';
export async function paperRequest(path: string, user: User | null, options: RequestInit = {}) {
  const token = user ? await user.getIdToken() : null;
  const response = await fetch(path, { ...options, cache: 'no-store', headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...options.headers } });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error ?? 'The paper request failed. Please try again.');
  return data;
}
