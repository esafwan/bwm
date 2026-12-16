import { COLUMNS } from '../state/useTasks'
import styles from './TaskBoard.module.css'

export default function TaskCard({ task, dispatch }) {
  return (
    <article className={styles.card}>
      <span>{task.title}</span>
      <select value={task.status} onChange={(e) => dispatch({ type: 'move', id: task.id, status: e.target.value })}>
        {COLUMNS.map((c) => <option key={c}>{c}</option>)}
      </select>
      <button onClick={() => dispatch({ type: 'remove', id: task.id })} aria-label="Delete">x</button>
    </article>
  )
}
