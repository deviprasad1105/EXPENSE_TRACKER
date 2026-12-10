import { useCallback, useEffect, useState } from 'react'
import { ArrowDownCircle, ArrowUpCircle, Plus, Trash2, Wallet } from 'lucide-react'
import api, { errorMessage, money, niceDate, todayISO } from '../api'
import { useRecordsChanged } from '../components/QuickAdd'
import { checkInvestments } from '../components/InvestPrompt'
import { useAuth } from '../auth'
import { AccountSelect, accountLabel, useAccounts } from '../components/Accounts'
import ReadOnlyNotice from '../components/ReadOnlyNotice'
import { EmptyRow, Msg, PageHeader, StatTile } from '../components/ui'
import DateInput from '../components/DateInput'
import LearnCategory, { learnable } from '../components/LearnCategory'

export default function Funds() {
  const { params, target, user } = useAuth()
  const [list, setList] = useState([])
  const [bal, setBal] = useState(null)
  const [form, setForm] = useState({ fund_date: todayISO(), amount: '', source: '', category: 'Salary', note: '' })
  const [categories, setCategories] = useState([])
  const [offer, setOffer] = useState(null)
  const [msg, setMsg] = useState(null)
  const [accountId, setAccountId] = useState(undefined)
  const [version, setVersion] = useState(0)
  const accounts = useAccounts(version, true)
  const open = accounts.filter((a) => a.is_active)
  const byId = Object.fromEntries(accounts.map((a) => [a.id, a]))

  const load = useCallback(async () => {
    const [f, d, c] = await Promise.all([api.get('/funds', { params }), api.get('/dashboard', { params }), api.get('/funds/categories', { params })])
    setList(f.data)
    setBal(d.data)
    setCategories(c.data)
  }, [params])

  useEffect(() => {
    load().catch((e) => setMsg({ type: 'error', text: errorMessage(e) }))
  }, [load])
  useRecordsChanged(useCallback(() => load().catch(() => {}), [load]))

  const submit = async (e) => {
    e.preventDefault()
    try {
      const source = form.source.trim() || form.category
      const r = await api.post('/funds', { ...form, source, amount: Number(form.amount), note: form.note || null, account_id: accountId ?? null }, { params })
      // Money back from a fund or shares sold: ask which investment it came from
      if (r.data?.id) checkInvestments({ fundIds: [r.data.id] })
      setVersion((v) => v + 1)
      setForm({ ...form, amount: '', source: '', note: '' })
      setMsg({ type: 'ok', text: 'Funds added' })
      load()
    } catch (err) {
      setMsg({ type: 'error', text: errorMessage(err) })
    }
  }

  const remove = async (f) => {
    if (!window.confirm(`Delete the fund entry of ${money(f.amount)}?`)) return
    try {
      await api.delete(`/funds/${f.id}`)
      if (user.role === 'ADMIN') setMsg({ type: 'ok', text: 'Fund entry deleted. A backup was saved (Administration → Backups).' })
      load()
    } catch (err) {
      setMsg({ type: 'error', text: errorMessage(err) })
    }
  }

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })

  const recategorise = async (f, category) => {
    try {
      await api.put(`/funds/${f.id}`, { category })
      setMsg({ type: 'ok', text: `“${f.source}” is now in ${category}` })
      setOffer(learnable(f, f.category, category) ? { kind: 'received', name: f.source, payee_key: f.payee_key, alias_id: f.alias_id, category } : null)
      load()
    } catch (err) {
      setMsg({ type: 'error', text: errorMessage(err) })
    }
  }

  return (
    <div>
      <PageHeader title="Balance" subtitle="Add the money you receive. Your available balance is everything added minus everything spent." />
      <ReadOnlyNotice />
      <Msg msg={msg} />
      {bal && (
        <div className="tiles">
          <StatTile hero negative={bal.balance < 0} icon={Wallet} label="Available balance" value={money(bal.balance)} />
          <StatTile icon={ArrowDownCircle} label="Total added" value={money(bal.total_funds)} />
          <StatTile icon={ArrowUpCircle} label="Total spent" value={money(bal.total_expenses)} />
        </div>
      )}
      {target?.writable && (
        <form className="card" onSubmit={submit}>
          <div className="card-head">
            <h3>Add money</h3>
          </div>
          <div className="form-grid">
            <div>
              <label>Date</label>
              <DateInput value={form.fund_date} onChange={set('fund_date')} required />
            </div>
            <div>
              <label>Amount</label>
              <input type="number" min="0.01" step="0.01" value={form.amount} onChange={set('amount')} required />
            </div>
            <div>
              <label>Category</label>
              <select value={form.category} onChange={set('category')} required>
                {categories.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </div>
            <div>
              <label>Received from</label>
              <input value={form.source} onChange={set('source')} placeholder={`e.g. employer, person (empty: ${form.category})`} maxLength={100} />
            </div>
            <div>
              <label>Note</label>
              <input value={form.note} onChange={set('note')} />
            </div>
            <AccountSelect accounts={open} value={accountId} onChange={setAccountId} label="Received in" />
          </div>
          <div className="form-actions">
            <button className="btn">
              <Plus size={16} /> Add funds
            </button>
          </div>
        </form>
      )}
      {offer && (
        <LearnCategory
          offer={offer}
          onClose={() => setOffer(null)}
          onDone={(text) => {
            setOffer(null)
            setMsg({ type: 'ok', text })
            load()
          }}
        />
      )}
      <div className="card flush">
        <div className="card-head">
          <h3>History</h3>
        </div>
        <div className="table-wrap" style={{ marginTop: 12 }}>
          <table className="table stack">
            <thead>
              <tr>
                <th>Date</th>
                <th>Received from</th>
                <th>Category</th>
                <th>Account</th>
                <th className="num">Amount</th>
                <th>Note</th>
                {target?.writable && <th></th>}
              </tr>
            </thead>
            <tbody>
              {list.map((f) => (
                <tr key={f.id}>
                  <td data-label="Date">{niceDate(f.fund_date, { relative: true })}</td>
                  <td data-label="Source" className="strong stack-title" title={f.raw_name && f.raw_name !== f.source ? `Original: ${f.raw_name}` : undefined}>
                    {f.source} {f.origin === 'UPI' && <span className="badge info">UPI</span>}
                    {f.alias_id && <span className="badge">alias</span>}
                  </td>
                  <td data-label="Category">
                    {f.editable ? (
                      <select value={f.category || 'Money received'} onChange={(e) => recategorise(f, e.target.value)} aria-label={`Category of ${f.source}`}>
                        {(categories.includes(f.category) ? categories : [f.category, ...categories]).filter(Boolean).map((c) => (
                          <option key={c}>{c}</option>
                        ))}
                      </select>
                    ) : (
                      f.category || 'Money received'
                    )}
                  </td>
                  <td data-label="Account" className="muted">{f.account_id && byId[f.account_id] ? accountLabel(byId[f.account_id]) : '—'}</td>
                  <td data-label="Amount" className="num strong" style={{ color: 'var(--success)' }}>+{money(f.amount)}</td>
                  <td data-label="Note" className={`muted ${f.note ? '' : 'stack-hide'}`}>{f.note}</td>
                  {target?.writable && (
                    <td>
                      <div className="actions">
                        <button className="btn ghost small" title="Delete" onClick={() => remove(f)} style={{ color: 'var(--danger)' }}>
                          <Trash2 size={14} />
                        </button>
                      </div>
                    </td>
                  )}
                </tr>
              ))}
              {!list.length && <EmptyRow cols={7}>No funds yet. Add your salary or pocket money to track your balance.</EmptyRow>}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
