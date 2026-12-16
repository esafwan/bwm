import { COLUMNS } from '../state/useTasks'
import TaskColumn from './TaskColumn'
import styles from './TaskBoard.module.css'

export default function TaskBoard({ tasks, dispatch }) {
  return (
    <div className={styles.board}>
      {COLUMNS.map((status) => (
        <TaskColumn
          key={status}
          status={status}
          tasks={tasks.filter((t) => t.status === status)}
          dispatch={dispatch}
        />
      ))}
    </div>
  )
}
