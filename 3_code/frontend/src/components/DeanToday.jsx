import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowRight, CheckCircle, MessageSquare } from 'lucide-react';
import api from '../api';
import ChatInterface from './ChatInterface';
import { SampleNotice, LoadError } from './SampleNotice';
import { SAMPLE_SUMMARY } from './deanSampleData';
import { STAFF_CHAT } from './roleMenus';
import './DeanToday.css';

const LEVELS = { urgent: 'Urgent', watch: 'Keep an eye on', info: 'Good to know' };

const greeting = () => {
    const hour = new Date().getHours();
    return hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';
};

const DeanToday = ({ userData, onNavigate }) => {
    const [state, setState] = useState({ status: 'loading' });
    const [question, setQuestion] = useState(null);
    const chatRef = useRef(null);

    const load = useCallback(async () => {
        setState({ status: 'loading' });
        try {
            const { data } = await api.get('/api/dean/stats');
            const isSample = data.data_source !== 'live';
            setState({ status: 'ready', isSample, summary: isSample ? SAMPLE_SUMMARY : data });
        } catch (err) {
            console.error('Could not load the dean summary:', err);
            setState({ status: 'error' });
        }
    }, []);
    useEffect(() => { load(); }, [load]);

    const ask = (item) => {
        setQuestion({ id: Date.now(), text: `Tell me more about this and what I should do: ${item.title}` });
        chatRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    };

    const { status, isSample, summary } = state;
    const items = summary?.attention || [];
    const stats = summary?.institutional_stats;
    const firstName = userData?.full_name?.split(' ')[0];

    return (
        <div className="dean-today">
            <section className="dean-today-main" aria-labelledby="today-title">
                <p className="dean-today-date">
                    {greeting()}{firstName ? `, ${firstName}` : ''} · {new Date().toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })}
                </p>
                <h1 id="today-title">What needs your attention today</h1>

                {status === 'loading' && <p className="dean-today-muted" role="status">Loading your college&apos;s data…</p>}
                {status === 'error' && <LoadError onRetry={load} />}

                {status === 'ready' && (
                    <>
                        {isSample
                            ? <SampleNotice>No student records are connected yet, so these alerts and numbers are examples of what you will see.</SampleNotice>
                            : <p className="dean-today-muted">Based on {stats.total_students.toLocaleString()} student {stats.total_students === 1 ? 'account' : 'accounts'} in Aura.</p>}

                        {items.length === 0 && (
                            <div className="attention-card attention-clear">
                                <CheckCircle size={22} /> Nothing needs your attention right now.
                            </div>
                        )}
                        {items.map((item) => (
                            <article key={item.id} className={`attention-card level-${item.level}`}>
                                <span className="attention-level">{LEVELS[item.level] || LEVELS.info}</span>
                                <h2>{item.title}</h2>
                                <p>{item.why}</p>
                                <p><strong>Next step:</strong> {item.next_step}</p>
                                <button type="button" onClick={() => ask(item)}><MessageSquare size={16} /> Ask Aura about this</button>
                            </article>
                        ))}

                        <dl className="dean-today-stats">
                            <div><dt>Students</dt><dd>{stats.total_students.toLocaleString()}</dd></div>
                            <div><dt>Below 2.5 GPA</dt><dd>{stats.at_risk_count.toLocaleString()}</dd></div>
                            <div><dt>Average GPA</dt><dd>{stats.average_gpa?.toFixed(2) ?? 'Not recorded'}</dd></div>
                        </dl>
                        <button type="button" className="dean-today-link" onClick={() => onNavigate('dean')}>See all college numbers <ArrowRight size={16} /></button>
                    </>
                )}
            </section>

            <aside className="dean-today-chat" ref={chatRef} aria-label="Ask Aura">
                <ChatInterface compact persona={STAFF_CHAT.dean} question={question} onNavigate={onNavigate} />
            </aside>
        </div>
    );
};

export default DeanToday;
