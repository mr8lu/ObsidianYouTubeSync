import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, type User } from '../api';

const COMMON_TIMEZONES = [
  'America/New_York',
  'America/Chicago',
  'America/Denver',
  'America/Los_Angeles',
  'America/Toronto',
  'America/Sao_Paulo',
  'Europe/London',
  'Europe/Paris',
  'Europe/Berlin',
  'Asia/Tokyo',
  'Asia/Seoul',
  'Asia/Singapore',
  'Asia/Kolkata',
  'Australia/Sydney',
  'UTC',
];

export const SettingsPage: React.FC<{
  user: User;
  onUserUpdated: (user: User) => void;
  onAccountDeleted: () => void;
}> = ({ user, onUserUpdated, onAccountDeleted }) => {
  const navigate = useNavigate();
  const [displayName, setDisplayName] = useState(user.display_name || '');
  const [timezone, setTimezone] = useState(user.timezone || 'America/New_York');
  const [shareOptIn, setShareOptIn] = useState(
    Boolean(user.share_display_name_opt_in ?? user.share_display_name),
  );
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [confirmDeleteData, setConfirmDeleteData] = useState(false);
  const [deletingData, setDeletingData] = useState(false);

  const [confirmDeleteAccount, setConfirmDeleteAccount] = useState(false);
  const [deletingAccount, setDeletingAccount] = useState(false);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      const tzChanged = timezone.trim() !== user.timezone;
      const res = await api.updateMe({
        display_name: displayName.trim(),
        timezone: timezone.trim(),
        share_display_name_opt_in: shareOptIn,
      });
      onUserUpdated(res.user);
      if (tzChanged) {
        await api.getRecap(undefined, true);
      }
      setMessage('Settings saved.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save settings');
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteData = async () => {
    setDeletingData(true);
    setError(null);
    setMessage(null);
    try {
      await api.deleteMyData();
      setConfirmDeleteData(false);
      setMessage('All of your uploaded watch events, recaps, and share links have been deleted.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete data');
    } finally {
      setDeletingData(false);
    }
  };

  const handleDeleteAccount = async () => {
    setDeletingAccount(true);
    setError(null);
    try {
      await api.deleteAccount();
      onAccountDeleted();
      navigate('/login', { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete account');
      setDeletingAccount(false);
    }
  };

  return (
    <div className="page-container" style={{ maxWidth: '640px' }}>
      <div className="panel" style={{ marginBottom: '1.25rem' }}>
        <h1 style={{ margin: '0 0 0.35rem', fontSize: '1.55rem', fontWeight: 900 }}>
          Account &amp; Privacy Settings
        </h1>
        <p style={{ margin: '0 0 1.25rem', color: 'var(--text-secondary)', fontSize: '0.92rem' }}>
          Signed in as <strong>{user.email}</strong>
        </p>

        {error && (
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        )}
        {message && (
          <div className="alert alert-success" role="status">
            {message}
          </div>
        )}

        <form onSubmit={handleSave}>
          <div className="form-field">
            <label htmlFor="settings-display-name">Display Name</label>
            <input
              id="settings-display-name"
              type="text"
              className="input"
              placeholder="Your name or handle"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
            />
          </div>

          <div className="form-field">
            <label htmlFor="settings-timezone">IANA Timezone (used for Peak Hour &amp; Streaks)</label>
            <input
              id="settings-timezone"
              type="text"
              list="iana-tz-list"
              className="input"
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
              required
            />
            <datalist id="iana-tz-list">
              {COMMON_TIMEZONES.map((tz) => (
                <option key={tz} value={tz} />
              ))}
            </datalist>
          </div>

          <div className="form-field" style={{ flexDirection: 'row', alignItems: 'center', gap: '0.6rem' }}>
            <input
              id="settings-share-opt-in"
              type="checkbox"
              checked={shareOptIn}
              onChange={(e) => setShareOptIn(e.target.checked)}
              style={{ width: 18, height: 18 }}
            />
            <label htmlFor="settings-share-opt-in" style={{ margin: 0, cursor: 'pointer' }}>
              Show my display name on public share links (otherwise shown as &ldquo;A YouTube Wrapped beta user&rdquo;)
            </label>
          </div>

          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? 'Saving...' : 'Save Settings'}
          </button>
        </form>
      </div>

      {/* Danger Zone */}
      <div className="panel" style={{ borderColor: 'rgba(248, 113, 113, 0.35)' }}>
        <h2 style={{ margin: '0 0 0.4rem', fontSize: '1.2rem', fontWeight: 800, color: '#fca5a5' }}>
          Data &amp; Account Deletion
        </h2>
        <p style={{ margin: '0 0 1rem', fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
          Delete your watch history and recaps while keeping your login, or permanently delete your
          entire account.
        </p>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
          <div>
            {!confirmDeleteData ? (
              <button
                type="button"
                className="btn btn-danger"
                onClick={() => setConfirmDeleteData(true)}
              >
                Delete My Watch Data
              </button>
            ) : (
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
                <span style={{ fontSize: '0.9rem', fontWeight: 700, color: '#fecaca' }}>
                  Are you sure? This removes all watch events, recaps, and share links.
                </span>
                <button
                  type="button"
                  className="btn btn-danger"
                  onClick={handleDeleteData}
                  disabled={deletingData}
                >
                  {deletingData ? 'Deleting...' : 'Confirm Delete Data'}
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setConfirmDeleteData(false)}
                >
                  Cancel
                </button>
              </div>
            )}
          </div>

          <div>
            {!confirmDeleteAccount ? (
              <button
                type="button"
                className="btn btn-danger"
                onClick={() => setConfirmDeleteAccount(true)}
              >
                Delete Account Permanently
              </button>
            ) : (
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
                <span style={{ fontSize: '0.9rem', fontWeight: 700, color: '#fecaca' }}>
                  Permanently delete your account and all data?
                </span>
                <button
                  type="button"
                  className="btn btn-danger"
                  onClick={handleDeleteAccount}
                  disabled={deletingAccount}
                >
                  {deletingAccount ? 'Deleting Account...' : 'Confirm Delete Account'}
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setConfirmDeleteAccount(false)}
                >
                  Cancel
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
