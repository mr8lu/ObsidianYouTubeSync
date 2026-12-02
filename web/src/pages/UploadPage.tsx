import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, type JobRecord, type UploadResponse } from '../api';

export const UploadPage: React.FC = () => {
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [uploadResult, setUploadResult] = useState<UploadResponse | null>(null);
  const [job, setJob] = useState<JobRecord | null>(null);

  useEffect(() => {
    if (!uploadResult) return;
    let active = true;
    let timer: number | undefined;

    const poll = async () => {
      try {
        const res = await api.getJob(uploadResult.job_id);
        if (!active) return;
        setJob(res.job);
        const st = res.job.status;
        if (st !== 'ready' && st !== 'partial' && st !== 'error') {
          timer = window.setTimeout(poll, 1100);
        }
      } catch (err) {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Failed to poll job status');
      }
    };

    poll();
    return () => {
      active = false;
      if (timer) window.clearTimeout(timer);
    };
  }, [uploadResult]);

  const handleFile = async (file: File) => {
    setError(null);
    const lower = file.name.toLowerCase();
    if (!lower.endsWith('.zip') && !lower.endsWith('.json') && !lower.endsWith('.html')) {
      setError('Please choose a Google Takeout .zip, watch-history.json, or watch-history.html file.');
      return;
    }
    setUploading(true);
    setUploadResult(null);
    setJob(null);
    try {
      const res = await api.uploadTakeout(file);
      setUploadResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setUploading(false);
    }
  };

  const getPhaseLabel = (j: JobRecord | null): string => {
    if (!j) return 'Parsing your Takeout file in memory...';
    if (j.status === 'error') return 'An error occurred while building your recap.';
    if (j.status === 'ready' || j.status === 'partial') return 'Your recap is ready!';
    const pct = j.progress || 0;
    if (pct < 45) return 'Fetching video details & durations...';
    if (pct < 85) return 'Tagging video topics in the universal ontology...';
    return 'Building your year-in-review recap...';
  };

  const isDone = job?.status === 'ready' || job?.status === 'partial';

  return (
    <div className="page-container">
      <div className="panel" style={{ marginBottom: '1.5rem' }}>
        <h1 style={{ margin: '0 0 0.4rem', fontSize: '1.6rem', fontWeight: 900 }}>
          Import Your Google Takeout History
        </h1>
        <p style={{ margin: 0, color: 'var(--text-secondary)' }}>
          Follow these quick steps to export only your YouTube watch history (usually takes 1–2 minutes).
        </p>

        <div className="steps-grid">
          <div className="step-card">
            <div className="step-num">1</div>
            <div style={{ fontWeight: 700, marginBottom: '0.25rem' }}>Open Google Takeout</div>
            <div style={{ fontSize: '0.88rem', color: 'var(--text-secondary)' }}>
              Visit{' '}
              <a href="https://takeout.google.com" target="_blank" rel="noreferrer">
                takeout.google.com
              </a>{' '}
              and click <strong>Deselect all</strong> at the top.
            </div>
          </div>

          <div className="step-card">
            <div className="step-num">2</div>
            <div style={{ fontWeight: 700, marginBottom: '0.25rem' }}>
              Select YouTube &amp; Only History
            </div>
            <div style={{ fontSize: '0.88rem', color: 'var(--text-secondary)' }}>
              Check <strong>YouTube and YouTube Music</strong>, click{' '}
              <em>All YouTube data included</em>, and select <strong>only history</strong>.
            </div>
          </div>

          <div className="step-card">
            <div className="step-num">3</div>
            <div style={{ fontWeight: 700, marginBottom: '0.25rem' }}>Choose JSON Format</div>
            <div style={{ fontSize: '0.88rem', color: 'var(--text-secondary)' }}>
              Click <em>Multiple formats</em> and switch History from HTML to{' '}
              <strong>JSON (recommended)</strong>.
            </div>
          </div>

          <div className="step-card">
            <div className="step-num">4</div>
            <div style={{ fontWeight: 700, marginBottom: '0.25rem' }}>Export &amp; Download ZIP</div>
            <div style={{ fontSize: '0.88rem', color: 'var(--text-secondary)' }}>
              Click <strong>Next step → Create export</strong>, download the{' '}
              <code>.zip</code>, and drop it below.
            </div>
          </div>
        </div>

        {error && (
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        )}

        <div
          className={`dropzone ${dragActive ? 'drag-active' : ''}`}
          role="button"
          tabIndex={0}
          aria-label="Upload Google Takeout .zip, .json, or .html file"
          onClick={() => fileInputRef.current?.click()}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault();
              fileInputRef.current?.click();
            }
          }}
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={(e) => {
            e.preventDefault();
            setDragActive(false);
          }}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            if (e.dataTransfer.files && e.dataTransfer.files[0]) {
              handleFile(e.dataTransfer.files[0]);
            }
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".zip,.json,.html,application/zip,application/json,text/html"
            style={{ display: 'none' }}
            onChange={(e) => {
              if (e.target.files && e.target.files[0]) {
                handleFile(e.target.files[0]);
              }
            }}
          />
          <div style={{ fontSize: '1.25rem', fontWeight: 800, marginBottom: '0.35rem' }}>
            {uploading
              ? 'Parsing file in memory...'
              : 'Drag & drop your Takeout .zip, .json, or .html here'}
          </div>
          <div style={{ color: 'var(--text-secondary)', fontSize: '0.92rem' }}>
            or click to browse from your device (up to 50 MB)
          </div>
        </div>

        <div
          style={{
            marginTop: '1rem',
            padding: '0.85rem 1rem',
            borderRadius: 'var(--radius-sm)',
            background: 'var(--bg-card)',
            border: '1px solid var(--border-subtle)',
            fontSize: '0.86rem',
            color: 'var(--text-secondary)',
          }}
        >
          <strong>Privacy promise:</strong> Your raw file is parsed strictly in memory and is never
          stored on disk. Only parsed watch events are kept, and you can delete your data or account
          any time in Settings.
        </div>
      </div>

      {uploadResult && (
        <div className="panel" aria-live="polite">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <h2 style={{ margin: 0, fontSize: '1.25rem', fontWeight: 800 }}>
              {getPhaseLabel(job)}
            </h2>
            <span className="beta-pill">{job?.status || uploadResult.status}</span>
          </div>

          <div className="progress-track" role="progressbar" aria-valuenow={job?.progress ?? 10} aria-valuemin={0} aria-valuemax={100}>
            <div
              className="progress-fill"
              style={{ width: `${Math.max(8, Math.min(100, job?.progress ?? 10))}%` }}
            />
          </div>

          <p style={{ margin: '0.35rem 0 0.9rem', color: 'var(--text-secondary)', fontSize: '0.92rem' }}>
            {job?.message || 'Starting background enrichment and topic tagging...'}
          </p>

          <div className="stats-grid" style={{ marginBottom: '1rem' }}>
            <div className="stat-tile">
              <div className="stat-tile-label">Watch Events Kept</div>
              <div className="stat-tile-value">
                {(uploadResult.stats.kept ?? 0).toLocaleString()}
              </div>
            </div>
            <div className="stat-tile">
              <div className="stat-tile-label">New Events Added</div>
              <div className="stat-tile-value">
                {(uploadResult.stats.inserted ?? 0).toLocaleString()}
              </div>
            </div>
            <div className="stat-tile">
              <div className="stat-tile-label">Ads Filtered</div>
              <div className="stat-tile-value">
                {(uploadResult.stats.skipped_ads ?? 0).toLocaleString()}
              </div>
            </div>
          </div>

          {isDone && (
            <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => navigate('/story')}
              >
                ▶ Launch Recap Story
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => navigate('/dashboard')}
              >
                Open Full Dashboard
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
