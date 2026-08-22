/**
 * /manager/reviews — Q2 review queue & human-approval center.
 * p.md Milestone 4: AI drafts are advisory; the manager amends, discusses
 * with the developer, and — only then — gives final human approval.
 * Every approval / send-back is written to the audit trail.
 */
'use client';

import { useState } from 'react';
import Link from 'next/link';
import GlobalNav from '@/components/GlobalNav';
import ReviewLifecycle from '@/components/ReviewLifecycle';
import type { ReviewStage } from '@/components/ReviewLifecycle';

/* ------------------------------------------------------------------ */
/* Mock queue + lifecycle data                                         */
/* ------------------------------------------------------------------ */

type Tone = 'teal' | 'sky' | 'amber' | 'coral' | 'slate';

interface ReviewRow {
  uuid: string;
  alias: string;
  team: string;
  stage: string;
  tone: Tone;
  disputes: number;
  confidence: 'high' | 'medium';
  updated: string;
}

const REVIEWS: ReviewRow[] = [
  { uuid: 'eng-uuid-001', alias: 'R. Osei', team: 'Infra & DX', stage: 'AWAITING HUMAN APPROVAL', tone: 'amber', disputes: 0, confidence: 'high', updated: 'Jul 25, 16:02' },
  { uuid: 'eng-uuid-003', alias: 'S. Iqbal', team: 'Payments Platform', stage: 'DISCUSSION SCHEDULED · JUL 29', tone: 'sky', disputes: 0, confidence: 'high', updated: 'Jul 25, 11:40' },
  { uuid: 'eng-uuid-002', alias: 'M. Petrov', team: 'Checkout', stage: 'MANAGER REVIEW · 1 CONTESTED ITEM', tone: 'coral', disputes: 1, confidence: 'medium', updated: 'Jul 24, 18:22' },
  { uuid: 'eng-uuid-004', alias: 'L. Tanaka', team: 'Payments Platform', stage: 'AI DRAFT READY', tone: 'slate', disputes: 0, confidence: 'high', updated: 'Jul 24, 09:15' },
  { uuid: 'eng-uuid-005', alias: 'A. Novak', team: 'Checkout', stage: 'APPROVED · JUL 24', tone: 'teal', disputes: 0, confidence: 'high', updated: 'Jul 24, 10:03' },
];

const TONE_COLORS: Record<Tone, string> = {
  teal: 'var(--teal)',
  sky: 'var(--sky)',
  amber: 'var(--amber)',
  coral: 'var(--coral)',
  slate: 'var(--slate)',
};

const FEATURED_UUID = 'eng-uuid-001';

const FEATURED_STAGES: ReviewStage[] = [
  { id: 'draft', label: 'AI Draft', detail: 'Generated from 12-week telemetry window', state: 'done', timestamp: 'Jul 21, 08:40', actor: 'ai-context-layer' },
  { id: 'amend', label: 'Manager Amendments', detail: '2 edits · 1 annotation added', state: 'done', timestamp: 'Jul 23, 14:12', actor: 'mgr-uuid-002' },
  { id: 'disputes', label: 'Contested Items', detail: '0 filed · none pending', state: 'done', timestamp: 'Jul 24, 09:00' },
  { id: 'discussion', label: '1:1 Discussion', detail: 'Held · meeting notes attached', state: 'done', timestamp: 'Jul 25, 10:30', actor: 'mgr-uuid-002 + eng-uuid-001' },
  { id: 'approval', label: 'Final Approval', detail: 'Human decision required — AI cannot approve', state: 'active', gate: true },
  { id: 'archived', label: 'Archived', detail: 'Immutable record + audit trail', state: 'pending' },
];

interface AuditEntry {
  t: string;
  type: string;
  color: string;
  kind: string;
  detail: string;
}

const AUDIT_SEED: AuditEntry[] = [
  { t: 'Jul 25, 16:02', type: 'AI', color: 'var(--lime)', kind: 'advisory.issued', detail: 'eng-uuid-001 draft advanced to HUMAN GATE · all prior stages verified' },
  { t: 'Jul 25, 10:30', type: 'DISCUSSION', color: 'var(--sky)', kind: 'meeting.logged', detail: '1:1 held · notes attached · developer confirmed no contested items' },
  { t: 'Jul 23, 14:12', type: 'AMENDED', color: 'var(--orange)', kind: 'draft.amended', detail: 'mgr-uuid-002 amended AI draft · 2 edits · 1 annotation' },
];

