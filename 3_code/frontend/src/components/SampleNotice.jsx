import React from 'react';
import { AlertTriangle, Info } from 'lucide-react';

/** Banner for a page or section that shows made-up figures. */
export const SampleNotice = ({ children }) => (
    <div role="note" className="sample-notice">
        <Info size={18} strokeWidth={2.5} style={{ flexShrink: 0, marginTop: '1px' }} />
        <span><strong>Sample data.</strong> {children || 'No college records are connected yet, so these names and numbers are examples.'}</span>
    </div>
);

/** Small tag for one card inside a page that is otherwise real. */
export const SampleTag = () => <span className="sample-tag">Sample</span>;

/** Shown in place of numbers when a page could not load them. */
export const LoadError = ({ onRetry }) => (
    <div role="alert" className="load-error">
        <AlertTriangle size={20} strokeWidth={2.5} style={{ flexShrink: 0 }} />
        <span style={{ flex: 1 }}>We couldn&apos;t load your data, so no numbers are shown.</span>
        {onRetry && <button type="button" onClick={onRetry}>Try again</button>}
    </div>
);
