import React, { useEffect, useRef, useState } from 'react';
import { Capacitor } from '@capacitor/core';
import { Check, Minus } from 'lucide-react';
import api from '../api';
import { PLANS, PLAN_ROWS, IN_DEVELOPMENT, usd, usdCents } from './hostingPlans';
import './PricingSection.css';

const mailto = (planName) =>
    `mailto:support@aumtech.ai?subject=${encodeURIComponent(`Aura pricing: ${planName}`)}`;

const Cell = ({ value }) => {
    if (value === true) return <><Check size={18} className="pricing-yes" aria-hidden="true" /><span className="sr-only">Included</span></>;
    if (value === false) return <><Minus size={18} className="pricing-no" aria-hidden="true" /><span className="sr-only">Not included</span></>;
    return value;
};

/** Plans, prices and comparison for the public home page. */
const PricingSection = () => {
    // The iPhone app shows this same page. Plans are sold to colleges, not in the app.
    const hidden = Capacitor.isNativePlatform();
    const [prices, setPrices] = useState(null);
    const [size, setSize] = useState(0);
    const ref = useRef(null);

    useEffect(() => {
        if (hidden) return;
        api.get('/api/plans/prices')
            .then((res) => setPrices(res.data?.available ? res.data : null))
            .catch(() => setPrices(null)); // the plans still show, with "Contact us" for the price
        if (window.location.hash === '#pricing') ref.current?.scrollIntoView();
    }, [hidden]);

    if (hidden) return null;

    return (
        <section id="pricing" className="pricing" ref={ref} aria-labelledby="pricing-title">
            <div className="pricing-inner">
                <h2 id="pricing-title">Choose who runs the database</h2>
                <p className="pricing-lead">
                    Every plan includes the same Aura app. The difference is where your college&rsquo;s data lives and who looks after it.
                </p>

                {prices && (
                    <div className="pricing-sizes" role="group" aria-label="Number of students">
                        {prices.sizes.map((n, i) => (
                            <button key={n} type="button" aria-pressed={i === size} onClick={() => setSize(i)}>
                                Up to {n.toLocaleString('en-US')} students
                            </button>
                        ))}
                    </div>
                )}

                <div className="pricing-cards">
                    {PLANS.map((plan) => {
                        const price = prices?.plans[plan.id];
                        return (
                            <article key={plan.id} className="pricing-card">
                                <h3>{plan.name}</h3>
                                <p className="pricing-summary">{plan.summary}</p>
                                {price ? (
                                    <>
                                        <p className="pricing-amount"><strong>{usd(price.yearly[size])}</strong> a year</p>
                                        <p className="pricing-detail">
                                            {usdCents(price.per_student[size])} per student at {prices.sizes[size].toLocaleString('en-US')} students
                                        </p>
                                        <p className="pricing-setup">One-time setup: <b>{usd(price.setup)}</b></p>
                                        <p className="pricing-detail">
                                            {plan.setupNote}{price.optional_setup && ` Our team can install it for you: add ${usd(price.optional_setup)}.`}
                                        </p>
                                    </>
                                ) : (
                                    <p className="pricing-amount"><strong>Contact us</strong></p>
                                )}
                                <p className="pricing-best">{plan.bestFor}</p>
                                <a className="pricing-cta" href={mailto(plan.name)}>Ask about this plan</a>
                            </article>
                        );
                    })}
                </div>

                {prices && (
                    <p className="pricing-note">
                        Prices are in US dollars, before tax.{' '}
                        More than {prices.sizes[prices.sizes.length - 1].toLocaleString('en-US')} students? <a href={mailto('larger college')}>Contact us</a>.
                    </p>
                )}

                <h3 className="pricing-compare-title">Compare the plans</h3>
                <div className="pricing-table-wrap" tabIndex={0} role="region" aria-label="Plan comparison">
                    <table className="pricing-table">
                        <thead>
                            <tr><th scope="col"><span className="sr-only">Feature</span></th>{PLANS.map((p) => <th key={p.id} scope="col">{p.name}</th>)}</tr>
                        </thead>
                        <tbody>
                            {PLAN_ROWS.map((row) => (
                                <tr key={row.label}>
                                    <th scope="row">{row.label}{row.inDevelopment && <span className="pricing-tag">In development</span>}</th>
                                    {row.values.map((v, i) => <td key={PLANS[i].id}><Cell value={v} /></td>)}
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
                <p className="pricing-note">{IN_DEVELOPMENT}</p>
            </div>
        </section>
    );
};

export default PricingSection;
