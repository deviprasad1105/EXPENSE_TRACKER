import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AtSign, BellOff, BellRing, EyeOff, Landmark, Gauge, CalendarX2, CheckCheck, Info, Repeat, Share2, ShieldAlert, Smartphone, SplitSquareHorizontal, UserCheck, UserX, Users } from 'lucide-react'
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
                {k.action && (
                  <Link to={n.link || k.action[0]} className="btn secondary small">
                    {k.action[1]}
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
