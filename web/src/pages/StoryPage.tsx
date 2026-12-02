import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { api, type RecapData } from '../api';
import { StoryDeck } from '../components/StoryDeck';

export const StoryPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const yearParam = searchParams.get('year');
  const selectedYear = yearParam ? Number(yearParam) : undefined;

  const [recap, setRecap] = useState<RecapData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadRecap = useCallback(async (yr?: number) => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getRecap(yr);
      setRecap(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load recap');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRecap(selectedYear);
  }, [loadRecap, selectedYear]);

  if (loading) {
    return (
      <div className="page-container" style={{ textAlign: 'center', paddingTop: '4rem' }}>
        <div className="panel">
          <h2 style={{ margin: 0 }}>Loading your Recap Story...</h2>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="page-container">
        <div className="panel">
          <div className="alert alert-error">{error}</div>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => loadRecap(selectedYear)}
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (!recap || recap.total_watches === 0) {
    return (
      <div className="page-container" style={{ maxWidth: '580px', textAlign: 'center' }}>
        <div className="panel">
          <h1 style={{ marginTop: 0, fontSize: '1.6rem', fontWeight: 900 }}>
            No Watch History Yet
          </h1>
          <p style={{ color: 'var(--text-secondary)', marginBottom: '1.35rem' }}>
            Upload your Google Takeout watch-history file to generate your interactive Recap Story.
          </p>
          <Link to="/upload" className="btn btn-primary">
            Upload Google Takeout
          </Link>
        </div>
      </div>
    );
  }

  const years = recap.available_years || [];

  return (
    <div>
      {years.length > 1 && (
        <div
          style={{
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center',
            gap: '0.5rem',
            padding: '0.5rem 1rem 0',
          }}
        >
          <label
            htmlFor="story-year-select"
            style={{ fontSize: '0.85rem', fontWeight: 700, color: 'var(--text-secondary)' }}
          >
            Year:
          </label>
          <select
            id="story-year-select"
            className="input"
            style={{ padding: '0.3rem 0.65rem' }}
            value={recap.year}
            onChange={(e) => setSearchParams({ year: e.target.value })}
          >
            {years.map((yr) => (
              <option key={yr} value={yr}>
                {yr}
              </option>
            ))}
          </select>
        </div>
      )}
      <StoryDeck
        recap={recap}
        onOpenShare={() => navigate(`/share?year=${recap.year}`)}
        onOpenDashboard={() => navigate(`/dashboard?year=${recap.year}`)}
      />
    </div>
  );
};
