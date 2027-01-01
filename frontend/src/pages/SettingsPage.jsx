import { useState, useEffect } from 'react';
import { HiPlus, HiTrash, HiEye, HiEyeSlash, HiKey } from 'react-icons/hi2';
import { getApiKeys, saveApiKey, deleteApiKey, getUserSettings, updateUserSettings } from '../api/client';
import toast from 'react-hot-toast';

const providers = [
  { id: 'openai', name: 'OpenAI', placeholder: 'sk-...' },
  { id: 'anthropic', name: 'Anthropic', placeholder: 'sk-ant-...' },
  { id: 'google', name: 'Google AI', placeholder: 'AIza...' },
  { id: 'mistral', name: 'Mistral', placeholder: '' },
];

export default function SettingsPage() {
  const [keys, setKeys] = useState([]);
  const [newKey, setNewKey] = useState({ provider: 'openai', api_key: '' });
  const [showKeys, setShowKeys] = useState({});
  const [settings, setSettings] = useState({ default_provider: 'openai', default_model: 'gpt-4o', theme: 'dark', stream_responses: true });

  useEffect(() => {
    loadKeys();
    loadSettings();
  }, []);

  const loadKeys = async () => {
    try {
      const data = await getApiKeys();
      setKeys(data);
    } catch {}
  };

  const loadSettings = async () => {
    try {
      const data = await getUserSettings();
      if (data) setSettings(data);
    } catch {}
  };

  const handleSaveKey = async () => {
    if (!newKey.api_key) return;
    try {
      await saveApiKey(newKey);
      toast.success(`${newKey.provider} API key saved`);
      setNewKey({ provider: 'openai', api_key: '' });
      loadKeys();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to save key');
    }
  };

  const handleDeleteKey = async (id) => {
    try {
      await deleteApiKey(id);
      toast.success('API key removed');
      loadKeys();
    } catch {
      toast.error('Failed to delete key');
    }
  };

  const handleSaveSettings = async () => {
    try {
      await updateUserSettings(settings);
      toast.success('Settings saved');
    } catch {
      toast.error('Failed to save settings');
    }
  };

  return (
    <div className="h-full overflow-y-auto p-6">
      <div className="max-w-2xl mx-auto space-y-8">
        <h2 className="text-xl font-semibold text-gray-200">Settings</h2>

        {/* API Keys */}
        <section className="card">
          <h3 className="text-sm font-medium text-gray-300 mb-4 flex items-center gap-2">
            <HiKey className="w-4 h-4 text-primary-400" /> API Keys
          </h3>
          <p className="text-xs text-gray-500 mb-4">
            Add your own API keys to use specific providers. Keys are encrypted and stored securely.
          </p>

          {/* Existing Keys */}
          {keys.length > 0 && (
            <div className="space-y-2 mb-4">
              {keys.map((k) => (
                <div key={k.id} className="flex items-center justify-between bg-gray-800/50 rounded-lg px-3 py-2">
                  <div className="flex items-center gap-3">
                    <span className="text-sm font-medium text-gray-300 capitalize w-20">{k.provider}</span>
                    <span className="text-xs text-gray-500 font-mono">
                      {showKeys[k.id] ? k.key_preview || '••••••••' : '••••••••'}
                    </span>
                  </div>
                  <div className="flex gap-1">
                    <button onClick={() => setShowKeys({ ...showKeys, [k.id]: !showKeys[k.id] })} className="btn-ghost">
                      {showKeys[k.id] ? <HiEyeSlash className="w-4 h-4" /> : <HiEye className="w-4 h-4" />}
                    </button>
                    <button onClick={() => handleDeleteKey(k.id)} className="btn-ghost hover:text-red-400">
                      <HiTrash className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Add Key */}
          <div className="flex gap-2">
            <select
              value={newKey.provider}
              onChange={(e) => setNewKey({ ...newKey, provider: e.target.value })}
              className="input-field w-32"
            >
              {providers.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
            <input
              type="password"
              value={newKey.api_key}
              onChange={(e) => setNewKey({ ...newKey, api_key: e.target.value })}
              className="input-field flex-1"
              placeholder={providers.find((p) => p.id === newKey.provider)?.placeholder || 'API key...'}
            />
            <button onClick={handleSaveKey} disabled={!newKey.api_key} className="btn-primary shrink-0">
              <HiPlus className="w-4 h-4" />
            </button>
          </div>
        </section>

        {/* Preferences */}
        <section className="card">
          <h3 className="text-sm font-medium text-gray-300 mb-4">Preferences</h3>

          <div className="space-y-4">
            <div>
              <label className="block text-xs text-gray-500 mb-1">Default Provider</label>
              <select
                value={settings.default_provider}
                onChange={(e) => setSettings({ ...settings, default_provider: e.target.value })}
                className="input-field"
              >
                {providers.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
                <option value="ollama">Ollama (Local)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs text-gray-500 mb-1">Default Model</label>
              <input
                type="text"
                value={settings.default_model}
                onChange={(e) => setSettings({ ...settings, default_model: e.target.value })}
                className="input-field"
                placeholder="gpt-4o"
              />
            </div>

            <div className="flex items-center justify-between">
              <label className="text-sm text-gray-300">Stream Responses</label>
              <button
                onClick={() => setSettings({ ...settings, stream_responses: !settings.stream_responses })}
                className={`w-11 h-6 rounded-full transition-colors ${settings.stream_responses ? 'bg-primary-500' : 'bg-gray-600'}`}
              >
                <div className={`w-5 h-5 rounded-full bg-white shadow transition-transform ${settings.stream_responses ? 'translate-x-5' : 'translate-x-0.5'}`} />
              </button>
            </div>

            <button onClick={handleSaveSettings} className="btn-primary w-full">
              Save Preferences
            </button>
          </div>
        </section>

        {/* About */}
        <section className="card">
          <h3 className="text-sm font-medium text-gray-300 mb-2">About ChatForge</h3>
          <p className="text-xs text-gray-500">
            Multi-Model AI Chat Platform. Compare responses from OpenAI, Anthropic, Google, Mistral, and local Ollama models side by side. Track usage, manage prompts, and export your conversations.
          </p>
          <p className="text-xs text-gray-600 mt-2">Version 1.0.0</p>
        </section>
      </div>
    </div>
  );
}
