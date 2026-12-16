import TaskCard from './TaskCard'
import styles from './TaskBoard.module.css'

export default function TaskColumn({ status, tasks, dispatch }) {
  return (
    <section className={styles.column}>
      <h2>{status} <small>({tasks.length})</small></h2>
      {tasks.map((t) => <TaskCard key={t.id} task={t} dispatch={dispatch} />)}
    </section>
  )
}
