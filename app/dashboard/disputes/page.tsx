/**
 * /dashboard/disputes — the developer's right to contest AI output.
 * p.md Milestone 4: "开发者可以质疑 AI 判断。"
 * Filing a dispute pauses the judgment, attaches counter-evidence, notifies
 * the manager — and the AI never resolves a dispute about itself alone.
 */
'use client';

import { useState } from 'react';
import Link from 'next/link';
import GlobalNav from '@/components/GlobalNav';

/* ------------------------------------------------------------------ */
/* Mock AI claims about eng-uuid-003 + evidence registry               */
/* ------------------------------------------------------------------ */

type ClaimKind = 'RISK FLAG' | 'SCORE INPUT' | 'BLINDSPOT';
type ClaimStatus = 'open' | 'pending' | 'accepted';

interface AiClaim {
  id: string;
  kind: ClaimKind;
  claim: string;
  source: string;
  status: ClaimStatus;
  note?: string;
  citations: { type: string; ref: string }[];
}

const CLAIMS: AiClaim[] = [
  {
    id: 'cl-1',
    kind: 'RISK FLAG',
    claim: 'Median review latency rose from 5h to 9h in May.',
    source: 'Collaboration vector input · review-timestamp analysis',
    status: 'pending',
    note: 'Filed Jul 24 · judgment paused · manager review scheduled Jul 29',
    citations: [
      { type: 'PR', ref: 'PR #1466' },
      { type: 'PR', ref: 'PR #1478' },
    ],
  },
  {
    id: 'cl-2',
    kind: 'SCORE INPUT',
    claim: 'Bug injection rate 3.1% — 2 defects traced back to PR #1473.',
    source: 'Quality vector input · defect cross-reference',
    status: 'open',
    citations: [
      { type: 'PR', ref: 'PR #1473' },
      { type: 'DOC', ref: 'DEFECT-Q2' },
    ],
  },
  {
    id: 'cl-3',
    kind: 'SCORE INPUT',
    claim: 'Story-point throughput fell 22% between May 12–31.',
    source: 'Impact vector input · Jira velocity window',
    status: 'open',
    citations: [{ type: 'JIRA', ref: 'PAY-341' }],
  },
  {
    id: 'cl-4',
    kind: 'BLINDSPOT',
    claim: 'May velocity dip attributed to SEV-2 firefighting (INC-2291).',
    source: 'Context engine attribution · resolved blind spot',
    status: 'accepted',
    note: 'Confirmed by context engine · attribution stands · no action needed',
    citations: [
      { type: 'INCIDENT', ref: 'INC-2291' },
      { type: 'PR', ref: 'PR #1509' },
    ],
  },
  {
    id: 'cl-5',
    kind: 'SCORE INPUT',
    claim: '≈6 hrs/week mentoring detected via co-authorship on ONB-77.',
    source: 'Mentorship vector input · co-authorship + review sentiment',
    status: 'accepted',
    note: 'Counts toward mentorship score — never deducted from velocity',
    citations: [
      { type: 'JIRA', ref: 'ONB-77' },
      { type: 'PR', ref: 'PR #1489' },
    ],
  },
];

const EVIDENCE_POOL = [
  { id: 'ev-1', type: 'PR', ref: 'PR #1509', title: 'SEV-2 hotfix + postmortem actions' },
  { id: 'ev-2', type: 'DOC', ref: 'RUN-44', title: 'Payments on-call runbook' },
  { id: 'ev-3', type: 'JIRA', ref: 'PAY-341', title: 'Unplanned work spike — payments rotation' },
  { id: 'ev-4', type: 'DOC', ref: 'GRAF-118', title: 'Latency dashboard — before/after' },
  { id: 'ev-5', type: 'SONAR', ref: 'SCAN #2210', title: 'Complexity & coverage delta' },
  { id: 'ev-6', type: 'CI', ref: 'RUN #8841', title: 'Pipeline timing comparison' },
  { id: 'ev-7', type: 'INCIDENT', ref: 'INC-2307', title: 'Webhook timeout storm' },
];

