import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { RotateCcw, Brain, Sparkles, ChevronLeft, ChevronRight, FileText, BookOpen } from 'lucide-react';
import api from '../api';
import './FlashcardGenerator.css';
import AiConsentModal from './AiConsentModal';
import StudyError from './StudyError';
import { hasAiConsent, studyError } from './studyFiles';

const FlashcardGenerator = ({ prefilledData, onBack }) => {
    const [mode, setMode] = useState('notes'); // 'notes' or 'canvas'
    const [notes, setNotes] = useState(prefilledData?.notes || '');

    // Canvas Mode Inputs
    const [courses, setCourses] = useState([]);
    const [selectedCourse, setSelectedCourse] = useState('');
    const [chapter, setChapter] = useState('');

    const [flashcards, setFlashcards] = useState([]);
    const [loading, setLoading] = useState(false);
    const [currentIndex, setCurrentIndex] = useState(0);
    const [isFlipped, setIsFlipped] = useState(false);
    const [source, setSource] = useState('notes');
    const [error, setError] = useState('');
    const [showConsentModal, setShowConsentModal] = useState(false);

    useEffect(() => {
        if (prefilledData?.notes) {
            setNotes(prefilledData.notes);
            setMode('notes');
        }
    }, [prefilledData]);

    useEffect(() => {
        // Fetch courses for dropdown
        const fetchCourses = async () => {
            try {
                const res = await api.get('/api/courses');
                setCourses(res.data);
            } catch (_err) {
                setError('Your courses could not be loaded. You can still paste notes.');
            }
        };
        fetchCourses();
    }, []);

    const handleGenerate = async () => {
        if (!hasAiConsent()) {
            setShowConsentModal(true);
            return;
        }

        if (mode === 'notes' && !notes.trim()) return;
        if (mode === 'canvas' && (!selectedCourse || !chapter.trim())) return;

        setLoading(true);
        setError('');
        try {
            const payload = mode === 'notes'
                ? { note_content: notes }
                : { course_name: selectedCourse, topic: chapter };

            const res = await api.post('/api/ai/flashcards', payload);
            setFlashcards(res.data.flashcards);
            setSource(res.data.source);
            setCurrentIndex(0);
            setIsFlipped(false);
        } catch (error) {
            setError(studyError(error));
        } finally {
            setLoading(false);
        }
    };

    const nextCard = () => {
        setIsFlipped(false);
        setTimeout(() => {
            setCurrentIndex((prev) => (prev + 1) % flashcards.length);
        }, 150);
    };

    const prevCard = () => {
        setIsFlipped(false);
        setTimeout(() => {
            setCurrentIndex((prev) => (prev - 1 + flashcards.length) % flashcards.length);
        }, 150);
    };

    return (
        <div className="flashcard-container">
            {/* Header */}
            <div className="flashcard-header" style={{ display: 'flex', alignItems: 'center', gap: '1.5rem', marginBottom: '2rem' }}>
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
                    <h2 className="flashcard-title" style={{ margin: 0, display: 'flex', alignItems: 'center', gap: '12px' }}>
                        <Brain className="text-primary" size={32} color="#4f46e5" />
                        Smart Study: AI Flashcards
                    </h2>
                    <p className="flashcard-subtitle" style={{ margin: '0.25rem 0 0 0' }}>Turn your own notes into study cards, or start from a course topic.</p>
                </div>
            </div>

            <StudyError message={error} />

            {flashcards.length === 0 ? (
                // Input Mode
                <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="card-white input-card">

                    {/* Mode Toggle Tabs */}
                    <div style={{ display: 'flex', borderBottom: '1px solid #e2e8f0', marginBottom: '1rem' }}>
                        <button
                            onClick={() => setMode('notes')}
                            style={{
                                flex: 1, padding: '1rem',
                                background: mode === 'notes' ? '#f8fafc' : 'white',
                                borderBottom: mode === 'notes' ? '2px solid #4f46e5' : 'none',
                                fontWeight: mode === 'notes' ? '700' : '500',
                                color: mode === 'notes' ? '#4f46e5' : '#64748b',
                                borderTopLeftRadius: '12px',
                                cursor: 'pointer', border: 'none'
                            }}
                        >
                            <FileText size={18} style={{ verticalAlign: 'middle', marginRight: '6px' }} />
                            Paste Notes
                        </button>
                        <button
                            onClick={() => setMode('canvas')}
                            style={{
                                flex: 1, padding: '1rem',
                                background: mode === 'canvas' ? '#f8fafc' : 'white',
                                borderBottom: mode === 'canvas' ? '2px solid #4f46e5' : 'none',
                                fontWeight: mode === 'canvas' ? '700' : '500',
                                color: mode === 'canvas' ? '#4f46e5' : '#64748b',
                                borderTopRightRadius: '12px',
                                cursor: 'pointer', border: 'none'
                            }}
                        >
                            <BookOpen size={18} style={{ verticalAlign: 'middle', marginRight: '6px' }} />
                            Course Topic
                        </button>
                    </div>

                    <div style={{ padding: '1.5rem' }}>
                        {mode === 'notes' ? (
                            <textarea
                                className="flashcard-textarea"
                                value={notes}
                                onChange={(e) => setNotes(e.target.value)}
                                placeholder="Paste your notes here... (e.g. 'Photosynthesis is the process by which plants use sunlight...')"
                            />
                        ) : (
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
                                <div>
                                    <label style={{ display: 'block', fontWeight: '600', marginBottom: '0.5rem', color: '#475569' }}>Select Course</label>
                                    <select
                                        value={selectedCourse}
                                        onChange={(e) => setSelectedCourse(e.target.value)}
                                        style={{ width: '100%', padding: '0.75rem', borderRadius: '8px', border: '1px solid #cbd5e1' }}
                                    >
                                        <option value="">-- Choose a course --</option>
                                        {courses.map(c => <option key={c.id} value={c.name}>{c.name}</option>)}
                                    </select>
                                </div>
                                <div>
                                    <label style={{ display: 'block', fontWeight: '600', marginBottom: '0.5rem', color: '#475569' }}>Chapter or Topic</label>
                                    <input
                                        type="text"
                                        value={chapter}
                                        onChange={(e) => setChapter(e.target.value)}
                                        placeholder="e.g. Chapter 4: Thermodynamics"
                                        style={{ width: '100%', padding: '0.75rem', borderRadius: '8px', border: '1px solid #cbd5e1' }}
                                    />
                                </div>
                                <p style={{ margin: 0, fontSize: '0.9rem', color: '#64748b' }}>Aura doesn&apos;t have your textbook or class files. These cards come from general knowledge of the topic.</p>
                            </div>
                        )}

                        <div style={{ marginTop: '1.5rem', display: 'flex', justifyContent: 'flex-end' }}>
                            <button
                                className="generate-btn"
                                onClick={handleGenerate}
                                disabled={loading || (mode === 'notes' ? !notes.trim() : (!selectedCourse || !chapter.trim()))}
                            >
                                {loading ? <RotateCcw className="spin" size={20} /> : <Sparkles size={20} />}
                                {loading ? 'Making your cards...' : 'Generate Flashcards'}
                            </button>
                        </div>
                    </div>
                </motion.div>
            ) : (
                // Flashcard Interactive Mode (Reused)
                <div className="card-mode-container">
                    <p style={{ margin: '0 0 1rem', fontSize: '0.9rem', color: '#64748b', textAlign: 'center' }}>
                        {source === 'notes' ? 'Made by AI from your notes.' : 'Made by AI from general knowledge, not your class files. Check them against your notes.'}
                    </p>
                    <div className="scene">
                        <motion.div
                            style={{ width: '100%', height: '100%', position: 'relative', transformStyle: 'preserve-3d', cursor: 'pointer' }}
                            animate={{ rotateY: isFlipped ? 180 : 0 }}
                            transition={{ duration: 0.6, type: 'spring' }}
                            onClick={() => setIsFlipped(!isFlipped)}
                        >
                            <div className="card-face card-front">
                                <span style={{ textTransform: 'uppercase', fontSize: '0.8rem', fontWeight: 'bold', color: '#64748b', marginBottom: '1rem' }}>Concept</span>
                                <h3 style={{ fontSize: '1.5rem', fontWeight: '700', color: '#1e293b' }}>{flashcards[currentIndex].front}</h3>
                                <div style={{ position: 'absolute', bottom: '1rem', fontSize: '0.8rem', color: '#94a3b8' }}>Tap to flip</div>
                            </div>
                            <div className="card-face card-back">
                                <span style={{ textTransform: 'uppercase', fontSize: '0.8rem', fontWeight: 'bold', opacity: 0.8, marginBottom: '1rem' }}>Definition</span>
                                <p style={{ fontSize: '1.25rem', lineHeight: '1.6' }}>{flashcards[currentIndex].back}</p>
                            </div>
                        </motion.div>
                    </div>

                    <div className="controls">
                        <button onClick={prevCard} className="circle-btn"><ChevronLeft size={24} /></button>
                        <span style={{ fontWeight: '600', color: '#64748b' }}>{currentIndex + 1} / {flashcards.length}</span>
                        <button onClick={nextCard} className="circle-btn"><ChevronRight size={24} /></button>
                    </div>

                    <button
                        onClick={() => { setFlashcards([]); setNotes(''); }}
                        style={{ background: 'transparent', border: 'none', color: '#64748b', textDecoration: 'underline', cursor: 'pointer' }}
                    >
                        Create New Set
                    </button>
                </div>
            )}
            
            <AiConsentModal 
                isOpen={showConsentModal} 
                onClose={() => setShowConsentModal(false)}
                onConsent={() => {
                    setShowConsentModal(false);
                    handleGenerate();
                }}
            />
        </div>
    );
};

export default FlashcardGenerator;
