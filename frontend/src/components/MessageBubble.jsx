import ReactMarkdown from 'react-markdown';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism';
import { HiUser, HiCpuChip, HiStar, HiClipboard } from 'react-icons/hi2';
import toast from 'react-hot-toast';

const providerColors = {
  openai: 'text-green-400',
  anthropic: 'text-orange-400',
  google: 'text-blue-400',
  mistral: 'text-purple-400',
  ollama: 'text-yellow-400',
};

export default function MessageBubble({ message, onRate }) {
  const isUser = message.role === 'user';

  const handleCopy = () => {
    navigator.clipboard.writeText(message.content);
    toast.success('Copied to clipboard');
  };

  return (
    <div className={`flex gap-3 ${isUser ? 'justify-end' : 'justify-start'} mb-4`}>
      {!isUser && (
        <div className="w-8 h-8 rounded-lg bg-primary-600/20 flex items-center justify-center shrink-0 mt-1">
          <HiCpuChip className="w-4 h-4 text-primary-400" />
        </div>
      )}

      <div className={`max-w-[80%] ${isUser ? 'bg-primary-600/20 border-primary-500/30' : 'bg-gray-800/50 border-gray-700/50'} border rounded-2xl px-4 py-3`}>
        {/* Provider badge */}
        {!isUser && message.model_id && (
          <div className="flex items-center gap-2 mb-2 text-xs">
            <span className={providerColors[message.provider] || 'text-gray-400'}>
              {message.provider}
            </span>
            <span className="text-gray-600">·</span>
            <span className="text-gray-500">{message.model_id}</span>
            {message.latency_ms > 0 && (
              <>
                <span className="text-gray-600">·</span>
                <span className="text-gray-500">{(message.latency_ms / 1000).toFixed(1)}s</span>
              </>
            )}
          </div>
        )}

        {/* Content */}
        <div className="markdown-content text-gray-200 text-sm leading-relaxed">
          <ReactMarkdown
            components={{
              code({ node, inline, className, children, ...props }) {
                const match = /language-(\w+)/.exec(className || '');
                return !inline && match ? (
                  <SyntaxHighlighter style={oneDark} language={match[1]} PreTag="div" {...props}>
                    {String(children).replace(/\n$/, '')}
                  </SyntaxHighlighter>
                ) : (
                  <code className={className} {...props}>{children}</code>
                );
              },
            }}
          >
            {message.content}
          </ReactMarkdown>
        </div>

        {/* Actions */}
        {!isUser && message.content && (
          <div className="flex items-center gap-2 mt-2 pt-2 border-t border-gray-700/30">
            <button onClick={handleCopy} className="btn-ghost text-xs flex items-center gap-1">
              <HiClipboard className="w-3.5 h-3.5" /> Copy
            </button>
            {message.tokens_output > 0 && (
              <span className="text-xs text-gray-600 ml-auto">
                {message.tokens_input + message.tokens_output} tokens
                {message.cost_estimate > 0 && ` · $${message.cost_estimate.toFixed(4)}`}
              </span>
            )}
            {onRate && (
              <div className="flex gap-0.5 ml-2">
                {[1, 2, 3, 4, 5].map((star) => (
                  <button
                    key={star}
                    onClick={() => onRate(message.id, star)}
                    className={`p-0.5 ${message.rating >= star ? 'text-yellow-400' : 'text-gray-600 hover:text-yellow-400'}`}
                  >
                    <HiStar className="w-3.5 h-3.5" />
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {isUser && (
        <div className="w-8 h-8 rounded-lg bg-gray-700 flex items-center justify-center shrink-0 mt-1">
          <HiUser className="w-4 h-4 text-gray-300" />
        </div>
      )}
    </div>
  );
}
