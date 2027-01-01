import { useState, useRef } from 'react';
import { HiPaperAirplane, HiPlus, HiXMark, HiStopCircle } from 'react-icons/hi2';
import useStore from '../store/useStore';
import { streamCompare } from '../api/client';
import MessageBubble from '../components/MessageBubble';
import ModelSelector from '../components/ModelSelector';
import toast from 'react-hot-toast';

const allModels = [
  { provider: 'openai', id: 'gpt-4o', name: 'GPT-4o', icon: '🟢' },
  { provider: 'openai', id: 'gpt-4o-mini', name: 'GPT-4o Mini', icon: '🟢' },
  { provider: 'anthropic', id: 'claude-sonnet-4-20250514', name: 'Claude Sonnet 4', icon: '🟠' },
  { provider: 'anthropic', id: 'claude-haiku-3-5-20241022', name: 'Claude Haiku 3.5', icon: '🟠' },
  { provider: 'google', id: 'gemini-1.5-pro', name: 'Gemini 1.5 Pro', icon: '🔵' },
  { provider: 'google', id: 'gemini-1.5-flash', name: 'Gemini 1.5 Flash', icon: '🔵' },
  { provider: 'mistral', id: 'mistral-large-latest', name: 'Mistral Large', icon: '🟣' },
  { provider: 'ollama', id: 'llama3', name: 'Llama 3', icon: '🟡' },
];

export default function ComparePage() {
  const [prompt, setPrompt] = useState('');
  const [selectedModels, setSelectedModels] = useState([]);
  const [responses, setResponses] = useState({});
  const [streaming, setStreaming] = useState(false);
  const [showPicker, setShowPicker] = useState(false);
  const abortRef = useRef(null);

  const addModel = (model) => {
    if (selectedModels.length >= 5 || selectedModels.find((m) => m.id === model.id)) return;
    setSelectedModels([...selectedModels, model]);
    setShowPicker(false);
  };

  const removeModel = (id) => {
    setSelectedModels(selectedModels.filter((m) => m.id !== id));
    setResponses((prev) => { const n = { ...prev }; delete n[id]; return n; });
  };

  const handleCompare = async () => {
    if (!prompt.trim() || selectedModels.length < 2) {
      toast.error('Enter a prompt and select at least 2 models');
      return;
    }

    setStreaming(true);
    setResponses({});
    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await streamCompare({
        prompt: prompt.trim(),
        models: selectedModels.map((m) => ({ provider: m.provider, model_id: m.id })),
        temperature: 0.7,
      }, {
        onModelStart: (data) => {
          setResponses((prev) => ({ ...prev, [data.model_id]: { content: '', done: false } }));
        },
        onToken: (data) => {
          setResponses((prev) => ({
            ...prev,
            [data.model_id]: { ...prev[data.model_id], content: (prev[data.model_id]?.content || '') + data.token },
          }));
        },
        onModelDone: (data) => {
          setResponses((prev) => ({
            ...prev,
            [data.model_id]: { ...prev[data.model_id], done: true, ...data },
          }));
        },
        onError: (err) => toast.error(err.error || 'Comparison error'),
        signal: controller.signal,
      });
    } catch (err) {
      if (err.name !== 'AbortError') toast.error('Comparison failed');
    } finally {
      setStreaming(false);
      abortRef.current = null;
    }
  };

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="p-4 border-b border-gray-800">
        <h2 className="text-lg font-semibold text-gray-200 mb-3">Side-by-Side Comparison</h2>

        {/* Model Pills */}
        <div className="flex flex-wrap gap-2 mb-3">
          {selectedModels.map((m) => (
            <span key={m.id} className="flex items-center gap-1.5 px-3 py-1 bg-gray-800 border border-gray-700 rounded-full text-sm text-gray-300">
              {m.icon} {m.name}
              <button onClick={() => removeModel(m.id)} className="hover:text-red-400">
                <HiXMark className="w-3.5 h-3.5" />
              </button>
            </span>
          ))}
          {selectedModels.length < 5 && (
            <div className="relative">
              <button onClick={() => setShowPicker(!showPicker)} className="flex items-center gap-1 px-3 py-1 border border-dashed border-gray-600 rounded-full text-sm text-gray-400 hover:border-gray-500 hover:text-gray-300">
                <HiPlus className="w-3.5 h-3.5" /> Add Model
              </button>
              {showPicker && (
                <>
                  <div className="fixed inset-0 z-10" onClick={() => setShowPicker(false)} />
                  <div className="absolute top-full mt-1 left-0 z-20 w-56 bg-gray-800 border border-gray-700 rounded-xl shadow-xl overflow-hidden">
                    {allModels.filter((m) => !selectedModels.find((s) => s.id === m.id)).map((m) => (
                      <button key={m.id} onClick={() => addModel(m)} className="w-full text-left px-3 py-2 text-sm text-gray-300 hover:bg-gray-700 flex items-center gap-2">
                        {m.icon} {m.name}
                      </button>
                    ))}
                  </div>
                </>
              )}
            </div>
          )}
        </div>

        {/* Prompt Input */}
        <div className="flex gap-2">
          <textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Enter a prompt to compare across models..."
            rows={2}
            className="input-field flex-1 resize-none"
          />
          {streaming ? (
            <button onClick={() => abortRef.current?.abort()} className="btn-secondary shrink-0 self-end">
              <HiStopCircle className="w-5 h-5" />
            </button>
          ) : (
            <button onClick={handleCompare} disabled={selectedModels.length < 2 || !prompt.trim()} className="btn-primary shrink-0 self-end">
              <HiPaperAirplane className="w-5 h-5" />
            </button>
          )}
        </div>
      </div>

      {/* Results Grid */}
      <div className="flex-1 overflow-auto p-4">
        {Object.keys(responses).length > 0 ? (
          <div className={`grid gap-4 ${selectedModels.length <= 2 ? 'grid-cols-2' : selectedModels.length <= 3 ? 'grid-cols-3' : 'grid-cols-2 lg:grid-cols-3'}`}>
            {selectedModels.map((m) => {
              const resp = responses[m.id];
              if (!resp) return null;
              return (
                <div key={m.id} className="card flex flex-col">
                  <div className="flex items-center gap-2 mb-3 pb-2 border-b border-gray-700">
                    <span>{m.icon}</span>
                    <span className="font-medium text-gray-200 text-sm">{m.name}</span>
                    {resp.done && resp.latency_ms > 0 && (
                      <span className="text-xs text-gray-500 ml-auto">{(resp.latency_ms / 1000).toFixed(1)}s</span>
                    )}
                  </div>
                  <div className="flex-1 overflow-y-auto">
                    <MessageBubble
                      message={{ id: m.id, role: 'assistant', content: resp.content, model_id: m.id, provider: m.provider }}
                    />
                  </div>
                  {resp.done && (
                    <div className="flex items-center gap-3 mt-2 pt-2 border-t border-gray-700 text-xs text-gray-500">
                      {resp.tokens_output > 0 && <span>{resp.tokens_output} tokens</span>}
                      {resp.cost_estimate > 0 && <span>${resp.cost_estimate.toFixed(4)}</span>}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        ) : (
          <div className="flex items-center justify-center h-full text-center">
            <div>
              <h3 className="text-lg font-medium text-gray-400">Compare AI Models</h3>
              <p className="text-gray-500 mt-1 text-sm">Select 2-5 models and enter a prompt to see how they respond</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