const KIND_COLORS: Record<ClaimKind, string> = {
  'RISK FLAG': 'var(--coral)',
  'SCORE INPUT': 'var(--sky)',
  BLINDSPOT: 'var(--lime)',
};

const TYPE_COLORS: Record<string, string> = {
  PR: 'var(--teal)', COMMIT: 'var(--lime)', JIRA: 'var(--sky)',
  CI: 'var(--orange)', INCIDENT: 'var(--coral)', DOC: 'var(--slate)', SONAR: 'var(--amber)',
};

function nowStr(): string {
  return new Date().toLocaleString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}

/* ------------------------------------------------------------------ */
/* Page                                                                */
/* ------------------------------------------------------------------ */

export default function DisputesPage() {
  const [openId, setOpenId] = useState<string | null>(null);
  const [drafts, setDrafts] = useState<Record<string, { text: string; evidence: string[] }>>({});
  const [filed, setFiled] = useState<Record<string, string>>({});

  function getDraft(id: string) {
    return drafts[id] ?? { text: '', evidence: [] };
  }

  function toggleEvidence(claimId: string, evId: string) {
    setDrafts((prev) => {
      const d = prev[claimId] ?? { text: '', evidence: [] };
      const has = d.evidence.includes(evId);
      return {
        ...prev,
        [claimId]: { ...d, evidence: has ? d.evidence.filter((x) => x !== evId) : [...d.evidence, evId] },
      };
    });
  }

  function setText(claimId: string, text: string) {
    setDrafts((prev) => ({ ...prev, [claimId]: { ...(prev[claimId] ?? { evidence: [] }), text } }));
  }

  function fileDispute(claimId: string) {
    setFiled((prev) => ({ ...prev, [claimId]: nowStr() }));
    setOpenId(null);
  }

  function statusOf(c: AiClaim): ClaimStatus {
    return filed[c.id] ? 'pending' : c.status;
  }

  return (
    <main className="dsp-page">
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap');
        :root {
          --bg:#0A1220; --panel:#101B30; --line:#1D2C47; --line-bright:#2E4470;
          --ink:#E9EFF8; --muted:#93A5C1; --faint:#64789B;
          --teal:#45D0A5; --sky:#62B6F7; --orange:#F5A15C; --lime:#A8D94F;
          --slate:#93A3BC; --coral:#F26D6D; --amber:#E8B44A;
        }
        .dsp-page {
          min-height: 100vh; color: var(--ink);
          font-family: 'IBM Plex Sans', system-ui, sans-serif;
          background:
            radial-gradient(900px 500px at 90% -10%, rgba(242,109,109,.06), transparent 60%),
            radial-gradient(820px 520px at 6% 20%, rgba(69,208,165,.07), transparent 55%),
            var(--bg);
        }
        .dsp-gridbg {
          position: fixed; inset: 0; pointer-events: none; z-index: 0;
          background-image:
            linear-gradient(rgba(98,182,247,.05) 1px, transparent 1px),
            linear-gradient(90deg, rgba(98,182,247,.05) 1px, transparent 1px);
          background-size: 44px 44px;
          -webkit-mask-image: radial-gradient(ellipse 95% 75% at 50% 0%, #000 25%, transparent 78%);
          mask-image: radial-gradient(ellipse 95% 75% at 50% 0%, #000 25%, transparent 78%);
        }
        .dsp-wrap { position: relative; z-index: 1; max-width: 900px; margin: 0 auto; padding: 40px 24px 72px; }
        .eyebrow {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 11px; font-weight: 500; letter-spacing: .2em;
          text-transform: uppercase; color: var(--faint);
        }
        .dsp-h1 {
          font-family: 'Space Grotesk', system-ui, sans-serif;
          font-size: 38px; font-weight: 700; letter-spacing: -0.02em; margin: 10px 0 6px; line-height: 1.05;
        }
        .dsp-sub { margin: 0; color: var(--muted); font-size: 15px; }
        .chip {
          display: inline-flex; align-items: center; gap: 7px;
          border: 1px solid var(--line); background: rgba(255,255,255,.02);
          border-radius: 999px; padding: 6px 12px;
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 12px; font-weight: 500; color: var(--muted);
        }
        .chip-uuid { color: var(--teal); border-color: rgba(69,208,165,.35); }
        .reveal { animation: dspRise .6s ease backwards; }
        @keyframes dspRise { from { opacity: 0; transform: translateY(14px); } }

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

        /* How disputes work */
        .steps {
          display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
          border: 1px solid var(--line); border-radius: 10px; overflow: hidden; background: rgba(255,255,255,.015);
        }
        .step { padding: 14px 18px; border-right: 1px solid var(--line); }
        .step:last-child { border-right: none; }
        .step b {
          display: block; font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 10px; letter-spacing: .18em; color: var(--teal); margin-bottom: 6px;
        }
        .step span { font-size: 13px; color: var(--muted); line-height: 1.5; }

        .sec-head { margin: 38px 0 16px; }
        .sec-h {
          font-family: 'Space Grotesk', system-ui, sans-serif;
          font-size: 22px; font-weight: 600; letter-spacing: -0.01em; margin: 6px 0 0;
        }

        /* Claim cards */
        .claim {
          background: var(--panel); border: 1px solid var(--line); border-radius: 12px;
          padding: 20px; transition: border-color .22s ease, transform .22s ease;
          animation: dspRise .6s ease backwards;
        }
        .claim:hover { border-color: var(--line-bright); transform: translateY(-2px); }
        .claim-top { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }
        .kind-chip {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 9.5px; letter-spacing: .14em; padding: 4px 9px;
          border-radius: 5px; border: 1px solid;
        }
        .status-chip {
          margin-left: auto;
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 9.5px; letter-spacing: .12em; padding: 4px 9px;
          border-radius: 5px; border: 1px solid;
        }
        .st-open { color: var(--slate); border-color: rgba(147,163,188,.4); }
        .st-pending { color: var(--amber); border-color: rgba(232,180,74,.5); background: rgba(232,180,74,.06); }
        .st-accepted { color: var(--teal); border-color: rgba(69,208,165,.45); }
        .claim-text {
          margin: 0 0 6px; font-size: 15.5px; line-height: 1.5; font-weight: 500;
        }
        .claim-source {
          margin: 0 0 12px; font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 10.5px; letter-spacing: .06em; color: var(--faint);
        }
        .cites { display: flex; flex-wrap: wrap; gap: 8px; }
        .cite {
          display: inline-flex; align-items: center; gap: 6px;
          border: 1px solid var(--line); border-radius: 6px; padding: 4px 9px;
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 11px; font-weight: 500; color: var(--muted); text-decoration: none;
        }
        .cite-type { font-size: 9px; letter-spacing: .12em; }
        .claim-note {
          margin: 12px 0 0; font-size: 12.5px; line-height: 1.55; color: var(--muted);
          border-left: 2px solid var(--line-bright); padding-left: 10px;
        }

        .btn {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 12px; font-weight: 600; letter-spacing: .08em;
          border-radius: 8px; padding: 11px 16px; cursor: pointer;
          border: 1px solid transparent;
          transition: transform .2s ease, box-shadow .2s ease, border-color .2s ease;
        }
        .btn-coral { background: transparent; color: var(--coral); border-color: rgba(242,109,109,.5); }
        .btn-coral:hover { transform: translateY(-2px); box-shadow: 0 10px 22px -14px rgba(242,109,109,.6); }
        .btn-primary { background: var(--teal); color: #06251C; }
        .btn-primary:hover { transform: translateY(-2px); box-shadow: 0 12px 26px -14px rgba(69,208,165,.6); }
        .btn-primary:disabled { opacity: .4; cursor: not-allowed; transform: none; box-shadow: none; }
        .btn-ghost { background: transparent; color: var(--muted); border-color: var(--line-bright); }
        .btn-ghost:hover { color: var(--ink); border-color: var(--muted); }

        /* Dispute form */
        .dform {
          margin-top: 14px; border: 1px solid rgba(242,109,109,.35); border-radius: 10px;
          background: rgba(242,109,109,.05); padding: 16px;
        }
        .dform-k {
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 10px; letter-spacing: .16em; color: var(--coral); margin-bottom: 10px; display: block;
        }
        .ev-pool { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
        .ev-btn {
          display: inline-flex; align-items: center; gap: 6px;
          border: 1px solid var(--line); border-radius: 6px; padding: 5px 10px;
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 11px; font-weight: 500; color: var(--muted);
          background: transparent; cursor: pointer;
          transition: border-color .18s, color .18s, background .18s, transform .18s;
        }
        .ev-btn:hover { border-color: var(--teal); color: var(--ink); transform: translateY(-1px); }
        .ev-sel { border-color: var(--teal); color: var(--teal); background: rgba(69,208,165,.08); }
        .dform textarea {
          width: 100%; box-sizing: border-box; min-height: 74px; resize: vertical;
          background: rgba(10,18,32,.6); color: var(--ink);
          border: 1px solid var(--line-bright); border-radius: 8px;
          padding: 10px 12px; font-family: 'IBM Plex Sans', system-ui, sans-serif; font-size: 13px; line-height: 1.5;
          outline: none; transition: border-color .2s;
        }
        .dform textarea:focus { border-color: var(--teal); }
        .dform-micro {
          margin: 10px 0 12px; font-size: 11.5px; line-height: 1.5; color: var(--faint);
        }
        .filed-box {
          margin-top: 14px; border: 1px solid rgba(232,180,74,.5); border-radius: 10px;
          background: rgba(232,180,74,.07); padding: 13px 16px;
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 11px; letter-spacing: .06em; color: var(--amber); line-height: 1.7;
        }

        .dsp-footer {
          margin-top: 48px; padding-top: 18px; border-top: 1px solid var(--line);
          display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap;
        }
        .dsp-footer span {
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

      <div className="dsp-gridbg" aria-hidden />
      <GlobalNav />

      <div className="dsp-wrap">
        {/* ---------- Header ---------- */}
        <header className="reveal">
          <span className="eyebrow">Developer Console · Contest AI Output</span>
          <h1 className="dsp-h1">Dispute an AI Judgment</h1>
          <p className="dsp-sub">
            Every AI claim about you can be contested with evidence. Disputing is a right, not an escalation.
          </p>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginTop: 18 }}>
            <span className="chip chip-uuid">UUID · eng-uuid-003</span>
            <span className="chip">Q2 2026 · 5 AI CLAIMS SHOWN</span>
            <span className="chip">1 CONTESTED · PENDING MANAGER</span>
          </div>
        </header>

        {/* ---------- Advisory ---------- */}
        <div className="advisory reveal" style={{ marginTop: 26, animationDelay: '90ms' }}>
          <div>
            <strong>⚠ AI OUTPUT IS ADVISORY ONLY — INCLUDING EVERYTHING ON THIS PAGE</strong>
            <p>
              When you file a dispute, the judgment is paused, your counter-evidence is attached, and your
              manager reviews both sides. The AI re-evaluates with your evidence, but it never resolves a
              dispute about itself alone — a human decides.
            </p>
          </div>
        </div>

        {/* ---------- How disputes work ---------- */}
        <div className="steps reveal" style={{ marginTop: 14, animationDelay: '150ms' }}>
          <div className="step">
            <b>STEP 1 · FILE</b>
            <span>Pick the claim, attach evidence from the registry, add counter-context.</span>
          </div>
          <div className="step">
            <b>STEP 2 · PAUSE</b>
            <span>The judgment stops feeding scores and drafts. Your manager is notified.</span>
          </div>
          <div className="step">
            <b>STEP 3 · HUMAN DECISION</b>
            <span>Manager weighs both sides with you. Resolution is recorded in the audit trail.</span>
          </div>
        </div>

        {/* ---------- Claims ---------- */}
        <div className="sec-head reveal" style={{ animationDelay: '210ms' }}>
          <span className="eyebrow">AI claims about you · Q2 2026 · with sources</span>
          <h2 className="sec-h">What the system currently believes</h2>
        </div>

        <div style={{ display: 'grid', gap: 14 }}>
          {CLAIMS.map((c, i) => {
            const st = statusOf(c);
            const d = getDraft(c.id);
            const isOpen = openId === c.id;
            const canFile = d.evidence.length > 0 || d.text.trim().length > 0;
            return (
              <div className="claim" key={c.id} style={{ animationDelay: `${260 + i * 80}ms` }}>
                <div className="claim-top">
                  <span className="kind-chip" style={{ color: KIND_COLORS[c.kind], borderColor: KIND_COLORS[c.kind] }}>
                    {c.kind}
                  </span>
                  {st === 'open' && <span className="status-chip st-open">OPEN FOR DISPUTE</span>}
                  {st === 'pending' && <span className="status-chip st-pending">CONTESTED · PENDING MANAGER</span>}
                  {st === 'accepted' && <span className="status-chip st-accepted">ACCEPTED · CONTEXT CONFIRMED</span>}
                </div>

                <p className="claim-text">{c.claim}</p>
                <p className="claim-source">SOURCE · {c.source}</p>

                <div className="cites">
                  {c.citations.map((ct, j) => (
                    <span className="cite" key={j}>
                      <span className="cite-type" style={{ color: TYPE_COLORS[ct.type] ?? 'var(--slate)' }}>
                        {ct.type}
                      </span>
                      {ct.ref}
                    </span>
                  ))}
                </div>

                {/* Pending (seeded or freshly filed) */}
                {st === 'pending' && (
                  <>
                    {filed[c.id] ? (
                      <div className="filed-box">
                        ⚑ DISPUTE FILED {filed[c.id]} · JUDGMENT PAUSED · mgr-uuid-002 NOTIFIED ·
                        AI RE-EVALUATING WITH YOUR EVIDENCE ({d.evidence.length} ITEM{d.evidence.length === 1 ? '' : 'S'}
                        {d.text.trim() ? ' + COUNTER-CONTEXT' : ''}) · FINAL CALL REMAINS HUMAN
                      </div>
                    ) : (
                      <p className="claim-note">{c.note}</p>
                    )}
                  </>
                )}

                {/* Accepted */}
                {st === 'accepted' && c.note && <p className="claim-note">{c.note}</p>}

                {/* Open → dispute CTA / form */}
                {st === 'open' && !isOpen && (
                  <div style={{ marginTop: 14 }}>
                    <button className="btn btn-coral" onClick={() => setOpenId(c.id)}>
                      ⚑ CONTEST WITH EVIDENCE
                    </button>
                  </div>
                )}

                {st === 'open' && isOpen && (
                  <div className="dform">
                    <span className="dform-k">COUNTER-EVIDENCE · SELECT FROM REGISTRY</span>
                    <div className="ev-pool">
                      {EVIDENCE_POOL.map((ev) => {
                        const sel = d.evidence.includes(ev.id);
                        return (
                          <button
                            key={ev.id}
                            className={`ev-btn ${sel ? 'ev-sel' : ''}`}
                            onClick={() => toggleEvidence(c.id, ev.id)}
                            title={ev.title}
                          >
                            <span className="cite-type" style={{ color: TYPE_COLORS[ev.type] ?? 'var(--slate)' }}>
                              {ev.type}
                            </span>
                            {sel ? '✓ ' : ''}{ev.ref}
                          </button>
                        );
                      })}
                    </div>
                    <textarea
                      placeholder="Counter-context (optional but encouraged): what was the AI missing?"
                      value={d.text}
                      onChange={(e) => setText(c.id, e.target.value)}
                    />
                    <p className="dform-micro">
                      Attach at least one evidence item or write counter-context. Filing pauses this judgment
                      immediately — it stops feeding your scores and AI drafts until resolved.
                    </p>
                    <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                      <button className="btn btn-primary" disabled={!canFile} onClick={() => fileDispute(c.id)}>
                        FILE DISPUTE → PAUSE JUDGMENT
                      </button>
                      <button className="btn btn-ghost" onClick={() => setOpenId(null)}>
                        CANCEL
                      </button>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {/* ---------- Footer ---------- */}
        <footer className="dsp-footer">
          <span>RIGHT TO DISPUTE · JUDGMENTS PAUSE ON FILING · HUMANS DECIDE · AUDIT TRAIL RECORDS</span>
          <Link href="/dashboard" className="back-link">← DEVELOPER CONSOLE</Link>
        </footer>
      </div>
    </main>
  );
}