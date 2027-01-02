import React, { useCallback, useEffect, useState } from 'react';
import api from '../api';
import { SampleNotice, LoadError } from './SampleNotice';
import './FundingRadar.css';

const PAGE = 25;
const dollars = (n) => `$${n.toLocaleString()}`;
const people = (n) => `${n.toLocaleString()} ${n === 1 ? 'student' : 'students'}`;

/** Students one step from an outcome Texas pays the college for. */
const FundingRadar = () => {
    const [state, setState] = useState({ status: 'loading' });
    const [kind, setKind] = useState('all');
    const [stepOnly, setStepOnly] = useState(true);
    const [limit, setLimit] = useState(PAGE);

    const load = useCallback(async () => {
        setState({ status: 'loading' });
        try {
            const { data } = await api.get('/api/dean/funding-radar');
            setState({ status: 'ready', radar: data });
        } catch (err) {
            console.error('Could not load the funding radar:', err);
            setState({ status: 'error' });
        }
    }, []);
    useEffect(() => { load(); }, [load]);

    const { status, radar } = state;
    const choose = (setter) => (value) => { setter(value); setLimit(PAGE); };
    const inView = status === 'ready' ? radar.students.filter((s) => !stepOnly || !s.on_course) : [];
    const list = inView.filter((s) => kind === 'all' || s.kind === kind);
    const value = list.reduce((sum, s) => sum + s.value, 0);

    return (
        <div className="radar">
            <h1>Texas funding radar</h1>
            <p className="radar-intro">Students who are one step from an outcome the state pays your college for.</p>

            {status === 'loading' && <p role="status">Loading your college&apos;s data…</p>}
            {status === 'error' && <LoadError onRetry={load} />}

            {status === 'ready' && (
                <>
                    {radar.data_source === 'sample'
                        ? <SampleNotice>These students and programs are made up. The state rates are real.</SampleNotice>
                        : <p className="radar-intro">{radar.institution_name}, records as of {new Date(`${radar.as_of}T12:00:00`).toLocaleDateString(undefined, { month: 'long', day: 'numeric', year: 'numeric' })}</p>}

                    <div className="radar-totals">
                        <div className="lead">
                            <h2>Something is in the way</h2>
                            <strong>{dollars(radar.totals.needs_step.value)}</strong>
                            <p>{people(radar.totals.needs_step.students)} who need help with one step</p>
                        </div>
                        <div>
                            <h2>On course</h2>
                            <strong>{dollars(radar.totals.on_course.value)}</strong>
                            <p>{people(radar.totals.on_course.students)} who will get there if they pass their classes</p>
                        </div>
                    </div>
                    <p className="radar-note">
                        Each value is the state&apos;s standard payment for one outcome, and each student is counted once.
                        It is not a forecast: the state averages two years of results and can reduce payments to fit its budget.
                        {' '}{people(radar.extra_weight_students)} here could earn the college more. {radar.weights_text}
                    </p>

                    <div className="radar-filters" role="group" aria-label="Type of outcome">
                        {[{ kind: 'all', label: 'All outcomes' }, ...radar.groups].map((g) => (
                            <button key={g.kind} type="button" aria-pressed={kind === g.kind} onClick={() => choose(setKind)(g.kind)}>
                                {g.label} ({(g.kind === 'all' ? inView : inView.filter((s) => s.kind === g.kind)).length.toLocaleString()})
                            </button>
                        ))}
                        <label>
                            <input type="checkbox" checked={stepOnly} onChange={(e) => choose(setStepOnly)(e.target.checked)} />
                            Only students with something in the way
                        </label>
                    </div>

                    <p className="radar-count" role="status"><strong>{people(list.length)}</strong>, worth {dollars(value)}</p>
                    {list.length > 0 && (
                        <table className="radar-table">
                            <thead>
                                <tr><th scope="col">Student</th><th scope="col">Outcome</th><th scope="col">Where they are</th><th scope="col">Next step</th><th scope="col" className="radar-pay">State pays</th></tr>
                            </thead>
                            <tbody>
                                {list.slice(0, limit).map((s) => (
                                    <tr key={s.campus_id}>
                                        <td>{s.name}<small>{s.program} · {s.campus_id}</small></td>
                                        <td data-label="Outcome">{s.outcome}</td>
                                        <td data-label="Where they are">{s.reason}</td>
                                        <td data-label="Next step">{s.next_step ? <strong>{s.next_step}</strong> : 'On course'}</td>
                                        <td data-label="State pays" className="radar-pay">{dollars(s.value)}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    )}
                    {list.length > limit && (
                        <button type="button" className="radar-more" onClick={() => setLimit(limit + PAGE * 2)}>
                            Show more ({(list.length - limit).toLocaleString()} left)
                        </button>
                    )}

                    <details className="radar-rates">
                        <summary>What Texas pays, and how Aura counts</summary>
                        <table>
                            <thead><tr><th scope="col">Outcome</th><th scope="col" className="radar-pay">Standard</th><th scope="col" className="radar-pay">High-demand field</th></tr></thead>
                            <tbody>
                                {radar.rates.map((r) => (
                                    <tr key={r.outcome}><td>{r.outcome}</td><td className="radar-pay">{dollars(r.standard)}</td><td className="radar-pay">{r.high_demand ? dollars(r.high_demand) : 'Same'}</td></tr>
                                ))}
                            </tbody>
                        </table>
                        <p>Source: <a href={radar.source.url} target="_blank" rel="noreferrer">{radar.source.label}</a>. {radar.source.year}. Checked {radar.source.checked}.</p>
                        <ul>
                            <li>Degree or certificate: 15 hours or less to go, counting students who left.</li>
                            <li>Transfer: the student plans to transfer and has at least 9 of the 15 hours the state requires.</li>
                            <li>Dual credit: a high school student with 9 to 14 of the 15 hours.</li>
                            <li>Left out: programs that don&apos;t meet the state&apos;s credential of value test, and students who earned the same type of credential in the last five years, because the state won&apos;t count it again.</li>
                        </ul>
                    </details>
                </>
            )}
        </div>
    );
};

export default FundingRadar;
