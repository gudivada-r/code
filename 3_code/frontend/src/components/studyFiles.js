import axios from 'axios';
import api from '../api';

// The web host refuses requests over about 4.5 MB, so bigger files go straight to the AI service.
const DIRECT_LIMIT = 4 * 1024 * 1024;

export const hasAiConsent = () => localStorage.getItem('aura_ai_consent') === 'true';

/** Send a file to one of the study tools, whatever its size. */
export const sendStudyFile = async (url, kind, file, filename, fields = {}) => {
    const form = new FormData();
    Object.entries(fields).forEach(([key, value]) => form.append(key, value));
    if (file.size <= DIRECT_LIMIT) {
        form.append('file', file, filename);
    } else {
        const { data } = await api.post('/api/ai/uploads', { kind, size: file.size, mime_type: file.type, filename });
        // Plain axios: the sign-in token must not be sent to another company's server.
        await axios.post(data.upload_url, file, {
            headers: {
                'Content-Type': 'application/octet-stream',
                'X-Goog-Upload-Offset': '0',
                'X-Goog-Upload-Command': 'upload, finalize'
            }
        });
        form.append('file_id', data.file_id);
    }
    const res = await api.post(url, form, { headers: { 'Content-Type': 'multipart/form-data' } });
    return res.data;
};

/** The server's own explanation when it gave one. */
export const studyError = (error) => {
    const detail = error.response?.data?.detail;
    if (typeof detail === 'string') return detail;
    if (!error.isAxiosError && error.message) return error.message;
    return 'Something went wrong and nothing was saved. Please check your connection and try again.';
};
