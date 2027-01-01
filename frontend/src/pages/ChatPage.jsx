import { useState, useEffect, useRef } from 'react';
import { useParams } from 'react-router-dom';
import { HiPaperAirplane, HiCog6Tooth, HiStopCircle } from 'react-icons/hi2';
import useStore from '../store/useStore';
import { getMessages, streamChat, rateMessage } from '../api/client';
import MessageBubble from '../components/MessageBubble';
import ModelSelector from '../components/ModelSelector';
import toast from 'react-hot-toast';

export default function ChatPage() {
  const { conversationId } = useParams();
  const [input, setInput] = useState('');
  const [showSettings, setShowSettings] = useState(false);
  const messagesEndRef = useRef(null);
  const abortRef = useRef(null);
  const inputRef = useRef(null);

  const {
    messages, setMessages, addMessage, updateLastMessage,
    isStreaming, setIsStreaming, streamingContent, setStreamingContent, appendStreamingContent, resetStreaming,
    selectedProvider, selectedModel, currentConversation, setCurrentConversation,
    addConversation, chatSettings,
  } = useStore();

  useEffect(() => {
    if (conversationId) loadMessages(conversationId);
    else { setMessages([]); setCurrentConversation(null); }
  }, [conversationId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, streamingContent]);

  const loadMessages = async (cid) => {
    try {
      const data = await getMessages(cid, { limit: 100 });
      setMessages(data.messages || []);
    } catch {}
  };

  const handleSend = async () => {
    const text = input.trim();
    if (!text || isStreaming) return;

    setInput('');
    const userMsg = { id: Date.now(), role: 'user', content: text, created_at: new Date().toISOString() };
    addMessage(userMsg);
    setIsStreaming(true);
    setStreamingContent('');

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      let convId = currentConversation?.id;
      let fullContent = '';
      let metadata = {};

      await streamChat({
        message: text,
        model_id: selectedModel,
        provider: selectedProvider,
        conversation_id: convId || undefined,
        temperature: chatSettings.temperature,
        max_tokens: chatSettings.maxTokens,
        system_prompt: chatSettings.systemPrompt || undefined,
        stream: true,
      }, {
        onMeta: (data) => {
          metadata = data;
          if (data.conversation_id && !convId) {
            convId = data.conversation_id;
            const conv = { id: convId, title: text.slice(0, 80), created_at: new Date().toISOString(), updated_at: new Date().toISOString() };
            setCurrentConversation(conv);
            addConversation(conv);
            window.history.replaceState(null, '', `/chat/${convId}`);
          }
        },
        onToken: (token) => {
          fullContent += token;
          appendStreamingContent(token);
        },
        onDone: (data) => {
          metadata = { ...metadata, ...data };
        },
        onError: (err) => {
          toast.error(err.error || 'Stream error');
        },
        signal: controller.signal,
      });

      const assistantMsg = {
        id: metadata.message_id || Date.now() + 1,
        role: 'assistant',
        content: fullContent,
        model_id: selectedModel,
        provider: selectedProvider,
        tokens_input: metadata.tokens_input || 0,
        tokens_output: metadata.tokens_output || 0,
        cost_estimate: metadata.cost_estimate || 0,
        latency_ms: metadata.latency_ms || 0,
        created_at: new Date().toISOString(),
      };
      addMessage(assistantMsg);
    } catch (err) {
      if (err.name !== 'AbortError') {
        toast.error('Failed to send message');
      }
    } finally {
      resetStreaming();
      setIsStreaming(false);
      abortRef.current = null;
    }
  };

  const handleStop = () => {
    abortRef.current?.abort();
  };

  const handleRate = async (messageId, rating) => {
    try {
      await rateMessage(messageId, rating);
      setMessages(messages.map((m) => m.id === messageId ? { ...m, rating } : m));
    } catch {}
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="flex flex-col h-full">
      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-6">
        {messages.length === 0 && !isStreaming && (
          <div className="flex flex-col items-center justify-center h-full text-center">
            <h2 className="text-2xl font-bold text-gray-300 mb-2">⚡ ChatForge</h2>
            <p className="text-gray-500 max-w-md">
              Start a conversation with any AI model. Switch providers on the fly, compare responses, and track your usage.
            </p>
          </div>
        )}

        {messages.map((msg) => (
          <MessageBubble key={msg.id} message={msg} onRate={msg.role === 'assistant' ? handleRate : null} />
        ))}

        {isStreaming && streamingContent && (
          <MessageBubble
            message={{
              id: 'streaming',
              role: 'assistant',
              content: streamingContent,
              model_id: selectedModel,
              provider: selectedProvider,
            }}
          />
        )}

        {isStreaming && !streamingContent && (
          <div className="flex gap-3 mb-4">
            <div className="w-8 h-8 rounded-lg bg-primary-600/20 flex items-center justify-center shrink-0">
              <div className="w-2 h-2 bg-primary-400 rounded-full animate-pulse" />
            </div>
            <div className="bg-gray-800/50 border border-gray-700/50 rounded-2xl px-4 py-3">
              <div className="flex gap-1">
                <div className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                <div className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                <div className="w-2 h-2 bg-gray-500 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input Area */}
      <div className="border-t border-gray-800 p-4">
        <div className="max-w-3xl mx-auto">
          {/* Controls Row */}
          <div className="flex items-center gap-2 mb-2">
            <ModelSelector compact />
            <button
              onClick={() => setShowSettings(!showSettings)}
              className={`btn-ghost ${showSettings ? 'text-primary-400' : ''}`}
            >
              <HiCog6Tooth className="w-4 h-4" />
            </button>
          </div>

          {/* Settings Panel */}
          {showSettings && (
            <div className="card mb-3 grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs text-gray-500 mb-1">Temperature</label>
                <input
                  type="range"
                  min="0"
                  max="2"
                  step="0.1"
                  value={chatSettings.temperature}
                  onChange={(e) => useStore.getState().setChatSetting('temperature', parseFloat(e.target.value))}
                  className="w-full"
                />
                <span className="text-xs text-gray-400">{chatSettings.temperature}</span>
              </div>
              <div>
                <label className="block text-xs text-gray-500 mb-1">Max Tokens</label>
                <input
                  type="number"
                  value={chatSettings.maxTokens}
                  onChange={(e) => useStore.getState().setChatSetting('maxTokens', parseInt(e.target.value) || 4096)}
                  className="input-field text-xs"
                  min={1}
                  max={128000}
                />
              </div>
              <div className="col-span-2">
                <label className="block text-xs text-gray-500 mb-1">System Prompt</label>
                <textarea
                  value={chatSettings.systemPrompt}
                  onChange={(e) => useStore.getState().setChatSetting('systemPrompt', e.target.value)}
                  className="input-field text-xs"
                  rows={2}
                  placeholder="Optional system instructions..."
                />
              </div>
            </div>
          )}

          {/* Input Box */}
          <div className="flex gap-2">
            <textarea
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Type a message..."
              rows={1}
              className="input-field flex-1 resize-none min-h-[42px] max-h-[200px]"
              style={{ height: 'auto', overflow: 'hidden' }}
              onInput={(e) => { e.target.style.height = 'auto'; e.target.style.height = e.target.scrollHeight + 'px'; }}
            />
            {isStreaming ? (
              <button onClick={handleStop} className="btn-secondary shrink-0">
                <HiStopCircle className="w-5 h-5" />
              </button>
            ) : (
              <button
                onClick={handleSend}
                disabled={!input.trim()}
                className="btn-primary shrink-0"
              >
                <HiPaperAirplane className="w-5 h-5" />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
