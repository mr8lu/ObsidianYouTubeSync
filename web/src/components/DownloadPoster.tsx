import React, { useRef, useState } from 'react';
import { toPng } from 'html-to-image';
import type { RecapData } from '../api';
import { formatHourLabel } from './Charts';

export const DownloadPosterButton: React.FC<{
  recap: RecapData;
  ownerLabel?: string;
  className?: string;
  buttonLabel?: string;
}> = ({
  recap,
  ownerLabel,
  className = 'btn btn-primary',
  buttonLabel = 'Download 1080x1920 PNG',
}) => {
  const posterRef = useRef<HTMLDivElement | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const handleDownload = async (e: React.MouseEvent) => {
    e.stopPropagation();
    if (!posterRef.current || busy) return;
    setBusy(true);
    setErr(null);
    try {
      const dataUrl = await toPng(posterRef.current, {
        width: 1080,
        height: 1920,
        pixelRatio: 1,
        cacheBust: true,
        backgroundColor: '#0f0c20',
      });
      const link = document.createElement('a');
      link.download = `youtube-wrapped-${recap.year}.png`;
      link.href = dataUrl;
      link.click();
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Failed to generate image');
    } finally {
      setBusy(false);
    }
  };

  const topChannels = (recap.top_channels || []).slice(0, 5);
  const topTopics = (recap.top_topics?.length ? recap.top_topics : recap.top_domains || []).slice(0, 5);
  const streakLen = recap.longest_streak?.length ?? recap.streaks?.longest_streak?.length ?? 0;

  return (
    <>
      <button
        type="button"
        className={className}
        onClick={handleDownload}
        disabled={busy}
        aria-label={`Download ${recap.year} recap summary image`}
      >
        {busy ? 'Rendering PNG...' : buttonLabel}
      </button>
      {err && (
        <div className="alert alert-error" style={{ marginTop: '0.5rem' }}>
          {err}
        </div>
      )}

      <div className="poster-offscreen-wrapper" aria-hidden="true">
        <div
          ref={posterRef}
          style={{
            width: '1080px',
            height: '1920px',
            padding: '84px 76px',
            background:
              'linear-gradient(155deg, #1a0b2e 0%, #3b0d38 45%, #0f172a 100%)',
            color: '#f8f9fc',
            fontFamily:
              "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif",
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            boxSizing: 'border-box',
          }}
        >
          {/* Header */}
          <div>
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
              }}
            >
              <div style={{ fontSize: '34px', fontWeight: 900, letterSpacing: '-0.02em' }}>
                ▶ YouTube Wrapped{' '}
                <span
                  style={{
                    fontSize: '20px',
                    padding: '6px 16px',
                    borderRadius: '999px',
                    background: 'rgba(255, 56, 92, 0.28)',
                    color: '#ff9eb5',
                    marginLeft: '12px',
                  }}
                >
                  BETA
                </span>
              </div>
              <div style={{ fontSize: '44px', fontWeight: 900, color: '#ffb84d' }}>
                {recap.year}
              </div>
            </div>
            {ownerLabel && (
              <div
                style={{
                  marginTop: '12px',
                  fontSize: '24px',
                  color: 'rgba(255,255,255,0.75)',
                  fontWeight: 600,
                }}
              >
                {ownerLabel}
              </div>
            )}
          </div>

          {/* Hero Totals */}
          <div
            style={{
              background: 'rgba(0,0,0,0.32)',
              borderRadius: '36px',
              padding: '48px',
              border: '2px solid rgba(255,255,255,0.16)',
            }}
          >
            <div
              style={{
                fontSize: '24px',
                fontWeight: 800,
                textTransform: 'uppercase',
                letterSpacing: '0.08em',
                color: '#ff9eb5',
              }}
            >
              Estimated Watch Time
            </div>
            <div
              style={{
                fontSize: '108px',
                fontWeight: 900,
                lineHeight: 1.05,
                marginTop: '8px',
              }}
            >
              {Math.round(recap.estimated_minutes).toLocaleString()} min
            </div>
            <div style={{ fontSize: '32px', color: 'rgba(255,255,255,0.86)', marginTop: '10px' }}>
              {recap.total_hours.toLocaleString()} hours ·{' '}
              {recap.total_watches.toLocaleString()} videos ·{' '}
              {recap.unique_channels.toLocaleString()} channels
            </div>
          </div>

          {/* Two columns: Top Channels & Top Topics */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '36px' }}>
            <div
              style={{
                background: 'rgba(0,0,0,0.28)',
                borderRadius: '32px',
                padding: '40px',
                border: '1px solid rgba(255,255,255,0.14)',
              }}
            >
              <div
                style={{
                  fontSize: '24px',
                  fontWeight: 800,
                  textTransform: 'uppercase',
                  color: '#ffb84d',
                  marginBottom: '22px',
                }}
              >
                Top Channels
              </div>
              {topChannels.length === 0 ? (
                <div style={{ fontSize: '24px', opacity: 0.7 }}>No channel data</div>
              ) : (
                topChannels.map((c, idx) => (
                  <div
                    key={c.name}
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      fontSize: '26px',
                      fontWeight: 700,
                      marginBottom: '16px',
                    }}
                  >
                    <span
                      style={{
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        whiteSpace: 'nowrap',
                        maxWidth: '300px',
                      }}
                    >
                      {idx + 1}. {c.name}
                    </span>
                    <span style={{ color: '#cbd0e3' }}>{Math.round(c.minutes)}m</span>
                  </div>
                ))
              )}
            </div>

            <div
              style={{
                background: 'rgba(0,0,0,0.28)',
                borderRadius: '32px',
                padding: '40px',
                border: '1px solid rgba(255,255,255,0.14)',
              }}
            >
              <div
                style={{
                  fontSize: '24px',
                  fontWeight: 800,
                  textTransform: 'uppercase',
                  color: '#2dd4bf',
                  marginBottom: '22px',
                }}
              >
                Top Topics
              </div>
              {topTopics.length === 0 ? (
                <div style={{ fontSize: '24px', opacity: 0.7 }}>Topics pending</div>
              ) : (
                topTopics.map((t, idx) => (
                  <div
                    key={t.id}
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      fontSize: '26px',
                      fontWeight: 700,
                      marginBottom: '16px',
                    }}
                  >
                    <span
                      style={{
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        whiteSpace: 'nowrap',
                        maxWidth: '300px',
                      }}
                    >
                      {idx + 1}. {t.label}
                    </span>
                    <span style={{ color: '#cbd0e3' }}>{Math.round(t.minutes)}m</span>
                  </div>
                ))
              )}
            </div>
          </div>

          {/* Personality + Streak Banner */}
          <div
            style={{
              background: 'linear-gradient(135deg, rgba(255,56,92,0.32), rgba(167,139,250,0.32))',
              borderRadius: '32px',
              padding: '44px',
              border: '2px solid rgba(255,255,255,0.2)',
            }}
          >
            <div style={{ fontSize: '22px', fontWeight: 800, textTransform: 'uppercase', color: '#fde68a' }}>
              Viewer Personality
            </div>
            <div style={{ fontSize: '52px', fontWeight: 900, marginTop: '6px' }}>
              {recap.archetype || 'The Curious Viewer'}
            </div>
            <div
              style={{
                display: 'flex',
                gap: '40px',
                marginTop: '24px',
                fontSize: '26px',
                fontWeight: 700,
              }}
            >
              <span>Longest Streak: {streakLen} days</span>
              <span>Peak Hour: {formatHourLabel(recap.busiest_hour?.hour ?? 20)}</span>
              <span>Active Days: {recap.days_active}</span>
            </div>
          </div>

          {/* Footer */}
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              fontSize: '22px',
              color: 'rgba(255,255,255,0.68)',
              fontWeight: 600,
            }}
          >
            <span>made with YouTube Wrapped beta</span>
            <span>Not affiliated with YouTube or Google</span>
          </div>
        </div>
      </div>
    </>
  );
};
