import React, { useEffect, useState } from 'react';
import { ChevronLeft, Download, Upload, Printer } from 'lucide-react';
import api from '../api';
import { PLANS, PLAN_ROWS, IN_DEVELOPMENT, usd, usdCents } from './hostingPlans';
import './PlanPricing.css';

// Built into the public site, so no real cost or profit figures here. They load from the server for admins only.

const errorText = (err, fallback) => {
    const detail = err.response?.data?.detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail) && detail[0]) {
        const where = (detail[0].loc || []).slice(1).join(' > ');
        return `${where ? `${where}: ` : ''}${detail[0].msg}`;
    }
    return fallback;
};

const NumberField = ({ label, value, onChange, hint, ...rest }) => (
    <label className="pp-field">
        <span>{label}</span>
        <input type="number" min="0" step="any" required value={value} onChange={(e) => onChange(e.target.value)} {...rest} />
        {hint && <small>{hint}</small>}
    </label>
);

/* ---------- Quote for one college ---------- */
const QuoteBuilder = ({ settings }) => {
    const [college, setCollege] = useState('');
    const [planId, setPlanId] = useState('managed');
    const [students, setStudents] = useState(settings.sizes[0]);
    const [profit, setProfit] = useState(settings.profit_pct);
    const [withSetup, setWithSetup] = useState(false);
    const [quote, setQuote] = useState(null);
    const [error, setError] = useState('');

    const plan = PLANS.find((p) => p.id === planId);
    const planIndex = PLANS.indexOf(plan);
    const hasOptional = settings.plans[planId].optional_setup_hours > 0;
    const optional = withSetup && hasOptional;

    useEffect(() => {
        let current = true; // a slow, older answer must not replace a newer one
        const timer = setTimeout(async () => {
            try {
                const res = await api.post('/api/admin/plan-pricing/quote', {
                    plan: planId, students: Number(students), profit_pct: Number(profit), include_optional_setup: optional,
                });
                if (current) { setQuote(res.data); setError(''); }
            } catch (err) {
                if (current) { setQuote(null); setError(errorText(err, 'The price could not be worked out. Try again.')); }
            }
        }, 200);
        return () => { current = false; clearTimeout(timer); };
    }, [planId, students, profit, optional, settings]);

    return (
        <div className="pp-quote">
            <div className="pp-panel pp-noprint">
                <h2>Quote for one college</h2>
                <label className="pp-field">
                    <span>College name</span>
                    <input type="text" value={college} onChange={(e) => setCollege(e.target.value)} />
                </label>
                <label className="pp-field">
                    <span>Plan</span>
                    <select value={planId} onChange={(e) => setPlanId(e.target.value)}>
                        {PLANS.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                    </select>
                </label>
                <NumberField label="Students" value={students} onChange={setStudents} min="1" max="500000" step="1" />
                {hasOptional && (
                    <label className="pp-check">
                        <input type="checkbox" checked={withSetup} onChange={(e) => setWithSetup(e.target.checked)} />
                        Add setup by our team
                    </label>
                )}
                <label className="pp-field">
                    <span>Profit in this quote: <b>{profit}%</b></span>
                    <input type="range" min="0" max="70" step="1" value={profit} onChange={(e) => setProfit(Number(e.target.value))} />
                    <small>Changes this quote only. Website prices stay at {settings.profit_pct}%.</small>
                </label>
                {Number(profit) !== settings.profit_pct && (
                    <button type="button" className="pp-link" onClick={() => setProfit(settings.profit_pct)}>Back to {settings.profit_pct}%</button>
                )}
                {error && <p className="pp-error" role="alert">{error}</p>}
                {quote && (
                    <dl className="pp-private">
                        <div><dt>Our cost, first year</dt><dd>{usd(quote.first_year_cost)}</dd></div>
                        <div><dt>Our profit, first year</dt><dd>{usd(quote.first_year_profit)} ({quote.first_year_profit_pct}%)</dd></div>
                        <div><dt>Profit, later years</dt><dd>{usd(quote.yearly_price - quote.yearly_cost)} ({quote.yearly_profit_pct}%)</dd></div>
                        <p>Not shown on the printed quote.</p>
                    </dl>
                )}
            </div>

            {quote && (
                <div className="pp-panel pp-print">
                    <div className="pp-quote-head">
                        <div>
                            <p>Aura price quote{college && ' for'}</p>
                            <h2>{college || 'Aura'}</h2>
                        </div>
                        <button type="button" className="pp-button pp-noprint" onClick={() => window.print()}><Printer size={18} /> Print or save as PDF</button>
                    </div>
                    <p className="pp-plan"><b>{plan.name}</b>, {Number(students).toLocaleString('en-US')} students. {plan.summary}</p>
                    <table className="pp-table">
                        <tbody>
                            <tr><th scope="row">Yearly price</th><td>{usd(quote.yearly_price)}</td></tr>
                            <tr><th scope="row">Per student, per year</th><td>{usdCents(quote.per_student)}</td></tr>
                            <tr><th scope="row">One-time setup</th><td>{usd(quote.setup_price)}</td></tr>
                            {quote.optional_setup_price > 0 && <tr><th scope="row">Setup by our team</th><td>{usd(quote.optional_setup_price)}</td></tr>}
                            <tr className="pp-total"><th scope="row">First-year total</th><td>{usd(quote.first_year_price)}</td></tr>
                        </tbody>
                    </table>
                    <h3>What this plan covers</h3>
                    <table className="pp-table pp-covers">
                        <tbody>
                            {PLAN_ROWS.map((row) => {
                                const v = row.values[planIndex];
                                return (
                                    <tr key={row.label}>
                                        <th scope="row">{row.label}{row.inDevelopment && ' (in development)'}</th>
                                        <td>{v === true ? 'Included' : v === false ? 'Not included' : v}</td>
                                    </tr>
                                );
                            })}
                        </tbody>
                    </table>
                    <p className="pp-small">{IN_DEVELOPMENT} Prices are in US dollars, before tax.</p>
                </div>
            )}
        </div>
    );
};

/* ---------- Costs and website prices ---------- */
const PLAN_FIELDS = [
    { key: 'support_hours', label: 'Our hours per year', bySize: true },
    { key: 'database_cost', label: 'Database cost per year ($)', bySize: true },
    { key: 'setup_hours', label: 'One-time setup hours' },
    { key: 'optional_setup_hours', label: 'Extra hours if we do the setup' },
];
const SHARED_FIELDS = [
    { key: 'profit_pct', label: 'Profit in website prices (%)', hint: 'Share of the price that is profit', max: '90' },
    { key: 'hourly_cost', label: 'Cost of one staff hour ($)' },
    { key: 'ai_cost_per_student', label: 'AI cost per student per year ($)' },
    { key: 'app_hosting_cost', label: 'App hosting per college per year ($)' },
    { key: 'shared_cost', label: 'Shared business costs per college per year ($)', hint: 'Sales, certification, product work' },
    { key: 'round_to', label: 'Round prices up to the next ($)', min: '1', step: '1' },
];

const blankSettings = () => ({
    profit_pct: '', hourly_cost: '', ai_cost_per_student: '', app_hosting_cost: '', shared_cost: 0, round_to: 500,
    sizes: [5000, 10000, 20000], show_on_website: false,
    plans: Object.fromEntries(PLANS.map((p) => [p.id, {
        support_hours: ['', '', ''], database_cost: ['', '', ''], setup_hours: '', optional_setup_hours: 0,
    }])),
});

/** Inputs hold text; the server needs numbers. */
const toNumbers = (v) => {
    if (Array.isArray(v)) return v.map(toNumbers);
    if (v && typeof v === 'object') return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, toNumbers(x)]));
    return typeof v === 'string' && v.trim() !== '' ? Number(v) : v;
};

