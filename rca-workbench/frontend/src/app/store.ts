import { configureStore } from '@reduxjs/toolkit';
import sessionReducer from '../features/session/sessionSlice';
import investigationReducer from '../features/investigation/investigationSlice';
import aiRunReducer from '../features/ai/aiRunSlice';

export const store = configureStore({
  reducer: {
    session: sessionReducer,
    investigation: investigationReducer,
    aiRun: aiRunReducer,
  },
});

export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;
