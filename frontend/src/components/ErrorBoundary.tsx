import { Component, type ErrorInfo, type ReactNode } from "react";
import { logger } from "../utils/logger";
import { Notice } from "./ui";

interface Props {
  children: ReactNode;
}

/** Keeps the navigation usable when a page crashes or its code cannot be loaded. */
export class ErrorBoundary extends Component<Props, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    logger.error("Page crashed", { error: error.message, component: info.componentStack?.trim().split("\n")[0] });
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <Notice title="This page stopped working">
        <button type="button" className="button" onClick={() => window.location.reload()}>
          Reload
        </button>
      </Notice>
    );
  }
}
