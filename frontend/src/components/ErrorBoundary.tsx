import { Component } from 'react';
import type { ErrorInfo, ReactNode } from 'react';

export default class ErrorBoundary extends Component<
  { children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Route rendering failed', error, info);
  }

  render() {
    if (this.state.failed) {
      return (
        <div className="page-header" role="alert">
          <h1>Something went wrong</h1>
          <p>The page could not be rendered. Reload the page or return home.</p>
          <button className="btn btn-primary" onClick={() => window.location.assign('/')}>
            Return Home
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
