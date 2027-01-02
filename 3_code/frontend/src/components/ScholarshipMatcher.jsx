import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
    GraduationCap,
    Sparkles,
    FileText,
    Search,
    BrainCircuit,
    Award,
    Clock,
    UserCircle,
    Copy,
    Check,
    X,
    HelpCircle
} from 'lucide-react';
import api from '../api';
import './ScholarshipMatcher.css';
import AiConsentModal from './AiConsentModal';
import { SampleNotice, SampleTag } from './SampleNotice';

const hasAiConsent = () => localStorage.getItem('aura_ai_consent') === 'true';

const CHECK_ICONS = {
    met: { icon: Check, color: '#059669', label: 'Met' },
    check: { icon: HelpCircle, color: '#b45309', label: 'Check this yourself' },
    not_met: { icon: X, color: '#b91c1c', label: 'Not met' }
};

const fitText = ({ fit, met, total }) => {
    if (fit === 'all_met') return 'Meets every listed requirement';
    if (fit === 'not_met') return 'Not a match right now';
    if (fit === 'check') return 'Check the requirements yourself';
    return `Meets ${met} of ${total} requirements, ${total - met} to check`;
};

const ScholarshipMatcher = () => {
    const [user, setUser] = useState(null);
    const [matches, setMatches] = useState([]);
    const [matchInfo, setMatchInfo] = useState(null); // { ai, closed_count } from the last check
    const [error, setError] = useState('');
    const [loading, setLoading] = useState(false);
    const [draftingId, setDraftingId] = useState(null);
    const [currentDraft, setCurrentDraft] = useState('');
    const [showDraftModal, setShowDraftModal] = useState(false);
    const [copied, setCopied] = useState(false);
    
    // AI Privacy Consent State
    const [showConsentModal, setShowConsentModal] = useState(false);
    const [pendingAction, setPendingAction] = useState(null);

    // Profile Edit State
    const [isEditingProfile, setIsEditingProfile] = useState(false);
    const [profileData, setProfileData] = useState({
        major: '',
        background: '',
        interests: ''
    });

    useEffect(() => {
        fetchUser();
    }, []);

    const fetchUser = async () => {
        try {
            const res = await api.get('/api/users/me');
            setUser(res.data);
            setProfileData({
                major: res.data.major || '',
                background: res.data.background || '',
                interests: res.data.interests || ''
            });

            handleMatch();
        } catch (err) {
            console.error("User fetch failed:", err.response?.data || err.message);
            setError('We could not load your profile. Please try again.');
        }

    };

    const handleUpdateProfile = async (e) => {
        e.preventDefault();
        setLoading(true);
        try {
            await api.put('/api/users/me', profileData);
            setUser({ ...user, ...profileData });
            setIsEditingProfile(false);
            handleMatch();
        } catch (err) {
            console.error("Update failed", err);
            setError('Your profile was not saved. Please try again.');
        } finally {
            setLoading(false);
        }
    };

    // Without consent this still checks GPA and open-to-all rules, and sends nothing to Google.
    const handleMatch = async () => {
        setLoading(true);
        setError('');
        try {
            const res = await api.post('/api/ai/scholarships/match', { use_ai: hasAiConsent() });
            setMatches(res.data.results);
            setMatchInfo(res.data);
        } catch (err) {
            console.error("Matching failed", err);
            setMatches([]);
            setMatchInfo(null);
            setError('We could not check scholarships just now. Please try again.');
        } finally {
            setLoading(false);
        }
    };

    const withConsent = (action) => {
        if (hasAiConsent()) return action();
        setPendingAction(() => action);
        setShowConsentModal(true);
    };

    const handleDraft = (scholarshipId) => withConsent(() => draftStatement(scholarshipId));

    const draftStatement = async (scholarshipId) => {
        setError('');
        setDraftingId(scholarshipId);
        try {
            const res = await api.post('/api/ai/scholarships/draft', { scholarship_id: scholarshipId });
            setCurrentDraft(res.data.draft);
            setShowDraftModal(true);
        } catch (err) {
            console.error("Drafting failed", err);
            setError('The draft could not be written just now. Please try again.');
        } finally {
            setDraftingId(null);
        }
    };

    const copyToClipboard = () => {
        navigator.clipboard.writeText(currentDraft);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
    };

    return (
        <div className="scholarship-container">
            {/* Header Area */}
            <div className="scholarship-header">
                <div>
                    <h1 className="title-gradient">Scholarship Matcher</h1>
                    <p className="subtitle">See which requirements you meet, why, and what you still need to check.</p>
                </div>
                <div className="header-stats">
                    <div className="stat-card">
                        <Award color="#4f46e5" />
                        <span>{matches.filter(m => m.met > 0 && m.fit !== 'not_met').length} worth a look</span>
                    </div>
                </div>
            </div>

            <div className="scholarship-grid">
                {/* Profile Section */}
                <div className="profile-section">
                    <div className="glass-card profile-card">
                        <div className="card-header">
                            <UserCircle size={20} />
                            <h3>Your Match Profile</h3>
                            <button onClick={() => setIsEditingProfile(!isEditingProfile)} className="edit-btn">
                                {isEditingProfile ? 'Cancel' : 'Update Profile'}
                            </button>
                        </div>

                        {isEditingProfile ? (
                            <form onSubmit={handleUpdateProfile} className="profile-form">
                                <div className="form-group">
                                    <label>Major / Field of Study</label>
                                    <input
                                        type="text"
                                        value={profileData.major}
                                        onChange={e => setProfileData({ ...profileData, major: e.target.value })}
                                        placeholder="e.g. Computer Science"
                                    />
                                </div>
                                <div className="form-group">
                                    <label>Background (Identity, Heritage, Region)</label>
                                    <textarea
                                        value={profileData.background}
                                        onChange={e => setProfileData({ ...profileData, background: e.target.value })}
                                        placeholder="Anything you want considered, such as first in your family to attend college..."
                                    />
                                </div>
                                <div className="form-group">
                                    <label>Interests & Goals</label>
                                    <textarea
                                        value={profileData.interests}
                                        onChange={e => setProfileData({ ...profileData, interests: e.target.value })}
                                        placeholder="Career goals, volunteering, clubs, leadership roles..."
                                    />
                                </div>
                                <button type="submit" disabled={loading} className="save-btn">
                                    {loading ? 'Saving...' : 'Search for Matches'}
                                </button>
                            </form>
                        ) : (
                            <div className="profile-display">
                                <div className="profile-item">
                                    <span className="label">Major:</span>
                                    <span className="value">{user?.major || 'Not set'}</span>
                                </div>
                                <div className="profile-item">
                                    <span className="label">GPA:</span>
                                    <span className="value">{user?.gpa ? user.gpa.toFixed(2) : 'Not recorded'}</span>
                                </div>
                                <p className="profile-info">Every reason shown comes from your GPA or from words in your own profile.</p>
                                <button onClick={() => withConsent(handleMatch)} disabled={loading} className="refresh-btn">
                                    <BrainCircuit size={16} />
                                    {loading ? 'Checking...' : 'Check again with AI'}
                                </button>
                            </div>
                        )}
                    </div>
                </div>

                {/* Match Results */}
                <div className="matches-section">
                    {error && <div role="alert" className="match-note match-error">{error}</div>}
                    {matches.some(m => m.is_sample) && (
                        <div style={{ marginBottom: '1rem' }}>
                            <SampleNotice>Your college has not added any scholarships yet, so these are examples, not real awards. You can&apos;t apply for them.</SampleNotice>
                        </div>
                    )}
                    {matchInfo?.ai === 'off' && <div className="match-note">Only GPA and open-to-all rules were checked. Choose &ldquo;Check again with AI&rdquo; to compare your major, background and interests too.</div>}
                    {matchInfo?.ai === 'unavailable' && <div className="match-note">The AI check isn&apos;t available right now, so only GPA and open-to-all rules were checked.</div>}
                    {loading && matches.length === 0 ? (
                        <div className="loading-state">
                            <Sparkles className="spin-slow" size={48} color="#4f46e5" />
                            <p>Checking scholarships against your profile...</p>
                        </div>
                    ) : (
                        <div className="matches-list">
                            <AnimatePresence>
                                {matches.map((match, idx) => (
                                    <motion.div
                                        key={match.scholarship.id}
                                        initial={{ opacity: 0, x: 20 }}
                                        animate={{ opacity: 1, x: 0 }}
                                        transition={{ delay: idx * 0.1 }}
                                        className="match-card glass-card"
                                    >
                                        <div className="match-content">
                                            <div className="match-main">
                                                <h4>{match.scholarship.title} {match.is_sample && <SampleTag />}</h4>
                                                <p className="provider">{match.scholarship.provider}</p>
                                                <div className="details-row">
                                                    <span className="amount">${match.scholarship.amount.toLocaleString()}</span>
                                                    <span className="category-tag">{match.scholarship.category}</span>
                                                    <span className="deadline">
                                                        <Clock size={14} />
                                                        {match.is_sample ? 'Example deadline' : new Date(match.scholarship.deadline).toLocaleDateString()}
                                                    </span>
                                                </div>
                                                <div className={`fit-line fit-${match.fit}`}>{fitText(match)}</div>
                                                <ul className="requirement-list">
                                                    {match.checks.map(check => {
                                                        const { icon: Icon, color, label } = CHECK_ICONS[check.status];
                                                        return (
                                                            <li key={check.requirement}>
                                                                <Icon size={18} color={color} strokeWidth={2.5} role="img" aria-label={label} />
                                                                <span><strong>{check.requirement}</strong><br />{check.reason}</span>
                                                            </li>
                                                        );
                                                    })}
                                                </ul>
                                            </div>

                                            <div className="match-actions">
                                                <button
                                                    className="draft-btn"
                                                    onClick={() => handleDraft(match.scholarship.id)}
                                                    disabled={draftingId === match.scholarship.id}
                                                >
                                                    {draftingId === match.scholarship.id ? (
                                                        <Sparkles className="spin" size={16} />
                                                    ) : (
                                                        <FileText size={16} />
                                                    )}
                                                    {draftingId === match.scholarship.id ? 'Drafting...' : 'Draft Statement'}
                                                </button>
                                                {!match.is_sample && <p className="apply-note">Apply through {match.scholarship.provider}.</p>}
                                            </div>
                                        </div>
                                    </motion.div>
                                ))}
                            </AnimatePresence>

                            {matchInfo && matches.length === 0 && !loading && (
                                <div className="empty-state">
                                    <Search size={48} color="#94a3b8" />
                                    <h3>No open scholarships</h3>
                                    <p>{matchInfo?.closed_count ? `${matchInfo.closed_count} listed earlier have passed their deadline.` : 'Your college has not added any scholarships yet.'}</p>
                                </div>
                            )}
                            {matches.length > 0 && matchInfo?.closed_count > 0 && <p className="apply-note">{matchInfo.closed_count} more have passed their deadline and are not shown.</p>}
                        </div>
                    )}
                </div>
            </div>

            {/* Draft Modal */}
            <AnimatePresence>
                {showDraftModal && (
                    <motion.div
                        className="modal-backdrop"
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        exit={{ opacity: 0 }}
                    >
                        <motion.div
                            className="draft-modal glass-card"
                            initial={{ scale: 0.9, opacity: 0 }}
                            animate={{ scale: 1, opacity: 1 }}
                        >
                            <div className="modal-header">
                                <h3>AI-Generated Personal Statement</h3>
                                <button onClick={() => setShowDraftModal(false)} className="close-btn">×</button>
                            </div>
                            <div className="modal-body">
                                <div className="draft-content">
                                    {currentDraft}
                                </div>
                            </div>
                            <div className="modal-footer">
                                <p className="disclaimer">Note: AI wrote this draft from your profile. Fill in the parts in [brackets] and put it in your own words.</p>
                                <button onClick={copyToClipboard} className="copy-btn">
                                    {copied ? <Check size={18} /> : <Copy size={18} />}
                                    {copied ? 'Copied!' : 'Copy to Clipboard'}
                                </button>
                            </div>
                        </motion.div>
                    </motion.div>
                )}
            </AnimatePresence>

            {/* AI Consent Modal */}
            <AiConsentModal 
                isOpen={showConsentModal} 
                onClose={() => {
                    setShowConsentModal(false);
                    setPendingAction(null);
                }}
                onConsent={() => {
                    setShowConsentModal(false);
                    if (pendingAction) {
                        pendingAction();
                        setPendingAction(null);
                    }
                }}
            />
        </div>
    );
};

export default ScholarshipMatcher;
