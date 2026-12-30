import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { getToken, setToken } from './api';
import Header from './components/Header';
import Sidebar from './components/Sidebar';
import Dashboard from './pages/Dashboard';
import Cases from './pages/Cases';
import CaseDetail from './pages/CaseDetail';
import UploadFile from './pages/UploadFile';
import EvidenceVault from './pages/EvidenceVault';
import EvidenceExplorer from './pages/EvidenceExplorer';
import QueryAnalyzer from './pages/QueryAnalyzer';
import AnalysisResults from './pages/AnalysisResults';
import TimelinePage from './pages/TimelinePage';
import EntityIntelligence from './pages/EntityIntelligence';
import RelationshipGraph from './pages/RelationshipGraph';
import AnomalyAnalysis from './pages/AnomalyAnalysis';
import LocationIntelligence from './pages/LocationIntelligence';
import Reports from './pages/Reports';
import AuditTrail from './pages/AuditTrail';
import Auth from './pages/Auth';
import Settings from './pages/Settings';
import UserManagement from './pages/UserManagement';
import GuidedDemo from './pages/GuidedDemo';

function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(!!getToken());
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');

  useEffect(() => {
    const onStorage = () => setIsAuthenticated(!!getToken());
    const onExpired = () => setIsAuthenticated(false);
    window.addEventListener('storage', onStorage);
    window.addEventListener('ufdr-auth-expired', onExpired);
    return () => {
      window.removeEventListener('storage', onStorage);
      window.removeEventListener('ufdr-auth-expired', onExpired);
    };
  }, []);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
  }, [theme]);

  const toggleTheme = () => setTheme(t => t === 'dark' ? 'light' : 'dark');

  const handleLogout = () => {
    setToken(null);
    setIsAuthenticated(false);
  };

  const handleLogin = () => setIsAuthenticated(true);

  if (!isAuthenticated) {
    return <Auth onLogin={handleLogin} />;
  }

  return (
    <Router>
      <div className="app-container">
        <Sidebar />
        <div className="content-area">
          <Header theme={theme} toggleTheme={toggleTheme} onLogout={handleLogout} />
          <main className="main-content">
            <Routes>
              <Route path="/dashboard" element={<Dashboard />} />
              <Route path="/cases" element={<Cases />} />
              <Route path="/cases/:caseId" element={<CaseDetail />} />
              <Route path="/upload" element={<UploadFile />} />
              <Route path="/vault" element={<EvidenceVault />} />
              <Route path="/explorer" element={<EvidenceExplorer />} />
              <Route path="/query" element={<QueryAnalyzer />} />
              <Route path="/analysis" element={<AnalysisResults />} />
              <Route path="/timeline" element={<TimelinePage />} />
              <Route path="/entities" element={<EntityIntelligence />} />
              <Route path="/graph" element={<RelationshipGraph />} />
              <Route path="/anomalies" element={<AnomalyAnalysis />} />
              <Route path="/locations" element={<LocationIntelligence />} />
              <Route path="/reports" element={<Reports />} />
              <Route path="/audit" element={<AuditTrail />} />
              <Route path="/settings" element={<Settings />} />
              <Route path="/users" element={<UserManagement />} />
              <Route path="/demo" element={<GuidedDemo />} />
              <Route path="/" element={<Navigate to="/dashboard" replace />} />
            </Routes>
          </main>
        </div>
      </div>
    </Router>
  );
}

export default App;
