import { useEffect, useRef, useState } from 'react';
import { ArrowRight, Check, Circle, Clock3, Plus, RefreshCw, Undo2, X } from 'lucide-react';
import { authHeaders } from '../lib/api';
import './FridayPlanner.css';

type Plan = {
  day: string;
  spent: string;
  tasks: { id: number; title: string; due: string | null; done: boolean }[];
  reminders: { id: number; text: string; time: string; repeat: string | null }[];
  habits: { name: string; done: boolean }[];
};
type Change =
  | { action: 'add'; title: string; due: string }
  | { action: 'move'; id: number; due: string }
  | { action: 'complete' | 'reopen'; id: number }
  | { action: 'habit'; title: string };

const dateLabel = (day: string) =>
  new Date(day + 'T12:00:00').toLocaleDateString(undefined, { day: 'numeric', month: 'short' });

export function FridayPlanner({ onClose }: { onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const loading = useRef(false);
  const [plan, setPlan] = useState<Plan>();
  const [filter, setFilter] = useState('Due');
  const [title, setTitle] = useState('');
  const [due, setDue] = useState('today');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  async function update(change?: Change) {
    if (loading.current) return;
    loading.current = true;
    setBusy(true);
    setError('');
    try {
      const response = await fetch('/v1/friday/today', {
        method: change ? 'POST' : 'GET',
        headers: authHeaders(change ? { 'Content-Type': 'application/json' } : {}),
        body: change && JSON.stringify(change),
        cache: 'no-store',
        signal: AbortSignal.timeout(12000),
      });
      if (!response.ok) throw new Error();
      const data = await response.json();
      setPlan(change ? data.plan : data);
      setMessage(change ? data.message : '');
      if (change?.action === 'add' && data.message.startsWith('Added task')) {
        setTitle('');
        setFilter(change.due === 'today' ? 'Due' : 'All open');
      }
    } catch {
      setError(change ? 'Could not confirm the change. Refresh before trying again.' : 'Cannot load your plan. Check the Friday server.');
    } finally {
      loading.current = false;
      setBusy(false);
    }
  }

  useEffect(() => {
    const node = dialog.current!;
    node.showModal();
    void update();
    const refresh = () => { if (!document.hidden) void update(); };
    const timer = window.setInterval(refresh, 30000);
    window.addEventListener('focus', refresh);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener('focus', refresh);
      node.close();
    };
  }, []);

  const tasks = plan?.tasks ?? [];
  const today = plan?.day ?? '';
  const open = tasks.filter(t => !t.done);
  const dueNow = open.filter(t => t.due && t.due <= today);
  const done = tasks.filter(t => t.done);
  const groups = { Due: dueNow, 'All open': open, 'Done today': done };
  const shown = groups[filter as keyof typeof groups];
  const disabled = busy || !!error;

  return (
    <dialog className="jv-plan" ref={dialog} aria-labelledby="plan-heading" onCancel={onClose}
      onClick={e => { if (e.target === dialog.current && e.clientX < dialog.current!.getBoundingClientRect().left) onClose(); }}>
      <header>
        <div>
          <small>On this PC {today && ' · ' + dateLabel(today)}</small>
          <h2 id="plan-heading">Today</h2>
        </div>
        <button className="jv-icon" aria-label="Refresh plan" disabled={busy} onClick={() => update()}><RefreshCw size={16} /></button>
        <button className="jv-icon" aria-label="Close planner" onClick={onClose}><X size={18} /></button>
      </header>
      {error && <p role="alert">{error} <button onClick={() => update()}>Refresh</button></p>}
      {!plan && busy && <p role="status">Loading your day…</p>}
      {plan && <>
        <div className="fp-summary">
          <div><strong>{dueNow.length}</strong>Due or overdue</div>
          <div><strong>{done.length}</strong>Completed</div>
          <div><strong>{plan.spent}</strong>Spent today</div>
        </div>
        <form onSubmit={e => { e.preventDefault(); if (title.trim() && !disabled) void update({ action: 'add', title: title.trim(), due }); }}>
          <input aria-label="New task" placeholder="Add a task…" maxLength={200} value={title} disabled={busy} onChange={e => setTitle(e.target.value)} />
          <select aria-label="Due date" value={due} disabled={busy} onChange={e => setDue(e.target.value)}>
            <option value="today">Today</option><option value="tomorrow">Tomorrow</option><option value="">No date</option>
          </select>
          <button aria-label="Add task" disabled={disabled || !title.trim()}><Plus size={19} /></button>
        </form>
        <div className="fp-filters" role="group" aria-label="Task filter">
          {Object.entries(groups).map(([name, rows]) => (
            <button key={name} aria-pressed={name === filter} onClick={() => setFilter(name)}>{name} · {rows.length}</button>
          ))}
        </div>
        <ul aria-label="Tasks">
          {shown.map(t => {
            const next = !t.due || t.due > today ? 'today' : 'tomorrow';
            const overdue = t.due && t.due < today && !t.done;
            return (
              <li key={t.id}>
                <button aria-label={(t.done ? 'Reopen ' : 'Complete ') + t.title} disabled={disabled}
                  onClick={() => update({ action: t.done ? 'reopen' : 'complete', id: t.id })}>
                  {t.done ? <Undo2 size={17} /> : <Circle size={17} />}
                </button>
                <div><span>{t.title}</span>
                  <small className={overdue ? 'late' : ''}>#{t.id} · {t.done ? 'Completed' : !t.due ? 'No date' : t.due === today ? 'Today' : (overdue ? 'Overdue · ' : '') + dateLabel(t.due)}</small>
                </div>
                {!t.done && <button disabled={disabled} aria-label={'Move ' + t.title + ' to ' + next}
                  onClick={() => update({ action: 'move', id: t.id, due: next })}>
                  {next === 'today' ? 'Today' : 'Tomorrow'} <ArrowRight size={13} />
                </button>}
              </li>
            );
          })}
        </ul>
        {!shown.length && <p>{filter === 'Due' ? 'All clear. No open tasks due today.' : filter === 'All open' ? 'No open tasks.' : 'No tasks completed today.'}</p>}
        <div role="status">{message}</div>
        <h3>Reminders</h3>
        {!plan.reminders.length && <p>No alerts left today. Try “Remind me to stretch in 20 minutes”.</p>}
        <ul>{plan.reminders.map(r => (
          <li key={r.id}><Clock3 size={16} /><time>{r.time}</time><div>{r.text}<small>#{r.id} {r.repeat && ' · ' + r.repeat}</small></div></li>
        ))}</ul>
        <h3>Habits</h3>
        {!plan.habits.length && <p>Say “Log my reading” to start a habit.</p>}
        <div className="fp-habits">{plan.habits.map(h => (
          <button key={h.name} aria-pressed={h.done} disabled={disabled || h.done}
            onClick={() => update({ action: 'habit', title: h.name })}>
            {h.done ? <Check size={16} /> : <Plus size={16} />}{h.name}
          </button>
        ))}</div>
      </>}
    </dialog>
  );
}
