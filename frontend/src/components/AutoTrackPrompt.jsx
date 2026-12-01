import { useEffect, useState } from 'react'
import { MessageSquareText } from 'lucide-react'
import { errorMessage } from '../api'
import { hasFeature } from '../auth'
import { AutoTrack, turnOnEverything } from '../autotrack'
import Modal from './Modal'
import { Alert } from './ui'

// "Not now" waits this long before asking again (kept on the phone)
const LATER_KEY = 'autotrack-prompt-later'
const ASK_AGAIN_DAYS = 7

const askedRecently = () => {
  try {
    return Date.now() - Number(localStorage.getItem(LATER_KEY) || 0) < ASK_AGAIN_DAYS * 86_400_000
  } catch {
    return false
  }
}

/**
 * Android app: when the app opens and this phone doesn't track yet, ask for permission to read bank SMS and turn
 * everything on (recording automatically), so nobody has to set it up. Also shown on phones that had the app
 * before, the first time they open this version. Older messages are added from Auto-tracking → Add past records.
 */
export default function AutoTrackPrompt({ user, paused }) {
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [denied, setDenied] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!AutoTrack || !hasFeature(user, 'upi') || askedRecently()) return
    AutoTrack.status()
      .then((s) => !(s.linked && s.sms) && setOpen(true))
      .catch(() => {})
  }, [user])

  const later = () => {
    try {
      localStorage.setItem(LATER_KEY, String(Date.now()))
    } catch {
      /* storage blocked: asked again next time */
    }
    setOpen(false)
  }

  const allow = async () => {
    setBusy(true)
    setError('')
    try {
      const status = await turnOnEverything()
      if (!status.sms) {
        // Android stops asking after "Don't allow" twice: then only its settings screen can allow it
        setDenied(true)
        return
      }
      setOpen(false)
      // So Android doesn't put the app to sleep and delay sending (one Allow / Deny question)
      if (!status.batteryFree) await AutoTrack.requestBatteryFree().catch(() => {})
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  // Waits while another pop-up (the welcome tour) is open
  if (!open || paused) return null
  return (
    <Modal title="Track your spending automatically" onClose={later}>
      <div style={{ display: 'flex', gap: 14, alignItems: 'flex-start' }}>
        <MessageSquareText size={36} style={{ flexShrink: 0, color: 'var(--primary)' }} />
        <div>
          <p>
            Expense Tracker can read your <b>bank and card SMS</b> and add each payment for you, with its amount, shop and category.
            You’ll get a notification for each one. To add older messages, use <b>Auto-tracking → Add past records</b>.
          </p>
          <p className="muted">
            Only messages from banks and payment apps about money are read. Personal messages and one-time passwords are never read or sent.
          </p>
          {denied && (
            <Alert type="warn">
              Android didn’t allow reading SMS. Open the app’s settings, tap <b>Permissions → SMS → Allow</b>, then come back and tap Allow again.
            </Alert>
          )}
          {error && <Alert type="error">{error}</Alert>}
        </div>
      </div>
      <div className="modal-actions" style={{ display: 'flex', gap: 8, justifyContent: 'flex-end', marginTop: 16 }}>
        <button className="btn secondary" onClick={later} disabled={busy}>
          Not now
        </button>
        {denied ? (
          <button className="btn secondary" onClick={() => AutoTrack.openAppSettings().catch(() => {})} disabled={busy}>
            Open settings
          </button>
        ) : null}
        <button className="btn" onClick={allow} disabled={busy}>
          {busy ? 'Turning on…' : 'Allow'}
        </button>
      </div>
    </Modal>
  )
}
