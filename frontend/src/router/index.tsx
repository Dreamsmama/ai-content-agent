import { createBrowserRouter } from 'react-router-dom'
import Layout from '../components/Layout'
import Dashboard from '../pages/Dashboard'
import Topics from '../pages/Topics'
import Videos from '../pages/Videos'
import Analytics from '../pages/Analytics'

export const router = createBrowserRouter([
  {
    path: '/',
    element: <Layout />,
    children: [
      { index: true, element: <Dashboard /> },
      { path: 'topics', element: <Topics /> },
      { path: 'videos', element: <Videos /> },
      { path: 'analytics', element: <Analytics /> },
    ],
  },
])
