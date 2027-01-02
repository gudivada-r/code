import React, { useState, useRef } from 'react';
import { Upload, Check, Loader2, ScanLine, ChevronLeft } from 'lucide-react';

import { motion, AnimatePresence } from 'framer-motion';
import AiConsentModal from './AiConsentModal';
import StudyError from './StudyError';
import SyllabusReview from './SyllabusReview';
import { hasAiConsent, sendStudyFile, studyError } from './studyFiles';

const SyllabusScanner = ({ onBack }) => {
    const [file, setFile] = useState(null);
    const [found, setFound] = useState(null);
    const [saved, setSaved] = useState(null);
    const [error, setError] = useState('');
    const [scanning, setScanning] = useState(false);
    const [dragActive, setDragActive] = useState(false);
    const [showConsentModal, setShowConsentModal] = useState(false);
    const inputRef = useRef(null);

    const handleFiles = (files) => {
        if (files && files[0]) {
            setFile(files[0]);
            setError('');
        }
    };

    const handleDrag = (e) => {
        e.preventDefault();
        e.stopPropagation();
        if (e.type === "dragenter" || e.type === "dragover") {
            setDragActive(true);
        } else if (e.type === "dragleave") {
            setDragActive(false);
        }
    };

    const handleDrop = (e) => {
        e.preventDefault();
        e.stopPropagation();
        setDragActive(false);
        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
            handleFiles(e.dataTransfer.files);
        }
    };

    const handleChange = (e) => {
        e.preventDefault();
        if (e.target.files && e.target.files[0]) {
            handleFiles(e.target.files);
        }
    };

    const onButtonClick = () => {
        inputRef.current.click();
    };

    const handleScan = async () => {
        if (!hasAiConsent()) {
            setShowConsentModal(true);
            return;
        }
        if (!file) return;
        setScanning(true);
        setError('');
        try {
            setFound(await sendStudyFile('/api/ai/parse-syllabus', 'syllabus', file, file.name));
        } catch (err) {
            setError(studyError(err));
        } finally {
            setScanning(false);
        }
    };

    const startOver = () => {
        setFile(null);
        setFound(null);
        setSaved(null);
        setError('');
    };

    return (
        <div style={{ maxWidth: '800px', margin: '0 auto', padding: '1rem' }}>
            {/* Header */}
            <div style={{ marginBottom: '2rem', display: 'flex', alignItems: 'center', gap: '1rem' }}>
                {onBack && (
                    <button 
                        onClick={onBack} 
                        style={{ 
                            background: 'white', 
                            border: '1px solid #e2e8f0', 
                            borderRadius: '12px', 
                            padding: '8px 16px',
                            display: 'flex', 
                            alignItems: 'center', 
                            gap: '8px',
                            cursor: 'pointer', 
                            color: '#475569',
                            fontWeight: '700',
                            boxShadow: '0 2px 4px rgba(0,0,0,0.05)',
                            flexShrink: 0,
                            transition: 'all 0.2s'
                        }}
                        onMouseOver={e => e.currentTarget.style.background = '#f8fafc'}
                        onMouseOut={e => e.currentTarget.style.background = 'white'}
                    >
                        <ChevronLeft size={20} strokeWidth={3} /> Back
                    </button>
                )}
                <div>
                    <h2 style={{ fontSize: '1.8rem', fontWeight: '800', display: 'flex', alignItems: 'center', gap: '10px', margin: 0 }}>
                        <ScanLine className="text-primary" size={32} color="#4f46e5" />
                        Smart Syllabus Scanner
                    </h2>
                    <p style={{ color: '#64748b', margin: '0.25rem 0 0 0' }}>
                        Upload your course syllabus. Aura reads the due dates and exams in it, you check them, and they go on your calendar.
                    </p>
                </div>
            </div>

            <StudyError message={error} />

            <AnimatePresence mode="wait">
                {!found && !saved ? (
                    <motion.div
                        key="pick"
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: 1, y: 0 }}
                        exit={{ opacity: 0, scale: 0.95 }}
                        className="card-white"
                        style={{
                            padding: '3rem',
                            border: `2px dashed ${dragActive ? '#4f46e5' : '#a5b4fc'}`,
                            textAlign: 'center',
                            cursor: 'pointer',
                            background: dragActive ? '#eef2ff' : 'linear-gradient(145deg, #f5f7ff 0%, #ffffff 60%)',
                            transition: 'all 0.2s ease-in-out',
                            borderRadius: '20px',
                            boxShadow: dragActive ? '0 0 0 4px rgba(99,102,241,0.12)' : '0 4px 12px rgba(99,102,241,0.08)'
                        }}
                        onDragEnter={handleDrag}
                        onDragLeave={handleDrag}
                        onDragOver={handleDrag}
                        onDrop={handleDrop}
                        onClick={onButtonClick}
                    >
                        <input
                            ref={inputRef}
                            type="file"
                            style={{ display: 'none' }}
                            onChange={handleChange}
                            accept=".pdf,.docx,.txt,image/*"
                        />

                        <div style={{ background: 'linear-gradient(135deg, #6366f1, #4f46e5)', width: '72px', height: '72px', borderRadius: '18px', display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 1.5rem auto', boxShadow: '0 8px 20px rgba(99,102,241,0.3)' }}>
                            <Upload size={32} color="white" />
                        </div>
                        {file ? (
                            <div>
                                <h3 style={{ fontSize: '1.2rem', fontWeight: '600', marginBottom: '0.5rem' }}>{file.name}</h3>
                                <p style={{ color: '#64748b' }}>{(file.size / 1024 / 1024).toFixed(2)} MB</p>
                                <button
                                    onClick={(e) => { e.stopPropagation(); handleScan(); }}
                                    disabled={scanning}
                                    style={{ marginTop: '1.5rem', background: 'linear-gradient(135deg, #6366f1, #4f46e5)', color: 'white', border: 'none', padding: '12px 32px', borderRadius: '10px', fontWeight: '600', cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '8px', boxShadow: '0 4px 12px rgba(99,102,241,0.35)' }}
                                >
                                    {scanning ? <Loader2 className="spin" size={20} /> : <ScanLine size={20} />}
                                    {scanning ? 'Reading your syllabus...' : 'Scan Syllabus'}
                                </button>
                            </div>
                        ) : (
                            <div>
                                <h3 style={{ fontSize: '1.25rem', fontWeight: '700', marginBottom: '0.5rem', color: '#1e293b' }}>Drop your syllabus here</h3>
                                <p style={{ color: '#64748b', marginBottom: '1rem' }}>or click to browse files</p>
                                <span style={{ display: 'inline-block', padding: '6px 16px', background: '#eef2ff', border: '1px solid #c7d2fe', borderRadius: '20px', color: '#4f46e5', fontSize: '0.8rem', fontWeight: '600' }}>PDF, Word or photo</span>
                            </div>
                        )}
                    </motion.div>
                ) : saved ? (
                    <motion.div
                        key="saved"
                        initial={{ scale: 0.8, opacity: 0 }}
                        animate={{ scale: 1, opacity: 1 }}
                        className="card-white"
                        style={{ textAlign: 'center', padding: '4rem 2rem' }}
                    >
                        <div style={{ background: '#dcfce7', width: '80px', height: '80px', borderRadius: '50%', display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 1.5rem auto' }}>
                            <Check size={40} color="#16a34a" />
                        </div>
                        <h3 style={{ fontSize: '1.5rem', fontWeight: '700', color: '#166534', marginBottom: '0.5rem' }}>{saved.added === 1 ? '1 date added' : `${saved.added} dates added`}</h3>
                        <p style={{ color: '#64748b' }}>
                            {saved.already_there > 0 ? `${saved.already_there} were already on your calendar.` : 'You can see them in your calendar and schedule.'}
                        </p>
                        <button onClick={startOver} style={{ marginTop: '1rem', background: 'white', border: '1px solid #cbd5e1', color: '#475569', padding: '10px 20px', borderRadius: '8px', fontWeight: '600', cursor: 'pointer' }}>Scan another syllabus</button>
                    </motion.div>
                ) : (
                    <motion.div key="review" initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="card-white">
                        <SyllabusReview found={found} onSaved={setSaved} onCancel={startOver} />
                    </motion.div>
                )}
            </AnimatePresence>
            <style>{`.spin { animation: spin 1s linear infinite; } @keyframes spin { 100% { transform: rotate(360deg); } }`}</style>
            
            <AiConsentModal 
                isOpen={showConsentModal} 
                onClose={() => setShowConsentModal(false)}
                onConsent={() => {
                    setShowConsentModal(false);
                    if (file) handleScan();
                }}
            />
        </div>
    );
};

export default SyllabusScanner;
