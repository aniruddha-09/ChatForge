import { create } from 'zustand';

const useStore = create((set, get) => ({
  // Auth
  token: localStorage.getItem('chatforge_token') || null,
  user: JSON.parse(localStorage.getItem('chatforge_user') || 'null'),
  setAuth: (token, user) => {
    localStorage.setItem('chatforge_token', token);
    localStorage.setItem('chatforge_user', JSON.stringify(user));
    set({ token, user });
  },
  logout: () => {
    localStorage.removeItem('chatforge_token');
    localStorage.removeItem('chatforge_user');
    set({ token: null, user: null });
  },

  // Conversations
  conversations: [],
  currentConversation: null,
  setConversations: (conversations) => set({ conversations }),
  setCurrentConversation: (conv) => set({ currentConversation: conv }),
  addConversation: (conv) => set((s) => ({ conversations: [conv, ...s.conversations] })),
  removeConversation: (id) =>
    set((s) => ({
      conversations: s.conversations.filter((c) => c.id !== id),
      currentConversation: s.currentConversation?.id === id ? null : s.currentConversation,
    })),

  // Messages
  messages: [],
  setMessages: (messages) => set({ messages }),
  addMessage: (msg) => set((s) => ({ messages: [...s.messages, msg] })),
  updateLastMessage: (content) =>
    set((s) => {
      const msgs = [...s.messages];
      if (msgs.length > 0) {
        msgs[msgs.length - 1] = { ...msgs[msgs.length - 1], content };
      }
      return { messages: msgs };
    }),

  // Streaming state
  isStreaming: false,
  streamingContent: '',
  setIsStreaming: (isStreaming) => set({ isStreaming }),
  setStreaming: (isStreaming) => set({ isStreaming }),
  setStreamingContent: (content) => set({ streamingContent: content }),
  appendStreamingContent: (chunk) =>
    set((s) => ({ streamingContent: s.streamingContent + chunk })),
  appendStreamContent: (chunk) =>
    set((s) => ({ streamingContent: s.streamingContent + chunk })),
  resetStreaming: () => set({ streamingContent: '', isStreaming: false }),
  resetStreamContent: () => set({ streamingContent: '' }),

  // Model selection
  selectedProvider: 'openai',
  selectedModel: 'gpt-4o',
  setSelectedProvider: (provider) => set({ selectedProvider: provider }),
  setSelectedModel: (model) => set({ selectedModel: model }),

  // Comparison
  compareModels: [],
  addCompareModel: (model) =>
    set((s) => ({
      compareModels: s.compareModels.length < 5 ? [...s.compareModels, model] : s.compareModels,
    })),
  removeCompareModel: (idx) =>
    set((s) => ({
      compareModels: s.compareModels.filter((_, i) => i !== idx),
    })),
  clearCompareModels: () => set({ compareModels: [] }),

  // UI
  sidebarOpen: true,
  toggleSidebar: () => set((s) => ({ sidebarOpen: !s.sidebarOpen })),
  activeTab: 'chat',
  setActiveTab: (tab) => set({ activeTab: tab }),

  // Settings
  chatSettings: {
    temperature: 0.7,
    maxTokens: 4096,
    systemPrompt: '',
    streamResponses: true,
    showTokenUsage: true,
    showCost: true,
    showLatency: true,
  },
  updateChatSettings: (updates) =>
    set((s) => ({ chatSettings: { ...s.chatSettings, ...updates } })),
  setChatSetting: (key, value) =>
    set((s) => ({ chatSettings: { ...s.chatSettings, [key]: value } })),
}));

export default useStore;
