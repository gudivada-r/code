import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowRight, CheckCircle, ChevronDown, ChevronUp, MessageSquare, Target } from 'lucide-react';
import api from '../api';
import ChatInterface from './ChatInterface';
import { SampleNotice, LoadError } from './SampleNotice';
import { STAFF_CHAT } from './roleMenus';
import './DeanToday.css';

const LEVELS = { urgent: 'Urgent', watch: 'Keep an eye on', info: 'Good to know' };
const SHOWN_FIRST = 5;

const greeting = () => {
    const hour = new Date().getHours();
    return hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';
};

/** The students behind one alert. Names are only requested when the dean opens the list. */
const AlertStudents = ({ alert }) => {
    const [state, setState] = useState({ status: 'closed' });
    const isOpen = state.status !== 'closed';
    const load = async () => {
        setState({ status: 'loading' });
        try {
            const { data } = await api.get(`/api/dean/brief/${encodeURIComponent(alert.id)}/students`);
            setState({ status: 'ready', students: data });
        } catch (err) {
            console.error('Could not load the students for an alert:', err);
            setState({ status: 'error' });
        }
    };
    return (
        <>
            <button type="button" aria-expanded={isOpen} onClick={() => (isOpen ? setState({ status: 'closed' }) : load())}>
                {isOpen ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                {isOpen ? 'Hide students' : `See the ${alert.student_count.toLocaleString()} students`}
            </button>
            {isOpen && (
                <div className="attention-students">
                    {state.status === 'loading' && <p role="status">Loading…</p>}
                    {state.status === 'error' && <LoadError onRetry={load} />}
                    {state.status === 'ready' && (
                        <div className="attention-students-scroll" tabIndex={0} role="region" aria-label={`Students: ${alert.title}`}>
                            <table>
                                <thead><tr><th scope="col">Student</th><th scope="col">Program</th><th scope="col">Why listed</th></tr></thead>
                                <tbody>
                                    {state.students.map((s) => (
                                        <tr key={s.campus_id}>
                                            <td>{s.name}<small>{s.campus_id}</small></td><td>{s.program}</td><td>{s.detail}</td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    )}
                    <p><strong>Rule:</strong> {alert.rule}</p>
                </div>
            )}
        </>
    );
};

/**
 * One source per view, never mixed: the college's own records, or Aura accounts, or the sample college.
 * A dean who has only Aura accounts can switch the whole page to the sample college and back.
 */
const DeanToday = ({ userData, onNavigate }) => {
    const [state, setState] = useState({ status: 'loading' });
    const [previewing, setPreviewing] = useState(false);
    const [showAll, setShowAll] = useState(false);
    const [question, setQuestion] = useState(null);
    const chatRef = useRef(null);

    const load = useCallback(async () => {
        setState({ status: 'loading' });
        try {
            const [brief, accounts] = await Promise.all([api.get('/api/dean/brief'), api.get('/api/dean/stats')]);
            setState({ status: 'ready', brief: brief.data, accounts: accounts.data });
        } catch (err) {
            console.error('Could not load the dean summary:', err);
            setState({ status: 'error' });
        }
    }, []);
    useEffect(() => { load(); }, [load]);

    const { status, brief, accounts } = state;
    const hasAccountsOnly = status === 'ready' && brief.data_source !== 'college' && accounts.data_source === 'live';
    const useAccounts = hasAccountsOnly && !previewing;
    const isSample = status === 'ready' && !useAccounts && brief.data_source !== 'college';

    const ask = (item) => {
        // The chat answers from real accounts when there are any, so a sample alert has to bring its own facts
        setQuestion({
            id: Date.now(),
            text: isSample && hasAccountsOnly
                ? `Here is a made-up sample alert: ${item.title}. ${item.why} What should a dean do about an alert like this?`
                : `Tell me more about this and what I should do: ${item.title}`,
        });
        chatRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    };

    const items = (useAccounts ? accounts : brief)?.attention || [];
    const shown = showAll ? items : items.slice(0, SHOWN_FIRST);
    const firstName = userData?.full_name?.split(' ')[0];
    const number = (n) => n?.toLocaleString() ?? 'Not recorded';
    const tiles = status !== 'ready' ? [] : useAccounts ? [
        ['Students', number(accounts.institutional_stats.total_students)],
        ['Below 2.5 GPA', number(accounts.institutional_stats.at_risk_count)],
        ['Average GPA', accounts.institutional_stats.average_gpa?.toFixed(2) ?? 'Not recorded'],
    ] : [
        ['Students this term', number(brief.stats.students)],
        ['Students in these alerts', number(brief.stats.flagged)],
        ['Average GPA', brief.stats.average_gpa?.toFixed(2) ?? 'Not recorded'],
    ];
    const togglePreview = () => { setPreviewing(!previewing); setShowAll(false); };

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
                        {isSample && (
                            <SampleNotice>
                                These alerts are about a made-up college, to show what you will see once your records are loaded.
                                {previewing && <> <button type="button" className="dean-today-link inline" onClick={togglePreview}>Back to my college</button></>}
                            </SampleNotice>
                        )}
                        {useAccounts && (
                            <p className="dean-today-muted">
                                Based on {accounts.institutional_stats.total_students.toLocaleString()} student {accounts.institutional_stats.total_students === 1 ? 'account' : 'accounts'} in Aura. Accounts only record GPA.{' '}
                                <button type="button" className="dean-today-link inline" onClick={togglePreview}>See sample alerts for registration, holds, attendance and withdrawals</button>
                            </p>
                        )}
                        {!isSample && !useAccounts && (
                            <p className="dean-today-muted">
                                {brief.institution_name}, records as of {new Date(`${brief.as_of}T12:00:00`).toLocaleDateString(undefined, { month: 'long', day: 'numeric', year: 'numeric' })}
                            </p>
                        )}

                        {items.length === 0 && (
                            <div className="attention-card attention-clear">
                                <CheckCircle size={22} /> Nothing needs your attention right now.
                            </div>
                        )}
                        {shown.map((item) => (
                            <article key={`${isSample}-${item.id}`} className={`attention-card level-${item.level}`}>
                                <span className="attention-level">{LEVELS[item.level] || LEVELS.info}</span>
                                <h2>{item.title}</h2>
                                <p>{item.why}</p>
                                <p><strong>Next step:</strong> {item.next_step}</p>
                                <div className="attention-actions">
                                    <button type="button" onClick={() => ask(item)}><MessageSquare size={16} /> Ask Aura about this</button>
                                    {item.student_count > 0 && <AlertStudents alert={item} />}
                                </div>
                            </article>
                        ))}
                        {items.length > SHOWN_FIRST && (
                            <button type="button" className="dean-today-link" aria-expanded={showAll} onClick={() => setShowAll(!showAll)}>
                                {showAll ? 'Show fewer' : `Show ${items.length - SHOWN_FIRST} more`} {showAll ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                            </button>
                        )}

                        <dl className="dean-today-stats">
                            {tiles.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
                        </dl>
                        <div className="dean-today-links">
                            <button type="button" className="dean-today-link" onClick={() => onNavigate('funding')}><Target size={16} /> Open the Texas funding radar</button>
                            <button type="button" className="dean-today-link" onClick={() => onNavigate('dean')}>See all college numbers <ArrowRight size={16} /></button>
                        </div>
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
