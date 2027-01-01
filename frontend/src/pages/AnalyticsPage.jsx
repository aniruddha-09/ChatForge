import { useState, useEffect } from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, LineChart, Line } from 'recharts';
import { getAnalytics } from '../api/client';

const COLORS = ['#818cf8', '#34d399', '#f59e0b', '#a78bfa', '#f87171', '#38bdf8'];

export default function AnalyticsPage() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getAnalytics()
      .then(setStats)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="w-8 h-8 border-2 border-primary-400 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (!stats) {
    return (
      <div className="flex items-center justify-center h-full text-gray-500">
        No analytics data yet. Start chatting to see your usage stats.
      </div>
    );
  }

  const providerData = Object.entries(stats.messages_by_provider || {}).map(([name, count]) => ({ name, count }));
  const dailyData = (stats.messages_by_day || []).map((d) => ({ date: d.date.slice(5), messages: d.count }));
  const topModels = (stats.top_models || []).slice(0, 6);

  return (
    <div className="h-full overflow-y-auto p-6">
      <div className="max-w-6xl mx-auto">
        <h2 className="text-xl font-semibold text-gray-200 mb-6">Usage Analytics</h2>

        {/* Summary Cards */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
          <StatCard label="Conversations" value={stats.total_conversations} />
          <StatCard label="Messages" value={stats.total_messages} />
          <StatCard label="Tokens Used" value={formatNumber(stats.total_tokens)} />
          <StatCard label="Total Cost" value={`$${(stats.total_cost || 0).toFixed(2)}`} />
        </div>

        {/* Charts */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Messages per Day */}
          {dailyData.length > 0 && (
            <div className="card">
              <h3 className="text-sm font-medium text-gray-300 mb-4">Messages per Day (30 days)</h3>
              <ResponsiveContainer width="100%" height={250}>
                <LineChart data={dailyData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                  <XAxis dataKey="date" tick={{ fill: '#9ca3af', fontSize: 11 }} />
                  <YAxis tick={{ fill: '#9ca3af', fontSize: 11 }} />
                  <Tooltip contentStyle={{ backgroundColor: '#1f2937', border: '1px solid #374151', borderRadius: '8px' }} />
                  <Line type="monotone" dataKey="messages" stroke="#818cf8" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}

          {/* Provider Distribution */}
          {providerData.length > 0 && (
            <div className="card">
              <h3 className="text-sm font-medium text-gray-300 mb-4">Messages by Provider</h3>
              <ResponsiveContainer width="100%" height={250}>
                <PieChart>
                  <Pie data={providerData} dataKey="count" nameKey="name" cx="50%" cy="50%" outerRadius={90} label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`}>
                    {providerData.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                  </Pie>
                  <Tooltip contentStyle={{ backgroundColor: '#1f2937', border: '1px solid #374151', borderRadius: '8px' }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}

          {/* Top Models */}
          {topModels.length > 0 && (
            <div className="card">
              <h3 className="text-sm font-medium text-gray-300 mb-4">Top Models</h3>
              <ResponsiveContainer width="100%" height={250}>
                <BarChart data={topModels} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                  <XAxis type="number" tick={{ fill: '#9ca3af', fontSize: 11 }} />
                  <YAxis type="category" dataKey="model_id" tick={{ fill: '#9ca3af', fontSize: 10 }} width={140} />
                  <Tooltip contentStyle={{ backgroundColor: '#1f2937', border: '1px solid #374151', borderRadius: '8px' }} />
                  <Bar dataKey="count" fill="#818cf8" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}

          {/* Cost by Provider */}
          {stats.cost_by_provider && Object.keys(stats.cost_by_provider).length > 0 && (
            <div className="card">
              <h3 className="text-sm font-medium text-gray-300 mb-4">Cost by Provider</h3>
              <div className="space-y-3">
                {Object.entries(stats.cost_by_provider).map(([provider, cost], i) => (
                  <div key={provider} className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <div className="w-3 h-3 rounded-full" style={{ backgroundColor: COLORS[i % COLORS.length] }} />
                      <span className="text-sm text-gray-300 capitalize">{provider}</span>
                    </div>
                    <span className="text-sm font-mono text-gray-400">${cost.toFixed(4)}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function StatCard({ label, value }) {
  return (
    <div className="card text-center">
      <p className="text-2xl font-bold text-primary-400">{value}</p>
      <p className="text-sm text-gray-400">{label}</p>
    </div>
  );
}

function formatNumber(n) {
  if (!n) return '0';
  if (n >= 1_000_000) return (n / 1_000_000).toFixed(1) + 'M';
  if (n >= 1_000) return (n / 1_000).toFixed(1) + 'K';
  return n.toString();
}
