import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, test, vi } from 'vitest';
import AccountModal from './AccountModal';
import UserMenu from './UserMenu';

// The role badge has three values, the same three as profiles.role (migration 058).
describe.each([['admin', 'ADMIN'], ['gis_officer', 'GIS'], ['user', 'USER']])('role %s', (role, tag) => {
  test(`user menu shows ${tag}`, () => {
    render(<UserMenu email="me@example.invalid" isAdmin={role === 'admin'} isGisOfficer={role === 'gis_officer'}
      onAccount={vi.fn()} onSavedAreas={vi.fn()} onAdmin={vi.fn()} onSignOut={vi.fn()} />);
    fireEvent.click(screen.getByRole('button', { name: /me@example/ }));
    expect(screen.getByText(tag)).toHaveClass('account__role-tag');
    // The badge gives no rights by itself: the admin entry follows the role, the GIS entry follows /gis/me.
    expect(Boolean(screen.queryByRole('menuitem', { name: /จัดการระบบ/ }))).toBe(role === 'admin');
    expect(screen.queryByRole('menuitem', { name: /จัดการข้อมูล GIS/ })).not.toBeInTheDocument();
  });

  test(`account window shows ${tag}`, () => {
    render(<AccountModal open onClose={vi.fn()} auth={{ user: { email: 'me@example.invalid' },
      profile: { display_name: 'ผู้ทดสอบ', role, created_at: '2026-12-01T00:00:00Z' } }} />);
    expect(screen.getByText(tag)).toHaveClass('account__role-tag');
  });
});
