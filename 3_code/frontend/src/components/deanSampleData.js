// Made-up figures for showing the dean pages before a college's records are connected.
// Any page that uses these must also show <SampleNotice />.
// The student counts and GPAs match the sample college in api/core/backend/app/campus/sample.py.
export const SAMPLE_SUMMARY = {
    institutional_stats: {
        total_students: 1186, at_risk_count: 131, average_gpa: 3.13,
        graduation_rate: 38.5, employment_rate: 81.2, retention_rate: 62.4,
    },
    college_breakdown: [
        { name: 'General Studies', students: 382, gpa: 3.15 },
        { name: 'Business', students: 222, gpa: 3.13 },
        { name: 'Nursing', students: 171, gpa: 3.03 },
        { name: 'Computer and IT', students: 129, gpa: 3.13 },
        { name: 'Welding', students: 104, gpa: 3.18 },
        { name: 'Dual credit', students: 89, gpa: 3.19 },
        { name: 'Medical Assisting', students: 61, gpa: 3.06 },
        { name: 'Office Skills', students: 28, gpa: 3.13 },
    ],
};

export const SAMPLE_INSIGHTS = [
    { title: 'Second-year math success', impact: 'Possible 3% drop in retention, based on College Algebra results.', status: 'critical' },
    { title: 'Career placement growth', impact: 'IT graduates are finding jobs two weeks faster than last year.', status: 'success' },
    { title: 'Grant milestone', impact: 'Grant approvals are 12% ahead of the quarterly target.', status: 'success' },
];

export const SAMPLE_MIGRATIONS = [
    { source: 'Computer and IT', target: 'Business', count: 12, velocity: '+15%', priority: 'High', trend: 'increasing' },
    { source: 'Nursing', target: 'General Studies', count: 8, velocity: '+5%', priority: 'Medium', trend: 'stable' },
    { source: 'General Studies', target: 'Welding', count: 15, velocity: '+22%', priority: 'Critical', trend: 'surging' },
];
