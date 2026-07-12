import { createSlice, createAsyncThunk } from '@reduxjs/toolkit';
import type { PayloadAction } from '@reduxjs/toolkit';
import axios from 'axios';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export interface Interaction {
  id?: number;
  hcp_id: string;
  hcp_name: string;
  hcp_email?: string;
  hcp_phone?: string;
  hcp_specialty?: string;
  interaction_type: 'meeting' | 'phone_call' | 'email' | 'other';
  notes: string;
  summary?: string;
  sentiment_score?: number;
  key_insights?: string[];
  action_items?: string[];
  product_discussed?: string[];
  location?: string;
  created_at?: string;
  updated_at?: string;
  

  date?: string;
  time?: string;
  attendees?: string;
  topics_discussed?: string;
  materials_shared?: string[];
  samples_distributed?: string[];
  sentiment?: 'positive' | 'neutral' | 'negative';
  outcomes?: string;
  follow_up_actions?: string;
  ai_suggested_followups?: string[];
}

export interface ChatMessage {
  id: string;
  text: string;
  sender: 'user' | 'bot';
  timestamp: string;
  type?: 'info' | 'success' | 'error';
}

interface InteractionState {
  interactions: Interaction[];
  formData: {
    hcp_id: string;
    hcp_name: string;
    hcp_email: string;
    hcp_phone: string;
    hcp_specialty: string;
    interaction_type: 'meeting' | 'phone_call' | 'email' | 'other';
    date: string;
    time: string;
    attendees: string;
    topics_discussed: string;
    materials_shared: string[];
    samples_distributed: string[];
    sentiment: 'positive' | 'neutral' | 'negative';
    outcomes: string;
    follow_up_actions: string;
    ai_suggested_followups: string[];
    location: string;
  };
  messages: ChatMessage[];
  loading: boolean;
  error: string | null;
}

const initialFormData = {
  hcp_id: '',
  hcp_name: '',
  hcp_email: '',
  hcp_phone: '',
  hcp_specialty: '',
  interaction_type: 'meeting' as const,
  date: new Date().toISOString().split('T')[0],
  time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false }),
  attendees: '',
  topics_discussed: '',
  materials_shared: [] as string[],
  samples_distributed: [] as string[],
  sentiment: 'neutral' as const,
  outcomes: '',
  follow_up_actions: '',
  ai_suggested_followups: [] as string[],
  location: '',
};

const initialState: InteractionState = {
  interactions: [],
  formData: { ...initialFormData },
  messages: [
    {
      id: '1',
      text: "Hello! I'm your AI assistant for logging HCP interactions. How can I help you today? You can describe your interaction in natural language (e.g. 'Met Dr. Smith, discussed Prodo-X efficacy, positive sentiment, shared brochure'), and I'll fill out the form for you.",
      sender: 'bot',
      timestamp: new Date().toLocaleTimeString(),
      type: 'info',
    },
  ],
  loading: false,
  error: null,
};


export const fetchInteractions = createAsyncThunk(
  'interactions/fetchAll',
  async () => {
    const response = await axios.get(`${API_URL}/api/interactions`);
    return response.data;
  }
);

export const logInteraction = createAsyncThunk(
  'interactions/log',
  async (interaction: Partial<Interaction>) => {

    const payload = {
      hcp_id: interaction.hcp_id || 'HCP_GEN',
      hcp_name: interaction.hcp_name || 'Dr. Unknown',
      hcp_email: interaction.hcp_email || '',
      hcp_phone: interaction.hcp_phone || '',
      hcp_specialty: interaction.hcp_specialty || '',
      interaction_type: interaction.interaction_type || 'meeting',
      notes: interaction.notes || interaction.topics_discussed || 'No notes provided.',
      location: interaction.location || '',
      duration_minutes: 30,
      summary: interaction.summary || '',
      sentiment_score: interaction.sentiment === 'positive' ? 0.8 : interaction.sentiment === 'negative' ? -0.5 : 0.0,
      key_insights: interaction.materials_shared || [],
      action_items: interaction.samples_distributed || [],
      product_discussed: interaction.product_discussed || [],
    };
    const response = await axios.post(`${API_URL}/api/interactions/log`, payload);
    return response.data;
  }
);

