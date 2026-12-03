import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Activity, FileSearch, Network, ShieldCheck } from 'lucide-react'
import { motion, useReducedMotion } from 'framer-motion'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { api, setToken } from './api'

export function Brand() {
  return (
    <Link to="/" className="brand">
      <img src="/mark.svg" alt="" />
      aureon<span>.</span>
    </Link>
  )
}

const points = Array.from({ length: 80 }, (_, index) => {
  const angle = index * 2.399963
  const y = 1 - (index / 79) * 2
  const radius = Math.sqrt(1 - y * y)
  return { x: 260 + Math.cos(angle) * radius * 137, y: 235 + y * 137, depth: Math.sin(angle) * radius }
})
function Sphere() {
  return (
    <div
      className="sphere"
      aria-hidden="true"
      onPointerMove={(event) => {
        const rect = event.currentTarget.getBoundingClientRect()
        event.currentTarget.style.setProperty(
          '--tilt',
          ((event.clientX - rect.left) / rect.width - 0.5) * 22 + 'deg',
        )
      }}
      onPointerLeave={(event) => event.currentTarget.style.removeProperty('--tilt')}
    >
      <svg viewBox="0 0 520 470">
        <defs>
          <radialGradient id="core">
            <stop stopColor="var(--primary)" stopOpacity=".52" />
            <stop offset="1" stopColor="var(--brand-dark)" stopOpacity=".14" />
          </radialGradient>
          <pattern id="grid" width="28" height="28" patternUnits="userSpaceOnUse">
            <path d="M28 0H0V28" fill="none" stroke="var(--border)" opacity=".6" />
          </pattern>
        </defs>
        <rect width="520" height="470" fill="url(#grid)" opacity=".64" />
        <circle cx="260" cy="235" r="141" fill="url(#core)" stroke="var(--brand-crimson)" />
        <circle cx="260" cy="235" r="186" fill="none" stroke="var(--border)" strokeDasharray="3 7" />
        <g className="orbit" fill="none" stroke="var(--accent)" strokeWidth="1">
          <ellipse cx="260" cy="235" rx="224" ry="66" transform="rotate(-30 260 235)" opacity=".72" />
          <ellipse cx="260" cy="235" rx="208" ry="75" transform="rotate(30 260 235)" opacity=".38" />
          <ellipse cx="260" cy="235" rx="175" ry="58" transform="rotate(78 260 235)" opacity=".42" />
        </g>
        {points.map((p, i) => (
          <g key={i}>
            {points
              .slice(i + 1, i + 10)
              .filter((q) => Math.hypot(p.x - q.x, p.y - q.y) < 54)
              .map((q) => (
                <line
                  key={q.y}
                  x1={p.x}
                  y1={p.y}
                  x2={q.x}
                  y2={q.y}
                  stroke="var(--accent)"
                  opacity=".28"
                />
              ))}
            <circle
              cx={p.x}
              cy={p.y}
              r={p.depth > 0.55 ? 3 : 1.65}
              fill="var(--accent)"
              opacity={0.62 + p.depth * 0.32}
            />
          </g>
        ))}
        <path
          d="M232 264l28-58 28 58m-45-21h34"
          stroke="var(--text-primary)"
          strokeWidth="2.6"
          fill="none"
        />
      </svg>
    </div>
  )
}

