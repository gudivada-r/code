// Made-up figures for showing the dean pages before a college's records are connected.
// Any page that uses these must also show <SampleNotice />.
export const SAMPLE_SUMMARY = {
    institutional_stats: {
        total_students: 6240, at_risk_count: 412, average_gpa: 2.94,
        graduation_rate: 38.5, employment_rate: 81.2, retention_rate: 62.4,
    },
    college_breakdown: [
        { name: 'General Studies', students: 2310, gpa: 2.81 },
        { name: 'Business', students: 1480, gpa: 2.96 },
        { name: 'Nursing and Health', students: 1120, gpa: 3.12 },
        { name: 'Computer and IT', students: 830, gpa: 3.02 },
        { name: 'Skilled Trades', students: 500, gpa: 3.18 },
    ],
    attention: [
        {
            id: 's1', level: 'urgent',
            title: 'Nursing: 18 first-year students are below a 2.5 GPA',
            why: 'That is twice as many as this time last term. Most of them are in Anatomy and Physiology I.',
            next_step: 'Ask the nursing advisors to contact these students this week.',
        },
        {
            id: 's2', level: 'urgent',
            title: '126 returning students have not registered for next term',
            why: 'Registration closes in 9 days, and 74 of them have an unpaid balance under $200.',
            next_step: 'Ask the business office about a short payment plan.',
        },
        {
            id: 's3', level: 'watch',
            title: 'College Algebra: 41 students missed two weeks of class',
            why: 'Students who miss two weeks in a row often withdraw before the term ends.',
            next_step: 'Ask the math chair to start tutoring outreach.',
        },
    ],
};

export const SAMPLE_INSIGHTS = [
    { title: 'Second-year math success', impact: 'Possible 3% drop in retention, based on College Algebra results.', status: 'critical' },
    { title: 'Career placement growth', impact: 'IT graduates are finding jobs two weeks faster than last year.', status: 'success' },
    { title: 'Grant milestone', impact: 'Grant approvals are 12% ahead of the quarterly target.', status: 'success' },
];

export const SAMPLE_MIGRATIONS = [
    { source: 'Computer and IT', target: 'Business', count: 12, velocity: '+15%', priority: 'High', trend: 'increasing' },
    { source: 'Nursing and Health', target: 'General Studies', count: 8, velocity: '+5%', priority: 'Medium', trend: 'stable' },
    { source: 'General Studies', target: 'Skilled Trades', count: 15, velocity: '+22%', priority: 'Critical', trend: 'surging' },
];
