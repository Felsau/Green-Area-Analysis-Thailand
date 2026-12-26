// Logging out must end only this browser's session. supabase-js defaults to
// scope 'global', which signed out every device sharing the account.
import { expect, test, vi } from 'vitest';
import { act, renderHook, waitFor } from '@testing-library/react';

const auth = vi.hoisted(() => ({
  getSession: vi.fn(async () => ({ data: { session: null } })),
  onAuthStateChange: vi.fn(() => ({ data: { subscription: { unsubscribe: vi.fn() } } })),
  signOut: vi.fn(async () => ({ error: null })),
}));

vi.mock('../lib/supabaseClient', () => ({
  supabase: { auth },
  supabaseConfigured: true,
}));

import { useAuth } from './useAuth';
import { API_BASE } from '../constants';
import { apiFetch, setApiAuthToken } from '../utils/apiClient';

test('signOut ends only the local session', async () => {
  const { result } = renderHook(() => useAuth());
  await waitFor(() => expect(result.current.initializing).toBe(false));
  await act(() => result.current.signOut());
  expect(auth.signOut).toHaveBeenCalledTimes(1);
  expect(auth.signOut).toHaveBeenCalledWith({ scope: 'local' });
});

// Render logs of 25 Dec 2026: every signed-in request got 401 for minutes while
// the session in the browser was still good, and nothing tried again.
test('a 401 from the backend renews the session through Supabase and retries', async () => {
  const oldToken = `a.${btoa(JSON.stringify({ iat: Math.floor(Date.now() / 1000) - 3600 }))}.b`;
  auth.refreshSession = vi.fn(async () => ({ data: { session: { access_token: 'renewed' } } }));
  const fetchMock = vi.fn(async (_url, o) => ({
    status: o.headers.Authorization === 'Bearer renewed' ? 200 : 401,
  }));
  vi.stubGlobal('fetch', fetchMock);
  vi.useFakeTimers();
  const { unmount } = renderHook(() => useAuth());
  await vi.runAllTimersAsync();  // the first getSession (signed out) clears the token
  setApiAuthToken(oldToken);

  const request = apiFetch(`${API_BASE}/ndvi/Tak`);
  await vi.runAllTimersAsync();
  expect((await request).status).toBe(200);
  expect(auth.refreshSession).toHaveBeenCalledTimes(1);

  unmount();  // signed-out screens must not keep renewing
  setApiAuthToken(oldToken);
  expect((await apiFetch(`${API_BASE}/ndvi/Tak`)).status).toBe(401);
  expect(auth.refreshSession).toHaveBeenCalledTimes(1);
  vi.useRealTimers();
  vi.unstubAllGlobals();
  setApiAuthToken(null);
});

// A server that has just started can hold /account/me for most of a minute. On a shared
// computer the answer must not bring back the name and menu of whoever signed out meanwhile.
test('a late profile answer is ignored after sign-out or an account switch', async () => {
  const as = (sub) => ({ access_token: `a.${btoa(JSON.stringify({ sub }))}.b`, user: { id: sub } });
  const answers = [];
  vi.stubGlobal('fetch', vi.fn(() => new Promise((resolve) => {
    answers.push((name) => resolve({ ok: true, status: 200, json: async () => ({ display_name: name }) }));
  })));
  let onChange;
  auth.onAuthStateChange.mockImplementationOnce((cb) => {
    onChange = cb;
    return { data: { subscription: { unsubscribe: vi.fn() } } };
  });
  const { result, unmount } = renderHook(() => useAuth());
  await waitFor(() => expect(result.current.initializing).toBe(false));

  act(() => { onChange('SIGNED_IN', as('A')); });
  act(() => { onChange('SIGNED_OUT', null); });
  await act(async () => { answers[0]('A'); });
  expect(result.current.profile).toBeNull();

  act(() => { onChange('SIGNED_IN', as('A')); });
  act(() => { onChange('SIGNED_IN', as('B')); });
  await act(async () => { answers[2]('B'); });
  await act(async () => { answers[1]('A'); });
  expect(result.current.profile.display_name).toBe('B');
  unmount();
  vi.unstubAllGlobals();
  setApiAuthToken(null);
});

// Someone on the reset page does not know the password, so "sign in again" is a dead end.
// The page itself has the "ขอลิงก์ใหม่" button the message points to.
test('an expired reset link asks for a new link instead of signing in', async () => {
  auth.updateUser = vi.fn(async () => ({ error: { message: 'Auth session missing!' } }));
  const { result } = renderHook(() => useAuth());
  let out;
  await act(async () => { out = await result.current.resetPassword('new-password'); });
  expect(out).toEqual({ ok: false, error: expect.stringContaining('ขอลิงก์ใหม่') });
});

test.each([
  ['Failed to fetch', /อินเทอร์เน็ต/],
  ['New password should be different from the old password.', /ไม่ซ้ำกับรหัสผ่านเดิม/],
  ['Password is known to be weak and easy to guess, please choose a different one.', /เดาง่าย/],
  ['Unable to validate email address: invalid format', /รูปแบบอีเมล/],
  ['Auth session missing!', /การเข้าสู่ระบบหมดอายุ/],
  ['Some message Supabase adds next year', /เกิดข้อผิดพลาด/],
])('sign-in error "%s" is shown in Thai, never raw English', async (message, expected) => {
  vi.spyOn(console, 'warn').mockImplementation(() => {});
  auth.signInWithPassword = vi.fn(async () => ({ data: {}, error: { message } }));
  const { result } = renderHook(() => useAuth());
  let out;
  await act(async () => { out = await result.current.signIn('a@example.com', 'x'); });
  expect(out.ok).toBe(false);
  expect(out.error).toMatch(expected);
  expect(out.error).not.toContain(message);
  console.warn.mockRestore();
});
