import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import ResetPasswordScreen from './ResetPasswordScreen';

// ลิงก์หมดอายุแล้วหน้านี้ต้องมีทางไปขอลิงก์ใหม่ · ต้องออกจากระบบก่อน ไม่งั้นสถานะของลิงก์เดิมค้าง
test('ขอลิงก์ใหม่ → ออกจากระบบก่อน แล้วไปหน้าลืมรหัสผ่าน', async () => {
  const steps = [];
  const auth = { user: null, signOut: async () => { steps.push('signOut'); } };
  render(<ResetPasswordScreen auth={auth} onGoTo={screenName => steps.push(screenName)} />);
  fireEvent.click(screen.getByRole('button', { name: 'ขอลิงก์ใหม่' }));
  await waitFor(() => expect(steps).toEqual(['signOut', 'forgot']));
});
