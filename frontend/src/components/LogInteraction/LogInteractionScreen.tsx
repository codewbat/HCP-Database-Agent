import React, { useEffect } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import type { RootState, AppDispatch } from '../../store/store';
import { FormView } from './FormView';
import { ChatView } from './ChatView';
import { InteractionList } from './InteractionList';
import { fetchInteractions, logInteraction } from '../../store/slices/interactionSlice';
import './LogInteractionScreen.css';

export const LogInteractionScreen: React.FC = () => {
  const dispatch = useDispatch<AppDispatch>();
  const { loading, error, interactions, formData } = useSelector((state: RootState) => state.interactions);

  useEffect(() => {
    dispatch(fetchInteractions());
  }, [dispatch]);

  const handleFormSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    dispatch(logInteraction(formData));
  };

  return (
    <div className="log-interaction-screen">
      <div className="screen-header">
        <div className="brand-title">AIVOA CRM</div>
        <div className="brand-subtitle">AI-First Healthcare Professional Interaction Management</div>
      </div>

      <div className="dashboard-grid">
        {/* Left Side: Structured Form */}
        <div className="dashboard-column form-column">
          <div className="column-card">
            <h2 className="main-title">Log HCP Interaction</h2>
            <FormView onSubmit={handleFormSubmit} loading={loading} />
          </div>
        </div>

        {/* Right Side: Chat Assistant + Recent Logs */}
        <div className="dashboard-column chat-column" style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
          <div className="column-card" style={{ padding: 0 }}>
            <ChatView loading={loading} />
          </div>
          <div className="column-card" style={{ maxHeight: '450px', overflowY: 'auto' }}>
            <InteractionList interactions={interactions} />
          </div>
        </div>
      </div>

      {error && (
        <div className="floating-error">
          <span>⚠️ {error}</span>
        </div>
      )}
    </div>
  );
};
