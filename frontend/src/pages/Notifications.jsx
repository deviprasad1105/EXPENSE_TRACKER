import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AtSign, BellOff, BellRing, Check, EyeOff, Landmark, Gauge, CalendarX2, CheckCheck, Info, Repeat, Share2, ShieldAlert, Smartphone, SplitSquareHorizontal, UserCheck, UserX, Users } from 'lucide-react'
import api from '../api'
import { PageHeader } from '../components/ui'
import { useAppResumed } from '../components/QuickAdd'

const KIND = {
  MISSED_ENTRY: { icon: CalendarX2, action: ['/daily', 'Add expenses'] },
  TEAM_MISSED: { icon: Users },
  APPROVAL: { icon: UserCheck, action: ['/admin', 'Review'] },
  USERNAME_REQUEST: { icon: AtSign },
  DELETION_REQUEST: { icon: UserX, action: ['/admin?tab=deletions', 'Review'] },
  DELETION_DECISION: { icon: UserX, action: ['/profile', 'Open profile'] },
  SHARE: { icon: Share2, action: ['/sharing', 'Open'] },
  SPLIT: { icon: SplitSquareHorizontal, action: ['/splits', 'Open'] },
  SUBSCRIPTION_DUE: { icon: BellRing, action: ['/subscriptions', 'Manage'] },
  SUBSCRIPTION_CHARGED: { icon: Repeat, action: ['/subscriptions', 'Open'] },
  SUBSCRIPTION_ENDED: { icon: Repeat, action: ['/subscriptions', 'Open'] },
  SECURITY: { icon: ShieldAlert, action: ['/settings', 'Security'] },
  BUDGET_ALERT: { icon: Gauge, action: ['/', 'See dashboard'] },
  BILL_DUE: { icon: CalendarX2, action: ['/cards', 'See cards'] },
  CARD_DUE: { icon: CalendarX2, action: ['/cards', 'Pay'] },
  // What auto-tracking read from bank messages: recorded, or waiting to be checked
  AUTOTRACK: { icon: Smartphone, action: ['/auto-tracking', 'Open'] },
  // A message from a bank, card or wallet that isn't one of the user's accounts: set it up, or ignore that sender
  AUTOTRACK_ACCOUNT: { icon: Landmark, action: ['/settings#accounts', 'Set up account'] },
  INFO: { icon: Info },
}

// The accounts an "Is it your … account?" question names (from its link: ?same=16,18)
const sameIds = (n) => {
  if (!n.link) return []
  const q = new URLSearchParams(n.link.split('?')[1]?.split('#')[0] || '')
  return (q.get('same') || '').split(',').filter(Boolean).map(Number)
}

const ago = (d) => {
  const s = (Date.now() - new Date(d).getTime()) / 1000
  if (s < 60) return 'just now'
  if (s < 3600) return `${Math.floor(s / 60)} min ago`
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`
  return new Date(d).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
}

export default function Notifications() {
  const [list, setList] = useState([])
  const load = useCallback(async () => setList((await api.get('/notifications')).data), [])
  useEffect(() => {
    load()
  }, [load])
  useAppResumed(load)

  const read = async (n) => {
    if (n.is_read) return
    await api.post(`/notifications/${n.id}/read`)
    load()
  }
  const readAll = async () => {
    await api.post('/notifications/read-all')
    load()
  }
  const unread = list.filter((n) => !n.is_read).length
  // "Is it your … account?": the accounts it may be (ids in the link's `same`), named from the user's accounts
  const [accounts, setAccounts] = useState({})
  const asksSame = list.some((n) => n.kind === 'AUTOTRACK_ACCOUNT' && !n.is_read && sameIds(n).length)
  useEffect(() => {
    if (asksSame) api.get('/accounts').then((r) => setAccounts(Object.fromEntries(r.data.map((a) => [a.id, a])))).catch(() => {})
  }, [asksSame])
  const confirm = async (n, id) => {
    try {
      const r = (await api.post('/autotrack/confirm-account', { notification_id: n.id, account_id: id })).data
      const digits = r.last4 || r.card_last4
      setIgnored(`Saved ••${digits} on ${r.account}.${r.filled ? ` ${r.filled} waiting message(s) now have this account.` : ''} Its payments are matched from now on.`)
      load()
    } catch (e) {
      setIgnored(e.response?.data?.detail || 'Could not save it. Try again.')
    }
  }
  const [ignored, setIgnored] = useState(null)
  const ignore = async (n) => {
    try {
      await api.post('/autotrack/ignored', { sender: n.sender })
      setIgnored(`Messages from ${n.sender} won't be read any more. Undo it on the Auto-tracking page.`)
      load()
    } catch {
      setIgnored('Could not ignore it. Try again.')
    }
  }

  return (
    <div style={{ maxWidth: 900 }}>
      <PageHeader title="Notifications" subtitle={unread ? `${unread} unread` : 'You’re all caught up.'}>
        <button className="btn secondary" onClick={readAll} disabled={!unread}>
          <CheckCheck size={16} /> Mark all as read
        </button>
      </PageHeader>
      {ignored && <div className="alert info" style={{ marginBottom: 12 }}>{ignored}</div>}
      <div className="card flush">
        <ul className="list">
          {list.map((n) => {
            const k = KIND[n.kind] || KIND.INFO
            const Icon = k.icon
            return (
              <li key={n.id} className={`notif ${n.is_read ? '' : 'unread'}`} onClick={() => read(n)}>
                <span className="notif-icon">
                  <Icon size={18} />
                </span>
                <div className="notif-body">
                  <div style={{ color: 'var(--text)', fontWeight: n.is_read ? 400 : 600 }}>{n.message}</div>
                  <div className="when">{ago(n.created_at)}</div>
                </div>
                {n.kind === 'AUTOTRACK_ACCOUNT' && !n.is_read &&
                  sameIds(n).map((id) => accounts[id] && (
                    <button key={id} className="btn small" onClick={(e) => (e.stopPropagation(), confirm(n, id))} title={`Save these last digits on ${accounts[id].name}`}>
                      <Check size={14} /> Yes, it's {accounts[id].name}
                    </button>
                  ))}
                {k.action && (
                  <Link to={n.link || k.action[0]} className="btn secondary small">
                    {n.kind === 'AUTOTRACK_ACCOUNT' && sameIds(n).length ? 'Another account' : k.action[1]}
                  </Link>
                )}
                {n.kind === 'AUTOTRACK_ACCOUNT' && n.sender && (
                  <button className="btn ghost small" onClick={(e) => (e.stopPropagation(), read(n), ignore(n))} title={`Don't read messages from ${n.sender} any more`}>
                    <EyeOff size={14} /> Ignore
                  </button>
                )}
                {!n.is_read && <span className="unread-dot" title="Unread" />}
              </li>
            )
          })}
          {!list.length && (
            <li className="empty" style={{ display: 'block' }}>
              <BellOff size={28} />
              No notifications yet.
            </li>
          )}
        </ul>
      </div>
    </div>
  )
}
