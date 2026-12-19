// บัญชีทดสอบที่ผู้ทดสอบหลายคนใช้ร่วมกัน (VITE_SHARED_ACCOUNT_EMAILS คั่นด้วยจุลภาค)
// หน้าบัญชีซ่อนการแก้ชื่อ เปลี่ยนอีเมล เปลี่ยนรหัสผ่าน และลบบัญชี เพราะคนเดียวกดแล้ว
// ทุกคนที่กำลังทดสอบเข้าไม่ได้ · backend ปฏิเสธการแก้ชื่อและลบบัญชีด้วย SHARED_ACCOUNT_EMAILS
// ส่วนรหัสผ่านกับอีเมลส่งตรงไป Supabase จึงกันได้ที่หน้าเว็บเท่านั้น
export function parseSharedEmails(raw = '') {
  return raw.split(',').map((e) => e.trim().toLowerCase()).filter(Boolean);
}

export function isSharedAccount(email, raw = import.meta.env.VITE_SHARED_ACCOUNT_EMAILS || '') {
  if (!email) return false;
  return parseSharedEmails(raw).includes(email.trim().toLowerCase());
}
