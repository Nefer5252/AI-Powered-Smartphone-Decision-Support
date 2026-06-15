import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { expect, test, vi } from 'vitest';
import { useConversation } from './useConversation';
import type { ChatResponse } from '../types';

function Harness({
  onSend,
}: {
  onSend: (question: string) => Promise<ChatResponse>;
}) {
  const conversation = useConversation({
    onSend: (question) => onSend(question),
    errorMessage: 'controlled error',
  });
  return (
    <div>
      <input
        aria-label="message"
        value={conversation.input}
        onChange={(event) => conversation.setInput(event.target.value)}
      />
      <button onClick={() => void conversation.send(conversation.input)}>Send</button>
      {conversation.messages.map((message, index) => (
        <p key={index}>
          {message.content}:{message.model_used || 'no-model'}
        </p>
      ))}
    </div>
  );
}

test('stores successful answer and model metadata', async () => {
  const onSend = vi.fn().mockResolvedValue({
    answer: 'answer',
    model_used: 'openrouter/free',
    provider: 'openrouter',
    fallback: false,
    latency_ms: 1,
    evidence_available: ['catalog'],
  });
  render(<Harness onSend={onSend} />);
  fireEvent.change(screen.getByLabelText('message'), { target: { value: 'question' } });
  fireEvent.click(screen.getByRole('button', { name: 'Send' }));
  await screen.findByText('answer:openrouter/free');
  expect(onSend).toHaveBeenCalledWith('question');
});

test('labels fallback answers without a provider model', async () => {
  const onSend = vi.fn().mockResolvedValue({
    answer: 'fallback answer',
    model_used: 'template_fallback',
    provider: 'local',
    fallback: true,
    latency_ms: 1,
    evidence_available: ['catalog'],
  });
  render(<Harness onSend={onSend} />);
  fireEvent.change(screen.getByLabelText('message'), { target: { value: 'question' } });
  fireEvent.click(screen.getByRole('button', { name: 'Send' }));
  await screen.findByText('fallback answer:no-model');
});

test('converts request errors into a controlled message', async () => {
  const onSend = vi.fn().mockRejectedValue(new Error('offline'));
  render(<Harness onSend={onSend} />);
  fireEvent.change(screen.getByLabelText('message'), { target: { value: 'question' } });
  fireEvent.click(screen.getByRole('button', { name: 'Send' }));
  await waitFor(() => expect(screen.getByText('controlled error:no-model')).toBeInTheDocument());
});
