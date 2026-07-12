import React, { useState, useRef, useEffect } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import type { RootState, AppDispatch } from '../../store/store';
import { postChatInput } from '../../store/slices/interactionSlice';

interface ChatViewProps {
  loading: boolean;
}

export const ChatView: React.FC<ChatViewProps> = ({ loading }) => {
  const dispatch = useDispatch<AppDispatch>();
  const messages = useSelector((state: RootState) => state.interactions.messages);
  const [input, setInput] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    if (messagesEndRef.current) {
      const container = messagesEndRef.current.parentElement;
      if (container) {
        container.scrollTo({
          top: container.scrollHeight,
          behavior: 'smooth'
        });
      }
    }
  };

  const renderInlineMarkdown = (text: string) => {
    const parts = text.split('**');
    return parts.map((part, i) => i % 2 === 1 ? <strong key={i}>{part}</strong> : part);
  };

  const renderMarkdown = (text: string) => {
    const lines = text.split('\n');
    let inTable = false;
    let inCodeBlock = false;
    let codeContent: string[] = [];
    let tableHeaders: string[] = [];
    let tableRows: string[][] = [];
    const elements: React.ReactNode[] = [];

    const flushTable = (key: string | number) => {
      if (tableHeaders.length > 0 || tableRows.length > 0) {
        elements.push(
          <div key={`table-${key}`} className="markdown-table-wrapper" style={{ overflowX: 'auto', margin: '1rem 0' }}>
            <table className="markdown-table" style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.9rem' }}>
              {tableHeaders.length > 0 && (
                <thead>
                  <tr style={{ borderBottom: '2px solid #ddd', background: '#f5f5f5' }}>
                    {tableHeaders.map((h, i) => (
                      <th key={i} style={{ padding: '8px', textAlign: 'left', fontWeight: '600', border: '1px solid #ddd' }}>{h}</th>
                    ))}
                  </tr>
                </thead>
              )}
              <tbody>
                {tableRows.map((row, ri) => (
                  <tr key={ri} style={{ borderBottom: '1px solid #eee' }}>
                    {row.map((cell, ci) => (
                      <td key={ci} style={{ padding: '8px', border: '1px solid #ddd' }}>{renderInlineMarkdown(cell)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
        tableHeaders = [];
        tableRows = [];
      }
      inTable = false;
    };

    lines.forEach((line, idx) => {
      const trimmed = line.trim();

      // Monospace Code Block rendering
      if (trimmed.startsWith('```')) {
        if (inCodeBlock) {
          elements.push(
            <pre key={`code-${idx}`} style={{ background: '#f8f9fa', border: '1px solid #e9ecef', borderRadius: '6px', padding: '0.75rem', fontFamily: '"Fira Code", monospace, Courier', fontSize: '0.85rem', overflowX: 'auto', whiteSpace: 'pre', margin: '0.75rem 0', color: '#2b2b2b' }}>
              {codeContent.join('\n')}
            </pre>
          );
          codeContent = [];
          inCodeBlock = false;
        } else {
          inCodeBlock = true;
        }
        return;
      }

      if (inCodeBlock) {
        codeContent.push(line);
        return;
      }

      // Markdown Table rendering
      if (trimmed.startsWith('|') && trimmed.endsWith('|')) {
        inTable = true;
        const cols = trimmed.split('|').map(c => c.trim()).filter((_, i, arr) => i > 0 && i < arr.length - 1);
        if (trimmed.includes('---')) {
          return;
        }
        if (tableHeaders.length === 0 && tableRows.length === 0) {
          tableHeaders = cols;
        } else {
          tableRows.push(cols);
        }
        return;
      } else if (inTable) {
        flushTable(idx);
      }

      // Headers, Lists, Paragraphs rendering
      if (trimmed.startsWith('## ')) {
        elements.push(<h2 key={idx} style={{ marginTop: '1.5rem', marginBottom: '0.75rem', color: '#111827', borderBottom: '1px solid #e5e7eb', paddingBottom: '0.35rem', fontSize: '1.25rem', fontWeight: 600 }}>{renderInlineMarkdown(trimmed.substring(3))}</h2>);
      } else if (trimmed.startsWith('### ')) {
        elements.push(<h3 key={idx} style={{ marginTop: '1.25rem', marginBottom: '0.5rem', color: '#1f2937', fontSize: '1.1rem', fontWeight: 600 }}>{renderInlineMarkdown(trimmed.substring(4))}</h3>);
      } else if (trimmed.startsWith('#### ')) {
        elements.push(<h4 key={idx} style={{ marginTop: '1rem', marginBottom: '0.4rem', color: '#374151', fontSize: '0.975rem', fontWeight: 600 }}>{renderInlineMarkdown(trimmed.substring(5))}</h4>);
      } else if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
        elements.push(<li key={idx} style={{ marginLeft: '1.25rem', listStyleType: 'disc', margin: '0.35rem 0', color: '#4b5563' }}>{renderInlineMarkdown(trimmed.substring(2))}</li>);
      } else if (/^\d+\.\s/.test(trimmed)) {
        const dotIndex = trimmed.indexOf('.');
        elements.push(<li key={idx} style={{ marginLeft: '1.25rem', listStyleType: 'decimal', margin: '0.35rem 0', color: '#4b5563' }}>{renderInlineMarkdown(trimmed.substring(dotIndex + 1).trim())}</li>);
      } else if (trimmed.startsWith('==') || trimmed.startsWith('--')) {
        elements.push(<hr key={idx} style={{ border: 'none', borderTop: '1px dashed #d1d5db', margin: '1rem 0' }} />);
      } else if (trimmed) {
        elements.push(<p key={idx} style={{ margin: '0.65rem 0', lineHeight: '1.6', color: '#374151' }}>{renderInlineMarkdown(line)}</p>);
      } else {
        elements.push(<div key={idx} style={{ height: '0.5rem' }} />);
      }
    });

    if (inTable) {
      flushTable('end');
    }

    return <div>{elements}</div>;
  };

  const renderMessageText = (text: string) => {
    if (text.includes('Interaction Logged Successfully!') || text.includes('Interaction Updated Successfully!') || text.includes('CRM Dashboard Summary')) {
      const isLog = text.includes('Interaction Logged Successfully!');
      const isDash = text.includes('CRM Dashboard Summary');
      const parts = text.split(/\*\*Summary:\*\*|\*\*Key Insights:\*\*/g);
      
      const headerPart = parts[0] || '';
      const summaryPart = parts[1] || '';
      const insightsPart = parts[2] || '';
      
      const cleanHeader = headerPart.replace(/✅|✏️|📊|\*\*/g, '').trim();
      
      return (
        <div className="agent-structured-card">
          <div className={`agent-card-header ${isLog ? 'log-success' : isDash ? 'dash-info' : 'edit-success'}`}>
            <span className="card-header-icon">{isLog ? '✅' : isDash ? '📊' : '✏️'}</span>
            <span className="card-header-text">{cleanHeader}</span>
          </div>
          
          {summaryPart.trim() && (
            <div className="agent-card-section summary-section">
              <div className="section-title">📝 Summary</div>
              <p className="section-content">{summaryPart.trim()}</p>
            </div>
          )}
          
          {insightsPart.trim() && (
            <div className="agent-card-section insights-section">
              <div className="section-title">💡 Key Insights</div>
              <ul className="insights-list">
                {insightsPart.split('\n')
                  .map(line => line.replace(/^-\s*|\+\s*/, '').trim())
                  .filter(line => line.length > 0)
                  .map((item, idx) => (
                    <li key={idx}>
                      <span className="bullet-dot">•</span>
                      <span className="insight-item-text">{item}</span>
                    </li>
                  ))
                }
              </ul>
            </div>
          )}
        </div>
      );
    }
    
    // Default: Render using our full custom markdown parser
    return renderMarkdown(text);
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSend = async () => {
    if (!input.trim() || loading) return;
    
    const messageToSend = input.trim();
    setInput('');
    
    // Add user message locally
    dispatch({
      type: 'interactions/addChatMessage',
      payload: {
        id: Date.now().toString(),
        text: messageToSend,
        sender: 'user',
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      }
    });

    // Send to agent endpoint
    dispatch(postChatInput(messageToSend));
  };

  const handleKeyPress = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const fillQuickNote = (noteText: string) => {
    setInput(noteText);
  };

  return (
    <div className="chat-view-container">
      <div className="chat-header">
        <span className="assistant-icon">🤖</span>
        <div className="header-info">
          <h3>AI Assistant</h3>
          <p>Log Interaction details here via chat</p>
        </div>
      </div>

      <div className="chat-messages-box">
        {messages.map((msg) => (
          <div key={msg.id} className={`chat-bubble-row ${msg.sender}`}>
            <div className={`chat-bubble ${msg.sender} ${msg.type || ''}`}>
              <div className="bubble-text">{renderMessageText(msg.text)}</div>
              <div className="bubble-time">{msg.timestamp}</div>
            </div>
          </div>
        ))}
        {loading && (
          <div className="chat-bubble-row bot">
            <div className="chat-bubble bot typing">
              <span className="dot-pulse"></span>
              <span className="dot-pulse"></span>
              <span className="dot-pulse"></span>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <div className="chat-input-row">
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyPress}
          placeholder="Describe Interaction..."
          rows={2}
          disabled={loading}
        />
        <button 
          onClick={handleSend} 
          disabled={!input.trim() || loading} 
          className="btn-chat-log"
        >
          <span className="icon-a">A</span>
          <span className="btn-text">Log</span>
        </button>
      </div>

      <div className="chat-shortcuts">
        <div className="shortcut-title">💡 Try quick examples:</div>
        <div className="shortcut-buttons">
          <button 
            type="button" 
            onClick={() => fillQuickNote("Today I met with Dr. Sarah Johnson and discussed product oncology efficiency. The sentiment was positive, and I shared the oncology brochures. We scheduled a follow up in 2 weeks.")}
          >
            📝 Log meeting with Dr. Johnson
          </button>
          <button 
            type="button" 
            onClick={() => fillQuickNote("Phone call with Dr. Smith. Discussed CardioPlus side effects. He was skeptical about price. Action: send price documentation tomorrow.")}
          >
            📞 Phone call with Dr. Smith
          </button>
        </div>
      </div>
    </div>
  );
};
