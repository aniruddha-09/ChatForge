import axios from 'axios';

const api = axios.create({ baseURL: '/api' });

// JWT interceptor
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('chatforge_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('chatforge_token');
      localStorage.removeItem('chatforge_user');
      if (!window.location.pathname.includes('/login')) {
        window.location.href = '/login';
      }
    }
    return Promise.reject(err);
  }
);

// Auth
export const register = (data) => api.post('/auth/register', data).then((r) => r.data);
export const login = (data) => api.post('/auth/login', data).then((r) => r.data);
export const getMe = () => api.get('/auth/me').then((r) => r.data);

// Providers & Models
export const getProviders = () => api.get('/providers').then((r) => r.data);
export const getModels = () => api.get('/models').then((r) => r.data);

// API Keys
export const storeApiKey = (data) => api.post('/api-keys', data).then((r) => r.data);
export const listApiKeys = () => api.get('/api-keys').then((r) => r.data);
export const deleteApiKey = (provider) => api.delete(`/api-keys/${provider}`).then((r) => r.data);

// Chat (non-streaming)
export const sendMessage = (data) => api.post('/chat', { ...data, stream: false }).then((r) => r.data);

// Chat streaming via SSE
export const streamChat = (data, onToken, onDone, onError) => {
  const token = localStorage.getItem('chatforge_token');
  fetch('/api/chat', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ ...data, stream: true }),
  })
    .then((res) => {
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      function pump() {
        reader.read().then(({ done, value }) => {
          if (done) return;
          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n');
          buffer = lines.pop();
          for (const line of lines) {
            if (line.startsWith('data: ')) {
              try {
                const event = JSON.parse(line.slice(6));
                if (event.type === 'token') onToken(event.content);
                else if (event.type === 'done') onDone(event);
                else if (event.type === 'meta') onToken('', event);
                else if (event.type === 'error') onError(event.error);
              } catch {}
            }
          }
          pump();
        });
      }
      pump();
    })
    .catch(onError);
};

// Comparison
export const compareModels = (data) => api.post('/compare', data).then((r) => r.data);

export const streamCompare = (data, onEvent) => {
  const token = localStorage.getItem('chatforge_token');
  fetch('/api/compare/stream', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(data),
  })
    .then((res) => {
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      function pump() {
        reader.read().then(({ done, value }) => {
          if (done) return;
          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n');
          buffer = lines.pop();
          for (const line of lines) {
            if (line.startsWith('data: ')) {
              try { onEvent(JSON.parse(line.slice(6))); } catch {}
            }
          }
          pump();
        });
      }
      pump();
    })
    .catch((err) => onEvent({ type: 'error', error: err.message }));
};

// Conversations
export const getConversations = (params) => api.get('/conversations', { params }).then((r) => r.data);
export const createConversation = (data) => api.post('/conversations', data).then((r) => r.data);
export const getConversation = (id) => api.get(`/conversations/${id}`).then((r) => r.data);
export const updateConversation = (id, data) => api.patch(`/conversations/${id}`, data).then((r) => r.data);
export const deleteConversation = (id) => api.delete(`/conversations/${id}`).then((r) => r.data);

// Messages
export const getMessages = (convId, params) => api.get(`/conversations/${convId}/messages`, { params }).then((r) => r.data);
export const rateMessage = (msgId, rating) => api.post(`/messages/${msgId}/rate`, { rating }).then((r) => r.data);

// Comparisons history
export const getComparisons = (convId) => api.get(`/comparisons/${convId}`).then((r) => r.data);
export const rateComparison = (respId, rating) => api.post(`/comparisons/${respId}/rate`, { rating }).then((r) => r.data);

// Templates
export const getTemplates = (params) => api.get('/templates', { params }).then((r) => r.data);
export const createTemplate = (data) => api.post('/templates', data).then((r) => r.data);
export const updateTemplate = (id, data) => api.put(`/templates/${id}`, data).then((r) => r.data);
export const deleteTemplate = (id) => api.delete(`/templates/${id}`).then((r) => r.data);
export const useTemplate = (id) => api.post(`/templates/${id}/use`).then((r) => r.data);

// Analytics
export const getAnalytics = () => api.get('/analytics').then((r) => r.data);

// Export
export const exportData = (data) => api.post('/export', data, { responseType: 'blob' }).then((r) => r.data);

// Settings
export const getSettings = () => api.get('/settings').then((r) => r.data);
export const updateSettings = (data) => api.put('/settings', data).then((r) => r.data);

export default api;
