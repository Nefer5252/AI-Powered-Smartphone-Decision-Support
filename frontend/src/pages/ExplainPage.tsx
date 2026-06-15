import { useCallback, useRef, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import ReactMarkdown from 'react-markdown';
import { askExplanation } from '../api/client';
import { useConversation } from '../hooks/useConversation';
import type { ChatMessage, RankingResponse } from '../types';

interface Props {
  rankingData: RankingResponse | null;
}

const EXPLAIN_MODELS = [
  { value: 'openrouter/free', label: 'Auto (Free Router)' },
];

export default function ExplainPage({ rankingData }: Props) {
  const [selectedModel, setSelectedModel] = useState('openrouter/free');
  const initializedRef = useRef(false);
  const sendRequest = useCallback(
    (question: string, history: ChatMessage[]) => {
      if (!rankingData) throw new Error('Ranking required');
      return askExplanation(question, rankingData.ranking_id, history, selectedModel);
    },
    [rankingData, selectedModel],
  );
  const {
    messages,
    input,
    setInput,
    loading,
    send,
    retry,
    canRetry,
    bottomRef,
  } = useConversation({
    onSend: sendRequest,
    errorMessage: 'Sorry, I encountered an error. Please try again.',
  });

  // Send initial greeting
  useEffect(() => {
    if (!rankingData || initializedRef.current) return;
    initializedRef.current = true;
    void send(
      `Briefly explain why ${rankingData.top_match.model_name} was ranked #1 with a score of ${rankingData.top_match.score.toFixed(1)}/100. Mention the top 2-3 factors that contributed most.`,
      { showUser: false },
    );
  }, [rankingData, selectedModel, send]);

  const handleSend = async () => {
    if (!rankingData) return;
    await send(input);
  };

  if (!rankingData) {
    return (
      <div className="page-header">
        <h1>No Results</h1>
        <p>Run an analysis first to get AI explanations.</p>
        <Link to="/preferences" className="btn btn-primary mt-xl">Go to Preferences</Link>
      </div>
    );
  }

  return (
    <motion.div
      className="chat-container"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.5 }}
    >
      <div className="page-header">
        <h1>AI Ranking <span className="gradient-text">Explanation</span></h1>
        <p>Ask questions grounded in the saved ranking, weights, and stability evidence.</p>
      </div>
      <div className="chatbot-toolbar">
        <label className="chatbot-model-picker">
          <span className="chatbot-model-label">Free model</span>
          <select
            className="chatbot-model-select"
            value={selectedModel}
            onChange={(event) => {
              initializedRef.current = false;
              setSelectedModel(event.target.value);
            }}
            disabled={loading}
          >
            {EXPLAIN_MODELS.map((model) => (
              <option key={model.value} value={model.value}>
                {model.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      {/* Messages */}
      <div className="chat-messages" aria-live="polite">
        {messages.map((msg, i) => (
          <div key={i} className={`chat-bubble chat-bubble-${msg.role === 'assistant' ? 'ai' : 'user'}`}>
            <span className="chat-bubble-label">
              {msg.role === 'assistant' ? 'SmartPick AI' : 'You'}
            </span>
            <ReactMarkdown>{msg.content}</ReactMarkdown>
          </div>
        ))}
        {loading && (
          <div className="typing-indicator" role="status" aria-label="Assistant is responding">
            <div className="typing-indicator-bar" />
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="chat-input-bar">
        <input
          type="text"
          className="input-field"
          placeholder="Ask about the ranking results..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleSend()}
          disabled={loading}
          id="chat-input"
          aria-label="Explanation question"
        />
        <button
          className="btn btn-primary"
          onClick={handleSend}
          disabled={loading || !input.trim()}
          id="btn-send"
        >
          Send
        </button>
        <button className="btn btn-ghost" onClick={retry} disabled={!canRetry}>
          Retry
        </button>
      </div>
    </motion.div>
  );
}
