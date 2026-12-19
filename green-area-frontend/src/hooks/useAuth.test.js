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

test('signOut ends only the local session', async () => {
  const { result } = renderHook(() => useAuth());
  await waitFor(() => expect(result.current.initializing).toBe(false));
  await act(() => result.current.signOut());
  expect(auth.signOut).toHaveBeenCalledTimes(1);
  expect(auth.signOut).toHaveBeenCalledWith({ scope: 'local' });
});