export function Landing() {
  const reduced = useReducedMotion()
  return (
    <div className="landing">
      <header className="public-nav">
        <Brand />
        <nav aria-label="Public">
          <a href="#capabilities">Capabilities</a>
          <a href="#use-cases">Use cases</a>
          <a href="#privacy">Data handling</a>
        </nav>
        <div className="actions">
          <Link to="/login">Sign in</Link>
          <Link to="/register" className="button">
            Get started
          </Link>
        </div>
      </header>
      <main>
        <section className="hero">
          <motion.div initial={reduced ? false : { opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }}>
            <p className="eyebrow">
              <Activity size={14} /> Enterprise intelligence
            </p>
            <h1>
              Intelligence beyond <em>boundaries.</em>
            </h1>
            <p className="lead">One platform. Multiple intelligent agents. Verified outcomes.</p>
            <p className="hero-copy">
              Turn business documents into evidence-backed findings, review decisions, and executive
              reports.
            </p>
            <div className="actions">
              <Link to="/register" className="button">
                Create a workspace
              </Link>
              <a href="#capabilities" className="button secondary">
                Explore capabilities
              </a>
            </div>
          </motion.div>
          <Sphere />
        </section>
        <section className="section" id="capabilities">
          <p className="eyebrow">Platform capabilities</p>
          <h2>From document to decision.</h2>
          <div className="feature-grid">
            {[
              [
                FileSearch,
                'Document intelligence',
                'Retrieve relevant excerpts across authorized workspace documents.',
              ],
              [
                Network,
                'Workflow orchestration',
                'Follow specialized agents as they retrieve evidence, analyze findings, and prepare a report.',
              ],
              [
                ShieldCheck,
                'Human review',
                'Inspect citations and record a review decision before downloading the executive PDF.',
              ],
            ].map(([Icon, title, detail]) => {
              const Symbol = Icon as typeof FileSearch
              return (
                <article className="panel feature" key={String(title)}>
                  <Symbol />
                  <h3>{String(title)}</h3>
                  <p>{String(detail)}</p>
                </article>
              )
            })}
          </div>
        </section>
        <section className="section details" id="use-cases">
          <h2>Built for business review.</h2>
          <p>
            Analyze quarterly performance, compare operating policies, and prepare risk assessments with
            source excerpts reviewers can inspect.
          </p>
        </section>
        <section className="section details" id="privacy">
          <h2>Data handling</h2>
          <p>
            Workspace access controls govern documents and reports. The configured live AI provider
            receives selected evidence excerpts. Use synthetic documents when demonstrating the
            application.
          </p>
          <Link className="button" to="/register">
            Create a workspace
          </Link>
        </section>
      </main>
      <footer className="public-nav">
        <Brand />
        <span>Transforming complex enterprise information into evidence-driven intelligence.</span>
      </footer>
    </div>
  )
}
const credentials = z.object({
  email: z.email(),
  password: z.string().min(12).max(128),
  name: z.string().max(80),
  signup_code: z.string().max(256),
})
export function Auth({ register }: { register: boolean }) {
  const {
    register: field,
    handleSubmit,
    formState,
  } = useForm<z.infer<typeof credentials>>({
    defaultValues: { name: '', email: '', password: '', signup_code: '' },
  })
  const [error, setError] = useState('')
  const navigate = useNavigate()
  const submit = handleSubmit(async (values) => {
    setError('')
    if (!credentials.safeParse(values).success || (register && !values.name.trim())) {
      setError(
        'Enter a valid email and a password of 12–128 characters. Registration also requires your name.',
      )
      return
    }
    try {
      const session = await api<{ access_token: string }>('/auth/' + (register ? 'register' : 'login'), {
        method: 'POST',
        body: JSON.stringify(values),
      })
      setToken(session.access_token)
      navigate('/app')
    } catch (failure) {
      setError((failure as Error).message)
    }
  })
  return (
    <main className="auth-page">
      <Brand />
      <div className="panel auth-panel">
        <p className="eyebrow">AUREON AI workspace</p>
        <h1>{register ? 'Create your account' : 'Welcome back'}</h1>
        <form onSubmit={submit}>
          {register && (
            <label>
              Full name
              <input {...field('name')} autoComplete="name" required maxLength={80} />
            </label>
          )}
          <label>
            Email
            <input {...field('email')} type="email" autoComplete="email" required />
          </label>
          <label>
            Password
            <input
              {...field('password')}
              type="password"
              autoComplete={register ? 'new-password' : 'current-password'}
              minLength={register ? 12 : undefined}
              maxLength={128}
              required
            />
          </label>
          {register && import.meta.env.VITE_AUREON_PROFILE === 'portfolio' && (
            <label>
              Workspace enrollment code
              <input
                {...field('signup_code')}
                type="password"
                autoComplete="off"
                maxLength={256}
                required
              />
            </label>
          )}
          {error && (
            <p role="alert" className="error">
              {error}
            </p>
          )}
          <button className="button" disabled={formState.isSubmitting}>
            {register ? 'Create account' : 'Sign in'}
          </button>
        </form>
        <p>
          {register ? 'Already have an account?' : 'New to Aureon?'}{' '}
          <Link to={register ? '/login' : '/register'}>{register ? 'Sign in' : 'Register'}</Link>
        </p>
      </div>
    </main>
  )
}
