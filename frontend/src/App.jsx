import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { isAndroidApp } from './api'
import { canUseSplits, hasFeature, useAuth } from './auth'
import Layout from './components/Layout'
import PasscodeGate from './components/Passcode'
import Login from './pages/Login'
import Register from './pages/Register'
import Dashboard from './pages/Dashboard'
import DailyEntry from './pages/DailyEntry'
import Expenses from './pages/Expenses'
import Funds from './pages/Funds'
import Reports from './pages/Reports'
import Sharing from './pages/Sharing'
import Notifications from './pages/Notifications'
import Admin from './pages/Admin'
import Organisation from './pages/Organisation'
import Profile from './pages/Profile'
import Settings from './pages/Settings'
import ForgotPassword from './pages/ForgotPassword'
import VerifyEmail from './pages/VerifyEmail'
import RecoverAccount from './pages/RecoverAccount'
import Splits from './pages/Splits'
import SplitGroup from './pages/SplitGroup'
import Subscriptions from './pages/Subscriptions'
import ImportRecords from './pages/Import'
import ImportHistory from './pages/ImportHistory'
import ImportPurge from './pages/ImportPurge'
import UpiTracker from './pages/UpiTracker'
import AutoTracking from './pages/AutoTracking'
import CreditCards from './pages/CreditCards'
import Vouchers from './accounting/Vouchers'
import Ledgers from './accounting/Ledgers'
import AccountingReports from './accounting/Reports'
import BankReconciliation from './accounting/Bank'
import AccountingSettings from './accounting/AccountingSettings'

function Protected({ children, adminOnly, orgAdminOnly }) {
  const { user, loading, serverDown, refresh, logout } = useAuth()
  if (loading) return <div className="center">Loading…</div>
  if (!user && serverDown)
    return (
      <div className="center">
        <div className="card" style={{ maxWidth: 420, textAlign: 'center' }}>
          <h3>Can’t reach the server</h3>
          <p className="muted">The backend at /api isn’t responding. You’re still signed in, so try again once it’s running.</p>
          <div className="actions" style={{ justifyContent: 'center' }}>
            <button className="btn" onClick={refresh}>Retry</button>
            <button className="btn secondary" onClick={logout}>Sign out</button>
          </div>
        </div>
      </div>
    )
  if (!user) return <Navigate to="/login" replace />
  if (adminOnly && user.role !== 'ADMIN') return <Navigate to="/" replace />
  if (orgAdminOnly && user.role !== 'ORG_ADMIN') return <Navigate to="/" replace />
  return children
}

/** Pages of a feature the user's plan doesn't include send them to one it does. */
function Feature({ name, children }) {
  const { user } = useAuth()
  if (name === 'split' ? canUseSplits(user) : hasFeature(user, name)) return children
  if (name === 'expense' && canUseSplits(user)) return <Navigate to="/splits" replace />
  if (name === 'expense' && hasFeature(user, 'subscription')) return <Navigate to="/subscriptions" replace />
  return <NoFeatures />
}

function NoFeatures() {
  return (
    <div className="card" style={{ maxWidth: 520 }}>
      <h3>Nothing is enabled for your account yet</h3>
      <p className="muted">Ask an administrator to add expense tracking, split bills or subscriptions to your plan.</p>
    </div>
  )
}

// The "new version" prompt is only for the Android app; the website never loads it
const AppUpdateGate = isAndroidApp ? lazy(() => import('./components/AppUpdateGate')) : null

export default function App() {
  return (
    <>
    {AppUpdateGate && (
      <Suspense fallback={null}>
        <AppUpdateGate />
      </Suspense>
    )}
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/verify-email" element={<VerifyEmail />} />
      {/* Reset emails no longer carry a link: older links lead to sign-in, where the temporary password works */}
      <Route path="/reset-password" element={<Navigate to="/login" replace />} />
      <Route path="/recover-account" element={<RecoverAccount />} />
      <Route
        element={
          <Protected>
            <PasscodeGate>
              <Layout />
            </PasscodeGate>
          </Protected>
        }
      >
        <Route index element={<Feature name="expense"><Dashboard /></Feature>} />
        <Route path="daily" element={<Feature name="expense"><DailyEntry /></Feature>} />
        <Route path="expenses" element={<Feature name="expense"><Expenses /></Feature>} />
        {/* Daily items are managed on Daily Entry now: the old page's address opens them there */}
        <Route path="items" element={<Navigate to="/daily?manage=1" replace />} />
        <Route path="funds" element={<Feature name="expense"><Funds /></Feature>} />
        <Route path="cards" element={<Feature name="expense"><CreditCards /></Feature>} />
        <Route path="investments" element={<Navigate to="/accounting/reports?r=investments" replace />} />
        <Route path="reports" element={<Feature name="expense"><Reports /></Feature>} />
        <Route path="sharing" element={<Feature name="expense"><Sharing /></Feature>} />
        <Route path="import" element={<Feature name="expense"><ImportRecords /></Feature>} />
        <Route path="import/history" element={<Feature name="expense"><ImportHistory /></Feature>} />
        <Route path="import/purge" element={<Feature name="expense"><ImportPurge /></Feature>} />
        <Route path="splits" element={<Feature name="split"><Splits /></Feature>} />
        <Route path="splits/:groupId" element={<Feature name="split"><SplitGroup /></Feature>} />
        <Route path="upi" element={<Feature name="upi"><UpiTracker /></Feature>} />
        <Route path="auto-tracking" element={<Feature name="upi"><AutoTracking /></Feature>} />
        <Route path="subscriptions" element={<Feature name="subscription"><Subscriptions /></Feature>} />
        <Route path="accounting/vouchers" element={<Feature name="accounting"><Vouchers /></Feature>} />
        <Route path="accounting/ledgers" element={<Feature name="accounting"><Ledgers /></Feature>} />
        <Route path="accounting/reports" element={<Feature name="accounting"><AccountingReports /></Feature>} />
        <Route path="accounting/bank" element={<Feature name="accounting"><BankReconciliation /></Feature>} />
        <Route path="accounting/settings" element={<Feature name="accounting"><AccountingSettings /></Feature>} />
        <Route path="notifications" element={<Notifications />} />
        <Route path="profile" element={<Profile />} />
        <Route path="settings" element={<Settings />} />
        <Route
          path="admin"
          element={
            <Protected adminOnly>
              <Admin />
            </Protected>
          }
        />
        <Route
          path="organisation"
          element={
            <Protected orgAdminOnly>
              <Organisation />
            </Protected>
          }
        />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
    </>
  )
}
