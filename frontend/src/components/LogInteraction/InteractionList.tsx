import React from 'react';
import type { Interaction } from '../../store/slices/interactionSlice';

interface InteractionListProps {
  interactions: Interaction[];
}

export const InteractionList: React.FC<InteractionListProps> = ({ interactions }) => {
  return (
    <div className="interaction-list-container">
      <div className="list-title">Recently Logged Interactions</div>
      {interactions.length === 0 ? (
        <div className="empty-state">No interactions logged yet. Use the form or chat on the right to start!</div>
      ) : (
        <div className="interactions-grid">
          {interactions.map((item) => {
            const dateStr = item.created_at 
              ? new Date(item.created_at).toLocaleDateString()
              : new Date().toLocaleDateString();

            const sentimentColor = item.sentiment_score !== undefined
              ? item.sentiment_score > 0.2 ? '#10b981' : item.sentiment_score < -0.2 ? '#ef4444' : '#6b7280'
              : '#6b7280';
              
            const sentimentEmoji = item.sentiment_score !== undefined
              ? item.sentiment_score > 0.2 ? '😄' : item.sentiment_score < -0.2 ? '😞' : '😐'
              : '😐';

            return (
              <div key={item.id} className="interaction-card">
                <div className="card-header">
                  <div className="hcp-info">
                    <span className="card-hcp-name">{item.hcp_name}</span>
                    <span className="card-hcp-specialty">{item.hcp_specialty || 'General'}</span>
                  </div>
                  <span className="interaction-type-badge">{item.interaction_type}</span>
                </div>

                <div className="card-body">
                  <div className="card-summary">
                    <strong>Summary: </strong> {item.summary || item.notes}
                  </div>
                  
                  {item.key_insights && item.key_insights.length > 0 && (
                    <div className="card-insights">
                      <strong>Insights: </strong>
                      <div className="insight-tags">
                        {item.key_insights.map((insight, idx) => (
                          <span key={idx} className="insight-tag">{insight}</span>
                        ))}
                      </div>
                    </div>
                  )}

                  {item.action_items && item.action_items.length > 0 && (
                    <div className="card-actions">
                      <strong>Action Items: </strong>
                      <ul className="action-items-list">
                        {item.action_items.map((action, idx) => (
                          <li key={idx}>{action}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>

                <div className="card-footer">
                  <span className="card-date">Logged on: {dateStr}</span>
                  <span className="card-sentiment" style={{ color: sentimentColor }}>
                    Sentiment: {sentimentEmoji} ({item.sentiment_score})
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
