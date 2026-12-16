import { useReducer } from 'react'

export const COLUMNS = ['todo', 'doing', 'done']

function reducer(state, action) {
  switch (action.type) {
    case 'add':
      return [...state, { id: crypto.randomUUID(), title: action.title, status: 'todo' }]
    case 'move':
      return state.map((t) => (t.id === action.id ? { ...t, status: action.status } : t))
    case 'remove':
      return state.filter((t) => t.id !== action.id)
    default:
      return state
  }
}

export function useTasks(initial = []) {
  const [tasks, dispatch] = useReducer(reducer, initial)
  return { tasks, dispatch }
}
