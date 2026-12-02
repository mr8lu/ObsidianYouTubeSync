import React, { useState } from 'react';
import { api, type User } from '../api';

export const AuthPage: React.FC<{
  onAuthenticated: (user: User) => void;
}> = ({ onAuthenticated }) => {
  const [mode, setMode] = useState<'login' | 'signup'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [inviteCode, setInviteCode] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (mode === 'login') {
        const res = await api.login(email.trim(), password);
        onAuthenticated(res.user);
      } else {
        const tz =
          Intl.DateTimeFormat().resolvedOptions().timeZone || 'America/New_York';
        const res = await api.signup({
          invite_code: inviteCode.trim(),
          email: email.trim(),
          password,
          display_name: displayName.trim() || undefined,
          share_display_name: false,
          timezone: tz,
        });
        onAuthenticated(res.user);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="page-container" style={{ maxWidth: '520px', paddingTop: '2.5rem' }}>
      <div style={{ textAlign: 'center', marginBottom: '1.75rem' }}>
        <div
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.6rem',
            marginBottom: '0.6rem',
          }}
        >
          <span className="brand-play" style={{ width: 36, height: 26, fontSize: '0.95rem' }}>
            ▶
          </span>
          <h1 style={{ fontSize: '1.9rem', fontWeight: 900, margin: 0 }}>
            YouTube Wrapped
          </h1>
          <span className="beta-pill">beta</span>
        </div>
        <p style={{ color: 'var(--text-secondary)', margin: '0.35rem 0 0', fontSize: '1rem' }}>
          Turn your Google Takeout watch history into an interactive, privacy-first year in review.
        </p>
      </div>

      <div className="panel">
        <div
          role="tablist"
          aria-label="Sign in or sign up with invite code"
          style={{
            display: 'grid',
            gridTemplateColumns: '1fr 1fr',
            gap: '0.5rem',
            marginBottom: '1.35rem',
            background: 'var(--bg-deep)',
            padding: '0.35rem',
            borderRadius: 'var(--radius-md)',
          }}
        >
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'login'}
            className={`btn ${mode === 'login' ? 'btn-primary' : 'btn-secondary'}`}
            style={{ border: 'none' }}
            onClick={() => {
              setMode('login');
              setError(null);
            }}
          >
            Sign In
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'signup'}
            className={`btn ${mode === 'signup' ? 'btn-primary' : 'btn-secondary'}`}
            style={{ border: 'none' }}
            onClick={() => {
              setMode('signup');
              setError(null);
            }}
          >
            Sign Up (Invite)
          </button>
        </div>

        {error && (
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit}>
          {mode === 'signup' && (
            <>
              <div className="form-field">
                <label htmlFor="invite-code">Invite Code</label>
                <input
                  id="invite-code"
                  type="text"
                  className="input"
                  placeholder="Enter your beta invite code"
                  value={inviteCode}
                  onChange={(e) => setInviteCode(e.target.value)}
                  required
                  autoComplete="off"
                />
              </div>
              <div className="form-field">
                <label htmlFor="display-name">Display Name (optional)</label>
                <input
                  id="display-name"
                  type="text"
                  className="input"
                  placeholder="How you appear if you opt in on shared links"
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  autoComplete="name"
                />
              </div>
            </>
          )}

          <div className="form-field">
            <label htmlFor="auth-email">Email Address</label>
            <input
              id="auth-email"
              type="email"
              className="input"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              autoComplete="email"
            />
          </div>

          <div className="form-field">
            <label htmlFor="auth-password">
              Password {mode === 'signup' ? '(at least 10 characters)' : ''}
            </label>
            <input
              id="auth-password"
              type="password"
              className="input"
              placeholder="••••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              minLength={mode === 'signup' ? 10 : 1}
              required
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
            />
          </div>

          <button
            type="submit"
            className="btn btn-primary"
            style={{ width: '100%', marginTop: '0.5rem' }}
            disabled={busy}
          >
            {busy
              ? mode === 'login'
                ? 'Signing in...'
                : 'Creating your account...'
              : mode === 'login'
                ? 'Sign In'
                : 'Create Account with Invite'}
          </button>
        </form>
      </div>

      <p className="disclaimer-note">
        YouTube Wrapped (beta) is an independent open-source project and is not affiliated with
        YouTube or Google.
      </p>
    </div>
  );
};