const CostSettings = ({ settings, website, onSaved }) => {
    const [form, setForm] = useState(settings || blankSettings());
    const [message, setMessage] = useState(null);
    const [saving, setSaving] = useState(false);

    const set = (key, value) => setForm((f) => ({ ...f, [key]: value }));
    const setPlan = (id, key, value, i) => setForm((f) => {
        const plan = f.plans[id];
        const next = i === undefined ? value : plan[key].map((old, n) => (n === i ? value : old));
        return { ...f, plans: { ...f.plans, [id]: { ...plan, [key]: next } } };
    });

    const loadFile = async (e) => {
        const file = e.target.files[0];
        e.target.value = '';
        if (!file) return;
        try {
            const data = JSON.parse(await file.text());
            const complete = Array.isArray(data.sizes) && PLANS.every((p) => PLAN_FIELDS.every((f) => {
                const v = data.plans?.[p.id]?.[f.key];
                return f.bySize ? Array.isArray(v) && v.length === data.sizes.length : v !== undefined;
            }));
            if (!complete) throw new Error('incomplete');
            setForm({ ...blankSettings(), ...data });
            setMessage({ text: 'File loaded. Check the figures, then save.' });
        } catch {
            setMessage({ bad: true, text: 'This file is not an Aura cost file, or part of it is missing.' });
        }
    };

    const downloadFile = () => {
        const url = URL.createObjectURL(new Blob([JSON.stringify(toNumbers(form), null, 2)], { type: 'application/json' }));
        const a = Object.assign(document.createElement('a'), { href: url, download: 'aura-plan-costs.json' });
        a.click();
        URL.revokeObjectURL(url);
    };

    const save = async (e) => {
        e.preventDefault();
        setSaving(true);
        try {
            const res = await api.put('/api/admin/plan-pricing', toNumbers(form));
            onSaved(res.data);
            setMessage({ text: res.data.settings.show_on_website ? 'Saved. The website now shows these prices.' : 'Saved. The website shows “Contact us” instead of prices.' });
        } catch (err) {
            setMessage({ bad: true, text: errorText(err, 'The costs were not saved. Try again.') });
        } finally {
            setSaving(false);
        }
    };

    return (
        <form className="pp-panel pp-noprint" onSubmit={save}>
            <div className="pp-quote-head">
                <div>
                    <h2>Costs and website prices</h2>
                    <p>Only admins can see this. Visitors see the finished prices.</p>
                </div>
                <div className="pp-actions">
                    <label className="pp-button pp-secondary"><Upload size={18} /> Load cost file<input type="file" accept=".json,application/json" onChange={loadFile} /></label>
                    <button type="button" className="pp-button pp-secondary" onClick={downloadFile}><Download size={18} /> Download</button>
                </div>
            </div>

            <div className="pp-grid">
                {SHARED_FIELDS.map(({ key, ...rest }) => <NumberField key={key} {...rest} value={form[key]} onChange={(v) => set(key, v)} />)}
            </div>

            <div className="pp-scroll">
                <table className="pp-table pp-costs">
                    <thead>
                        <tr><th scope="col">Plan</th><th scope="col">Cost item</th>{form.sizes.map((n) => <th key={n} scope="col">Up to {Number(n).toLocaleString('en-US')}</th>)}</tr>
                    </thead>
                    <tbody>
                        {PLANS.flatMap((p) => PLAN_FIELDS.map((f, row) => (
                            <tr key={`${p.id}-${f.key}`}>
                                {row === 0 && <th scope="rowgroup" rowSpan={PLAN_FIELDS.length}>{p.name}</th>}
                                <td>{f.label}</td>
                                {f.bySize
                                    ? form.sizes.map((n, i) => (
                                        <td key={n}><input type="number" min="0" step="any" required aria-label={`${p.name}, ${f.label}, up to ${n}`}
                                            value={form.plans[p.id][f.key][i]} onChange={(e) => setPlan(p.id, f.key, e.target.value, i)} /></td>
                                    ))
                                    : <td colSpan={form.sizes.length}><input type="number" min="0" step="any" required aria-label={`${p.name}, ${f.label}`}
                                        value={form.plans[p.id][f.key]} onChange={(e) => setPlan(p.id, f.key, e.target.value)} /></td>}
                            </tr>
                        )))}
                    </tbody>
                </table>
            </div>

            <label className="pp-check">
                <input type="checkbox" checked={form.show_on_website} onChange={(e) => set('show_on_website', e.target.checked)} />
                Show prices on the website
            </label>
            <button type="submit" className="pp-button" disabled={saving}>{saving ? 'Saving…' : 'Save'}</button>
            {message && <p className={message.bad ? 'pp-error' : 'pp-ok'} role="status">{message.text}</p>}

            {website && (
                <>
                    <h3>Prices from the saved costs</h3>
                    <div className="pp-scroll">
                        <table className="pp-table">
                            <thead>
                                <tr><th scope="col">Plan</th>{website.sizes.map((n) => <th key={n} scope="col">Up to {n.toLocaleString('en-US')}</th>)}<th scope="col">Setup</th></tr>
                            </thead>
                            <tbody>
                                {PLANS.map((p) => {
                                    const w = website.plans[p.id];
                                    return (
                                        <tr key={p.id}>
                                            <th scope="row">{p.name}</th>
                                            {w.yearly.map((y, i) => <td key={i}>{usd(y)} <small>({usdCents(w.per_student[i])} each)</small></td>)}
                                            <td>{usd(w.setup)}{w.optional_setup ? ` + ${usd(w.optional_setup)} optional` : ''}</td>
                                        </tr>
                                    );
                                })}
                            </tbody>
                        </table>
                    </div>
                </>
            )}
        </form>
    );
};

const PlanPricing = ({ onBack }) => {
    const [data, setData] = useState(null);
    const [error, setError] = useState('');

    useEffect(() => {
        api.get('/api/admin/plan-pricing')
            .then((res) => setData(res.data))
            .catch((err) => setError(errorText(err, 'Pricing could not be loaded. Reload the page to try again.')));
    }, []);

    return (
        <div className="pp">
            <header className="pp-noprint">
                {onBack && <button type="button" className="pp-button pp-secondary" onClick={onBack}><ChevronLeft size={18} /> Back</button>}
                <h1>Pricing &amp; Quotes</h1>
            </header>
            {error && <p className="pp-error" role="alert">{error}</p>}
            {!data && !error && <p>Loading pricing…</p>}
            {data && (
                <>
                    {data.settings
                        ? <QuoteBuilder settings={data.settings} />
                        : <p className="pp-panel">Add your costs below to start making quotes.</p>}
                    <CostSettings settings={data.settings} website={data.website} onSaved={setData} />
                </>
            )}
        </div>
    );
};

export default PlanPricing;
