import { create } from 'zustand';
import type { Conversation, Message, Citation } from '../types/chat';
import * as chatApi from '../api/chat';

interface ChatState {
  conversations: Conversation[];
  activeConversationId: string | null;
  messages: Message[];
  isLoadingConversations: boolean;
  isLoadingMessages: boolean;
  isStreaming: boolean;
  streamingContent: string;
  streamingCitations: Citation[];

  loadConversations: () => Promise<void>;
  createConversation: () => Promise<string>;
  selectConversation: (id: string) => Promise<void>;
  deleteConversation: (id: string) => Promise<void>;
  sendMessage: (question: string) => Promise<void>;
  clearStreamingState: () => void;
}

export const useChatStore = create<ChatState>((set, get) => ({
  conversations: [],
  activeConversationId: null,
  messages: [],
  isLoadingConversations: false,
  isLoadingMessages: false,
  isStreaming: false,
  streamingContent: '',
  streamingCitations: [],

  loadConversations: async () => {
    set({ isLoadingConversations: true });
    try {
      const res = await chatApi.listConversations();
      set({ conversations: res.items });
    } finally {
      set({ isLoadingConversations: false });
    }
  },

  createConversation: async () => {
    const conv = await chatApi.createConversation();
    set((state) => ({ conversations: [conv, ...state.conversations] }));
    return conv.id;
  },

  selectConversation: async (id: string) => {
    set({ activeConversationId: id, messages: [], isLoadingMessages: true });
    try {
      const res = await chatApi.getMessages(id);
      set({ messages: res.items });
    } finally {
      set({ isLoadingMessages: false });
    }
  },

  deleteConversation: async (id: string) => {
    await chatApi.deleteConversation(id);
    set((state) => ({
      conversations: state.conversations.filter((c) => c.id !== id),
      messages: state.activeConversationId === id ? [] : state.messages,
      activeConversationId: state.activeConversationId === id ? null : state.activeConversationId,
    }));
  },

  sendMessage: async (question: string) => {
    const state = get();
    let convId = state.activeConversationId;

    if (!convId) {
      convId = await get().createConversation();
      set({ activeConversationId: convId });
    }

    // 添加用户消息到列表
    const userMsg: Message = {
      id: `temp-${Date.now()}`,
      conversation_id: convId,
      role: 'user',
      content: question,
      citations: '[]',
      token_count: 0,
      created_at: new Date().toISOString(),
    };
    set((s) => ({ messages: [...s.messages, userMsg], isStreaming: true, streamingContent: '', streamingCitations: [] }));

    chatApi.askQuestionStream(
      convId,
      question,
      // onToken
      (token) => set((s) => ({ streamingContent: s.streamingContent + token })),
      // onCitation
      (citation) => set((s) => ({ streamingCitations: [...s.streamingCitations, citation as Citation] })),
      // onMetadata
      () => {},
      // onDone
      (data) => {
        const assistantMsg: Message = {
          id: data.message_id,
          conversation_id: convId,
          role: 'assistant',
          content: get().streamingContent,
          citations: JSON.stringify(get().streamingCitations),
          token_count: data.total_tokens,
          created_at: new Date().toISOString(),
        };
        set((s) => ({
          messages: [...s.messages, assistantMsg],
          isStreaming: false,
          streamingContent: '',
          streamingCitations: [],
        }));
        // 刷新会话列表以更新标题
        get().loadConversations();
      },
      // onError
      (error) => {
        set({ isStreaming: false, streamingContent: '', streamingCitations: [] });
        console.error('Stream error:', error);
      },
    );
  },

  clearStreamingState: () => set({ isStreaming: false, streamingContent: '', streamingCitations: [] }),
}));
