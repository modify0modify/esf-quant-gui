import { Component } from 'react'
import type { ReactNode, ErrorInfo } from 'react'

interface Props {
  children: ReactNode
  page: string
}

interface State {
  hasError: boolean
  error: Error | null
}

export default class ErrorBoundary extends Component<Props, State> {
  state: State = {
    hasError: false,
    error: null,
  }

  static getDerivedStateFromError(error: Error): State {
    return {
      hasError: true,
      error,
    }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error(
      `[ESF Quant] Page rendering failure: ${this.props.page}`,
      error,
      info.componentStack
    )
  }

  reset = () => {
    this.setState({
      hasError: false,
      error: null,
    })
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="view">
          <section className="panel">
            <div className="panel__body">
              <div className="empty">
                <h4>Unable to load this section</h4>

                <p>
                  An unexpected error occurred in the{' '}
                  {this.props.page} workspace.
                  Other workspaces remain available.
                </p>

                <pre style={{
                  whiteSpace: 'pre-wrap',
                  overflowWrap: 'anywhere',
                  marginTop: 16,
                  fontSize: 12,
                  color: 'var(--ink-2)',
                }}>
                  {this.state.error?.message}
                </pre>

                <button
                  className="btn btn--primary"
                  onClick={this.reset}
                  style={{ marginTop: 16 }}
                >
                  Retry section
                </button>
              </div>
            </div>
          </section>
        </div>
      )
    }

    return this.props.children
  }
}
