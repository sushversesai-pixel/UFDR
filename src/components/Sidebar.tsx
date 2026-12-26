import React from 'react';
import { NavLink } from 'react-router-dom';
import { LayoutDashboard, UploadCloud, Database, Search, BarChart3, FileText, Settings, Shield, Folder, Vault, Network, MapPin, AlertTriangle, Clock, Users, PlayCircle, List } from 'lucide-react';
import './Sidebar.css';

const Sidebar = () => {
  const navItems = [
    { name: 'Dashboard', icon: LayoutDashboard, path: '/dashboard' },
    { name: 'Cases', icon: Folder, path: '/cases' },
    { name: 'Upload Evidence', icon: UploadCloud, path: '/upload' },
    { name: 'Evidence Vault', icon: Vault, path: '/vault' },
    { name: 'Evidence Explorer', icon: List, path: '/explorer' },
    { name: 'Query Analyzer', icon: Search, path: '/query' },
    { name: 'Analysis Results', icon: BarChart3, path: '/analysis' },
    { name: 'Timeline', icon: Clock, path: '/timeline' },
    { name: 'Entity Intelligence', icon: Users, path: '/entities' },
    { name: 'Relationship Graph', icon: Network, path: '/graph' },
    { name: 'Anomaly Analysis', icon: AlertTriangle, path: '/anomalies' },
    { name: 'Location Intel', icon: MapPin, path: '/locations' },
    { name: 'Reports', icon: FileText, path: '/reports' },
    { name: 'Audit Trail', icon: Shield, path: '/audit' },
    { name: 'User Management', icon: Users, path: '/users' },
    { name: 'Settings', icon: Settings, path: '/settings' },
    { name: 'Guided Demo', icon: PlayCircle, path: '/demo' },
  ];

  return (
    <div className="sidebar">
      <div className="sidebar-header">
        <div className="logo-container">
          <Shield className="logo-icon" size={24} color="#fff" />
        </div>
        <div className="logo-text">
          <h1>UFDR Sentinel</h1>
          <span>Forensic Intelligence</span>
        </div>
      </div>
      <nav className="sidebar-nav">
        {navItems.map((item) => (
          <NavLink key={item.path} to={item.path} className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
            <item.icon size={20} className="nav-icon" />
            <span>{item.name}</span>
          </NavLink>
        ))}
      </nav>
      <div className="sidebar-footer">
        <span>Version 2.0.0</span>
      </div>
    </div>
  );
};

export default Sidebar;
