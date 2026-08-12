// Global error boundary (TASK-4.7) — catches render errors app-wide without a
// full white-screen crash. Must be a class component; React has no hook equivalent.
"use client";

import { Component, type ErrorInfo, type ReactNode } from "react";
import { Button } from "../ui/Button";

export interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  error: Error | null;
  resetKey: number;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { error: null, resetKey: 0 };

  static getDerivedStateFromError(error: Error): Partial<ErrorBoundaryState> {
    return { error };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo): void {
    console.error("Unhandled render error caught by ErrorBoundary:", error, errorInfo);
  }

  private handleReset = (): void => {
    this.setState((prev) => ({ error: null, resetKey: prev.resetKey + 1 }));
  };

  render(): ReactNode {
    if (this.state.error) {
      return (
        <div
          className="flex flex-col items-start gap-sm mt-md first:mt-0 w-full p-md border border-danger rounded-md bg-[color-mix(in_srgb,var(--color-danger)_6%,var(--color-canvas))] text-danger"
          role="alert"
        >
          <span>Something went wrong. Please try again.</span>
          <Button variant="secondary" size="sm" onClick={this.handleReset}>
            Try again
          </Button>
        </div>
      );
    }

    return <div key={this.state.resetKey}>{this.props.children}</div>;
  }
}
