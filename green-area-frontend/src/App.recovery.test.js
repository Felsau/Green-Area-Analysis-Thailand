import { fireEvent, render, screen } from '@testing-library/react';
import App from './App';

// จำลองลำดับเหตุการณ์ของ supabase-js ตอนเปิดลิงก์ตั้งรหัสผ่านจากอีเมล
vi.mock('./lib/supabaseClient', () => {
  const session = { access_token: 'a.b.c', user: { id: 'u1', email: 'tester@example.com' } };
  const listeners = new Set();
  return {
    supabaseConfigured: true,
    SUPABASE_URL: 'https://mock.supabase.co',
    supabase: { auth: {
      getSession: async () => ({ data: { session } }),
      onAuthStateChange: (fn) => {
        listeners.add(fn);
        queueMicrotask(() => fn('PASSWORD_RECOVERY', session));
        return { data: { subscription: { unsubscribe: () => listeners.delete(fn) } } };
      },
      updateUser: async () => ({ error: null }),
      signOut: async ({ scope }) => {
        if (scope !== 'others') listeners.forEach(fn => fn('SIGNED_OUT', null));
        return { error: null };
      },
    } },
  };
});
vi.mock('./Dashboard', () => ({ default: () => <div>แดชบอร์ด</div> }));

beforeEach(() => sessionStorage.clear());  // ลิงก์จากอีเมลเปิดในแท็บใหม่

// เดิมเด้งไปหน้าแรก ผู้ใช้ไม่รู้ว่าตั้งรหัสผ่านสำเร็จหรือยัง
test('ตั้งรหัสผ่านใหม่เสร็จ → หน้าเข้าสู่ระบบพร้อมข้อความว่าสำเร็จ', async () => {
  render(<App />);
  fireEvent.change(await screen.findByLabelText('รหัสผ่านใหม่'), { target: { value: 'new-password-1' } });
  fireEvent.change(screen.getByLabelText('ยืนยันรหัสผ่านใหม่'), { target: { value: 'new-password-1' } });
  fireEvent.click(screen.getByRole('button', { name: 'บันทึกรหัสผ่านใหม่' }));
  expect(await screen.findByText(/ตั้งรหัสผ่านใหม่แล้ว/)).toBeInTheDocument();
  expect(screen.getByRole('heading', { name: 'เข้าสู่ระบบ' })).toBeInTheDocument();
});

test('ขอลิงก์ใหม่ → หน้าลืมรหัสผ่าน', async () => {
  render(<App />);
  fireEvent.click(await screen.findByRole('button', { name: 'ขอลิงก์ใหม่' }));
  expect(await screen.findByRole('heading', { name: /ลืมรหัสผ่าน/ })).toBeInTheDocument();
});
