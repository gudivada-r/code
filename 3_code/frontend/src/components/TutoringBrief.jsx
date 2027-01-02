import React, { useEffect, useState } from 'react';
import { Image as ImageIcon, Sparkles } from 'lucide-react';
import api from '../api';
import { LoadError } from './SampleNotice';

/** The AI-written summary a tutor reads before a session. */
export const BriefCard = ({ brief, title = 'AI brief' }) => (
    <div style={{ marginTop: '0.75rem', padding: '1rem', background: '#f5f3ff', border: '1px solid #ddd6fe', borderRadius: '12px', fontSize: '0.9rem', lineHeight: 1.5, color: '#334155', textAlign: 'left' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.75rem', fontWeight: 700, color: '#6d28d9', marginBottom: '0.5rem' }}>
            <Sparkles size={14} /> {title}
        </div>
        {brief.topic && <div style={{ fontWeight: 700, color: '#1e293b' }}>{brief.topic}</div>}
        <div>{brief.stuck_on}</div>
        {brief.picture_shows && <div style={{ marginTop: '0.5rem' }}><strong>In the picture:</strong> {brief.picture_shows}</div>}
        {brief.ask_first?.length > 0 && (
            <div style={{ marginTop: '0.5rem' }}>
                <strong>Ask first:</strong>
                <ul style={{ margin: '0.25rem 0 0', paddingLeft: '1.2rem' }}>{brief.ask_first.map(q => <li key={q}>{q}</li>)}</ul>
            </div>
        )}
    </div>
);

/** Loads the student's picture only when asked. It needs the sign-in token, so a plain link won't work. */
export const SessionPicture = ({ id }) => {
    const [url, setUrl] = useState(null);
    const [status, setStatus] = useState('idle');

    useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);

    const load = async () => {
        setStatus('loading');
        try {
            const res = await api.get(`/api/tutoring/appointments/${id}/picture`, { responseType: 'blob' });
            setUrl(URL.createObjectURL(res.data));
            setStatus('idle');
        } catch (err) {
            console.error('Picture failed to load', err.message);
            setStatus('error');
        }
    };

    if (url) return <img src={url} alt="Attached by the student" style={{ display: 'block', maxWidth: '100%', maxHeight: '420px', marginTop: '0.75rem', borderRadius: '12px', border: '1px solid #e2e8f0' }} />;
    return (
        <button type="button" onClick={load} disabled={status === 'loading'} style={{ marginTop: '0.75rem', display: 'inline-flex', alignItems: 'center', gap: '6px', padding: '8px 14px', borderRadius: '8px', border: '1px solid #e2e8f0', background: 'white', color: '#4f46e5', fontWeight: 600, cursor: 'pointer' }}>
            <ImageIcon size={16} /> {status === 'loading' ? 'Opening...' : status === 'error' ? 'Could not open. Try again' : 'Show picture'}
        </button>
    );
};

const SessionCard = ({ item, withLabel }) => (
    <div className="card-white">
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: '1rem', flexWrap: 'wrap', marginBottom: '0.5rem' }}>
            <strong>{item.course_code}: {item.course_name}</strong>
            <span style={{ color: '#4f46e5', fontWeight: 600 }}>{new Date(item.start_time).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })}</span>
        </div>
        {item.with && <div style={{ color: '#64748b', fontSize: '0.9rem' }}>{withLabel} {item.with}</div>}
        {item.note && <p style={{ margin: '0.75rem 0 0', whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{item.note}</p>}
        {item.brief && <BriefCard brief={item.brief} />}
        {item.has_picture && <SessionPicture id={item.id} />}
    </div>
);

/** Sessions the signed-in person booked, and the ones they tutor. */
export const TutoringSessions = () => {
    const [sessions, setSessions] = useState(null);
    const [failed, setFailed] = useState(false);

    const load = () => {
        setFailed(false);
        api.get('/api/tutoring/my-sessions').then(res => setSessions(res.data)).catch(() => setFailed(true));
    };
    useEffect(load, []);

    if (failed) return <LoadError onRetry={load} />;
    if (!sessions) return <p style={{ color: '#64748b' }}>Loading your sessions...</p>;
    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {sessions.tutoring.length > 0 && <h3 style={{ margin: 0 }}>Sessions you are tutoring</h3>}
            {sessions.tutoring.map(item => <SessionCard key={item.id} item={item} withLabel="Student:" />)}
            {sessions.tutoring.length > 0 && <h3 style={{ margin: '1rem 0 0' }}>Sessions you booked</h3>}
            {sessions.booked.length === 0 && <p style={{ color: '#64748b' }}>You have not booked a session yet.</p>}
            {sessions.booked.map(item => <SessionCard key={item.id} item={item} withLabel="Tutor:" />)}
        </div>
    );
};
