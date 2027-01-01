import { useState, useEffect } from 'react';
import { Outlet, NavLink, useNavigate } from 'react-router-dom';
import { HiChatBubbleLeftRight, HiScale, HiBookOpen, HiChartBar, HiCog6Tooth, HiPlus, HiTrash, HiBars3, HiArrowRightOnRectangle } from 'react-icons/hi2';
import useStore from '../store/useStore';
import { getConversations, deleteConversation, createConversation } from '../api/client';
import toast from 'react-hot-toast';
import { formatDistanceToNow } from 'date-fns';

const navItems = [
  { to: '/chat', icon: HiChatBubbleLeftRight, label: 'Chat' },
  { to: '/compare', icon: HiScale, label: 'Compare' },
  { to: '/templates', icon: HiBookOpen, label: 'Templates' },
  { to: '/analytics', icon: HiChartBar, label: 'Analytics' },
  { to: '/settings', icon: HiCog6Tooth, label: 'Settings' },
];

export default function Layout() {
  const { sidebarOpen, toggleSidebar, conversations, setConversations, setCurrentConversation, user, logout } = useStore();
  const navigate = useNavigate();

  useEffect(() => {
    loadConversations();
  }, []);

  const loadConversations = async () => {
    try {
      const data = await getConversations({ limit: 50 });
      setConversations(data.conversations || []);
    } catch {}
  };

  const handleNewChat = async () => {
    setCurrentConversation(null);
    useStore.getState().setMessages([]);
    navigate('/chat');
  };

  const handleDeleteConv = async (e, id) => {
    e.stopPropagation();
    try {
      await deleteConversation(id);
      useStore.getState().removeConversation(id);
      toast.success('Conversation deleted');
    } catch {
      toast.error('Failed to delete');
    }
  };

  const handleSelectConv = (conv) => {
    setCurrentConversation(conv);
    navigate(`/chat/${conv.id}`);
  };

  return (
    <div className="flex h-screen bg-gray-950">
      {/* Sidebar */}
      <aside
        className={`${sidebarOpen ? 'w-72' : 'w-0'} transition-all duration-300 overflow-hidden flex flex-col border-r border-gray-800 bg-gray-950`}
      >
        {/* Logo */}
        <div className="p-4 border-b border-gray-800">
          <h1 className="text-xl font-bold text-primary-400 flex items-center gap-2">
            ⚡ ChatForge
          </h1>
        </div>

        {/* New Chat Button */}
        <div className="p-3">
          <button onClick={handleNewChat} className="btn-primary w-full flex items-center justify-center gap-2">
            <HiPlus className="w-5 h-5" /> New Chat
          </button>
        </div>

        {/* Navigation */}
        <nav className="px-3 pb-2">
          {navItems.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors mb-0.5 ${
                  isActive ? 'bg-primary-600/20 text-primary-400' : 'text-gray-400 hover:bg-gray-800 hover:text-gray-200'
                }`
              }
            >
              <Icon className="w-4 h-4" /> {label}
            </NavLink>
          ))}
        </nav>

        {/* Conversation List */}
        <div className="flex-1 overflow-y-auto px-3 border-t border-gray-800 pt-2">
          <p className="text-xs text-gray-500 uppercase tracking-wider px-3 mb-2">Recent Chats</p>
          {conversations.map((conv) => (
            <div
              key={conv.id}
              onClick={() => handleSelectConv(conv)}
              className="group flex items-center justify-between px-3 py-2 rounded-lg text-sm text-gray-400 hover:bg-gray-800 hover:text-gray-200 cursor-pointer mb-0.5"
            >
              <div className="truncate flex-1">
                <p className="truncate">{conv.title}</p>
                <p className="text-xs text-gray-600">
                  {conv.updated_at ? formatDistanceToNow(new Date(conv.updated_at + 'Z'), { addSuffix: true }) : ''}
                </p>
              </div>
              <button
                onClick={(e) => handleDeleteConv(e, conv.id)}
                className="opacity-0 group-hover:opacity-100 p-1 hover:text-red-400 transition-opacity"
              >
                <HiTrash className="w-3.5 h-3.5" />
              </button>
            </div>
          ))}
        </div>

        {/* User */}
        <div className="p-3 border-t border-gray-800 flex items-center justify-between">
          <span className="text-sm text-gray-400 truncate">{user?.username}</span>
          <button onClick={() => { logout(); navigate('/login'); }} className="btn-ghost">
            <HiArrowRightOnRectangle className="w-4 h-4" />
          </button>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 flex flex-col overflow-hidden">
        {/* Top Bar */}
        <header className="h-12 border-b border-gray-800 flex items-center px-4 gap-3 shrink-0">
          <button onClick={toggleSidebar} className="btn-ghost">
            <HiBars3 className="w-5 h-5" />
          </button>
        </header>

        {/* Content */}
        <div className="flex-1 overflow-hidden">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
