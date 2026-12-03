import { useEffect, useState, type FormEvent } from 'react'
import { useQuery, useQueryClient, useMutation } from '@tanstack/react-query'
import { Link, Navigate, NavLink, Route, Routes, useNavigate, useParams } from 'react-router-dom'
import {
  Activity,
  Archive,
  Database,
  FileText,
  GitBranch,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Plus,
  Search,
  ShieldCheck,
  Sun,
  Users,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Background, Controls, ReactFlow } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import {
  api,
  setToken,
  uploadFile,
  type User,
  type Workspace,
  type DocumentRecord,
  type Run,
  type Audit,
  type Evidence,
} from './api'
import { Brand } from './public'

const json = (payload: unknown) => ({ method: 'POST', body: JSON.stringify(payload) })
const links = [
  ['', 'Overview', LayoutDashboard],
  ['workflows', 'Workflow Studio', GitBranch],
  ['documents', 'Documents', Database],
  ['knowledge', 'Knowledge Base', Search],
  ['approvals', 'Approvals', ShieldCheck],
  ['reports', 'Reports', Archive],
  ['activity', 'Audit activity', Activity],
  ['settings', 'Workspace settings', Users],
] as const
const stages = [
  'Orchestrator',
  'Document Intelligence',
  'Research',
  'Analysis',
  'Verification',
  'Report Generation',
]
type Overview = {
  runs: Record<string, number>
  indexed_documents: number
  provider: string
  retrieval: string
  profile?: string
}
function Status({ status }: { status: string }) {
  return <span className={'pill ' + status}>{status.replaceAll('_', ' ')}</span>
}
function Title({ title, detail, action }: { title: string; detail: string; action?: React.ReactNode }) {
  return (
    <header className="welcome">
      <div>
        <p className="eyebrow">Enterprise workspace</p>
        <h1>{title}</h1>
        <p>{detail}</p>
      </div>
      {action}
    </header>
  )
}
function Notice({ error }: { error: Error | null }) {
  return (
    error && (
      <p role="alert" className="error">
        {error.message}
      </p>
    )
  )
}

const canReview = (role: string) => ['administrator', 'reviewer'].includes(role)
const sourceLocation = (item: Evidence) =>
  item.name.toLowerCase().endsWith('.pdf') ? 'Page ' + item.page : item.section || 'Document text'

function Skeleton({ label }: { label: string }) {
  return (
    <div className="panel pad skeleton" role="status">
      <span>{label}</span>
      <i />
      <i />
    </div>
  )
}

function Toast({ message }: { message: string }) {
  const [visible, setVisible] = useState(true)
  useEffect(() => {
    const timer = window.setTimeout(() => setVisible(false), 4500)
    return () => window.clearTimeout(timer)
  }, [])
  return visible ? (
    <p className="action-feedback toast" role="status">
      {message}
    </p>
  ) : null
}