export const postChatInput = createAsyncThunk(
  'interactions/chat',
  async (message: string) => {
    const response = await axios.post(`${API_URL}/api/interactions/chat`, { message });
    return response.data;
  }
);

const interactionSlice = createSlice({
  name: 'interactions',
  initialState,
  reducers: {
    updateFormField: (state, action: PayloadAction<{ field: string; value: any }>) => {
      const { field, value } = action.payload;
      state.formData = {
        ...state.formData,
        [field]: value,
      };
    },
    resetForm: (state) => {
      state.formData = { ...initialFormData };
    },
    addChatMessage: (state, action: PayloadAction<ChatMessage>) => {
      state.messages.push(action.payload);
    },
    clearMessages: (state) => {
      state.messages = [];
    },
  },
  extraReducers: (builder) => {
    builder

    .addCase(fetchInteractions.pending, (state) => {
        state.loading = true;
      })
      .addCase(fetchInteractions.fulfilled, (state, action) => {
        state.loading = false;
        state.interactions = action.payload;
      })
      .addCase(fetchInteractions.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || 'Failed to fetch interactions';
      })

      .addCase(logInteraction.pending, (state) => {
        state.loading = true;
      })
      .addCase(logInteraction.fulfilled, (state, action) => {
        state.loading = false;
        state.interactions.unshift(action.payload);
        state.formData = { ...initialFormData };
      })
      .addCase(logInteraction.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || 'Failed to log interaction';
      })

      .addCase(postChatInput.pending, (state) => {
        state.loading = true;
      })
      .addCase(postChatInput.fulfilled, (state, action) => {
        state.loading = false;
        const { reply, interaction } = action.payload;
        

        state.messages.push({
          id: Date.now().toString(),
          text: reply,
          sender: 'bot',
          timestamp: new Date().toLocaleTimeString(),
          type: 'success',
        });
        

        if (interaction) {
          if (interaction.hcp_name) state.formData.hcp_name = interaction.hcp_name;
          if (interaction.hcp_id) state.formData.hcp_id = interaction.hcp_id;
          if (interaction.hcp_specialty) state.formData.hcp_specialty = interaction.hcp_specialty;
          if (interaction.interaction_type) {
            const typeLower = interaction.interaction_type.toLowerCase();
            if (['meeting', 'phone_call', 'email', 'other'].includes(typeLower)) {
              state.formData.interaction_type = typeLower;
            }
          }
          if (interaction.notes) state.formData.topics_discussed = interaction.notes;
          if (interaction.location) state.formData.location = interaction.location;
          

          if (interaction.sentiment_score !== undefined) {
            const score = interaction.sentiment_score;
            if (score > 0.2) state.formData.sentiment = 'positive';
            else if (score < -0.2) state.formData.sentiment = 'negative';
            else state.formData.sentiment = 'neutral';
          }
          

          if (interaction.key_insights) {
            state.formData.materials_shared = interaction.key_insights;
          }
          if (interaction.action_items) {
            state.formData.ai_suggested_followups = interaction.action_items.map(
              (item: string) => `+ ${item}`
            );
          }
          

          if (interaction.attendees) state.formData.attendees = interaction.attendees;
          if (interaction.samples_distributed) state.formData.samples_distributed = interaction.samples_distributed;
          if (interaction.outcomes) state.formData.outcomes = interaction.outcomes;
          if (interaction.follow_up_actions) state.formData.follow_up_actions = interaction.follow_up_actions;


          if (interaction.id) {
            const index = state.interactions.findIndex(item => item.id === interaction.id);
            if (index !== -1) {
              state.interactions[index] = {
                ...state.interactions[index],
                ...interaction
              };
            }
          }
        }
      })
      .addCase(postChatInput.rejected, (state, _action) => {
        state.loading = false;
        state.messages.push({
          id: Date.now().toString(),
          text: "I'm sorry, I encountered an error trying to process that interaction details. Please check the network connection or fill the form details directly.",
          sender: 'bot',
          timestamp: new Date().toLocaleTimeString(),
          type: 'error',
        });
      });
  },
});

export const { updateFormField, resetForm, addChatMessage, clearMessages } = interactionSlice.actions;
export default interactionSlice.reducer;
