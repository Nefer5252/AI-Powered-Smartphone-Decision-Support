import { useCallback, useEffect, useRef, useState } from 'react';
import type { ChatMessage, ChatResponse } from '../types';

interface SendOptions {
  showUser?: boolean;
}

interface UseConversationOptions {
  initialMessages?: ChatMessage[];
  onSend: (question: string, history: ChatMessage[]) => Promise<ChatResponse>;
  errorMessage: string;
}

export function useConversation({
  initialMessages = [],
  onSend,
  errorMessage,
}: UseConversationOptions) {
  const [messages, setMessages] = useState<ChatMessage[]>(initialMessages);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [lastQuestion, setLastQuestion] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const send = useCallback(async (question: string, options: SendOptions = {}) => {
    const trimmed = question.trim();
    if (!trimmed || loading) return;
    const history = messages.map(({ role, content }) => ({ role, content }));
    const showUser = options.showUser ?? true;
    if (showUser) {
      setMessages((current) => [...current, { role: 'user', content: trimmed }]);
    }
    setInput('');
    setLoading(true);
    setLastQuestion(trimmed);
    try {
      const response = await onSend(trimmed, history);
      setMessages((current) => [
        ...current,
        {
          role: 'assistant',
          content: response.answer,
          model_used: response.fallback ? undefined : response.model_used,
        },
      ]);
    } catch {
      setMessages((current) => [
        ...current,
        { role: 'assistant', content: errorMessage },
      ]);
    } finally {
      setLoading(false);
    }
  }, [errorMessage, loading, messages, onSend]);

  const retry = useCallback(() => {
    if (lastQuestion) void send(lastQuestion);
  }, [lastQuestion, send]);

  return {
    messages,
    setMessages,
    input,
    setInput,
    loading,
    send,
    retry,
    canRetry: Boolean(lastQuestion) && !loading,
    bottomRef,
  };
}
