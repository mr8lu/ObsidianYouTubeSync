import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { api, type RecapData, type UploadRecord } from '../api';
import {
  DayOfWeekSvg,
  DomainDonutSvg,
  EstimatedBadge,
  HourlyHistogramSvg,
  MonthlySeriesSvg,
  formatHourLabel,
} from '../components/Charts';
import { DownloadPosterButton } from '../components/DownloadPoster';

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const yearParam = searchParams.get('year');
  const selectedYear = yearParam ? Number(yearParam) : undefined;

  const [recap, setRecap] = useState<RecapData | null>(null);
  const [uploads, setUploads] = useState<UploadRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async (yr?: number, refresh = false) => {
    setLoading(true);
    setError(null);
    try {
      const [recapRes, uploadsRes] = await Promise.all([
        api.getRecap(yr, refresh),
        api.listUploads(),
      ]);
      setRecap(recapRes);
      setUploads(uploadsRes.uploads || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData(selectedYear);
  }, [loadData, selectedYear]);

  if (loading) {
    return (
      <div className="page-container">
        <div className="panel" style={{ textAlign: 'center' }}>
          <h2 style={{ margin: 0 }}>Loading your dashboard...</h2>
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
            onClick={() => loadData(selectedYear)}
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (!recap || (recap.total_watches === 0 && uploads.length === 0)) {
    return (
      <div className="page-container" style={{ maxWidth: '620px', textAlign: 'center' }}>
        <div className="panel">
          <h1 style={{ marginTop: 0, fontSize: '1.7rem', fontWeight: 900 }}>
            Welcome to YouTube Wrapped (beta)
          </h1>
          <p style={{ color: 'var(--text-secondary)', marginBottom: '1.35rem' }}>
            You haven&apos;t uploaded a Google Takeout watch-history file yet. Import your history
            to unlock your swipeable story cards, topic ontology breakdown, and downloadable poster.
          </p>
          <Link to="/upload" className="btn btn-primary">
            Upload Google Takeout
          </Link>
        </div>
      </div>
    );
  }

  const years = recap.available_years || [];
  const topChannels = (recap.top_channels || []).slice(0, 8);
  const maxChanMin = Math.max(1, ...topChannels.map((c) => c.minutes || 1));
  const topDomains = (recap.top_domains || []).slice(0, 6);
  const topLeaves = (recap.top_topics || []).slice(0, 10);
  const longestStreak = recap.longest_streak ?? recap.streaks?.longest_streak ?? { length: 0, start: null, end: null };

  return (
    <div className="page-container">
      {/* Header Bar */}
      <div
        className="panel"
        style={{
          marginBottom: '1.25rem',
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '1rem',
        }}
      >
        <div>
          <div style={{ fontSize: '0.82rem', fontWeight: 800, color: 'var(--accent-pink)', textTransform: 'uppercase' }}>
            {recap.year} Year in Review · {recap.timezone}
          </div>
          <h1 style={{ margin: '0.2rem 0', fontSize: '1.75rem', fontWeight: 900 }}>
            {recap.archetype || 'The Curious Viewer'}
          </h1>
          <EstimatedBadge percentEstimated={recap.percent_estimated} />
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '0.6rem' }}>
          {years.length > 1 && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <label htmlFor="dash-year-select" style={{ fontSize: '0.86rem', fontWeight: 700 }}>
                Year:
              </label>
              <select
                id="dash-year-select"
                className="input"
                style={{ padding: '0.45rem 0.7rem' }}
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
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => navigate(`/story?year=${recap.year}`)}
          >
            ▶ Play Story
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => navigate(`/share?year=${recap.year}`)}
          >
            Share &amp; Export
          </button>
          <DownloadPosterButton recap={recap} buttonLabel="Download PNG" className="btn btn-secondary" />
        </div>
      </div>

      {/* Top-level Metric Tiles */}
      <div className="stats-grid">
        <div className="stat-tile">
          <div className="stat-tile-label">Est. Minutes</div>
          <div className="stat-tile-value">{Math.round(recap.estimated_minutes).toLocaleString()}</div>
        </div>
        <div className="stat-tile">
          <div className="stat-tile-label">Est. Hours</div>
          <div className="stat-tile-value">{recap.total_hours.toLocaleString()}</div>
        </div>
        <div className="stat-tile">
          <div className="stat-tile-label">Videos Watched</div>
          <div className="stat-tile-value">{recap.total_watches.toLocaleString()}</div>
        </div>
        <div className="stat-tile">
          <div className="stat-tile-label">Unique Channels</div>
          <div className="stat-tile-value">{recap.unique_channels.toLocaleString()}</div>
        </div>
        <div className="stat-tile">
          <div className="stat-tile-label">Longest Streak</div>
          <div className="stat-tile-value">{longestStreak.length}d</div>
        </div>
      </div>

      {/* Channels & Topics */}
      <div className="dashboard-two-col">
        <div className="panel">
          <h2 style={{ marginTop: 0, fontSize: '1.2rem', fontWeight: 800 }}>Top Channels</h2>
          {topChannels.length === 0 ? (
            <p style={{ color: 'var(--text-secondary)' }}>No channel activity recorded.</p>
          ) : (
            <div className="story-bar-list">
              {topChannels.map((c, idx) => (
                <div key={c.name} className="story-bar-item">
                  <div className="story-bar-top">
                    <span className="story-bar-name">
                      #{idx + 1} {c.name}
                    </span>
                    <span>
                      {Math.round(c.minutes)}m · {c.watches} plays ({c.share_pct}%)
                    </span>
                  </div>
                  <div className="story-bar-track">
                    <div
                      className="story-bar-fill"
                      style={{
                        width: `${Math.max(6, Math.round((c.minutes / maxChanMin) * 100))}%`,
                        background: 'var(--accent-pink)',
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="panel">
          <h2 style={{ marginTop: 0, fontSize: '1.2rem', fontWeight: 800 }}>
            Top Knowledge Domains &amp; Topics
          </h2>
          {topDomains.length === 0 ? (
            <p style={{ color: 'var(--text-secondary)' }}>
              {recap.topics_status_message || 'No topic tags available.'}
            </p>
          ) : (
            <>
              <DomainDonutSvg domains={topDomains} />
              <div style={{ marginTop: '1rem' }}>
                <div className="stat-tile-label" style={{ marginBottom: '0.45rem' }}>
                  Top Leaf Topics
                </div>
                <div className="chip-list">
                  {topLeaves.map((t) => (
                    <span key={t.id} className="chip">
                      {t.label} ({Math.round(t.minutes)}m)
                    </span>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      </div>

      {/* Temporal Charts */}
      <div className="dashboard-two-col">
        <div className="panel">
          <h2 style={{ marginTop: 0, fontSize: '1.2rem', fontWeight: 800 }}>
            Hour of Day (Peak: {formatHourLabel(recap.busiest_hour?.hour ?? 0)})
          </h2>
          {recap.busiest_day && (
            <p style={{ marginTop: 0, fontSize: '0.88rem', color: 'var(--text-secondary)' }}>
              Busiest day: <strong>{recap.busiest_day.date}</strong> ({Math.round(recap.busiest_day.minutes)} min across {recap.busiest_day.watches} videos)
            </p>
          )}
          <HourlyHistogramSvg
            buckets={recap.hourly_histogram || []}
            highlightHour={recap.busiest_hour?.hour}
          />
        </div>

        <div className="panel">
          <h2 style={{ marginTop: 0, fontSize: '1.2rem', fontWeight: 800 }}>
            Day of Week &amp; Monthly Pace
          </h2>
          <DayOfWeekSvg days={recap.day_of_week_distribution || []} />
          <MonthlySeriesSvg months={recap.monthly_minutes_series || []} />
        </div>
      </div>

      {/* Entities & Fun Cards */}
      <div className="dashboard-two-col">
        <div className="panel">
          <h2 style={{ marginTop: 0, fontSize: '1.2rem', fontWeight: 800 }}>
            People, Places &amp; Works
          </h2>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <div>
              <div className="stat-tile-label" style={{ marginBottom: '0.3rem' }}>People</div>
              <div className="chip-list">
                {(recap.top_entities?.people || []).length === 0 ? (
                  <span style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>None tagged</span>
                ) : (
                  recap.top_entities.people.slice(0, 8).map((p) => (
                    <span key={p.name} className="chip">{p.name}</span>
                  ))
                )}
              </div>
            </div>
            <div>
              <div className="stat-tile-label" style={{ marginBottom: '0.3rem' }}>Places</div>
              <div className="chip-list">
                {(recap.top_entities?.places || []).length === 0 ? (
                  <span style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>None tagged</span>
                ) : (
                  recap.top_entities.places.slice(0, 8).map((p) => (
                    <span key={p.name} className="chip">{p.name}</span>
                  ))
                )}
              </div>
            </div>
            <div>
              <div className="stat-tile-label" style={{ marginBottom: '0.3rem' }}>Works &amp; Products</div>
              <div className="chip-list">
                {(recap.top_entities?.works || []).length === 0 ? (
                  <span style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>None tagged</span>
                ) : (
                  recap.top_entities.works.slice(0, 8).map((w) => (
                    <span key={w.name} className="chip">{w.name}</span>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>

        <div className="panel">
          <h2 style={{ marginTop: 0, fontSize: '1.2rem', fontWeight: 800 }}>Fun Highlights</h2>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
            {(recap.fun_cards || []).map((fc) => (
              <div key={fc.id} className="story-bar-item">
                <div className="story-bar-top">
                  <span style={{ color: 'var(--accent-amber)' }}>{fc.title}</span>
                  <span>{fc.value}</span>
                </div>
                <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                  {fc.blurb}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Upload History */}
      <div className="panel">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.85rem' }}>
          <h2 style={{ margin: 0, fontSize: '1.2rem', fontWeight: 800 }}>Upload History</h2>
          <Link to="/upload" className="btn btn-secondary" style={{ padding: '0.4rem 0.85rem', fontSize: '0.86rem' }}>
            + New Upload
          </Link>
        </div>
        {uploads.length === 0 ? (
          <p style={{ color: 'var(--text-secondary)', margin: 0 }}>No uploads recorded yet.</p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
            {uploads.map((u) => (
              <div
                key={u.id}
                className="story-bar-item"
                style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}
              >
                <div>
                  <div style={{ fontWeight: 700 }}>{u.filename}</div>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                    Uploaded {new Date(u.uploaded_at).toLocaleString()} · Kept {(u.stats?.kept ?? 0).toLocaleString()} events
                  </div>
                </div>
                <span className="beta-pill">{u.status}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
