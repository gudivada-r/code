import React, { useState } from 'react';
import api from '../api';
import StudyError from './StudyError';
import { studyError } from './studyFiles';

const TYPE_COLORS = {
    exam: ['#fecaca', '#991b1b'],
    quiz: ['#fef08a', '#854d0e'],
    assignment: ['#fed7aa', '#9a3412']
};

/** The dates read from a syllabus. The student checks them before anything is saved. */
const SyllabusReview = ({ found, courseId, syllabusName, onSaved, onCancel }) => {
    const [events, setEvents] = useState(() => found.events.map(e => ({ ...e, keep: true })));
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState('');
    const chosen = events.filter(e => e.keep && e.date);

    const change = (index, values) => setEvents(list => list.map((e, i) => i === index ? { ...e, ...values } : e));

    const save = async () => {
        setSaving(true);
        setError('');
        try {
            const res = await api.post('/api/calendar/events', {
                events: chosen.map(({ title, date, type, source_text }) => ({ title, date, type, source_text })),
                course_id: courseId || null,
                syllabus_name: syllabusName || null
            });
            onSaved(res.data);
        } catch (err) {
            setError(studyError(err));
            setSaving(false);
        }
    };

    return (
        <div>
            <StudyError message={error} />
            <h3 style={{ fontWeight: '700', margin: '0 0 0.25rem' }}>
                {events.length === 1 ? '1 date found' : `${events.length} dates found`}
            </h3>
            <p style={{ color: '#64748b', fontSize: '0.9rem', margin: '0 0 1rem' }}>
                Check these against your syllabus. Fix a date or untick anything you don&apos;t want.
                {events.some(e => e.year_assumed) && ' Your syllabus doesn\'t state the year, so Aura worked it out.'}
            </p>
            <div style={{ maxHeight: '400px', overflowY: 'auto', borderTop: '1px solid #e2e8f0' }}>
                {events.map((evt, idx) => {
                    const [background, color] = TYPE_COLORS[evt.type] || ['#e2e8f0', '#475569'];
                    return (
                        <div key={idx} style={{ display: 'flex', gap: '12px', padding: '12px 0', borderBottom: '1px solid #f1f5f9', opacity: evt.keep ? 1 : 0.5 }}>
                            <input
                                type="checkbox"
                                checked={evt.keep}
                                onChange={e => change(idx, { keep: e.target.checked })}
                                aria-label={`Add ${evt.title}`}
                                style={{ appearance: 'auto', WebkitAppearance: 'auto', accentColor: '#4f46e5', width: '20px', height: '20px', minHeight: 0, padding: 0, flexShrink: 0, marginTop: '2px' }}
                            />
                            <div style={{ flex: 1, minWidth: 0 }}>
                                <div style={{ fontWeight: '600', color: '#1e293b' }}>{evt.title}</div>
                                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', alignItems: 'center', margin: '6px 0' }}>
                                    <span style={{ background, color, padding: '3px 8px', borderRadius: '6px', fontSize: '0.75rem', fontWeight: '700', textTransform: 'capitalize' }}>{evt.type}</span>
                                    <input
                                        type="date"
                                        value={evt.date}
                                        onChange={e => change(idx, { date: e.target.value })}
                                        aria-label={`Date of ${evt.title}`}
                                        style={{ padding: '4px 8px', borderRadius: '6px', border: '1px solid #cbd5e1', fontSize: '0.9rem' }}
                                    />
                                    {evt.date && <span style={{ fontSize: '0.85rem', color: '#64748b' }}>{new Date(`${evt.date}T00:00:00`).toLocaleDateString(undefined, { weekday: 'long' })}</span>}
                                </div>
                                {evt.source_text && <div style={{ fontSize: '0.8rem', color: '#64748b', overflowWrap: 'anywhere' }}>Syllabus says: &ldquo;{evt.source_text}&rdquo;</div>}
                            </div>
                        </div>
                    );
                })}
            </div>
            {found.undated.length > 0 && (
                <div style={{ background: '#f8fafc', borderRadius: '10px', padding: '1rem', marginTop: '1rem', fontSize: '0.9rem', color: '#475569' }}>
                    <strong>No exact date given, so these won&apos;t be added:</strong>
                    <ul style={{ margin: '0.5rem 0 0', paddingLeft: '1.2rem' }}>
                        {found.undated.map((item, i) => <li key={i}>{item.title}{item.source_text && ` ("${item.source_text}")`}</li>)}
                    </ul>
                </div>
            )}
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '12px', justifyContent: 'flex-end', marginTop: '1.25rem' }}>
                <button onClick={onCancel} style={{ background: 'white', border: '1px solid #cbd5e1', color: '#475569', padding: '12px 20px', borderRadius: '8px', fontWeight: '600', cursor: 'pointer' }}>Cancel</button>
                <button
                    onClick={save}
                    disabled={saving || chosen.length === 0}
                    style={{ background: '#4f46e5', color: 'white', border: 'none', padding: '12px 20px', borderRadius: '8px', fontWeight: '600', cursor: 'pointer', opacity: saving || chosen.length === 0 ? 0.6 : 1 }}
                >
                    {saving ? 'Saving...' : `Add ${chosen.length} to my calendar`}
                </button>
            </div>
        </div>
    );
};

export default SyllabusReview;
