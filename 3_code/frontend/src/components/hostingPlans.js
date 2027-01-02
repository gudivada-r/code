// Plan names and features, shared by the home page and the admin quote page.
// This file is public. Prices come from the server; costs must never be written here.

export const PLANS = [
    {
        id: 'self',
        name: 'Self-managed',
        summary: 'Your college runs the database on its own server. We give you the scripts to build it and load it.',
        setupNote: 'Covers handover, connection and training.',
        bestFor: 'Best if you have your own database team',
    },
    {
        id: 'cloud',
        name: 'Your cloud',
        summary: 'You provide a cloud database, such as AWS. Our team builds it and loads your existing college data.',
        setupNote: 'Done by our team',
        bestFor: 'Best if you want the data in your own account',
    },
    {
        id: 'managed',
        name: 'Fully managed',
        summary: 'We create a new database for your college and look after everything, from loading to backups.',
        setupNote: 'Done by our team',
        bestFor: 'Best if you want nothing to maintain',
    },
];

// Values follow the order of PLANS. true = included, false = not included.
export const PLAN_ROWS = [
    { label: 'Where your data lives', values: ['Your server', 'Your cloud account', 'A database we run for your college'] },
    { label: 'Server or cloud bill', values: ['Paid by you', 'Paid by you', 'Included'] },
    { label: 'Building the Aura database', inDevelopment: true, values: ['You run our scripts', 'Done by us', 'Done by us'] },
    { label: 'Loading your data', inDevelopment: true, values: ['You run our Python script on CSV files', 'We load it from your current systems', 'We load it from your current systems'] },
    { label: 'How Aura reads your data', inDevelopment: true, values: ['Read-only connection you control', 'Read-only connection you control', 'Managed by us'] },
    { label: 'Setup by our team', values: ['Optional, at extra cost', 'Included in setup price', 'Included in setup price'] },
    { label: 'Watching the data loads', values: [false, true, true] },
    { label: 'Backups and database updates', values: ['Your team', 'Your team', 'Done by us'] },
    { label: 'Aura app for students, faculty, advisors and deans', values: [true, true, true] },
    { label: 'AI answers, with a fair-use limit', values: [true, true, true] },
    { label: 'Support for the Aura app', values: [true, true, true] },
];

export const IN_DEVELOPMENT =
    'Items marked “In development” are still being built, so we agree a start date with each college. In every plan, questions to the AI chat are answered by Google Gemini.';

export const usd = (n) => `$${Math.round(n).toLocaleString('en-US')}`;
export const usdCents = (n) => `$${Number(n).toFixed(2)}`;
