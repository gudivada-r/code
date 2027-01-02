import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { ChevronDown, LogOut, Settings, X } from 'lucide-react';
import logoAsset from '../assets/logo.png';
import { menuFor, ROLE_LABELS } from './roleMenus';

const readNavConfig = () => {
    try { return JSON.parse(localStorage.getItem('aura_nav_config')) || {}; } catch { return {}; }
};

const NavItem = ({ icon: Icon, label, active, onClick, ...rest }) => (
    <button type="button" className={`nav-item ${active ? 'active' : ''}`} aria-current={active ? 'page' : undefined} onClick={onClick} {...rest}>
        <Icon size={20} strokeWidth={2.75} style={{ flexShrink: 0 }} /> {label}
    </button>
);

const Sidebar = ({ activeTab, onTabChange, isOpen, onClose, views, currentRole, onRoleChange, onEditProfile }) => {
    const navigate = useNavigate();
    const isLoggedIn = !!localStorage.getItem('token');
    const [navConfig, setNavConfig] = useState(readNavConfig);
    const [showMore, setShowMore] = useState(false);

    useEffect(() => {
        const update = () => setNavConfig(readNavConfig());
        window.addEventListener('aura_nav_updated', update);
        return () => window.removeEventListener('aura_nav_updated', update);
    }, []);

    const { main, more } = menuFor(currentRole, navConfig);
    const moreOpen = showMore || more.some((item) => item.tab === activeTab);

    const open = (tab) => { onTabChange(tab); onClose(); };
    const handleLogout = () => {
        ['token', 'viewRole', 'adminMode'].forEach((key) => localStorage.removeItem(key));
        navigate('/login');
    };
    const renderItem = ({ tab, label, icon }) => (
        <NavItem key={tab} icon={icon} label={label} active={activeTab === tab} onClick={() => open(tab)} />
    );

    return (
        <>
            <div className={`sidebar-overlay ${isOpen ? 'visible' : ''}`} onClick={onClose}></div>

            <div className={`sidebar ${isOpen ? 'open' : ''}`}>
                <div className="sidebar-brand">
                    <img src={logoAsset} alt="" />
                    <div>
                        <div style={{ fontSize: '1.35rem', fontWeight: '900', lineHeight: 1.1, color: '#1e293b', letterSpacing: '-0.02em' }}>Aura</div>
                        <div style={{ fontSize: '0.75rem', whiteSpace: 'nowrap', color: '#64748b', fontWeight: '600' }}>Your Campus Co-Pilot</div>
                    </div>
                    <button type="button" className="mobile-only sidebar-close" onClick={onClose} aria-label="Close menu">
                        <X size={22} strokeWidth={3} />
                    </button>
                </div>

                {views.length > 1 && (
                    <label className="view-as">
                        View as
                        <select value={currentRole} onChange={(e) => { onRoleChange(e.target.value); onClose(); }}>
                            {views.map((v) => <option key={v} value={v}>{ROLE_LABELS[v]}</option>)}
                        </select>
                    </label>
                )}

                <nav className="sidebar-nav" aria-label="Main menu">
                    {main.map(renderItem)}
                    {more.length > 0 && (
                        <>
                            <button type="button" className="nav-item" aria-expanded={moreOpen} onClick={() => setShowMore(!moreOpen)}>
                                <ChevronDown size={20} strokeWidth={2.75} style={{ transform: moreOpen ? 'rotate(180deg)' : 'none', transition: 'transform 0.2s' }} /> More tools
                            </button>
                            {moreOpen && more.map(renderItem)}
                        </>
                    )}
                </nav>

                <div className="sidebar-account">
                    <NavItem icon={Settings} label="Settings" id="settings-nav-btn" active={activeTab === 'edit-profile'} onClick={() => { onEditProfile(); onClose(); }} />
                    <NavItem
                        icon={LogOut}
                        label={isLoggedIn ? 'Log out' : 'Log in'}
                        id="logout-nav-btn"
                        onClick={isLoggedIn ? handleLogout : () => navigate('/login')}
                        style={{ color: isLoggedIn ? '#dc2626' : '#4f46e5', fontWeight: '700' }}
                    />
                    <div className="sidebar-legal">
                        {[['privacy', 'Privacy'], ['msa', 'MSA'], ['sla', 'SLA']].map(([tab, label]) => (
                            <button type="button" key={tab} onClick={() => open(tab)}>{label}</button>
                        ))}
                    </div>
                </div>
            </div>
        </>
    );
};

export default Sidebar;
