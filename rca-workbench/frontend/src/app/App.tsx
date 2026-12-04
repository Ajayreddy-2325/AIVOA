import { useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import type { AppDispatch, RootState } from './store';
import { WorkbenchPage } from '../pages/WorkbenchPage';
import { ListPage } from '../pages/ListPage';
import { clearRun } from '../features/ai/aiRunSlice';
import { loadSaved, resetInvestigation } from '../features/investigation/investigationSlice';
import type { SavedInvestigation } from '../api/client';

export function App() {
  const dispatch = useDispatch<AppDispatch>();
  const { actorName, actorRole } = useSelector((state: RootState) => state.session);
  const [page, setPage] = useState<'workbench' | 'list'>('workbench');
  const actor = { actorName, actorRole };

  if (page === 'list') return <ListPage actor={actor} onBack={() => setPage('workbench')} onNew={() => {
    dispatch(resetInvestigation());
    dispatch(clearRun());
    setPage('workbench');
  }} onOpen={(record: SavedInvestigation) => {
    dispatch(loadSaved(record));
    dispatch(clearRun());
    setPage('workbench');
  }} />;
  return <WorkbenchPage onOpenList={() => setPage('list')} />;
}
