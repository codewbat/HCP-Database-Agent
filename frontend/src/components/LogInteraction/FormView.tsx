import React, { useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import type { RootState } from '../../store/store';
import { updateFormField } from '../../store/slices/interactionSlice';

interface FormViewProps {
  onSubmit: (e: React.FormEvent) => void;
  loading: boolean;
}

export const FormView: React.FC<FormViewProps> = ({ onSubmit, loading }) => {
  const dispatch = useDispatch();
  const formData = useSelector((state: RootState) => state.interactions.formData);

  const [newMaterial, setNewMaterial] = useState('');
  const [newSample, setNewSample] = useState('');

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    dispatch(updateFormField({ field: e.target.name, value: e.target.value }));
  };

  const handleSentimentChange = (sentiment: 'positive' | 'neutral' | 'negative') => {
    dispatch(updateFormField({ field: 'sentiment', value: sentiment }));
  };

  const addMaterial = () => {
    if (newMaterial.trim()) {
      const updated = [...formData.materials_shared, newMaterial.trim()];
      dispatch(updateFormField({ field: 'materials_shared', value: updated }));
      setNewMaterial('');
    }
  };

  const removeMaterial = (index: number) => {
    const updated = formData.materials_shared.filter((_, i) => i !== index);
    dispatch(updateFormField({ field: 'materials_shared', value: updated }));
  };

  const addSample = () => {
    if (newSample.trim()) {
      const updated = [...formData.samples_distributed, newSample.trim()];
      dispatch(updateFormField({ field: 'samples_distributed', value: updated }));
      setNewSample('');
    }
  };

  const removeSample = (index: number) => {
    const updated = formData.samples_distributed.filter((_, i) => i !== index);
    dispatch(updateFormField({ field: 'samples_distributed', value: updated }));
  };

  const applySuggestedFollowUp = (suggestion: string) => {
    // Append to follow-up actions
    const currentActions = formData.follow_up_actions;
    const cleanSuggestion = suggestion.replace(/^\+\s*/, '');
    const newActions = currentActions 
      ? `${currentActions}\n- ${cleanSuggestion}` 
      : `- ${cleanSuggestion}`;
    dispatch(updateFormField({ field: 'follow_up_actions', value: newActions }));
  };

  return (
    <form onSubmit={onSubmit} className="form-view">
      <div className="section-title">Interaction Details</div>
      
      <div className="form-grid-2">
        <div className="form-group">
          <label htmlFor="hcp_name">HCP Name</label>
          <input
            type="text"
            id="hcp_name"
            name="hcp_name"
            value={formData.hcp_name}
            onChange={handleChange}
            placeholder="Search or select HCP..."
            required
          />
        </div>

        <div className="form-group">
          <label htmlFor="interaction_type">Interaction Type</label>
          <select
            id="interaction_type"
            name="interaction_type"
            value={formData.interaction_type}
            onChange={handleChange}
          >
            <option value="meeting">Meeting</option>
            <option value="phone_call">Phone Call</option>
            <option value="email">Email</option>
            <option value="other">Other</option>
          </select>
        </div>
      </div>

      <div className="form-grid-2">
        <div className="form-group">
          <label htmlFor="date">Date</label>
          <input
            type="date"
            id="date"
            name="date"
            value={formData.date}
            onChange={handleChange}
            required
          />
        </div>

        <div className="form-group">
          <label htmlFor="time">Time</label>
          <input
            type="time"
            id="time"
            name="time"
            value={formData.time}
            onChange={handleChange}
            required
          />
        </div>
      </div>

      <div className="form-group">
        <label htmlFor="attendees">Attendees</label>
        <input
          type="text"
          id="attendees"
          name="attendees"
          value={formData.attendees}
          onChange={handleChange}
          placeholder="Enter names or search..."
        />
      </div>

      <div className="form-group">
        <label htmlFor="topics_discussed">Topics Discussed</label>
        <textarea
          id="topics_discussed"
          name="topics_discussed"
          value={formData.topics_discussed}
          onChange={handleChange}
          rows={3}
          placeholder="Enter key discussion points..."
          required
        />
      </div>

      <div className="voice-note-section">
        <button type="button" className="btn-voice-note">
          🎙️ Summarize from Voice Note (Requires Consent)
        </button>
      </div>

      <div className="sub-section-title">Materials Shared / Samples Distributed</div>
      
      {/* Materials Shared */}
      <div className="form-group">
        <label>Materials Shared</label>
        <div className="tags-input-container">
          <input
            type="text"
            value={newMaterial}
            onChange={(e) => setNewMaterial(e.target.value)}
            placeholder="Add material name..."
            onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), addMaterial())}
          />
          <button type="button" onClick={addMaterial} className="btn-search-add">
            🔍 Search/Add
          </button>
        </div>
        <div className="tags-list">
          {formData.materials_shared.map((item, idx) => (
            <span key={idx} className="tag-chip">
              {item} <button type="button" onClick={() => removeMaterial(idx)}>&times;</button>
            </span>
          ))}
          {formData.materials_shared.length === 0 && <span className="no-tags">No materials added.</span>}
        </div>
      </div>

      {/* Samples Distributed */}
      <div className="form-group">
        <label>Samples Distributed</label>
        <div className="tags-input-container">
          <input
            type="text"
            value={newSample}
            onChange={(e) => setNewSample(e.target.value)}
            placeholder="Add sample name..."
            onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), addSample())}
          />
          <button type="button" onClick={addSample} className="btn-add-sample">
            + Add Sample
          </button>
        </div>
        <div className="tags-list">
          {formData.samples_distributed.map((item, idx) => (
            <span key={idx} className="tag-chip">
              {item} <button type="button" onClick={() => removeSample(idx)}>&times;</button>
            </span>
          ))}
          {formData.samples_distributed.length === 0 && <span className="no-tags">No samples added.</span>}
        </div>
      </div>

      {/* Sentiment */}
      <div className="form-group">
        <label>Observed/Inferred HCP Sentiment</label>
        <div className="sentiment-radio-group">
          <label className={`sentiment-label ${formData.sentiment === 'positive' ? 'selected' : ''}`}>
            <input
              type="radio"
              name="sentiment"
              checked={formData.sentiment === 'positive'}
              onChange={() => handleSentimentChange('positive')}
            />
            😄 Positive
          </label>
          <label className={`sentiment-label ${formData.sentiment === 'neutral' ? 'selected' : ''}`}>
            <input
              type="radio"
              name="sentiment"
              checked={formData.sentiment === 'neutral'}
              onChange={() => handleSentimentChange('neutral')}
            />
            😐 Neutral
          </label>
          <label className={`sentiment-label ${formData.sentiment === 'negative' ? 'selected' : ''}`}>
            <input
              type="radio"
              name="sentiment"
              checked={formData.sentiment === 'negative'}
              onChange={() => handleSentimentChange('negative')}
            />
            😞 Negative
          </label>
        </div>
      </div>

      <div className="form-group">
        <label htmlFor="outcomes">Outcomes</label>
        <textarea
          id="outcomes"
          name="outcomes"
          value={formData.outcomes}
          onChange={handleChange}
          rows={2}
          placeholder="Key outcomes or agreements..."
        />
      </div>

      <div className="form-group">
        <label htmlFor="follow_up_actions">Follow-up Actions</label>
        <textarea
          id="follow_up_actions"
          name="follow_up_actions"
          value={formData.follow_up_actions}
          onChange={handleChange}
          rows={2}
          placeholder="Enter next steps or tasks..."
        />
      </div>

      {/* AI Suggested Follow ups */}
      {formData.ai_suggested_followups && formData.ai_suggested_followups.length > 0 && (
        <div className="ai-suggested-followups">
          <div className="suggested-title">AI Suggested Follow-ups:</div>
          <div className="suggestions-list">
            {formData.ai_suggested_followups.map((suggestion, index) => (
              <div 
                key={index} 
                className="suggestion-item" 
                onClick={() => applySuggestedFollowUp(suggestion)}
                title="Click to add to Follow-up Actions"
              >
                + {suggestion.replace(/^\+\s*/, '')}
              </div>
            ))}
          </div>
        </div>
      )}

      <button type="submit" disabled={loading} className="btn-submit-interaction">
        {loading ? 'Saving...' : 'Log HCP Interaction'}
      </button>
    </form>
  );
};