export default function Console() {
  const client = useQueryClient()
  const navigate = useNavigate()
  const user = useQuery({ queryKey: ['me'], queryFn: () => api<User>('/me') })
  const spaces = useQuery({
    queryKey: ['spaces'],
    queryFn: () => api<Workspace[]>('/workspaces'),
    enabled: !!user.data,
  })
  const [active, setActive] = useState<{ account: number; workspace: number }>()
  const [open, setOpen] = useState(false)
  const [theme, setTheme] = useState(localStorage.getItem('aureon-theme') || 'dark')
  const [name, setName] = useState('')
  const selectSpace = (workspace: number) => {
    if (!user.data) return
    setActive({ account: user.data.id, workspace })
    localStorage.setItem('aureon-workspace-' + user.data.id, String(workspace))
  }
  const create = useMutation({
    mutationFn: () => api<Workspace>('/workspaces', json({ name })),
    onSuccess: async (space) => {
      await client.invalidateQueries({ queryKey: ['spaces'] })
      selectSpace(space.id)
      setName('')
    },
  })
  const logout = useMutation({
    mutationFn: () => api('/auth/logout', json({})),
    onSuccess: () => {
      setToken('')
      client.clear()
      window.location.assign('/login')
    },
  })
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('aureon-theme', theme)
  }, [theme])
  if (user.isPending)
    return (
      <p className="loading" role="status">
        Loading your session…
      </p>
    )
  if (user.isError && user.error.message === 'Authentication required')
    return <Navigate to="/login" replace />
  if (!user.data)
    return (
      <main className="loading">
        <Notice error={user.error} />
        <Link to="/login">Sign in</Link>
      </main>
    )
  const preferred =
    active?.account === user.data.id
      ? active.workspace
      : Number(localStorage.getItem('aureon-workspace-' + user.data.id))
  const space = spaces.data?.find((candidate) => candidate.id === preferred) ?? spaces.data?.[0]
  return (
    <div className="app-shell">
      <aside className={'sidebar ' + (open ? 'open' : '')}>
        <Brand />
        <p className="eyebrow">Workspace</p>
        <nav aria-label="Workspace">
          {links
            .filter(
              ([path]) => !['approvals', 'activity'].includes(path) || (space && canReview(space.role)),
            )
            .map(([path, label, Icon]) => (
              <NavLink
                key={path}
                end={!path}
                to={'/app' + (path ? '/' + path : '')}
                onClick={() => setOpen(false)}
              >
                <Icon size={17} />
                {label}
              </NavLink>
            ))}
        </nav>
      </aside>
      <div>
        <header className="topbar">
          <div className="actions">
            <button
              className="button secondary mobile"
              aria-label="Toggle navigation"
              aria-expanded={open}
              onClick={() => setOpen(!open)}
            >
              <Menu size={17} />
            </button>
            {space && (
              <select
                aria-label="Current workspace"
                value={space.id}
                title="Switch workspace"
                onChange={(event) => {
                  selectSpace(Number(event.target.value))
                  navigate('/app')
                }}
              >
                {spaces.data?.map((item) => (
                  <option value={item.id} key={item.id}>
                    {item.name}
                  </option>
                ))}
              </select>
            )}
          </div>
          <div className="actions">
            <span title={user.data.email}>{user.data.name}</span>
            <button
              className="button secondary"
              aria-label="Switch color theme"
              title="Switch color theme"
              onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
            >
              {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
            </button>
            <button
              className="button secondary"
              aria-label="Sign out"
              title="Sign out"
              disabled={logout.isPending}
              onClick={() => logout.mutate()}
            >
              <LogOut size={16} />
            </button>
          </div>
        </header>
        <main className="content">
          <Notice error={spaces.error || logout.error} />
          {spaces.isPending ? (
            <p role="status">Loading workspaces…</p>
          ) : space ? (
            <Space
              key={space.id}
              space={space}
              user={user.data}
              createForm={
                <form
                  onSubmit={(event) => {
                    event.preventDefault()
                    create.mutate()
                  }}
                >
                  <label>
                    New workspace name
                    <input
                      value={name}
                      onChange={(event) => setName(event.target.value)}
                      required
                      maxLength={100}
                    />
                  </label>
                  <button className="button" disabled={create.isPending}>
                    Create workspace
                  </button>
                  <Notice error={create.error} />
                </form>
              }
            />
          ) : (
            <>
              <Title
                title="Create a workspace"
                detail="Workspaces keep your documents and reports together."
              />
              <form
                className="panel pad"
                onSubmit={(event) => {
                  event.preventDefault()
                  create.mutate()
                }}
              >
                <label>
                  Workspace name
                  <input
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                    required
                    maxLength={100}
                  />
                </label>
                <button className="button" disabled={create.isPending}>
                  Create workspace
                </button>
                <Notice error={create.error} />
              </form>
            </>
          )}
        </main>
      </div>
    </div>
  )
}

function Space({
  space,
  user,
  createForm,
}: {
  space: Workspace
  user: User
  createForm: React.ReactNode
}) {
  const base = '/workspaces/' + space.id
  const runs = useQuery({
    queryKey: [base, 'runs'],
    queryFn: () => api<Run[]>(base + '/runs'),
    refetchInterval: 3500,
  })
  const docs = useQuery({
    queryKey: [base, 'documents'],
    queryFn: () => api<DocumentRecord[]>(base + '/documents'),
    refetchInterval: 3500,
  })
  const overview = useQuery({
    queryKey: [base, 'overview'],
    queryFn: () => api<Overview>(base + '/overview'),
    refetchInterval: 7500,
  })
  const writable = ['administrator', 'analyst'].includes(space.role)
  return (
    <>
      <Notice error={runs.error || docs.error || overview.error} />
      <Routes>
        <Route
          index
          element={
            <Dashboard
              user={user}
              runs={runs.data ?? []}
              overview={overview.data}
              loading={overview.isPending}
              writable={writable}
            />
          }
        />
        <Route
          path="documents"
          element={
            docs.isPending ? (
              <Skeleton label="Loading documents…" />
            ) : (
              <Documents
                base={base}
                docs={docs.data ?? []}
                portfolio={overview.data?.profile === 'portfolio'}
                writable={writable}
                canDelete={space.role === 'administrator'}
              />
            )
          }
        />
        <Route path="knowledge" element={<Knowledge base={base} />} />
        <Route
          path="workflows"
          element={
            <Workflows
              base={base}
              runs={runs.data ?? []}
              docs={docs.data ?? []}
              writable={writable}
              provider={overview.data?.provider}
            />
          }
        />
        <Route path="workflows/:id" element={<RunDetails base={base} space={space} user={user} />} />
        <Route
          path="approvals"
          element={
            canReview(space.role) ? (
              <ReviewLibrary base={base} status="review" />
            ) : (
              <Navigate to="/app" replace />
            )
          }
        />
        <Route path="reports" element={<ReviewLibrary base={base} status="approved" />} />
        <Route
          path="activity"
          element={canReview(space.role) ? <AuditLog base={base} /> : <Navigate to="/app" replace />}
        />
        <Route
          path="settings"
          element={<Settings space={space} base={base} createForm={createForm} />}
        />
        <Route path="*" element={<Navigate to="/app" replace />} />
      </Routes>
    </>
  )
}

