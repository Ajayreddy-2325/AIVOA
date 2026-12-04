import { createSlice, type PayloadAction } from '@reduxjs/toolkit';

export type ActorRole = 'Investigator' | 'QA Reviewer';

interface SessionState {
  actorName: string;
  actorRole: ActorRole;
}

const initialState: SessionState = {
  actorName: 'Alex Morgan',
  actorRole: 'Investigator',
};

const sessionSlice = createSlice({
  name: 'session',
  initialState,
  reducers: {
    setActorRole(state, action: PayloadAction<ActorRole>) {
      state.actorRole = action.payload;
    },
    setActorName(state, action: PayloadAction<string>) {
      state.actorName = action.payload;
    },
  },
});

export const { setActorRole, setActorName } = sessionSlice.actions;
export default sessionSlice.reducer;
