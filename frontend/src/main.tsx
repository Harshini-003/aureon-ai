import React from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Auth, Landing } from './public'
import './style.css'

const Console = React.lazy(() => import('./workspace'))
const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
createRoot(document.getElementById('root')!).render(
  <QueryClientProvider client={client}>
    <BrowserRouter>
      <React.Suspense fallback={<p className="loading">Loading workspace…</p>}>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={<Auth register={false} />} />
          <Route path="/register" element={<Auth register />} />
          <Route path="/app/*" element={<Console />} />
        </Routes>
      </React.Suspense>
    </BrowserRouter>
  </QueryClientProvider>,
)
