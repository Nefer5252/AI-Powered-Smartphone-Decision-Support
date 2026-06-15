import api, { getApiErrorMessage, getWebSocketUrl } from './client';
import { expect, test } from 'vitest';

test('uses relative API configuration by default', () => {
  expect(api.defaults.baseURL).toBe('');
});

test('derives websocket protocol from the browser origin', () => {
  expect(getWebSocketUrl('/ws/detect')).toBe('ws://localhost:3000/ws/detect');
});

test('normalizes API error detail for user-facing states', () => {
  expect(getApiErrorMessage({
    isAxiosError: true,
    response: { data: { detail: 'Catalog is unavailable.' } },
  }, 'Fallback')).toBe('Catalog is unavailable.');
});