function Dashboard({
  user,
  runs,
  overview,
  loading,
  writable,
}: {
  user: User
  runs: Run[]
  overview?: Overview
  loading: boolean
  writable: boolean
}) {
  const stats = overview?.runs
  const counts = [
    { name: 'Approved', count: stats?.approved ?? 0 },
    { name: 'In review', count: stats?.review ?? 0 },
    { name: 'Active', count: (stats?.queued ?? 0) + (stats?.running ?? 0) },
    { name: 'Failed', count: stats?.failed ?? 0 },
    { name: 'Rejected', count: stats?.rejected ?? 0 },
    { name: 'Revision', count: stats?.revision_requested ?? 0 },
  ]
  const metrics = [
    [
      'Workflow runs',
      stats && Object.values(stats).reduce((total, count) => total + count, 0),
      GitBranch,
    ],
    ['Indexed documents', overview?.indexed_documents, FileText],
    ['Pending approvals', counts[1].count, ShieldCheck],
    ['Approved reports', counts[0].count, Archive],
  ] as const
  return (
    <>
      <Title
        title={'Welcome, ' + user.name.split(/\s+/)[0]}
        detail="Track the work moving through your intelligence workspace."
        action={
          writable && (
            <Link className="button" to="/app/workflows">
              <Plus size={17} /> New workflow
            </Link>
          )
        }
      />
      {loading && <Skeleton label="Loading workspace metrics…" />}
      <div className="metrics">
        {metrics.map(([name, value, Icon]) => (
          <article className="panel metric" key={name}>
            <header>
              <p>{name}</p>
              <Icon size={17} />
            </header>
            <strong>{overview ? value : '—'}</strong>
          </article>
        ))}
      </div>
      <div className="chart-grid">
        <article className="panel pad">
          <h3>Workflow execution</h3>
          <div className="chart">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={counts}>
                <CartesianGrid vertical={false} stroke="var(--border)" />
                <XAxis dataKey="name" tick={{ fill: 'var(--text-muted)', fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fill: 'var(--text-muted)', fontSize: 11 }} />
                <Tooltip contentStyle={{ background: 'var(--surface)', borderColor: 'var(--border)' }} />
                <Bar
                  dataKey="count"
                  fill="var(--primary)"
                  radius={[5, 5, 0, 0]}
                  isAnimationActive={false}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </article>
        <article className="panel pad">
          <h3>Workflow health</h3>
          {counts.some((item) => item.count) ? (
            <div className="chart">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={counts}
                    dataKey="count"
                    nameKey="name"
                    innerRadius={53}
                    outerRadius={77}
                    isAnimationActive={false}
                  >
                    {counts.map((item, index) => (
                      <Cell
                        key={item.name}
                        fill={
                          [
                            'var(--success)',
                            'var(--warning)',
                            'var(--primary)',
                            'var(--error)',
                            'var(--brand-crimson)',
                            'var(--accent)',
                          ][index]
                        }
                      />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{ background: 'var(--surface)', borderColor: 'var(--border)' }}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="empty">Run a workflow to see its outcomes here.</p>
          )}
        </article>
      </div>
      {overview && (
        <ul className="workflow-totals" aria-label="Workflow counts by status">
          {counts.map(({ name, count }) => (
            <li key={name}>
              {name} <strong>{count}</strong>
            </li>
          ))}
        </ul>
      )}
      <article className="panel pad">
        <div className="panel-head">
          <h3>Recent workflows</h3>
          <Link to="/app/workflows">View workflows</Link>
        </div>
        <RunList runs={runs.slice(0, 6)} />
      </article>
    </>
  )
}
function RunList({ runs }: { runs: Run[] }) {
  return runs.length ? (
    runs.map((run) => (
      <Link className="row" to={'/app/workflows/' + run.id} key={run.id}>
        <div>
          {run.prompt}
          <p>{run.provider === 'demo' ? 'DEMO MODE' : 'LIVE AI · ' + run.provider}</p>
        </div>
        <Status status={run.status} />
      </Link>
    ))
  ) : (
    <p className="empty">No workflows to display.</p>
  )
}

function ReviewLibrary({ base, status }: { base: string; status: 'approved' | 'review' }) {
  const entries = useQuery({
    queryKey: [base, 'runs', status],
    queryFn: () => api<Run[]>(base + '/runs?status=' + status),
    refetchInterval: 3500,
  })
  const approved = status === 'approved'
  return (
    <>
      <Title
        title={approved ? 'Reports library' : 'Approval center'}
        detail={
          approved
            ? 'Preview and download approved executive assessments.'
            : 'Inspect citations and record an independent review decision.'
        }
      />
      <Notice error={entries.error} />
      {entries.isPending ? (
        <Skeleton label="Loading assessments…" />
      ) : (
        <div className="stack">
          {entries.data?.length ? (
            entries.data.map((run) => (
              <Link className="panel pad library-card" to={'/app/workflows/' + run.id} key={run.id}>
                <Archive size={20} />
                <div>
                  <h3>{run.prompt}</h3>
                  <p>
                    Assessment #{run.id} ·{' '}
                    {run.provider === 'demo' ? 'Demo Mode' : 'Live AI · ' + run.provider}
                  </p>
                </div>
                <Status status={run.status} />
              </Link>
            ))
          ) : (
            <div className="panel pad empty">
              {approved
                ? 'Approved assessments will appear here.'
                : 'There are no assessments awaiting review.'}
            </div>
          )}
        </div>
      )}
    </>
  )
}
function Documents({
  base,
  docs,
  writable,
  canDelete,
  portfolio,
}: {
  base: string
  docs: DocumentRecord[]
  writable: boolean
  canDelete: boolean
  portfolio: boolean
}) {
  const client = useQueryClient()
  const [files, setFiles] = useState<File[]>([])
  const [preview, setPreview] = useState<Evidence[]>([])
  const [progress, setProgress] = useState({ file: 0, percent: 0 })
  const upload = useMutation({
    mutationFn: async () => {
      const failures = []
      const retryFiles = []
      for (const [fileIndex, file] of files.entries()) {
        setProgress({ file: fileIndex + 1, percent: 0 })
        try {
          await uploadFile(base + '/documents', file, (percent) =>
            setProgress({ file: fileIndex + 1, percent }),
          )
        } catch (error) {
          retryFiles.push(file)
          failures.push(file.name + ' — ' + (error as Error).message)
        }
      }
      setFiles(retryFiles)
      if (failures.length) throw new Error(failures.join(' · '))
    },
    onSuccess: () => setFiles([]),
    onSettled: () => client.invalidateQueries({ queryKey: [base, 'documents'] }),
  })
  const remove = useMutation({
    mutationFn: (id: number) => api(base + '/documents/' + id, { method: 'DELETE' }),
    onSuccess: () => {
      setPreview([])
      return client.invalidateQueries({ queryKey: [base, 'documents'] })
    },
  })
  const inspect = useMutation({
    mutationFn: (id: number) => api<Evidence[]>(base + '/documents/' + id + '/chunks'),
    onSuccess: setPreview,
  })
  const reindex = useMutation({
    mutationFn: (id: number) => api(base + '/documents/' + id + '/reindex', json({})),
    onSuccess: () => {
      setPreview([])
      return client.invalidateQueries({ queryKey: [base, 'documents'] })
    },
  })
  return (
    <>
      <Title
        title="Document intelligence"
        detail="Upload source material and inspect extracted evidence."
      />
      <div className="stack">
        {writable && (
          <form
            className="panel pad"
            onSubmit={(event) => {
              event.preventDefault()
              upload.mutate()
            }}
            onDragOver={(event) => event.preventDefault()}
            onDrop={(event) => {
              event.preventDefault()
              if (!upload.isPending) setFiles(Array.from(event.dataTransfer.files))
            }}
          >
            <label>
              Choose files or drop them here
              <input
                type="file"
                multiple
                accept={portfolio ? '.txt,.csv' : '.pdf,.docx,.txt,.csv'}
                disabled={upload.isPending}
                onChange={(event) => setFiles(Array.from(event.target.files ?? []))}
              />
            </label>
            <p>
              {files.map((file) => file.name).join(', ') ||
                (portfolio ? 'UTF-8 TXT or CSV · up to 16 KiB' : 'PDF, DOCX, TXT, CSV')}
            </p>
            {portfolio && (
              <p>
                Portfolio mode processes plain text only. PDF and DOCX require the scanned production
                deployment.
              </p>
            )}
            {upload.isPending && (
              <label>
                Uploading file {progress.file} of {files.length}
                <progress value={progress.percent} max={100} />
              </label>
            )}
            {upload.isSuccess && (
              <Toast
                key={upload.submittedAt}
                message="Upload received. Indexing runs in the background."
              />
            )}
            <button className="button" disabled={!files.length || upload.isPending}>
              {upload.isPending ? 'Uploading…' : 'Upload documents'}
            </button>
            <Notice error={upload.error} />
          </form>
        )}
        <article className="panel pad">
          <h3>Workspace documents</h3>
          <Notice error={remove.error || inspect.error || reindex.error} />
          {reindex.isSuccess && (
            <p className="action-feedback" role="status">
              Re-indexing requested.
            </p>
          )}
          {remove.isSuccess && (
            <p className="action-feedback" role="status">
              Document deleted.
            </p>
          )}
          {docs.length ? (
            docs.map((doc) => (
              <div className="row document-card" key={doc.id}>
                <div>
                  <strong>{doc.name}</strong>
                  <p>{doc.error}</p>
                </div>
                <div className="actions">
                  <Status status={doc.status} />
                  {doc.status === 'ready' && (
                    <button className="button secondary" onClick={() => inspect.mutate(doc.id)}>
                      Preview
                    </button>
                  )}
                  {writable && ['ready', 'failed'].includes(doc.status) && (
                    <button
                      className="button secondary"
                      disabled={reindex.isPending}
                      onClick={() => reindex.mutate(doc.id)}
                    >
                      Re-index
                    </button>
                  )}
                  {canDelete && (
                    <button
                      className="button secondary"
                      disabled={remove.isPending}
                      onClick={() => {
                        if (window.confirm('Delete ' + doc.name + ' from this workspace?'))
                          remove.mutate(doc.id)
                      }}
                    >
                      Delete
                    </button>
                  )}
                </div>
              </div>
            ))
          ) : (
            <p className="empty">No documents uploaded.</p>
          )}
        </article>
        {!!preview.length && (
          <article className="panel pad findings">
            <div className="panel-head">
              <h3>{preview[0].name}</h3>
              <button className="button secondary" onClick={() => setPreview([])}>
                Close preview
              </button>
            </div>
            {preview.map((item) => (
              <article key={item.id}>
                <p>
                  {sourceLocation(item)} · Excerpt {item.id}
                </p>
                <blockquote>{item.text}</blockquote>
              </article>
            ))}
          </article>
        )}
      </div>
    </>
  )
}
function Knowledge({ base }: { base: string }) {
  const [query, setQuery] = useState('')
  const search = useMutation({
    mutationFn: (prompt: string) => api<Evidence[]>(base + '/search', json({ prompt })),
  })
  return (
    <>
      <Title title="Knowledge base" detail="Search indexed evidence in this workspace." />
      <div className="panel pad">
        <form
          onSubmit={(event) => {
            event.preventDefault()
            if (query.trim()) search.mutate(query.trim())
          }}
        >
          <label>
            Search documents
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              required
              maxLength={1500}
            />
          </label>
          <button className="button" disabled={search.isPending || !query.trim()}>
            Search
          </button>
        </form>
        <Notice error={search.error} />
        {search.isPending && <Skeleton label="Ranking evidence…" />}
        {search.data?.length === 0 && (
          <p className="empty">
            No relevant excerpts found. Try a distinctive term from an indexed document.
          </p>
        )}
        {search.data?.map((item) => (
          <div key={item.id} className="row">
            <div>
              <strong>
                {item.name} · {sourceLocation(item)}
              </strong>
              <p>
                <Highlight text={item.text} query={search.variables ?? ''} />
              </p>
            </div>
          </div>
        ))}
      </div>
    </>
  )
}

function Highlight({ text, query }: { text: string; query: string }) {
  const words = new Set(query.toLocaleLowerCase().match(/[\p{L}\p{N}]{2,}/gu))
  return text
    .split(/([\p{L}\p{N}]+)/u)
    .map((part, index) => (words.has(part.toLocaleLowerCase()) ? <mark key={index}>{part}</mark> : part))
}
function Workflows({
  base,
  runs,
  docs,
  writable,
  provider,
}: {
  base: string
  runs: Run[]
  docs: DocumentRecord[]
  writable: boolean
  provider?: string
}) {
  const [prompt, setPrompt] = useState('')
  const [selected, setSelected] = useState<number[]>([])
  const client = useQueryClient()
  const start = useMutation({
    mutationFn: () => api<Run>(base + '/runs', json({ prompt, document_ids: selected })),
    onSuccess: () => {
      setPrompt('')
      return client.invalidateQueries({ queryKey: [base, 'runs'] })
    },
  })
  return (
    <>
      <Title
        title="Workflow studio"
        detail="Give the agents a business question and select supporting documents."
        action={
          provider && (
            <span className="pill">{provider === 'demo' ? 'DEMO MODE' : 'LIVE AI · ' + provider}</span>
          )
        }
      />
      <div className="stack">
        {writable && (
          <form
            className="panel pad"
            onSubmit={(event) => {
              event.preventDefault()
              start.mutate()
            }}
          >
            <label>
              Analysis request
              <textarea
                value={prompt}
                onChange={(event) => setPrompt(event.target.value)}
                required
                maxLength={1500}
                placeholder="Identify the operational risks and cite supporting evidence."
              />
            </label>
            <fieldset>
              <legend>Sources · leave all unchecked to search every indexed document</legend>
              {docs
                .filter((doc) => doc.status === 'ready')
                .map((doc) => (
                  <label className="actions" key={doc.id}>
                    <input
                      style={{ width: 'auto' }}
                      type="checkbox"
                      checked={selected.includes(doc.id)}
                      onChange={(event) =>
                        setSelected(
                          event.target.checked
                            ? [...selected, doc.id]
                            : selected.filter((id) => id !== doc.id),
                        )
                      }
                    />
                    {doc.name}
                  </label>
                ))}
            </fieldset>
            <button
              className="button"
              disabled={start.isPending || !docs.some((doc) => doc.status === 'ready')}
            >
              Start analysis
            </button>
            <Notice error={start.error} />
          </form>
        )}
        <div className="panel pad">
          <h3>Execution history</h3>
          <RunList runs={runs} />
        </div>
      </div>
    </>
  )
}
function RunDetails(props: { base: string; space: Workspace; user: User }) {
  const { id } = useParams()
  return <Assessment key={id} {...props} id={id!} />
}

function Assessment({
  base,
  space,
  user,
  id,
}: {
  base: string
  space: Workspace
  user: User
  id: string
}) {
  const navigate = useNavigate()
  const client = useQueryClient()
  const run = useQuery({
    queryKey: [base, 'run', id],
    queryFn: () => api<Run>(base + '/runs/' + id),
    refetchInterval: (query) =>
      ['queued', 'running', 'review', 'revision_requested'].includes(query.state.data?.status ?? '')
        ? 2200
        : false,
  })
  const [note, setNote] = useState('')
  const [objective, setObjective] = useState<string>()
  const [preview, setPreview] = useState<{ run: string | undefined; url: string }>()
  useEffect(
    () => () => {
      if (preview) URL.revokeObjectURL(preview.url)
    },
    [preview],
  )
  const pdfPreview = useMutation({
    mutationFn: () => api<Blob>(base + '/runs/' + id + '/pdf?inline=true'),
    onSuccess: (blob) => setPreview({ run: id, url: URL.createObjectURL(blob) }),
  })
  const revise = useMutation({
    mutationFn: (prompt: string) => api<Run>(base + '/runs/' + id + '/revision', json({ prompt })),
    onSuccess: async (revision) => {
      setObjective(undefined)
      await client.invalidateQueries({ queryKey: [base] })
      navigate('/app/workflows/' + revision.id)
    },
  })
  const decide = useMutation({
    mutationFn: (decision: string) => api(base + '/runs/' + id + '/decision', json({ decision, note })),
    onSuccess: () => {
      setNote('')
      return client.invalidateQueries({ queryKey: [base] })
    },
  })
  const download = useMutation({
    mutationFn: () => api<Blob>(base + '/runs/' + id + '/pdf'),
    onSuccess: (blob) => {
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = 'aureon-report-' + id + '.pdf'
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    },
  })
  if (!run.data)
    return run.error ? <Notice error={run.error} /> : <Skeleton label="Loading execution…" />
  const data = run.data
  return (
    <>
      <Title
        title={'Workflow #' + data.id}
        detail={data.prompt}
        action={<Status status={data.status} />}
      />
      <div className="stack">
        {data.previous_run_id && (
          <Link to={'/app/workflows/' + data.previous_run_id}>
            View previous assessment #{data.previous_run_id}
          </Link>
        )}
        <article className="panel pad stack">
          <div className="panel-head">
            <h3>Agent execution</h3>
            <span className="pill">
              {data.provider === 'demo' ? 'DEMO MODE' : 'LIVE AI · ' + data.provider}
            </span>
          </div>
          <div className="flow">
            <ReactFlow
              fitView
              nodesDraggable={false}
              nodesConnectable={false}
              nodes={stages.map((label, index) => ({
                id: label,
                position: { x: index * 175, y: 0 },
                data: { label: label + (data.stages.includes(label) ? ' ✓' : '') },
              }))}
              edges={stages.slice(1).map((label, index) => ({
                id: label,
                source: stages[index],
                target: label,
                animated: data.status === 'running' && data.stages.length === index + 1,
              }))}
            >
              <Background />
              <Controls showInteractive={false} />
            </ReactFlow>
          </div>
          <p>
            {data.stages.length} of {stages.length} stages completed
          </p>
          <progress max={stages.length} value={data.stages.length} aria-label="Workflow progress" />
          <ol className="timeline" aria-label="Execution timeline">
            {stages.map((name) => {
              const step = data.timeline.find((item) => item.name === name)
              const status = step?.status ?? (data.stages.includes(name) ? 'completed' : 'pending')
              return (
                <li key={name}>
                  <div className="panel-head">
                    <strong>{name}</strong>
                    <Status status={status} />
                  </div>
                  {step && (
                    <p>
                      <time dateTime={step.started}>{new Date(step.started).toLocaleString()}</time>
                      {step.duration_ms !== undefined
                        ? ' · ' + (step.duration_ms / 1000).toFixed(2) + ' s'
                        : ''}
                    </p>
                  )}
                  {step?.error && <p className="error">{step.error}</p>}
                </li>
              )
            })}
          </ol>
          {data.error && (
            <p role="alert" className="error">
              {data.error}
            </p>
          )}
        </article>
        {data.report && (
          <article className="panel pad stack findings">
            <h3>Assessment and evidence</h3>
            <p>{data.report.summary}</p>
            {data.report.findings.map((item, index) => {
              const source = data.report?.evidence.find((evidence) => evidence.id === item.evidence_id)
              return (
                <article key={index}>
                  <div className="panel-head">
                    <strong>{item.claim}</strong>
                    <span className={'pill severity-' + (item.severity ?? 'unrated')}>
                      {item.severity ?? 'unrated'} severity
                    </span>
                  </div>
                  <blockquote>{item.quote}</blockquote>
                  <p>
                    {source ? source.name + ' · ' + sourceLocation(source) : 'Source unavailable'} ·
                    Excerpt {item.evidence_id}
                  </p>
                  {item.mitigation && (
                    <p className="mitigation">
                      <strong>Suggested mitigation</strong> {item.mitigation}
                    </p>
                  )}
                  {source && (
                    <details>
                      <summary>Inspect source excerpt</summary>
                      <blockquote>{source.text}</blockquote>
                    </details>
                  )}
                </article>
              )
            })}
            {data.report.limitations.map((item) => (
              <p key={item}>{item}</p>
            ))}
          </article>
        )}
        {data.decision && (
          <article className="panel pad stack">
            <div className="panel-head">
              <h3>Review record</h3>
              <Status status={data.decision.decision} />
            </div>
            <p>
              {data.decision.reviewer} ·{' '}
              <time dateTime={data.decision.created}>
                {new Date(data.decision.created).toLocaleString()}
              </time>
            </p>
            {data.decision.note && <blockquote>{data.decision.note}</blockquote>}
          </article>
        )}
        {data.status === 'review' && data.author_id === user.id && (
          <p className="panel pad">This assessment is awaiting an independent reviewer.</p>
        )}
        {data.status === 'review' && canReview(space.role) && data.author_id !== user.id && (
          <div className="panel pad stack">
            <h3>Review decision</h3>
            <label>
              Review note
              <textarea
                value={note}
                maxLength={1000}
                onChange={(event) => setNote(event.target.value)}
                placeholder="Required for rejection or revision requests"
              />
            </label>
            <div className="actions">
              <button
                className="button"
                disabled={decide.isPending}
                onClick={() => decide.mutate('approved')}
              >
                Approve report
              </button>
              <button
                className="button secondary"
                disabled={decide.isPending || !note.trim()}
                onClick={() => decide.mutate('rejected')}
              >
                Reject report
              </button>
              <button
                className="button secondary"
                disabled={decide.isPending || !note.trim()}
                onClick={() => decide.mutate('revision_requested')}
              >
                Request revision
              </button>
            </div>
            <Notice error={decide.error} />
          </div>
        )}
        {data.revision_id && (
          <Link className="panel pad" to={'/app/workflows/' + data.revision_id}>
            Open revised assessment #{data.revision_id}
          </Link>
        )}
        {data.status === 'revision_requested' &&
          !data.revision_id &&
          data.author_id === user.id &&
          ['administrator', 'analyst'].includes(space.role) && (
            <form
              className="panel pad"
              onSubmit={(event) => {
                event.preventDefault()
                revise.mutate((objective ?? data.prompt).trim())
              }}
            >
              <label>
                Revised analysis objective
                <textarea
                  value={objective ?? data.prompt}
                  onChange={(event) => setObjective(event.target.value)}
                  maxLength={1500}
                  required
                />
              </label>
              <button className="button" disabled={revise.isPending}>
                Submit revision
              </button>
              <Notice error={revise.error} />
            </form>
          )}
        {data.status === 'approved' && (
          <div className="panel pad stack">
            <div className="actions">
              <button
                className="button secondary"
                disabled={pdfPreview.isPending}
                onClick={() => (preview?.run === id ? setPreview(undefined) : pdfPreview.mutate())}
              >
                {preview && preview.run === id ? 'Close PDF preview' : 'Preview PDF'}
              </button>
              <button className="button" disabled={download.isPending} onClick={() => download.mutate()}>
                Download PDF
              </button>
            </div>
            {preview && preview.run === id && (
              <iframe className="pdf-preview" title="Approved report PDF" src={preview.url} />
            )}
            <Notice error={download.error || pdfPreview.error} />
          </div>
        )}
      </div>
    </>
  )
}
function AuditLog({ base }: { base: string }) {
  const [action, setAction] = useState('')
  const [outcome, setOutcome] = useState('')
  const filter = new URLSearchParams()
  if (action) filter.set('action', action)
  if (outcome) filter.set('outcome', outcome)
  const entries = useQuery({
    queryKey: [base, 'audit', action, outcome],
    queryFn: () => api<Audit[]>(base + '/audit?' + filter.toString()),
  })
  return (
    <>
      <Title title="Audit activity" detail="Review recorded workspace actions." />
      <div className="panel pad stack">
        <div className="filter-row">
          <label>
            Action category
            <select value={action} onChange={(event) => setAction(event.target.value)}>
              <option value="">All actions</option>
              <option value="workspace.">Workspace</option>
              <option value="member.">Membership</option>
              <option value="document.">Documents</option>
              <option value="workflow.">Workflows</option>
              <option value="report.">Reports</option>
            </select>
          </label>
          <label>
            Outcome
            <select value={outcome} onChange={(event) => setOutcome(event.target.value)}>
              <option value="">All outcomes</option>
              <option value="success">Success</option>
              <option value="failure">Failure</option>
            </select>
          </label>
        </div>
        <Notice error={entries.error} />
        {entries.isPending && <Skeleton label="Loading audit activity…" />}
        {entries.data?.length === 0 && <p className="empty">No audit records match these filters.</p>}
        <ol className="timeline">
          {entries.data?.map((item) => (
            <li key={item.id}>
              <div className="panel-head">
                <strong>{item.action.replaceAll('.', ' ').replaceAll('_', ' ')}</strong>
                {item.outcome && <Status status={item.outcome} />}
              </div>
              <p>
                {item.actor}
                {item.target_id ? ' · ' + item.target_type + ' #' + item.target_id : ''} ·{' '}
                <time dateTime={item.created}>{new Date(item.created).toLocaleString()}</time>
              </p>
            </li>
          ))}
        </ol>
      </div>
    </>
  )
}
function Settings({
  base,
  space,
  createForm,
}: {
  base: string
  space: Workspace
  createForm: React.ReactNode
}) {
  const client = useQueryClient()
  const members = useQuery({
    queryKey: [base, 'members'],
    queryFn: () => api<(User & { role: string })[]>(base + '/members'),
    enabled: space.role === 'administrator',
  })
  const [email, setEmail] = useState('')
  const [role, setRole] = useState('reviewer')
  const member = useMutation({
    mutationFn: () => api(base + '/members', json({ email, role })),
    onSuccess: () => {
      setEmail('')
      return client.invalidateQueries({ queryKey: [base, 'members'] })
    },
  })
  const submit = (event: FormEvent) => {
    event.preventDefault()
    member.mutate()
  }
  return (
    <>
      <Title title="Workspace settings" detail={space.name + ' · ' + space.role} />
      <div className="stack">
        <div className="panel pad">{createForm}</div>
        {space.role === 'administrator' && (
          <section className="panel pad stack">
            <h3>Workspace members</h3>
            <Notice error={members.error} />
            {members.isPending && <Skeleton label="Loading members…" />}
            {members.data?.map((person) => (
              <div className="row" key={person.id}>
                <div>
                  <strong>{person.name}</strong>
                  <p>{person.email}</p>
                </div>
                <Status status={person.role} />
              </div>
            ))}
          </section>
        )}
        {space.role === 'administrator' && (
          <form className="panel pad" onSubmit={submit}>
            <h3>Add a registered member</h3>
            <label>
              Member email
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
              />
            </label>
            <label>
              Role
              <select value={role} onChange={(event) => setRole(event.target.value)}>
                <option>reviewer</option>
                <option>analyst</option>
                <option>viewer</option>
              </select>
            </label>
            <button className="button" disabled={member.isPending}>
              Add member
            </button>
            <Notice error={member.error} />
            {member.isSuccess && <p role="status">Member added.</p>}
          </form>
        )}
      </div>
    </>
  )
}
