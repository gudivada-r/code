import React from 'react';
import { AlertTriangle } from 'lucide-react';

/** Says what went wrong, in place of a result. */
const StudyError = ({ message }) => message ? (
    <div role="alert" className="load-error" style={{ marginBottom: '1.5rem', textAlign: 'left' }}>
        <AlertTriangle size={20} strokeWidth={2.5} style={{ flexShrink: 0 }} />
        <span style={{ flex: 1 }}>{message}</span>
    </div>
) : null;

export default StudyError;
