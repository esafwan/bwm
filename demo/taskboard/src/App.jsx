import { useState } from 'react'
import { useTasks } from './state/useTasks'
import TaskBoard from './components/TaskBoard'

export default function App() {
  const { tasks, dispatch } = useTasks([])
  const [title, setTitle] = useState('')

  const submit = (e) => {
    e.preventDefault()
    if (!title.trim()) return
    dispatch({ type: 'add', title: title.trim() })
    setTitle('')
  }

  return (
    <main>
      <h1>Taskboard</h1>
      <form onSubmit={submit}>
        <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="New task" />
        <button>Add</button>
      </form>
      <TaskBoard tasks={tasks} dispatch={dispatch} />
    </main>
  )
}
