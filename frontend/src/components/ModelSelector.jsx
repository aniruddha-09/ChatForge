import { useState, useEffect } from 'react';
import { HiChevronDown } from 'react-icons/hi2';
import useStore from '../store/useStore';
import { getProviders } from '../api/client';

const providerIcons = {
  openai: '🟢',
  anthropic: '🟠',
  google: '🔵',
  mistral: '🟣',
  ollama: '🟡',
};

export default function ModelSelector({ compact = false }) {
  const { selectedProvider, selectedModel, setSelectedProvider, setSelectedModel } = useStore();
  const [providers, setProviders] = useState([]);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    getProviders().then(setProviders).catch(() => {});
  }, []);

  const currentProvider = providers.find((p) => p.provider === selectedProvider);
  const currentModel = currentProvider?.models?.find((m) => m.id === selectedModel);

  return (
    <div className="relative">
      <button
        onClick={() => setOpen(!open)}
        className={`flex items-center gap-2 ${compact ? 'px-2 py-1 text-xs' : 'px-3 py-2 text-sm'} bg-gray-800 border border-gray-700 rounded-lg hover:bg-gray-700 transition-colors`}
      >
        <span>{providerIcons[selectedProvider] || '⚪'}</span>
        <span className="text-gray-200">{currentModel?.name || selectedModel}</span>
        <HiChevronDown className="w-4 h-4 text-gray-400" />
      </button>

      {open && (
        <>
          <div className="fixed inset-0 z-10" onClick={() => setOpen(false)} />
          <div className="absolute top-full mt-1 left-0 z-20 w-72 bg-gray-800 border border-gray-700 rounded-xl shadow-xl overflow-hidden">
            {providers.map((p) => (
              <div key={p.provider}>
                <div className="px-3 py-2 bg-gray-850 border-b border-gray-700 flex items-center gap-2">
                  <span>{providerIcons[p.provider]}</span>
                  <span className="text-xs font-semibold text-gray-300 uppercase">{p.provider}</span>
                  {!p.available && (
                    <span className="text-xs text-gray-500 ml-auto">No API key</span>
                  )}
                </div>
                {p.models.map((m) => (
                  <button
                    key={m.id}
                    onClick={() => {
                      setSelectedProvider(p.provider);
                      setSelectedModel(m.id);
                      setOpen(false);
                    }}
                    className={`w-full text-left px-4 py-2 text-sm hover:bg-gray-700 transition-colors flex items-center justify-between ${
                      selectedModel === m.id ? 'bg-primary-600/20 text-primary-400' : 'text-gray-300'
                    }`}
                  >
                    <div>
                      <p className="font-medium">{m.name}</p>
                      <p className="text-xs text-gray-500">{m.description}</p>
                    </div>
                    {m.cost_per_1k_input > 0 && (
                      <span className="text-xs text-gray-500 ml-2 shrink-0">
                        ${m.cost_per_1k_input}/1K
                      </span>
                    )}
                  </button>
                ))}
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