function nowStr(): string {
  return new Date().toLocaleString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}

/* ------------------------------------------------------------------ */
/* Page                                                                */
/* ------------------------------------------------------------------ */

export default function ManagerReviewsPage() {
  const [stages, setStages] = useState<ReviewStage[]>(FEATURED_STAGES);
  const [approveState, setApproveState] = useState<'idle' | 'confirm' | 'done'>('idle');
  const [sentBack, setSentBack] = useState(false);
  const [audit, setAudit] = useState<AuditEntry[]>(AUDIT_SEED);

  function confirmApproval() {
    const ts = nowStr();
    setStages((prev): ReviewStage[] =>
      prev.map((s): ReviewStage => {
        if (s.id === 'approval') return { ...s, state: 'done', timestamp: ts, actor: 'mgr-uuid-002' };
        if (s.id === 'archived') return { ...s, state: 'active', timestamp: ts };
        return s;
      })
    );
    setAudit((prev) => [
      { t: ts, type: 'APPROVED', color: 'var(--teal)', kind: 'review.approved', detail: `Final human approval — ${FEATURED_UUID} Q2 dossier · recorded immutably` },
      ...prev,
    ]);
    setApproveState('done');
  }

  function sendBack() {
    const ts = nowStr();
    setSentBack(true);
    setAudit((prev) => [
      { t: ts, type: 'RETURNED', color: 'var(--coral)', kind: 'draft.returned', detail: `${FEATURED_UUID} dossier returned to AI draft · amendments requested by mgr-uuid-002` },
      ...prev,
    ]);
  }

  const featuredRow = REVIEWS.find((r) => r.uuid === FEATURED_UUID);

  return (
    <main className="rvq-page">
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap');
        :root {
          --bg:#0A1220; --panel:#101B30; --line:#1D2C47; --line-bright:#2E4470;
          --ink:#E9EFF8; --muted:#93A5C1; --faint:#64789B;
          --teal:#45D0A5; --sky:#62B6F7; --orange:#F5A15C; --lime:#A8D94F;
          --slate:#93A3BC; --coral:#F26D6D; --amber:#E8B44A;
        }
        .rvq-page {
          min-height: 100vh; color: var(--ink);
          font-family: 'IBM Plex Sans', system-ui, sans-serif;
          background:
            radial-gradient(1000px 520px at 12% -12%, rgba(232,180,74,.07), transparent 60%),
            radial-gradient(820px 520px at 96% 10%, rgba(69,208,165,.07), transparent 55%),
            var(--bg);
        }
        .rvq-gridbg {
          position: fixed; inset: 0; pointer-events: none; z-index: 0;
          background-image:
            linear-gradient(rgba(98,182,247,.05) 1px, transparent 1px),
            linear-gradient(90deg, rgba(98,182,247,.05) 1px, transparent 1px);
          background-size: 44px 44px;
          -webkit-mask-image: radial-gradient(ellipse 95% 75% at 50% 0%, #000 25%, transparent 78%);
          mask-image: radial-gradient(ellipse 95% 75% at 50% 0%, #000 25%, transparent 78%);
        }
        .rvq-wrap { position: relative; z-index: 1; max-width: 1080px; margin: 0 auto; padding: 40px 24px 72px; }
        .eyebrow {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 11px; font-weight: 500; letter-spacing: .2em;
          text-transform: uppercase; color: var(--faint);
        }
        .rvq-h1 {
          font-family: 'Space Grotesk', system-ui, sans-serif;
          font-size: 38px; font-weight: 700; letter-spacing: -0.02em; margin: 10px 0 6px; line-height: 1.05;
        }
        .rvq-sub { margin: 0; color: var(--muted); font-size: 15px; }
        .chip {
          display: inline-flex; align-items: center; gap: 7px;
          border: 1px solid var(--line); background: rgba(255,255,255,.02);
          border-radius: 999px; padding: 6px 12px;
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 12px; font-weight: 500; color: var(--muted);
        }
        .chip-hot { color: var(--amber); border-color: rgba(232,180,74,.4); }
        .reveal { animation: rvqRise .6s ease backwards; }
        @keyframes rvqRise { from { opacity: 0; transform: translateY(14px); } }

        .advisory {
          display: flex; gap: 14px; align-items: flex-start;
          background: rgba(232,180,74,.07);
          border: 1px solid rgba(232,180,74,.35);
          border-left: 4px solid var(--amber);
          border-radius: 10px; padding: 16px 18px;
        }
        .advisory strong {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 12px; letter-spacing: .14em; color: var(--amber);
        }
        .advisory p { margin: 6px 0 0; font-size: 13.5px; line-height: 1.55; color: var(--muted); }

        .sec-head { margin: 40px 0 16px; }
        .sec-h {
          font-family: 'Space Grotesk', system-ui, sans-serif;
          font-size: 22px; font-weight: 600; letter-spacing: -0.01em; margin: 6px 0 0;
        }

        /* Queue */
        .queue { border: 1px solid var(--line); border-radius: 12px; background: var(--panel); overflow: hidden; }
        .qrow {
          display: flex; align-items: center; gap: 16px; flex-wrap: wrap;
          padding: 15px 18px; border-bottom: 1px solid var(--line);
          transition: background .18s ease; animation: rvqRise .55s ease backwards;
        }
        .qrow:last-child { border-bottom: none; }
        .qrow:hover { background: rgba(255,255,255,.025); }
        .qid { min-width: 210px; }
        .quuid {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 12px; font-weight: 500; color: var(--teal);
        }
        .qalias { font-size: 12px; color: var(--faint); margin-top: 2px; }
        .qstage {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 10.5px; letter-spacing: .1em; padding: 5px 10px;
          border-radius: 6px; border: 1px solid; white-space: nowrap;
        }
        .qmeta {
          margin-left: auto; display: flex; gap: 16px; flex-wrap: wrap;
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 10.5px; letter-spacing: .06em; color: var(--faint);
        }
        .qopen {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 11px; letter-spacing: .1em; color: var(--muted);
          text-decoration: none; border: 1px solid var(--line-bright);
          border-radius: 7px; padding: 8px 13px;
          transition: color .18s, border-color .18s, transform .18s;
        }
        .qopen:hover { color: var(--teal); border-color: var(--teal); transform: translateY(-1px); }

        /* Featured approval panel */
        .feat-panel {
          border: 1px solid rgba(232,180,74,.35); border-radius: 12px;
          background: linear-gradient(180deg, rgba(232,180,74,.05), rgba(232,180,74,0)), var(--panel);
          padding: 22px;
        }
        .feat-title {
          font-family: 'Space Grotesk', system-ui, sans-serif;
          font-size: 18px; font-weight: 600; margin: 0 0 4px;
        }
        .feat-sub { margin: 0 0 18px; font-size: 13px; color: var(--muted); }
        .btn {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 12px; font-weight: 600; letter-spacing: .08em;
          border-radius: 8px; padding: 12px 18px; cursor: pointer;
          border: 1px solid transparent;
          transition: transform .2s ease, box-shadow .2s ease, border-color .2s ease, background .2s ease;
        }
        .btn-primary { background: var(--teal); color: #06251C; }
        .btn-primary:hover { transform: translateY(-2px); box-shadow: 0 12px 26px -14px rgba(69,208,165,.6); }
        .btn-primary:disabled { opacity: .45; cursor: not-allowed; transform: none; box-shadow: none; }
        .btn-ghost { background: transparent; color: var(--ink); border-color: var(--line-bright); }
        .btn-ghost:hover { border-color: var(--coral); color: var(--coral); transform: translateY(-2px); }
        .btn-amber { background: var(--amber); color: #2A1E05; }
        .btn-amber:hover { transform: translateY(-2px); box-shadow: 0 12px 26px -14px rgba(232,180,74,.6); }
        .confirm-box {
          border: 1px solid rgba(232,180,74,.5); border-radius: 10px;
          background: rgba(232,180,74,.08); padding: 16px 18px;
        }
        .confirm-box p { margin: 0 0 12px; font-size: 13.5px; line-height: 1.55; color: var(--ink); }
        .done-banner {
          border: 1px solid rgba(69,208,165,.5); border-radius: 10px;
          background: rgba(69,208,165,.08); padding: 14px 18px;
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 12px; letter-spacing: .08em; color: var(--teal); line-height: 1.6;
        }
        .back-banner {
          border: 1px solid rgba(242,109,109,.5); border-radius: 10px;
          background: rgba(242,109,109,.07); padding: 14px 18px;
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 12px; letter-spacing: .08em; color: var(--coral); line-height: 1.6;
        }
        .gate-micro {
          margin: 12px 2px 0; font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 10.5px; letter-spacing: .1em; color: var(--faint);
        }

        /* Audit */
        .audit { border: 1px solid var(--line); border-radius: 12px; background: var(--panel); padding: 8px 18px; }
        .audit-row {
          display: flex; align-items: flex-start; gap: 14px; padding: 12px 0;
          border-bottom: 1px dashed var(--line); animation: rvqRise .5s ease backwards;
        }
        .audit-row:last-child { border-bottom: none; }
        .audit-t {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 11px; color: var(--faint); flex: none; width: 108px; padding-top: 2px;
        }
        .audit-type {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 9.5px; letter-spacing: .14em; padding: 4px 9px;
          border-radius: 5px; border: 1px solid; flex: none; width: 96px; text-align: center; margin-top: 1px;
        }
        .audit-detail { font-size: 12.5px; color: var(--muted); line-height: 1.5; }
        .audit-kind {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 10px; color: var(--faint);
        }

        .rvq-footer {
          margin-top: 48px; padding-top: 18px; border-top: 1px solid var(--line);
          display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap;
        }
        .rvq-footer span {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 10px; letter-spacing: .16em; color: var(--faint);
        }
        .back-link {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 11px; letter-spacing: .1em; color: var(--muted);
          text-decoration: none; transition: color .2s;
        }
        .back-link:hover { color: var(--teal); }
      `}</style>

      <div className="rvq-gridbg" aria-hidden />
      <GlobalNav />

      <div className="rvq-wrap">
        {/* ---------- Header ---------- */}
        <header className="reveal">
          <span className="eyebrow">Manager Console · Review Queue</span>
          <h1 className="rvq-h1">Q2 2026 Final Reviews</h1>
          <p className="rvq-sub">AI drafted them. You amend them, discuss them, and — only you — approve them.</p>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginTop: 18 }}>
            <span className="chip">5 DOSSIERS · PAYMENTS / CHECKOUT / INFRA & DX</span>
            <span className="chip chip-hot">1 AWAITING HUMAN APPROVAL</span>
            <span className="chip chip-hot">1 CONTESTED ITEM OPEN</span>
          </div>
        </header>

        {/* ---------- Advisory ---------- */}
        <div className="advisory reveal" style={{ marginTop: 26, animationDelay: '90ms' }}>
          <div>
            <strong>⚠ AI DRAFTS ARE ADVISORY ONLY — APPROVAL IS YOURS</strong>
            <p>
              Nothing below becomes final until a human manager approves it. Contested items pause their
              judgment until resolved, and every approval, amendment, and send-back is written to the
              immutable audit trail under your UUID.
            </p>
          </div>
        </div>

        {/* ---------- Queue ---------- */}
        <div className="sec-head reveal" style={{ animationDelay: '150ms' }}>
          <span className="eyebrow">Queue · ordered by gate proximity</span>
          <h2 className="sec-h">Dossiers in flight</h2>
        </div>
        <div className="queue reveal" style={{ animationDelay: '200ms' }}>
          {REVIEWS.map((r, i) => (
            <div className="qrow" key={r.uuid} style={{ animationDelay: `${240 + i * 70}ms` }}>
              <div className="qid">
                <div className="quuid">{r.uuid}</div>
                <div className="qalias">{r.alias} · {r.team}</div>
              </div>
              <span className="qstage" style={{ color: TONE_COLORS[r.tone], borderColor: TONE_COLORS[r.tone] }}>
                {r.stage}
              </span>
              <div className="qmeta">
                <span>{r.disputes > 0 ? `${r.disputes} CONTESTED` : 'NO DISPUTES'}</span>
                <span>AI CONF · {r.confidence.toUpperCase()}</span>
                <span>UPD · {r.updated}</span>
              </div>
              <Link href={`/manager/developers/${r.uuid}`} className="qopen">OPEN DOSSIER →</Link>
            </div>
          ))}
        </div>

        {/* ---------- Featured approval ---------- */}
        <div className="sec-head reveal" style={{ animationDelay: '420ms' }}>
          <span className="eyebrow">Human gate · {FEATURED_UUID} {featuredRow ? `· ${featuredRow.alias}` : ''}</span>
          <h2 className="sec-h">Awaiting your final approval</h2>
        </div>
        <div className="feat-panel reveal" style={{ animationDelay: '470ms' }}>
          <h3 className="feat-title">Review lifecycle — {FEATURED_UUID}</h3>
          <p className="feat-sub">
            Every dossier travels this exact track. Stages 1–4 are preparation; stage 5 is the human gate.
            The AI can draft, amend on request, and re-evaluate — it can never approve.
          </p>
          <ReviewLifecycle stages={stages} />

          <div style={{ marginTop: 22 }}>
            {approveState === 'done' && (
              <div className="done-banner">
                ✓ FINAL APPROVAL RECORDED · {FEATURED_UUID} · Q2 2026 · APPROVER mgr-uuid-002 · AUDIT ENTRY WRITTEN · DOSSIER NOW IMMUTABLE
              </div>
            )}
            {sentBack && approveState !== 'done' && (
              <div className="back-banner">
                ⊘ RETURNED TO AI DRAFT · AMENDMENTS REQUESTED · LIFECYCLE RESTARTS AT STAGE 1 · AUDIT ENTRY WRITTEN
              </div>
            )}
            {approveState === 'confirm' && (
              <div className="confirm-box">
                <p>
                  Record final approval for <strong>{FEATURED_UUID}</strong> as{' '}
                  <strong>mgr-uuid-002</strong>? The Q2 dossier becomes final and immutable, and the
                  approval is written to the audit trail. This decision is yours — the AI has no vote here.
                </p>
                <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                  <button className="btn btn-amber" onClick={confirmApproval}>CONFIRM FINAL APPROVAL</button>
                  <button className="btn btn-ghost" onClick={() => setApproveState('idle')}>CANCEL</button>
                </div>
              </div>
            )}
            {approveState === 'idle' && !sentBack && (
              <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                <button className="btn btn-primary" onClick={() => setApproveState('confirm')}>
                  APPROVE & ARCHIVE
                </button>
                <button className="btn btn-ghost" onClick={sendBack}>
                  SEND BACK TO DRAFT
                </button>
              </div>
            )}
            <p className="gate-micro">
              ⚑ HUMAN GATE ENFORCED · FINAL REVIEW REQUIRES HUMAN APPROVAL · AI OUTPUT REMAINS ADVISORY UPSTREAM
            </p>
          </div>
        </div>

        {/* ---------- Audit ---------- */}
        <div className="sec-head reveal" style={{ animationDelay: '560ms' }}>
          <span className="eyebrow">Accountability · this queue</span>
          <h2 className="sec-h">Audit trail</h2>
        </div>
        <div className="audit reveal" style={{ animationDelay: '610ms' }}>
          {audit.map((a, i) => (
            <div className="audit-row" key={`${a.kind}-${i}`} style={{ animationDelay: `${650 + i * 60}ms` }}>
              <span className="audit-t">{a.t}</span>
              <span className="audit-type" style={{ color: a.color, borderColor: a.color }}>{a.type}</span>
              <div>
                <div className="audit-detail">{a.detail}</div>
                <div className="audit-kind">{a.kind}</div>
              </div>
            </div>
          ))}
        </div>

        {/* ---------- Footer ---------- */}
        <footer className="rvq-footer">
          <span>HUMAN GATE ENFORCED · AI DRAFTS ADVISORY · AUDIT TRAIL IMMUTABLE</span>
          <Link href="/manager" className="back-link">← MANAGER DASHBOARD</Link>
        </footer>
      </div>
    </main>
  );
}