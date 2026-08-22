/**
 * GlobalNav — role-based navigation shell.
 * Four consoles, one platform. Advisory-only tag is always visible:
 * the governance posture is part of the chrome, not a footnote.
 */
'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';

const ROLES = [
  { label: 'DEVELOPER', href: '/dashboard' },
  { label: 'MANAGER', href: '/manager' },
  { label: 'DIRECTOR', href: '/director' },
  { label: 'ADMIN', href: '/admin' },
];

export default function GlobalNav() {
  const pathname = usePathname() ?? '';
  const isActive = (href: string) => pathname === href || pathname.startsWith(href + '/');

  return (
    <>
      <style>{`
        .gnav-bar {
          position: sticky; top: 0; z-index: 50;
          background: rgba(10, 18, 32, 0.92);
          backdrop-filter: blur(9px);
          -webkit-backdrop-filter: blur(9px);
          border-bottom: 1px solid var(--line, #1D2C47);
        }
        .gnav-inner {
          max-width: 1120px; margin: 0 auto; padding: 0 24px; height: 58px;
          display: flex; align-items: center; justify-content: space-between; gap: 16px;
        }
        .gnav-brand { display: flex; align-items: center; gap: 11px; text-decoration: none; color: inherit; }
        .gnav-mark {
          width: 27px; height: 27px; flex: none; border-radius: 7px;
          border: 1px solid rgba(69,208,165,.5);
          background: linear-gradient(135deg, rgba(69,208,165,.16), rgba(98,182,247,.12));
          display: flex; align-items: flex-end; justify-content: center; gap: 2.5px; padding: 6px 6px 5px;
        }
        .gnav-bar1, .gnav-bar2, .gnav-bar3 { width: 3px; border-radius: 1px; display: block; }
        .gnav-name {
          font-family: 'Space Grotesk', system-ui, sans-serif;
          font-size: 13px; font-weight: 700; letter-spacing: .07em; line-height: 1.15;
        }
        .gnav-sub {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 8.5px; letter-spacing: .2em; color: var(--faint, #64789B);
        }
        .gnav-links { display: flex; gap: 4px; align-items: center; }
        .gnav-link {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 11px; font-weight: 500; letter-spacing: .12em;
          color: var(--muted, #93A5C1); text-decoration: none;
          padding: 9px 12px; border-radius: 7px; border: 1px solid transparent;
          transition: color .18s ease, border-color .18s ease, background .18s ease;
        }
        .gnav-link:hover { color: var(--ink, #E9EFF8); background: rgba(255,255,255,.03); }
        .gnav-active {
          color: var(--teal, #45D0A5);
          border-color: rgba(69,208,165,.4);
          background: rgba(69,208,165,.07);
        }
        .gnav-tag {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 9px; letter-spacing: .16em; color: var(--amber, #E8B44A);
          border: 1px solid rgba(232,180,74,.4); border-radius: 5px; padding: 4px 8px;
          white-space: nowrap;
        }
        @media (max-width: 900px) { .gnav-tag { display: none; } }
        @media (max-width: 720px) {
          .gnav-sub { display: none; }
          .gnav-link { padding: 8px 8px; font-size: 10px; letter-spacing: .08em; }
        }
      `}</style>

      <nav className="gnav-bar" aria-label="Role-based navigation">
        <div className="gnav-inner">
          <Link href="/" className="gnav-brand">
            <span className="gnav-mark" aria-hidden>
              <span className="gnav-bar1" style={{ height: 6, background: 'var(--orange, #F5A15C)' }} />
              <span className="gnav-bar2" style={{ height: 10, background: 'var(--sky, #62B6F7)' }} />
              <span className="gnav-bar3" style={{ height: 15, background: 'var(--teal, #45D0A5)' }} />
            </span>
            <span>
              <span className="gnav-name">ENGINEERING INTELLIGENCE</span>
              <br />
              <span className="gnav-sub">ADVISORY TELEMETRY · Q2 2026</span>
            </span>
          </Link>

          <div className="gnav-links">
            {ROLES.map((r) => (
              <Link
                key={r.href}
                href={r.href}
                className={`gnav-link ${isActive(r.href) ? 'gnav-active' : ''}`}
              >
                {r.label}
              </Link>
            ))}
            <span className="gnav-tag">AI = ADVISORY</span>
          </div>
        </div>
      </nav>
    </>
  );
}