import { useState, useEffect } from 'react';
import { HiPlus, HiPencil, HiTrash, HiDocumentDuplicate } from 'react-icons/hi2';
import { getTemplates, createTemplate, updateTemplate, deleteTemplate } from '../api/client';
import toast from 'react-hot-toast';

export default function TemplatesPage() {
  const [templates, setTemplates] = useState([]);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState({ name: '', description: '', system_prompt: '', category: 'general' });

  useEffect(() => { loadTemplates(); }, []);

  const loadTemplates = async () => {
    try {
      const data = await getTemplates();
      setTemplates(data);
    } catch {}
  };

  const handleSave = async () => {
    try {
      if (editing) {
        await updateTemplate(editing, form);
        toast.success('Template updated');
      } else {
        await createTemplate(form);
        toast.success('Template created');
      }
      setForm({ name: '', description: '', system_prompt: '', category: 'general' });
      setEditing(null);
      loadTemplates();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to save');
    }
  };

  const handleEdit = (t) => {
    setEditing(t.id);
    setForm({ name: t.name, description: t.description, system_prompt: t.system_prompt, category: t.category });
  };

  const handleDelete = async (id) => {
    try {
      await deleteTemplate(id);
      toast.success('Template deleted');
      loadTemplates();
    } catch {
      toast.error('Failed to delete');
    }
  };

  const handleUse = (t) => {
    navigator.clipboard.writeText(t.system_prompt);
    toast.success('System prompt copied — paste it in chat settings');
  };

  return (
    <div className="h-full overflow-y-auto p-6">
      <div className="max-w-4xl mx-auto">
        <h2 className="text-xl font-semibold text-gray-200 mb-6">Prompt Templates</h2>

        {/* Create / Edit Form */}
        <div className="card mb-6">
          <h3 className="text-sm font-medium text-gray-300 mb-3">
            {editing ? 'Edit Template' : 'Create Template'}
          </h3>
          <div className="grid grid-cols-2 gap-3 mb-3">
            <div>
              <label className="block text-xs text-gray-500 mb-1">Name</label>
              <input
                type="text"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="input-field"
                placeholder="My Template"
              />
            </div>
            <div>
              <label className="block text-xs text-gray-500 mb-1">Category</label>
              <select
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
                className="input-field"
              >
                <option value="general">General</option>
                <option value="coding">Coding</option>
                <option value="writing">Writing</option>
                <option value="analysis">Analysis</option>
                <option value="creative">Creative</option>
              </select>
            </div>
          </div>
          <div className="mb-3">
            <label className="block text-xs text-gray-500 mb-1">Description</label>
            <input
              type="text"
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="input-field"
              placeholder="Brief description..."
            />
          </div>
          <div className="mb-3">
            <label className="block text-xs text-gray-500 mb-1">System Prompt</label>
            <textarea
              value={form.system_prompt}
              onChange={(e) => setForm({ ...form, system_prompt: e.target.value })}
              className="input-field"
              rows={4}
              placeholder="You are a helpful assistant that..."
            />
          </div>
          <div className="flex gap-2">
            <button onClick={handleSave} disabled={!form.name || !form.system_prompt} className="btn-primary">
              {editing ? 'Update' : 'Create'}
            </button>
            {editing && (
              <button onClick={() => { setEditing(null); setForm({ name: '', description: '', system_prompt: '', category: 'general' }); }} className="btn-secondary">
                Cancel
              </button>
            )}
          </div>
        </div>

        {/* Templates List */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {templates.map((t) => (
            <div key={t.id} className="card group">
              <div className="flex items-start justify-between mb-2">
                <div>
                  <h4 className="font-medium text-gray-200">{t.name}</h4>
                  <span className="text-xs text-primary-400 bg-primary-600/10 px-2 py-0.5 rounded-full">
                    {t.category}
                  </span>
                </div>
                <div className="flex gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                  <button onClick={() => handleUse(t)} className="btn-ghost" title="Use">
                    <HiDocumentDuplicate className="w-4 h-4" />
                  </button>
                  {!t.is_default && (
                    <>
                      <button onClick={() => handleEdit(t)} className="btn-ghost" title="Edit">
                        <HiPencil className="w-4 h-4" />
                      </button>
                      <button onClick={() => handleDelete(t.id)} className="btn-ghost hover:text-red-400" title="Delete">
                        <HiTrash className="w-4 h-4" />
                      </button>
                    </>
                  )}
                </div>
              </div>
              <p className="text-sm text-gray-400 mb-2">{t.description}</p>
              <p className="text-xs text-gray-500 line-clamp-3 font-mono bg-gray-800/50 rounded p-2">
                {t.system_prompt}
              </p>
              {t.use_count > 0 && (
                <p className="text-xs text-gray-600 mt-2">Used {t.use_count} times</p>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
