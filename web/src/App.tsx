import React, { useEffect, useState } from 'react';
import {
  Link,
  NavLink,
  Navigate,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from 'react-router-dom';
import { api, setUnauthorizedHandler, type User } from './api';
import { AuthPage } from './pages/AuthPage';
import { UploadPage } from './pages/UploadPage';
import { StoryPage } from './pages/StoryPage';
import { DashboardPage } from './pages/DashboardPage';
import { SharePage } from './pages/SharePage';
import { PublicSharePage } from './pages/PublicSharePage';
import { SettingsPage } from './pages/SettingsPage';

export const App: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const [user, setUser] = useState<User | null>(null);
  const [bootstrapping, setBootstrapping] = useState(true);

  const isPublicShareRoute = location.pathname.startsWith('/s/');

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUser(null);
      if (!window.location.pathname.startsWith('/s/')) {
        navigate('/login', { replace: true });
      }
    });
    return () => setUnauthorizedHandler(null);
  }, [navigate]);

  useEffect(() => {
    let active = true;
    api
      .getMe(true)
      .then((res) => {
        if (active) setUser(res.user);
      })
      .catch(() => {
        if (active) setUser(null);
      })
      .finally(() => {
        if (active) setBootstrapping(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleLogout = async () => {
    try {
      await api.logout();
    } catch {
      // ignore logout error
    }
    setUser(null);
    navigate('/login', { replace: true });
  };

  if (bootstrapping && !isPublicShareRoute) {
    return (
      <div className="app-shell">
        <div className="page-container" style={{ textAlign: 'center', paddingTop: '4rem' }}>
          <div className="panel">
            <h2 style={{ margin: 0 }}>Loading YouTube Wrapped (beta)...</h2>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <header className="top-nav">
        <Link to={user ? '/dashboard' : '/'} className="brand-mark" style={{ textDecoration: 'none' }}>
          <span className="brand-play">▶</span>
          <span>YouTube Wrapped</span>
          <span className="beta-pill">beta</span>
        </Link>

        {user ? (
          <nav className="nav-links" aria-label="Main navigation">
            <NavLink to="/story" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              Story
            </NavLink>
            <NavLink to="/dashboard" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              Dashboard
            </NavLink>
            <NavLink to="/upload" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              Upload
            </NavLink>
            <NavLink to="/share" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              Share
            </NavLink>
            <NavLink to="/settings" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              Settings
            </NavLink>
            <button
              type="button"
              className="nav-link"
              style={{ background: 'transparent', border: 'none', cursor: 'pointer' }}
              onClick={handleLogout}
              aria-label="Sign out"
            >
              Sign Out
            </button>
          </nav>
        ) : (
          <nav className="nav-links" aria-label="Guest navigation">
            {isPublicShareRoute && (
              <Link to="/login" className="nav-link">
                Sign In / Sign Up
              </Link>
            )}
          </nav>
        )}
      </header>

      <main style={{ flex: 1 }}>
        <Routes>
          <Route path="/s/:token" element={<PublicSharePage />} />
          <Route
            path="/login"
            element={
              user ? (
                <Navigate to="/dashboard" replace />
              ) : (
                <AuthPage
                  onAuthenticated={(u) => {
                    setUser(u);
                    navigate('/dashboard', { replace: true });
                  }}
                />
              )
            }
          />
          <Route
            path="/upload"
            element={user ? <UploadPage /> : <Navigate to="/login" replace />}
          />
          <Route
            path="/story"
            element={user ? <StoryPage /> : <Navigate to="/login" replace />}
          />
          <Route
            path="/dashboard"
            element={user ? <DashboardPage /> : <Navigate to="/login" replace />}
          />
          <Route
            path="/share"
            element={user ? <SharePage /> : <Navigate to="/login" replace />}
          />
          <Route
            path="/settings"
            element={
              user ? (
                <SettingsPage
                  user={user}
                  onUserUpdated={(u) => setUser(u)}
                  onAccountDeleted={() => setUser(null)}
                />
              ) : (
                <Navigate to="/login" replace />
              )
            }
          />
          <Route
            path="/"
            element={
              user ? (
                <Navigate to="/dashboard" replace />
              ) : (
                <AuthPage
                  onAuthenticated={(u) => {
                    setUser(u);
                    navigate('/dashboard', { replace: true });
                  }}
                />
              )
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
};
