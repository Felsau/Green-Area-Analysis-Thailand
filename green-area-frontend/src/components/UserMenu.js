import { useState } from 'react';

// User avatar + dropdown in the topbar — account settings, saved areas, sign out.
export default function UserMenu({ displayName, email, isAdmin, isGisOfficer, onAccount, onSavedAreas, onAdmin, onSignOut, onOpenGis }) {
  const [open, setOpen] = useState(false);
  const initial = (displayName || email || '?').trim().charAt(0).toUpperCase();

  const pick = (fn) => () => { setOpen(false); fn(); };

  return (
    <div className="usermenu">
      <button className="usermenu__trigger" onClick={() => setOpen(o => !o)}>
        <span className="usermenu__avatar">{initial}</span>
        <span className="usermenu__name">{displayName || email}</span>
        <span className="usermenu__chevron">▾</span>
      </button>

      {open && (
        <>
          <button className="usermenu__scrim" aria-label="ปิดเมนู" onClick={() => setOpen(false)} />
          <div className="usermenu__panel" role="menu" data-screen-label="เมนูผู้ใช้">
            <div className="usermenu__panel-head">
              <div className="usermenu__panel-name">{displayName || email}</div>
              <div className="usermenu__panel-email">{email}</div>
              <div className="usermenu__panel-role">
                <span className="usermenu__role-label">บทบาท</span>
                <span className="account__role-tag">{isAdmin ? 'ADMIN' : isGisOfficer ? 'GIS' : 'USER'}</span>
              </div>
            </div>
            <div className="usermenu__panel-items">
              <button role="menuitem" className="usermenu__item usermenu__item--active" onClick={pick(onAccount)}>
                บัญชีผู้ใช้<span>→</span>
              </button>
              <button role="menuitem" className="usermenu__item" disabled={!onSavedAreas} title={!onSavedAreas?'กลับไป Legacy เพื่อเปิดพื้นที่ที่บันทึกไว้':undefined} onClick={pick(onSavedAreas)}>
                พื้นที่ที่บันทึกไว้
              </button>
              {onOpenGis && <button role="menuitem" className="usermenu__item" onClick={pick(onOpenGis)}>จัดการข้อมูล GIS<span>→</span></button>}
              {isAdmin && (
                <button role="menuitem" className="usermenu__item" onClick={pick(onAdmin)}>
                  จัดการระบบ<span>→</span>
                </button>
              )}
            </div>
            <div className="usermenu__panel-signout">
              <button role="menuitem" className="usermenu__item" onClick={pick(onSignOut)}>ออกจากระบบ</button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
