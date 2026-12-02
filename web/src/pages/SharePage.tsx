import React, { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  api,
  type RecapData,
  type ShareLinkCreated,
  type ShareLinkRecord,
} from '../api';
import { DownloadPosterButton } from '../components/DownloadPoster';

export const SharePage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const yearParam = searchParams.get('year');
  const selectedYear = yearParam ? Number(yearParam) : undefined;

  const [recap, setRecap] = useState<RecapData | null>(null);
  const [shares, setShares] = useState<ShareLinkRecord[]>([]);
  const [latestCreated, setLatestCreated] = useState<ShareLinkCreated | null>(null);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [recapData, sharesRes] = await Promise.all([
        api.getRecap(selectedYear),
        api.listShares(),
      ]);
      setRecap(recapData);
      setShares(sharesRes.shares || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load sharing page');
    } finally {
      setLoading(false);
    }
  }, [selectedYear]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleCreateShare = async () => {
    setCreating(true);
    setError(null);
    setCopied(false);
    try {
      const created = await api.createShare(recap?.year);
      setLatestCreated(created);
      const updated = await api.listShares();
      setShares(updated.shares || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create share link');
    } finally {
      setCreating(false);
    }
  };

  const handleCopy = async (urlPath: string) => {
    const fullUrl = `${window.location.origin}${urlPath}`;
    try {
      await navigator.clipboard.writeText(fullUrl);
      setCopied(true);
    } catch {
      setCopied(true);
    }
  };

  const handleRevoke = async (shareId: number) => {
    setError(null);
    try {
      await api.revokeShare(shareId);
      if (latestCreated && latestCreated.id === shareId) {
        setLatestCreated(null);
      }
      const updated = await api.listShares();
      setShares(updated.shares || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to revoke share link');
    }
  };

  if (loading) {
    return (
      <div className="page-container">
        <div className="panel" style={{ textAlign: 'center' }}>
          <h2 style={{ margin: 0 }}>Loading share options...</h2>
        </div>
      </div>
    );
  }

  if (!recap || recap.total_watches === 0) {
    return (
      <div className="page-container" style={{ maxWidth: '580px', textAlign: 'center' }}>
        <div className="panel">
          <h1 style={{ marginTop: 0, fontSize: '1.6rem', fontWeight: 900 }}>
            Upload History to Share
          </h1>
          <p style={{ color: 'var(--text-secondary)', marginBottom: '1.25rem' }}>
            Once you upload your Google Takeout file, you can create read-only share links and
            download a 1080×1920 summary card.
          </p>
          <Link to="/upload" className="btn btn-primary">
            Upload Google Takeout
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="page-container" style={{ maxWidth: '720px' }}>
      <div className="panel" style={{ marginBottom: '1.25rem' }}>
        <h1 style={{ margin: '0 0 0.4rem', fontSize: '1.6rem', fontWeight: 900 }}>
          Share &amp; Download Your {recap.year} Recap
        </h1>
        <p style={{ margin: '0 0 1.25rem', color: 'var(--text-secondary)' }}>
          Shared links expose only sanitized year-level aggregates (never your email, raw history,
          or individual video timestamps). You can revoke any link immediately.
        </p>

        {error && (
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        )}

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem' }}>
          <button
            type="button"
            className="btn btn-primary"
            onClick={handleCreateShare}
            disabled={creating}
          >
            {creating ? 'Creating Share Link...' : 'Create Public Share Link'}
          </button>
          <DownloadPosterButton
            recap={recap}
            buttonLabel="Download Image (1080×1920 PNG)"
            className="btn btn-secondary"
          />
        </div>

        {latestCreated && (
          <div
            style={{
              marginTop: '1.25rem',
              padding: '1rem',
              borderRadius: 'var(--radius-md)',
              background: 'var(--bg-card)',
              border: '1px solid rgba(52, 211, 153, 0.45)',
            }}
          >
            <div style={{ fontSize: '0.82rem', fontWeight: 800, color: 'var(--success)', textTransform: 'uppercase' }}>
              Active Share Link Ready
            </div>
            <div
              style={{
                display: 'flex',
                flexWrap: 'wrap',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '0.6rem',
                marginTop: '0.45rem',
              }}
            >
              <code
                style={{
                  padding: '0.45rem 0.7rem',
                  borderRadius: 'var(--radius-sm)',
                  background: 'var(--bg-deep)',
                  color: 'var(--text-primary)',
                  fontSize: '0.92rem',
                  wordBreak: 'break-all',
                }}
              >
                {`${window.location.origin}${latestCreated.url_path}`}
              </code>
              <div style={{ display: 'flex', gap: '0.5rem' }}>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => handleCopy(latestCreated.url_path)}
                  aria-label="Copy share link URL"
                >
                  {copied ? 'Copied!' : 'Copy URL'}
                </button>
                <Link
                  to={latestCreated.url_path}
                  className="btn btn-secondary"
                  aria-label="Preview public share link"
                >
                  Preview
                </Link>
                <button
                  type="button"
                  className="btn btn-danger"
                  onClick={() => handleRevoke(latestCreated.id)}
                  aria-label="Revoke this share link"
                >
                  Revoke
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="panel">
        <h2 style={{ margin: '0 0 0.85rem', fontSize: '1.2rem', fontWeight: 800 }}>
          Your Share Links
        </h2>
        {shares.length === 0 ? (
          <p style={{ color: 'var(--text-secondary)', margin: 0 }}>
            No share links created yet.
          </p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
            {shares.map((s) => {
              const isRevoked = Boolean(s.revoked_at);
              return (
                <div
                  key={s.id}
                  className="story-bar-item"
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    flexWrap: 'wrap',
                    gap: '0.5rem',
                  }}
                >
                  <div>
                    <div style={{ fontWeight: 700 }}>
                      {s.year} Recap Share #{s.id}
                    </div>
                    <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                      Created {new Date(s.created_at).toLocaleString()} · Token hash{' '}
                      <code>{s.token_hash.slice(0, 10)}…</code>
                    </div>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <span className="beta-pill">
                      {isRevoked ? 'Revoked' : 'Active'}
                    </span>
                    {!isRevoked && (
                      <button
                        type="button"
                        className="btn btn-danger"
                        style={{ padding: '0.35rem 0.75rem', fontSize: '0.84rem' }}
                        onClick={() => handleRevoke(s.id)}
                        aria-label={`Revoke share link ${s.id}`}
                      >
                        Revoke
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};
