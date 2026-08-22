/**
 * ReviewLifecycle — the human-approval gate, visualized.
 * p.md: "AI 生成草稿，经理修正，终审必须人工批准。"
 * Every review travels the same track; the approval stage is a HUMAN GATE
 * that no AI step can pass.
 */

export type StageState = 'done' | 'active' | 'pending' | 'blocked';

export interface ReviewStage {
  id: string;
  label: string;
  detail?: string;
  state: StageState;
  timestamp?: string;
  actor?: string;
  /** Marks the stage as a mandatory human decision point */
  gate?: boolean;
}

export default function ReviewLifecycle({ stages }: { stages: ReviewStage[] }) {
  return (
    <>
      <style>{`
        .rlc-scroll { overflow-x: auto; padding-bottom: 4px; }
        .rlc-track { display: flex; min-width: 760px; }
        .rlc-step { flex: 1; min-width: 122px; padding-right: 8px; }
        .rlc-node-row { display: flex; align-items: center; gap: 8px; }
        .rlc-node {
          width: 26px; height: 26px; flex: none; border-radius: 50%;
          display: flex; align-items: center; justify-content: center;
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 11px; font-weight: 600; border: 1.5px solid;
        }
        .rlc-done { background: var(--teal, #45D0A5); border-color: var(--teal, #45D0A5); color: #06251C; }
        .rlc-active {
          border-color: var(--amber, #E8B44A); color: var(--amber, #E8B44A);
          background: rgba(232,180,74,.1); animation: rlcPulse 2s infinite;
        }
        .rlc-pending { border-color: var(--line-bright, #2E4470); color: var(--faint, #64789B); }
        .rlc-blocked { border-color: var(--coral, #F26D6D); color: var(--coral, #F26D6D); background: rgba(242,109,109,.08); }
        @keyframes rlcPulse {
          0% { box-shadow: 0 0 0 0 rgba(232,180,74,.4); }
          70% { box-shadow: 0 0 0 8px rgba(232,180,74,0); }
          100% { box-shadow: 0 0 0 0 rgba(232,180,74,0); }
        }
        .rlc-line { flex: 1; height: 2px; background: var(--line, #1D2C47); border-radius: 2px; }
        .rlc-line-done { background: rgba(69,208,165,.55); }
        .rlc-label {
          margin-top: 10px; display: flex; gap: 6px; align-items: center; flex-wrap: wrap;
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 10px; font-weight: 500; letter-spacing: .14em;
          text-transform: uppercase; color: var(--ink, #E9EFF8);
        }
        .rlc-gate {
          font-size: 8.5px; letter-spacing: .12em; color: var(--amber, #E8B44A);
          border: 1px solid rgba(232,180,74,.45); border-radius: 4px; padding: 2px 6px;
        }
        .rlc-detail { margin: 5px 0 0; font-size: 11.5px; line-height: 1.45; color: var(--muted, #93A5C1); }
        .rlc-time {
          display: block; margin-top: 5px;
          font-family: 'IBM Plex Mono', ui-monospace, monospace;
          font-size: 9.5px; letter-spacing: .06em; color: var(--faint, #64789B);
        }
      `}</style>

      <div className="rlc-scroll">
        <div className="rlc-track">
          {stages.map((s, i) => {
            const glyph =
              s.state === 'done' ? '✓' : s.gate ? '⚑' : s.state === 'blocked' ? '!' : '';
            return (
              <div className="rlc-step" key={s.id}>
                <div className="rlc-node-row">
                  <span className={`rlc-node rlc-${s.state}`}>{glyph}</span>
                  {i < stages.length - 1 && (
                    <span className={`rlc-line ${s.state === 'done' ? 'rlc-line-done' : ''}`} />
                  )}
                </div>
                <div className="rlc-label">
                  {s.label}
                  {s.gate && <span className="rlc-gate">HUMAN GATE</span>}
                </div>
                {s.detail && <p className="rlc-detail">{s.detail}</p>}
                {s.timestamp && (
                  <span className="rlc-time">
                    {s.timestamp}
                    {s.actor ? ` · ${s.actor}` : ''}
                  </span>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </>
  );
}