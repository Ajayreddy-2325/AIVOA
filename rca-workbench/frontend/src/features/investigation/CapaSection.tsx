import { Badge, Button, Popover, Select, Text } from '@mantine/core';
import { useDispatch, useSelector } from 'react-redux';
import type { AppDispatch, RootState } from '../../app/store';
import { AIField, ItemProvenance } from '../../components/AIField';
import { addCapaItem, deleteItem, editItem } from './investigationSlice';
import { newHumanId } from './ids';

const effectivenessFields = [
  ['metric', 'Metric'], ['data_source', 'Data source'], ['target', 'Target'], ['window', 'Sample or window'],
  ['start_trigger', 'Start trigger'], ['failure_action', 'Failure action'],
] as const;

export function CapaSection({ locked }: { locked: boolean }) {
  const dispatch = useDispatch<AppDispatch>();
  const { analysis } = useSelector((state: RootState) => state.investigation);
  const items = analysis.capa ?? [];
  const causes = analysis.causes ?? [];

  return (
    <div className="section-stack">
      <div className="handoff-banner"><span className="handoff-icon">↗</span><div><b>Proposed CAPA · handoff</b><p>Actions are suggestions for review. Corrections contain this event; corrective and preventive actions need a defined effectiveness check. Execution remains in the CAPA system.</p></div><Button variant="default" size="xs" disabled title="Out of scope — handled by the CAPA system">Export to CAPA module</Button></div>
      <div className="section-intro"><p>Review action type, reason, linked cause, accountable role, due date, and effectiveness fields in the action table.</p><span>{items.length} proposals</span></div>
      <div className="capa-table-wrap">
        <table className="capa-table">
          <thead><tr><th>Action and rationale</th><th>Linked causes</th><th>Owner and due date</th><th>Effectiveness check · VOE</th><th>Status</th></tr></thead>
          <tbody>
            {items.map((item: any, index: number) => {
              const linkedCauses = causes.filter((cause: any) => (item.cause_ids ?? []).includes(cause.id));
              const hasCheck = item.type !== 'correction';
              return <tr id={`capa-${item.id}`} key={item.id}>
                <td className="capa-action-cell">
                  <div className="capa-row-heading"><span className="eyebrow">PROPOSAL {index + 1}</span><ItemProvenance item={item} /><Button size="xs" variant="subtle" color="red" disabled={locked} onClick={() => dispatch(deleteItem(item.id))}>Delete</Button></div>
                  <Select aria-label={`Proposal ${index + 1} type`} value={item.type ?? 'corrective'} data={['correction', 'corrective', 'preventive']} disabled={locked} onChange={(value) => value && dispatch(editItem({ id: item.id, field: 'type', value }))} size="xs" />
                  <AIField label="Action description" value={item.description} provenance={item} aiValue={item.ai_value?.description} multiline disabled={locked} onChange={(value) => dispatch(editItem({ id: item.id, field: 'description', value }))} />
                  <div className="rationale-row"><AIField label="Rationale" value={item.rationale} provenance={item} aiValue={item.ai_value?.rationale} multiline disabled={locked} onChange={(value) => dispatch(editItem({ id: item.id, field: 'rationale', value }))} />
                    <Popover width={250} position="bottom" withArrow shadow="md"><Popover.Target><Button size="xs" variant="subtle" aria-label={`CAPA type guidance for proposal ${index + 1}`}>Why this type?</Button></Popover.Target><Popover.Dropdown><Text size="xs">Correction contains or fixes this instance. Corrective action removes a cause of this event. Preventive action addresses a potential similar event elsewhere.</Text></Popover.Dropdown></Popover>
                  </div>
                </td>
                <td><div className="capa-cause-links">{linkedCauses.length ? linkedCauses.map((cause: any) => <Badge key={cause.id} variant="light" color="gray" title={cause.statement}>{cause.category}: {cause.statement}</Badge>) : <Text size="xs" c="dimmed">No linked cause</Text>}</div></td>
                <td><div className="capa-owner-fields">
                  <AIField label="Owner role" value={item.owner} provenance={item} aiValue={item.ai_value?.owner} disabled={locked} onChange={(value) => dispatch(editItem({ id: item.id, field: 'owner', value }))} />
                  <AIField label="Due date" value={item.due_date} provenance={item} aiValue={item.ai_value?.due_date} inputType="date" disabled={locked} onChange={(value) => dispatch(editItem({ id: item.id, field: 'due_date', value }))} />
                  {item.due_window && <Text size="xs" c="dimmed">AI due window: {item.due_window}</Text>}
                </div></td>
                <td>{hasCheck ? <div className="capa-effectiveness-grid">{effectivenessFields.map(([field, label]) => <AIField key={field} label={label} value={item.effectiveness?.[field]} provenance={item} aiValue={item.ai_value?.effectiveness?.[field]} multiline={['data_source', 'failure_action'].includes(field)} disabled={locked} onChange={(value) => dispatch(editItem({ id: item.id, field: `effectiveness.${field}`, value }))} />)}</div> : <Badge variant="outline" color="gray">Not required for correction</Badge>}</td>
                <td><Select aria-label={`Proposal ${index + 1} status`} value={item.status ?? 'open'} data={['open', 'in-progress', 'done']} disabled={locked} onChange={(value) => value && dispatch(editItem({ id: item.id, field: 'status', value }))} size="xs" /></td>
              </tr>;
            })}
          </tbody>
        </table>
        {!items.length && <div className="empty-inline">CAPA proposals will appear after the investigation.</div>}
      </div>
      <Button className="add-capa-button" variant="default" size="xs" disabled={locked} onClick={() => dispatch(addCapaItem({ id: newHumanId() }))}>+ Add CAPA proposal</Button>
    </div>
  );
}
