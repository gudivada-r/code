import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { 
    Users, TrendingUp, AlertTriangle, PieChart, BarChart3, 
    ChevronRight, Search, Filter, Download, Building2, 
    GraduationCap, Briefcase, Heart, ChevronLeft, Map, ArrowRight, X, Activity
} from 'lucide-react';
import api from '../api';
import { SampleNotice, LoadError } from './SampleNotice';
import { SAMPLE_SUMMARY, SAMPLE_INSIGHTS, SAMPLE_MIGRATIONS } from './deanSampleData';

const COLORS = ['#6366f1', '#ec4899', '#10b981', '#f59e0b', '#8b5cf6'];
const percent = (n) => (n == null ? null : `${n}%`);

const DeanDashboard = ({ onBack }) => {
    // 'loading' | 'error' | 'live' | 'sample'. Real and made-up figures are never shown together.
    const [source, setSource] = useState('loading');
    const [stats, setStats] = useState(null);
    const [collegeStats, setCollegeStats] = useState([]);
    const [insights, setInsights] = useState([]);
    const [migrations, setMigrations] = useState([]);
    const [actionModal, setActionModal] = useState({ isOpen: false, title: '', type: '', data: null, loading: false });
    const [analyticsModal, setAnalyticsModal] = useState({ isOpen: false });
    const isSample = source === 'sample';

    const fetchDeanData = async () => {
        setSource('loading');
        try {
            const { data } = await api.get('/api/dean/stats');
            const live = data.data_source === 'live';
            const summary = live ? data : SAMPLE_SUMMARY;
            setStats(summary.institutional_stats);
            setCollegeStats(summary.college_breakdown.map((c, i) => ({ ...c, color: COLORS[i % COLORS.length] })));
            setInsights(live ? [] : SAMPLE_INSIGHTS.map(s => ({
                ...s, desc: s.impact, type: s.status, icon: s.status === 'critical' ? AlertTriangle : TrendingUp
            })));
            setMigrations(live ? [] : SAMPLE_MIGRATIONS);
            setSource(live ? 'live' : 'sample');
            if (live) {
                // Optional: the page is still useful when there are no predictions
                const res = await api.get('/api/dean/migration-tracker').catch(() => null);
                const counts = {};
                (res?.data?.data || []).forEach((m) => {
                    const target = m.prediction.match(/to\s+([^,]+)/i)?.[1].trim() || 'Unknown';
                    counts[target] = (counts[target] || 0) + 1;
                });
                setMigrations(Object.entries(counts).map(([target, count]) => ({ target, count })));
            }
        } catch (err) {
            console.error('Dean Data Fetch Failed:', err);
            setSource('error');
        }
    };
    useEffect(() => { fetchDeanData(); }, []);

    const handleActionClick = async (type) => {
        const titles = {
            'facilities': 'Facilities Master Plan',
            'academic': 'Academic Review',
            'corporate': 'Corporate Partnerships'
        };
        
        setActionModal({ isOpen: true, title: titles[type], type, data: null, loading: true });

        try {
            const endpointMap = {
                'facilities': '/api/dean/facilities',
                'academic': '/api/dean/academic-review',
                'corporate': '/api/dean/corporate-partnerships'
            };
            const res = await api.get(endpointMap[type]);
            if (res.data && res.data.data) {
                setActionModal({ isOpen: true, title: titles[type], type, data: res.data.data, loading: false });
                return;
            }
            throw new Error("Missing data");
        } catch (err) {
            console.error(`Error fetching ${type} data:`, err);
            const mockFallback = {
                'facilities': { total_courses_active: 1250, overall_utilization: "82%", stem_building_progress: "Phase 2 - 60% Complete", alerts: ["Science Lab 302 overcapacity (105%)", "New Arts Annex opening Fall 2026"] },
                'academic': { programs_reviewed: 3, accreditation_status: "Fully Accredited - Next Review 2028", programs: [{name: "Computer Science", degree: "B.S."}, {name: "Business Administration", degree: "B.A."}, {name: "Nursing", degree: "B.S.N."}] },
                'corporate': { total_partners: 36, internships_placed: 412, partners: [{name: "TechGlobal Inc.", industry: "Tech", level: "Premium"}, {name: "National Health Solutions", industry: "Healthcare", level: "Standard"}, {name: "Apex Financial", industry: "Finance", level: "Premium"}] }
            };
            setActionModal({ isOpen: true, title: titles[type], type, data: mockFallback[type], loading: false });
        }
    };

    const handleExport = () => {
        const reportData = {
            report_title: "College numbers",
            data_source: isSample ? 'SAMPLE DATA - not real college records' : 'Student accounts in Aura',
            timestamp: new Date().toLocaleString(),
            summary_stats: stats,
            migration_predictions: migrations,
            college_performance: collegeStats
        };
        
        const blob = new Blob([JSON.stringify(reportData, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = `Aura_College_Numbers_${isSample ? 'SAMPLE_' : ''}${new Date().toISOString().split('T')[0]}.json`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    };

    const handleLiveAnalytics = () => {
        setAnalyticsModal({ isOpen: true });
    };

    return (
        <div style={{ maxWidth: '1600px', margin: '0 auto', width: '100%' }}>
            {/* Header */}
            <div style={{ 
                marginBottom: '2.5rem', 
                display: 'flex', 
                justifyContent: 'space-between', 
                alignItems: window.innerWidth <= 768 ? 'flex-start' : 'flex-end',
                flexDirection: window.innerWidth <= 768 ? 'column' : 'row',
                gap: '1.5rem'
            }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
                    {onBack && (
                        <button 
                            onClick={onBack} 
                            style={{ 
                                background: 'white', 
                                border: '1px solid #e2e8f0', 
                                borderRadius: '12px', 
                                padding: '8px 12px',
                                display: 'flex', 
                                alignItems: 'center', 
                                gap: '6px',
                                cursor: 'pointer', 
                                color: '#475569',
                                fontWeight: '700',
                                boxShadow: '0 2px 4px rgba(0,0,0,0.05)',
                                flexShrink: 0
                            }}
                        >
                            <ChevronLeft size={18} strokeWidth={3} />
                        </button>
                    )}
                    <div>
                        <h1 style={{ fontSize: window.innerWidth <= 768 ? '1.5rem' : '2.5rem', fontWeight: '900', color: '#1e293b', margin: 0, letterSpacing: '-0.03em', lineHeight: 1.1 }}>College Numbers</h1>
                        <p style={{ color: '#64748b', fontSize: window.innerWidth <= 768 ? '0.9rem' : '1.1rem', margin: '0.25rem 0 0 0' }}>Students, grades and programs across your college</p>
                    </div>
                </div>
                
                {(isSample || source === 'live') && <div style={{ display: 'flex', gap: '0.75rem', width: window.innerWidth <= 768 ? '100%' : 'auto' }}>
                    <button onClick={handleExport} style={{ flex: 1, background: 'white', border: '1px solid #e2e8f0', padding: '10px 16px', borderRadius: '12px', fontWeight: '700', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px', cursor: 'pointer', fontSize: '0.85rem' }}>
                        <Download size={16} /> Export
                    </button>
                    {isSample && <button onClick={handleLiveAnalytics} style={{ flex: 1, background: '#4f46e5', color: 'white', border: 'none', padding: '10px 16px', borderRadius: '12px', fontWeight: '800', boxShadow: '0 4px 12px rgba(79, 70, 229, 0.3)', cursor: 'pointer', fontSize: '0.85rem' }}>
                        Analytics preview
                    </button>}
                </div>}
            </div>

            {source === 'loading' && <p role="status" style={{ color: '#64748b' }}>Loading your college&apos;s data…</p>}
            {source === 'error' && <LoadError onRetry={fetchDeanData} />}
            {isSample && <div style={{ marginBottom: '1.5rem' }}><SampleNotice>No student records are connected yet, so everything on this page is an example.</SampleNotice></div>}
            {source === 'live' && <p style={{ color: '#64748b', marginBottom: '1.5rem' }}>Based on {stats.total_students.toLocaleString()} student {stats.total_students === 1 ? 'account' : 'accounts'} in Aura. Figures Aura does not receive yet are marked.</p>}

            {(isSample || source === 'live') && <>

            {/* High Level Stats */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 160px), 1fr))', gap: '1rem', marginBottom: '2.5rem' }}>
                <StatCard label="Students" value={stats.total_students.toLocaleString()} />
                <StatCard label="Below 2.5 GPA" value={stats.at_risk_count.toLocaleString()} color="#e11d48" />
                <StatCard label="Average GPA" value={stats.average_gpa?.toFixed(2)} />
                <StatCard label="Graduation" value={percent(stats.graduation_rate)} />
                <StatCard label="Retention" value={percent(stats.retention_rate)} />
                <StatCard label="Employment" value={percent(stats.employment_rate)} />
            </div>

            {/* Student Migration Tracker Module */}
            {migrations.length > 0 && <div style={{ marginBottom: '2.5rem', background: 'white', borderRadius: '24px', padding: '2rem', border: '1px solid #e2e8f0', boxShadow: '0 4px 6px -1px rgba(0,0,0,0.05)' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '2rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                        <div style={{ background: '#f5f3ff', padding: '12px', borderRadius: '14px', color: '#8b5cf6' }}>
                            <Map size={24} />
                        </div>
                        <div>
                            <h3 style={{ fontSize: '1.5rem', fontWeight: '800', color: '#1e293b', margin: 0 }}>Students likely to change programs</h3>
                            <p style={{ margin: '0.25rem 0 0 0', color: '#64748b', fontSize: '0.95rem' }}>Predicted from the courses students are taking outside their program.</p>
                        </div>
                    </div>
                </div>

                <div style={{ overflowX: 'auto' }}>
                    <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
                        <thead>
                            <tr style={{ color: '#64748b', fontSize: '0.85rem', textTransform: 'uppercase', letterSpacing: '0.5px', borderBottom: '2px solid #e2e8f0' }}>
                                {isSample && <th style={{ padding: '1rem', fontWeight: '700' }}>From</th>}
                                <th style={{ padding: '1rem', fontWeight: '700' }}>Likely to move to</th>
                                <th style={{ padding: '1rem', fontWeight: '700', textAlign: 'center' }}>Students</th>
                                {isSample && <th style={{ padding: '1rem', fontWeight: '700' }}>Change</th>}
                                {isSample && <th style={{ padding: '1rem', fontWeight: '700' }}>Priority</th>}
                            </tr>
                        </thead>
                        <tbody>
                            {migrations.map((mig, idx) => (
                                <tr key={idx} style={{ borderBottom: '1px solid #f1f5f9', transition: 'background 0.2s' }} onMouseOver={e => e.currentTarget.style.background = '#f8fafc'} onMouseOut={e => e.currentTarget.style.background = 'transparent'}>
                                    {isSample && <td style={{ padding: '1.25rem 1rem', fontWeight: '700', color: '#1e293b' }}>{mig.source}</td>}
                                    <td style={{ padding: '1.25rem 1rem', fontWeight: '700', color: '#4f46e5' }}>{mig.target}</td>
                                    <td style={{ padding: '1.25rem 1rem', fontWeight: '800', color: '#334155', textAlign: 'center' }}>{mig.count}</td>
                                    {isSample && <>
                                    <td style={{ padding: '1.25rem 1rem' }}>
                                        <div style={{ display: 'flex', alignItems: 'center', gap: '5px', color: mig.trend === 'surging' ? '#ef4444' : mig.trend === 'increasing' ? '#f59e0b' : '#10b981', fontWeight: '700' }}>
                                            {mig.velocity} {mig.trend === 'surging' ? '↑↑' : mig.trend === 'increasing' ? '↑' : '→'}
                                        </div>
                                    </td>
                                    <td style={{ padding: '1.25rem 1rem' }}>
                                        <span style={{ 
                                            background: mig.priority === 'High' ? '#fee2e2' : mig.priority === 'Critical' ? '#7f1d1d' : mig.priority === 'Medium' ? '#fef3c7' : '#f1f5f9', 
                                            color: mig.priority === 'High' ? '#dc2626' : mig.priority === 'Critical' ? '#ffffff' : mig.priority === 'Medium' ? '#d97706' : '#64748b', 
                                            padding: '4px 12px', borderRadius: '12px', fontSize: '0.8rem', fontWeight: '700', textTransform: 'uppercase' 
                                        }}>
                                            {mig.priority}
                                        </span>
                                    </td>
                                    </>}
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>

                {/* GAP-009: illustration only, so it is shown with sample data and never with real data */}
                {isSample && <div style={{ marginTop: '2rem', padding: '1.5rem', background: '#f8fafc', borderRadius: '16px', border: '1px solid #e2e8f0' }}>
                    <h4 style={{ margin: '0 0 1rem 0', color: '#1e293b', fontSize: '1.1rem' }}>Movement between programs</h4>
                    <div style={{ height: '300px', display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'white', border: '1px solid #e2e8f0', borderRadius: '12px', overflow: 'hidden' }}>
                        {/* Mock SVG representing a functional Sankey diagram */}
                        <svg width="100%" height="100%" viewBox="0 0 800 300" preserveAspectRatio="none">
                            {/* Flows */}
                            <path d="M 150 60 C 350 60, 450 160, 650 160" fill="none" stroke="#4f46e5" strokeWidth="25" opacity="0.3" />
                            <path d="M 150 160 C 350 160, 450 60, 650 60" fill="none" stroke="#ec4899" strokeWidth="15" opacity="0.3" />
                            <path d="M 150 260 C 350 260, 450 160, 650 160" fill="none" stroke="#10b981" strokeWidth="35" opacity="0.3" />
                            <path d="M 150 60 C 350 60, 450 260, 650 260" fill="none" stroke="#f59e0b" strokeWidth="10" opacity="0.3" />
                            
                            {/* Source Nodes */}
                            <rect x="0" y="30" width="150" height="60" fill="#e0e7ff" stroke="#4f46e5" strokeWidth="2" rx="4" />
                            <text x="75" y="65" fontSize="14" fill="#3730a3" fontWeight="bold" textAnchor="middle">CS & Engineering</text>
                            
                            <rect x="0" y="130" width="150" height="60" fill="#fce7f3" stroke="#ec4899" strokeWidth="2" rx="4" />
                            <text x="75" y="165" fontSize="14" fill="#9d174d" fontWeight="bold" textAnchor="middle">Arts & Sciences</text>
                            
                            <rect x="0" y="230" width="150" height="60" fill="#d1fae5" stroke="#10b981" strokeWidth="2" rx="4" />
                            <text x="75" y="265" fontSize="14" fill="#065f46" fontWeight="bold" textAnchor="middle">Business Admin</text>
                            
                            {/* Target Nodes */}
                            <rect x="650" y="30" width="150" height="60" fill="#fef3c7" stroke="#f59e0b" strokeWidth="2" rx="4" />
                            <text x="725" y="65" fontSize="14" fill="#92400e" fontWeight="bold" textAnchor="middle">Data Science</text>
                            
                            <rect x="650" y="130" width="150" height="60" fill="#e0e7ff" stroke="#4f46e5" strokeWidth="2" rx="4" />
                            <text x="725" y="165" fontSize="14" fill="#3730a3" fontWeight="bold" textAnchor="middle">Mgmt & Econ</text>
                            
                            <rect x="650" y="230" width="150" height="60" fill="#fce7f3" stroke="#ec4899" strokeWidth="2" rx="4" />
                            <text x="725" y="265" fontSize="14" fill="#9d174d" fontWeight="bold" textAnchor="middle">Psych & Social</text>
                        </svg>
                    </div>
                </div>}
            </div>}

            <div style={{ display: 'flex', flexDirection: window.innerWidth <= 1024 ? 'column' : 'row', gap: '2rem' }}>
                {/* College Performance */}
                <div style={{ background: 'white', borderRadius: '24px', padding: window.innerWidth <= 768 ? '1.25rem' : '2rem', border: '1px solid #e2e8f0', boxShadow: '0 4px 6px -1px rgba(0,0,0,0.05)', flex: 1.5 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '2rem' }}>
                        <h3 style={{ fontSize: '1.25rem', fontWeight: '900', color: '#1e293b', margin: 0 }}>Average GPA by program</h3>
                    </div>

                    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
                        {collegeStats.map(college => (
                            <div key={college.name}>
                                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.75rem', alignItems: 'center' }}>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                                        <div style={{ width: '10px', height: '10px', borderRadius: '3px', background: college.color }}></div>
                                        <span style={{ fontWeight: '800', color: '#1e293b', fontSize: '0.9rem' }}>{college.name}</span>
                                    </div>
                                    <span style={{ fontSize: '0.8rem', color: '#64748b', fontWeight: '700' }}><b style={{ color: '#0f172a' }}>{college.gpa == null ? 'No GPA recorded' : `${college.gpa.toFixed(2)} GPA`}</b> · {college.students.toLocaleString()} {college.students === 1 ? 'student' : 'students'}</span>
                                </div>
                                <div style={{ width: '100%', height: '10px', background: '#f1f5f9', borderRadius: '10px', overflow: 'hidden' }}>
                                    <motion.div 
                                        initial={{ width: 0 }}
                                        animate={{ width: `${(college.gpa / 4) * 100}%` }}
                                        transition={{ duration: 1, ease: "easeOut" }}
                                        style={{ height: '100%', background: college.color, borderRadius: '10px' }}
                                    />
                                </div>
                            </div>
                        ))}
                    </div>
                </div>

                {/* Written examples, not worked out from records */}
                {isSample && <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem', flex: 1 }}>
                    <div style={{ background: '#4f46e5', borderRadius: '24px', padding: '1.5rem', color: 'white', position: 'relative', overflow: 'hidden' }}>
                        <div style={{ position: 'relative', zIndex: 1 }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '1rem' }}>
                                <PieChart size={20} />
                                <span style={{ fontWeight: '800', letterSpacing: '1px', textTransform: 'uppercase', fontSize: '0.75rem', opacity: 0.9 }}>Exec Insight</span>
                            </div>
                            <h4 style={{ fontSize: '1.1rem', fontWeight: '800', margin: '0 0 1rem 0', lineHeight: 1.4 }}>
                                Enrollment velocity is trending 15% higher than last quarter.
                            </h4>
                            <p style={{ margin: 0, opacity: 0.9, fontSize: '0.9rem', lineHeight: 1.5 }}>
                                Data clusters show strong student migration alignment with AI specialized tracks.
                            </p>
                        </div>
                    </div>

                    <div style={{ background: 'white', borderRadius: '24px', padding: '1.5rem', border: '1px solid #e2e8f0', flex: 1 }}>
                        <h3 style={{ fontSize: '1.1rem', fontWeight: '900', color: '#1e293b', marginBottom: '1.25rem' }}>Strategic Alerts</h3>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                            {insights.map((insight, idx) => (
                                <div key={idx} style={{ display: 'flex', gap: '0.75rem', padding: '1rem', background: '#f8fafc', borderRadius: '16px', borderLeft: `3px solid ${insight.type === 'critical' ? '#e11d48' : '#10b981'}` }}>
                                    <div style={{ color: insight.type === 'critical' ? '#e11d48' : '#10b981', marginTop: '2px' }}>
                                        <insight.icon size={18} />
                                    </div>
                                    <div>
                                        <div style={{ fontWeight: '800', fontSize: '0.9rem', color: '#1e293b', marginBottom: '4px', lineHeight: 1.3 }}>{insight.title}</div>
                                        <p style={{ margin: 0, fontSize: '0.8rem', color: '#64748b', lineHeight: 1.4 }}>{insight.desc}</p>
                                    </div>
                                </div>
                            ))}
                        </div>
                    </div>
                </div>}
            </div>

            {isSample && <div style={{ marginTop: '2.5rem', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 280px), 1fr))', gap: '1.5rem' }}>
                <ActionCard onClick={() => handleActionClick('facilities')} icon={Building2} title="Facilities Master Plan" desc="Review space utilization reports and building progress." />
                <ActionCard onClick={() => handleActionClick('academic')} icon={GraduationCap} title="Academic Review" desc="2026 Curriculum updates and accreditation status." />
                <ActionCard onClick={() => handleActionClick('corporate')} icon={Briefcase} title="Corporate Partnerships" desc="Track industry hiring trends and placements." />
            </div>}
            </>}

            {/* Action Card Modal */}
            {actionModal.isOpen && (
                <div style={{ position: 'fixed', top: 0, left: 0, width: '100%', height: '100%', background: 'rgba(15, 23, 42, 0.6)', backdropFilter: 'blur(4px)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 999 }}>
                    <div style={{ background: 'white', padding: '2.5rem', borderRadius: '24px', width: '90%', maxWidth: '600px', boxShadow: '0 25px 50px -12px rgba(0,0,0,0.25)', border: '1px solid #e2e8f0', position: 'relative' }}>
                        <button onClick={() => setActionModal({ isOpen: false, title: '', type: '', data: null, loading: false })} style={{ position: 'absolute', top: '20px', right: '20px', background: 'transparent', border: 'none', cursor: 'pointer', color: '#64748b' }}>
                            <X size={24} />
                        </button>
                        
                        <div style={{ display: 'flex', alignItems: 'center', gap: '15px', marginBottom: '2rem' }}>
                            <div style={{ background: '#f5f3ff', padding: '12px', borderRadius: '14px', color: '#8b5cf6' }}>
                                {actionModal.type === 'facilities' ? <Building2 size={28}/> : actionModal.type === 'academic' ? <GraduationCap size={28}/> : <Briefcase size={28}/>}
                            </div>
                            <div>
                                <h2 style={{ margin: 0, fontSize: '1.75rem', fontWeight: '800', color: '#1e293b' }}>{actionModal.title}</h2>
                                <p style={{ margin: '0.25rem 0 0 0', color: '#64748b', fontSize: '0.95rem' }}>Sample report. These are not your college's records.</p>
                            </div>
                        </div>

                        {actionModal.loading ? (
                            <div style={{ padding: '2rem', textAlign: 'center', color: '#64748b', fontWeight: 'bold' }}>Loading…</div>
                        ) : actionModal.data ? (
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
                                {actionModal.type === 'facilities' && (
                                    <>
                                        <div style={{ display: 'flex', gap: '1rem' }}>
                                            <div style={{ flex: 1, background: '#f8fafc', padding: '1rem', borderRadius: '12px' }}><p style={{ margin: 0, fontSize: '0.8rem', color: '#64748b' }}>Active Courses Tracked</p><h3 style={{ margin: 0, fontSize: '1.5rem', color: '#10b981' }}>{actionModal.data.total_courses_active}</h3></div>
                                            <div style={{ flex: 1, background: '#f8fafc', padding: '1rem', borderRadius: '12px' }}><p style={{ margin: 0, fontSize: '0.8rem', color: '#64748b' }}>Facility Utilization</p><h3 style={{ margin: 0, fontSize: '1.5rem', color: '#3b82f6' }}>{actionModal.data.overall_utilization}</h3></div>
                                        </div>
                                        <div><h4 style={{ margin: '0 0 0.5rem 0', color: '#1e293b' }}>STEM Building Progress</h4><p style={{ margin: 0, color: '#4f46e5', fontWeight: '700' }}>{actionModal.data.stem_building_progress}</p></div>
                                        <div><h4 style={{ margin: '0 0 0.5rem 0', color: '#1e293b' }}>Active Alerts</h4><ul style={{ margin: 0, paddingLeft: '1.25rem', color: '#ef4444' }}>{actionModal.data.alerts.map((a, i) => <li key={i}>{a}</li>)}</ul></div>
                                    </>
                                )}
                                {actionModal.type === 'academic' && (
                                    <>
                                        <div style={{ display: 'flex', gap: '1rem' }}>
                                            <div style={{ flex: 1, background: '#f8fafc', padding: '1rem', borderRadius: '12px' }}><p style={{ margin: 0, fontSize: '0.8rem', color: '#64748b' }}>Programs Flagged for Review</p><h3 style={{ margin: 0, fontSize: '1.5rem', color: '#10b981' }}>{actionModal.data.programs_reviewed}</h3></div>
                                            <div style={{ flex: 2, background: '#f8fafc', padding: '1rem', borderRadius: '12px' }}><p style={{ margin: 0, fontSize: '0.8rem', color: '#64748b' }}>Accreditation Status</p><h3 style={{ margin: 0, fontSize: '1rem', color: '#1e293b' }}>{actionModal.data.accreditation_status}</h3></div>
                                        </div>
                                        <div><h4 style={{ margin: '0 0 0.5rem 0', color: '#1e293b' }}>Flagged Curriculums</h4><ul style={{ margin: 0, paddingLeft: '1.25rem', color: '#64748b' }}>{actionModal.data.programs.map((p, i) => <li key={i}><strong>{p.name}</strong> ({p.degree})</li>)}</ul></div>
                                    </>
                                )}
                                {actionModal.type === 'corporate' && (
                                    <>
                                        <div style={{ display: 'flex', gap: '1rem' }}>
                                            <div style={{ flex: 1, background: '#f8fafc', padding: '1rem', borderRadius: '12px' }}><p style={{ margin: 0, fontSize: '0.8rem', color: '#64748b' }}>Total Active Partners</p><h3 style={{ margin: 0, fontSize: '1.5rem', color: '#10b981' }}>{actionModal.data.total_partners}</h3></div>
                                            <div style={{ flex: 1, background: '#f8fafc', padding: '1rem', borderRadius: '12px' }}><p style={{ margin: 0, fontSize: '0.8rem', color: '#64748b' }}>Internships Placed</p><h3 style={{ margin: 0, fontSize: '1.5rem', color: '#3b82f6' }}>{actionModal.data.internships_placed}</h3></div>
                                        </div>
                                        <div><h4 style={{ margin: '0 0 0.5rem 0', color: '#1e293b' }}>Top Hiring Partners</h4><ul style={{ margin: 0, paddingLeft: '1.25rem', color: '#64748b' }}>{actionModal.data.partners.map((p, i) => <li key={i}><strong>{p.name}</strong> - {p.industry} <span style={{ color: p.level === 'Premium' ? '#8b5cf6' : '#94a3b8', fontSize: '0.8rem', fontWeight: 'bold' }}>[{p.level}]</span></li>)}</ul></div>
                                    </>
                                )}
                            </div>
                        ) : null}
                    </div>
                </div>
            )}

            {/* Live Analytics Modal */}
            {analyticsModal.isOpen && (
                <div style={{ position: 'fixed', top: 0, left: 0, width: '100%', height: '100%', background: 'rgba(15, 23, 42, 0.8)', backdropFilter: 'blur(8px)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000 }}>
                    <div style={{ background: 'white', padding: '3rem', borderRadius: '32px', width: '95%', maxWidth: '1200px', height: '90vh', overflowY: 'auto', boxShadow: '0 25px 50px -12px rgba(0,0,0,0.5)', border: '1px solid #e2e8f0', position: 'relative' }}>
                        <button onClick={() => setAnalyticsModal({ isOpen: false })} style={{ position: 'absolute', top: '30px', right: '30px', background: 'white', border: '1px solid #e2e8f0', width: '44px', height: '44px', borderRadius: '12px', display: 'flex', alignItems: 'center', justifyContent: 'center', cursor: 'pointer', color: '#64748b' }}>
                            <X size={24} />
                        </button>

                        <div style={{ marginBottom: '3rem' }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '15px', marginBottom: '1rem' }}>
                                <div style={{ background: '#eef2ff', padding: '12px', borderRadius: '14px', color: '#4f46e5' }}>
                                    <PieChart size={32} />
                                </div>
                                <div>
                                    <h2 style={{ margin: 0, fontSize: '2.5rem', fontWeight: '900', color: '#1e293b', letterSpacing: '-0.02em' }}>Analytics preview</h2>
                                    <p style={{ margin: 0, color: '#64748b', fontSize: '1.1rem' }}>Sample data. Every figure in this window is an example.</p>
                                </div>
                            </div>
                        </div>

                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '2.5rem' }}>
                            <div style={{ background: '#f8fafc', padding: '2rem', borderRadius: '24px', border: '1px solid #e2e8f0' }}>
                                <h3 style={{ fontSize: '1.25rem', fontWeight: '800', marginBottom: '1.5rem', display: 'flex', alignItems: 'center', gap: '10px' }}>
                                    <TrendingUp size={20} color="#10b981" /> 
                                    Strategic Enrollment Velocity
                                </h3>
                                <div style={{ height: '300px', display: 'flex', alignItems: 'flex-end', gap: '12px', paddingBottom: '20px' }}>
                                    {[65, 82, 45, 90, 78, 95, 88].map((h, i) => (
                                        <div key={i} style={{ flex: 1, position: 'relative' }}>
                                            <motion.div 
                                                initial={{ height: 0 }} 
                                                animate={{ height: `${h}%` }} 
                                                transition={{ duration: 1, delay: i * 0.1 }}
                                                style={{ background: 'linear-gradient(180deg, #4f46e5 0%, #818cf8 100%)', borderRadius: '8px' }} 
                                            />
                                            <span style={{ position: 'absolute', bottom: '-25px', left: '50%', transform: 'translateX(-50%)', fontSize: '0.7rem', fontWeight: 'bold', color: '#94a3b8' }}>M{i+1}</span>
                                        </div>
                                    ))}
                                </div>
                                <p style={{ color: '#64748b', fontSize: '0.85rem', marginTop: '1rem' }}>Monthly enrolment trends showing strong AI/ML program growth.</p>
                            </div>

                            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
                                <div style={{ background: '#1e293b', color: 'white', padding: '2rem', borderRadius: '24px', flex: 1 }}>
                                    <h3 style={{ fontSize: '1.1rem', fontWeight: '700', marginBottom: '1rem', opacity: 0.8 }}>System Latency & Load</h3>
                                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                                        <div>
                                            <div style={{ fontSize: '2.5rem', fontWeight: '900' }}>24ms</div>
                                            <div style={{ fontSize: '0.9rem', opacity: 0.7 }}>API Response Time</div>
                                        </div>
                                        <div style={{ textAlign: 'right' }}>
                                            <div style={{ fontSize: '1.5rem', fontWeight: '700', color: '#10b981' }}>Healthy</div>
                                            <div style={{ fontSize: '0.9rem', opacity: 0.7 }}>99.9% Uptime</div>
                                        </div>
                                    </div>
                                </div>
                                <div style={{ background: '#f5f3ff', padding: '2rem', borderRadius: '24px', flex: 1, border: '1px solid #e0e7ff' }}>
                                    <h4 style={{ margin: '0 0 1rem 0', color: '#4f46e5', fontWeight: '800' }}>Recent Intelligence Triggers</h4>
                                    <ul style={{ margin: 0, paddingLeft: '1.25rem', color: '#4338ca', fontSize: '0.9rem', display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                                        <li>Proactive Retention Scan - <strong>Success</strong> (342 students flagged)</li>
                                        <li>Major Switching Probability - <strong>Success</strong> (High Precision)</li>
                                        <li>Accreditation Sync - <strong>In Progress</strong></li>
                                    </ul>
                                </div>
                            </div>
                        </div>

                        <div style={{ marginTop: '2.5rem', background: '#fcfcfc', border: '1px solid #f1f5f9', padding: '2rem', borderRadius: '24px' }}>
                             <h4 style={{ marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '10px' }}><Activity size={18}/> Example activity log</h4>
                             <div style={{ fontSize: '0.85rem', fontFamily: 'monospace', color: '#475569', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                                <div style={{ display: 'flex', gap: '20px' }}>
                                    <span style={{ color: '#94a3b8' }}>[23:25:01]</span>
                                    <span style={{ color: '#10b981' }}>SUCCESS</span>
                                    <span>Syncing cluster mod01_student_profiles (4,120 records)</span>
                                </div>
                                <div style={{ display: 'flex', gap: '20px' }}>
                                    <span style={{ color: '#94a3b8' }}>[23:25:04]</span>
                                    <span style={{ color: '#10b981' }}>SUCCESS</span>
                                    <span>Syncing cluster mod03_intervention_flags (842 records)</span>
                                </div>
                                <div style={{ display: 'flex', gap: '20px' }}>
                                    <span style={{ color: '#94a3b8' }}>[23:25:08]</span>
                                    <span style={{ color: '#3b82f6' }}>INFO</span>
                                    <span>AI Analysis heartbeat - Normal</span>
                                </div>
                             </div>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
};

const StatCard = ({ label, value, color = '#1e293b' }) => (
    <div style={{ background: 'white', padding: '1.25rem', borderRadius: '16px', border: '1px solid #e2e8f0' }}>
        <div style={{ color: '#64748b', fontSize: '0.9rem', fontWeight: '700', marginBottom: '0.5rem' }}>{label}</div>
        {value == null
            ? <div style={{ fontSize: '0.95rem', fontWeight: '600', color: '#64748b' }}>Not connected yet</div>
            : <div style={{ fontSize: '1.9rem', fontWeight: '900', color }}>{value}</div>}
    </div>
);

const ActionCard = ({ icon: Icon, title, desc, onClick }) => (
    <div 
         onClick={onClick}
         style={{ background: 'white', padding: '1.5rem', borderRadius: '20px', border: '1px solid #e2e8f0', cursor: 'pointer', transition: 'all 0.2s', boxShadow: '0 2px 4px rgba(0,0,0,0.02)' }} 
         onMouseOver={e => { e.currentTarget.style.borderColor = '#4f46e5'; e.currentTarget.style.transform = 'translateY(-2px)'; e.currentTarget.style.boxShadow = '0 10px 15px -3px rgba(79,70,229,0.1)'; }}
         onMouseOut={e => { e.currentTarget.style.borderColor = '#e2e8f0'; e.currentTarget.style.transform = 'translateY(0)'; e.currentTarget.style.boxShadow = '0 2px 4px rgba(0,0,0,0.02)'; }}>
        <div style={{ background: '#f1f5f9', width: '48px', height: '48px', borderRadius: '12px', display: 'flex', alignItems: 'center', justifyContent: 'center', marginBottom: '1.25rem', color: '#4f46e5' }}>
            <Icon size={24} />
        </div>
        <h4 style={{ fontSize: '1.1rem', fontWeight: '800', color: '#1e293b', margin: '0 0 0.5rem 0' }}>{title}</h4>
        <p style={{ fontSize: '0.9rem', color: '#64748b', margin: 0, lineHeight: 1.5 }}>{desc}</p>
    </div>
);

export default DeanDashboard;
