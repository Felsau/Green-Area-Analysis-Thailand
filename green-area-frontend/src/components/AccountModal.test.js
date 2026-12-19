// บัญชีทดสอบที่ใช้ร่วมกัน: ห้ามมีปุ่มที่ทำให้คนอื่นที่กำลังทดสอบเข้าไม่ได้
import { render, screen } from '@testing-library/react';
import { vi } from 'vitest';
import AccountModal from './AccountModal';
import { isSharedAccount, parseSharedEmails } from '../utils/sharedAccount';

const makeAuth = (email) => ({
  user: { email },
  profile: { display_name: 'ผู้ทดสอบ', role: 'user', created_at: '2026-12-01T00:00:00Z' },
  updateProfile: vi.fn(), changePassword: vi.fn(), changeEmail: vi.fn(), deleteAccount: vi.fn(),
});

afterEach(() => vi.unstubAllEnvs());

test('shared test account: no rename, email, password or delete controls', () => {
  vi.stubEnv('VITE_SHARED_ACCOUNT_EMAILS', 'a@x.com, Tester@Example.com');
  render(<AccountModal open onClose={() => {}} auth={makeAuth('tester@example.com')} />);
  expect(screen.getByText(/บัญชีทดสอบที่ใช้ร่วมกันหลายคน/)).toBeInTheDocument();
  for (const label of ['บันทึกข้อมูล', 'เปลี่ยนอีเมล', 'เปลี่ยนรหัสผ่าน', 'ลบบัญชี']) {
    expect(screen.queryByRole('button', { name: label })).not.toBeInTheDocument();
  }
});

test('normal account keeps every control', () => {
  vi.stubEnv('VITE_SHARED_ACCOUNT_EMAILS', 'tester@example.com');
  render(<AccountModal open onClose={() => {}} auth={makeAuth('me@example.com')} />);
  for (const label of ['บันทึกข้อมูล', 'เปลี่ยนอีเมล', 'เปลี่ยนรหัสผ่าน', 'ลบบัญชี']) {
    expect(screen.getByRole('button', { name: label })).toBeInTheDocument();
  }
});

test('parse and match are case- and space-insensitive; empty env locks nobody', () => {
  expect(parseSharedEmails(' A@x.com ,, b@y.com ')).toEqual(['a@x.com', 'b@y.com']);
  expect(isSharedAccount('B@Y.com', 'a@x.com,b@y.com')).toBe(true);
  expect(isSharedAccount('b@y.com', '')).toBe(false);
  expect(isSharedAccount(null, 'b@y.com')).toBe(false);
});
