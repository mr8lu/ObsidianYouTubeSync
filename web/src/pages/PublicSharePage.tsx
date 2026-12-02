import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api, type PublicShareResponse } from '../api';
import { StoryDeck } from '../components/StoryDeck';
import { DownloadPosterButton } from '../components/DownloadPoster';

export const PublicSharePage: React.FC = () => {
  const { token } = useParams<{ token: string }>();
  const [data, setData] = useState<PublicShareResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    let active = true;
    setLoading(true);
    setError(null);
    api
      .getPublicShare(token)
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : 'This share link was not found or has been revoked.',
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [token]);

  if (loading) {
    return (
      <div className="page-container" style={{ textAlign: 'center', paddingTop: '4rem' }}>
        <div className="panel">
          <h2 style={{ margin: 0 }}>Loading shared YouTube Wrapped recap...</h2>
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="page-container" style={{ maxWidth: '540px', textAlign: 'center', paddingTop: '3rem' }}>
        <div className="panel">
          <h1 style={{ marginTop: 0, fontSize: '1.5rem', fontWeight: 900 }}>
            Share Link Unavailable
          </h1>
          <p style={{ color: 'var(--text-secondary)' }}>
            {error || 'This link may have been revoked or does not exist.'}
          </p>
          <Link to="/" className="btn btn-primary">
            Go to YouTube Wrapped (beta)
          </Link>
        </div>
        <footer className="disclaimer-note">
          made with YouTube Wrapped beta · Not affiliated with YouTube or Google
        </footer>
      </div>
    );
  }

  return (
    <div>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '0.5rem',
          padding: '0.6rem 1.25rem 0',
          maxWidth: '520px',
          margin: '0 auto',
        }}
      >
        <div style={{ fontSize: '0.88rem', fontWeight: 700, color: 'var(--text-secondary)' }}>
          Shared by <strong>{data.display_name}</strong> ({data.year})
        </div>
        <DownloadPosterButton
          recap={data.recap}
          ownerLabel={data.display_name}
          buttonLabel="Download PNG"
          className="btn btn-secondary"
        />
      </div>

      <StoryDeck
        recap={data.recap}
        isPublic={true}
        ownerLabel={data.display_name}
      />

      <footer
        style={{
          textAlign: 'center',
          padding: '0.85rem 1rem 1.5rem',
          fontSize: '0.84rem',
          color: 'var(--text-muted)',
        }}
      >
        <strong>made with YouTube Wrapped beta</strong> · Read-only aggregate snapshot with no
        personal identifiers · <Link to="/">Create your own</Link>
      </footer>
    </div>
  );
};
