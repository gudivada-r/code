import api from '../api';
import { sendStudyFile } from './studyFiles';

// Given a long recording, the AI can stop early without saying so. Pieces of this length
// came back complete in our tests.
export const PART_SECONDS = 4 * 60;
const RATE = 16000; // plenty for speech
const MAX_HOURS = 3;

const wavBlob = (samples) => {
    const view = new DataView(new ArrayBuffer(44 + samples.length * 2));
    const text = (at, s) => [...s].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)));
    text(0, 'RIFF'); view.setUint32(4, 36 + samples.length * 2, true); text(8, 'WAVEfmt ');
    view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
    view.setUint32(24, RATE, true); view.setUint32(28, RATE * 2, true);
    view.setUint16(32, 2, true); view.setUint16(34, 16, true);
    text(36, 'data'); view.setUint32(40, samples.length * 2, true);
    for (let i = 0; i < samples.length; i++) {
        view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, samples[i])) * 32767, true);
    }
    return new Blob([view], { type: 'audio/wav' });
};

const audioSeconds = (file) => new Promise((resolve) => {
    const audio = new Audio();
    const url = URL.createObjectURL(file);
    const done = (seconds) => { URL.revokeObjectURL(url); resolve(seconds); };
    audio.onloadedmetadata = () => done(audio.duration);
    audio.onerror = () => done(NaN);
    audio.src = url;
});

/** Cut an audio file the student chose into pieces. Short files are sent as they are. */
const splitFile = async (file) => {
    const seconds = await audioSeconds(file);
    if (seconds <= PART_SECONDS + 60) return [file];
    if (Number.isFinite(seconds) && seconds > MAX_HOURS * 3600) {
        throw new Error(`That recording is over ${MAX_HOURS} hours. Please split it into shorter files.`);
    }
    let sound;
    try {
        const Context = window.OfflineAudioContext || window.webkitOfflineAudioContext;
        sound = await new Context(1, 1, RATE).decodeAudioData(await file.arrayBuffer());
    } catch (_err) {
        // This browser can't open it. The server checks the length and says so if it is too long.
        return [file];
    }
    const size = PART_SECONDS * RATE;
    const parts = [];
    for (let start = 0; start < sound.length; start += size) {
        const mixed = new Float32Array(Math.min(size, sound.length - start));
        for (let c = 0; c < sound.numberOfChannels; c++) {
            const channel = sound.getChannelData(c);
            for (let i = 0; i < mixed.length; i++) mixed[i] += channel[start + i] / sound.numberOfChannels;
        }
        parts.push(wavBlob(mixed));
    }
    return parts;
};

/** audio is a file the student chose, or the list of pieces from the recorder. */
export const transcribeLecture = async (audio, language, onProgress) => {
    const parts = Array.isArray(audio) ? audio : await splitFile(audio);
    const nameOf = (part) => part.name || `recording.${part.type.includes('mp4') ? 'm4a' : part.type.includes('wav') ? 'wav' : 'webm'}`;
    const transcripts = new Array(parts.length);
    const gaps = [];
    let next = 0;
    let finished = 0;
    onProgress(0, parts.length);
    const worker = async () => {
        while (next < parts.length) {
            const i = next++;
            const res = await sendStudyFile('/api/ai/transcribe', 'audio', parts[i], nameOf(parts[i]), { language });
            transcripts[i] = res.transcript;
            if (res.may_be_incomplete) gaps.push(i);
            onProgress(++finished, parts.length);
        }
    };
    await Promise.all([worker(), worker(), worker()]);

    const transcript = transcripts.filter(Boolean).join('\n\n');
    if (!transcript) throw new Error('No speech could be heard in that recording.');
    const { data } = await api.post('/api/ai/lecture-summary', { transcript, language });
    const minutes = PART_SECONDS / 60;
    return {
        ...data,
        transcript,
        gaps: gaps.sort((a, b) => a - b).map(i => parts.length === 1 ? 'the end' : `minutes ${i * minutes} to ${(i + 1) * minutes}`)
    };
};
