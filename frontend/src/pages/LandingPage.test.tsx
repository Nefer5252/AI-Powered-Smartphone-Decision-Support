import { render, screen } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import LandingPage from './LandingPage';
import { expect, test } from 'vitest';

test('renders the landing route', () => {
  render(
    <BrowserRouter>
      <LandingPage />
    </BrowserRouter>,
  );
  expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument();
});
