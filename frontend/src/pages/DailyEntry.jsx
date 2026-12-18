import { useCallback, useEffect, useState } from 'react'
import { checkInvestments } from '../components/InvestPrompt'
import { Link, useSearchParams } from 'react-router-dom'
import { CheckCircle2, Plus, Star, X } from 'lucide-react'
import api, { errorMessage, money, niceDate, todayISO } from '../api'
import { useRecordsChanged } from '../components/QuickAdd'
import { useAuth } from '../auth'
import { AccountSelect, accountLabel, useAccounts } from '../components/Accounts'
import ReadOnlyNotice from '../components/ReadOnlyNotice'
import { EmptyRow, Msg, PageHeader } from '../components/ui'
import DateInput from '../components/DateInput'
import DailyItemsManager from '../components/DailyItemsManager'

const emptyExtra = () => ({ item_name: '', category: 'General', quantity: 1, amount: '', note: '' })
const sameName = (a, b) => (a || '').trim().toLowerCase() === (b || '').trim().toLowerCase()

// Where a saved expense came from, shown beside it: everything recorded on the day is listed, not only Daily Entry's
function sourceOf(e) {
  if (e.daily_item_id) return ['Daily item', 'ok']
  if (e.is_extra) return ['Extra', '']
  if (e.origin === 'UPI') return ['UPI', 'info']
  if (e.origin === 'SMS') return ['Auto-tracked', 'info']
  return ['Added', '']
}

export default function DailyEntry() {
  const { params, target } = useAuth()
  const [day, setDay] = useState(todayISO())
  const [rows, setRows] = useState([])
  const [extras, setExtras] = useState([])
  const [saved, setSaved] = useState([])
  const [categories, setCategories] = useState([])
  const [msg, setMsg] = useState(null)
  const [accountId, setAccountId] = useState(undefined)
  const [accountsVersion, setAccountsVersion] = useState(0)
  const accounts = useAccounts(accountsVersion)
  const [allItems, setAllItems] = useState([])
  // The daily items pop-up (it was its own page, /items, which now opens it here)
  const [searchParams, setSearchParams] = useSearchParams()
  const [managing, setManaging] = useState(searchParams.get('manage') === '1')
  const closeManager = useCallback(() => {
    setManaging(false)
    if (searchParams.has('manage')) setSearchParams({}, { replace: true })
  }, [searchParams, setSearchParams])

  const load = useCallback(async () => {
    const [items, existing, cats] = await Promise.all([
      api.get('/daily-items', { params }),
      api.get('/expenses', { params: { ...params, start: day, end: day } }),
      api.get('/expenses/categories', { params }),
    ])
    const savedItemIds = new Set(existing.data.map((e) => e.daily_item_id).filter(Boolean))
    // Already recorded on the day: saved from this item, or an expense of the same name (e.g. the auto-tracked
    // payment an item was made from), so it isn't saved twice
    const isSaved = (it) => savedItemIds.has(it.id) || existing.data.some((e) => !e.daily_item_id && sameName(e.item_name, it.name))
    setAllItems(items.data)
    setRows(
      items.data.filter((it) => it.is_active).map((it) => ({
        ...it,
        include: !isSaved(it),
        quantity: it.default_quantity,
        unit: Number(it.default_amount),
        amount: Number(it.default_amount) * it.default_quantity,
        alreadySaved: isSaved(it),
      })),
    )
    setSaved(existing.data)
    setCategories(cats.data)
    setExtras([])
  }, [params, day])

  useEffect(() => {
    load().catch((e) => setMsg({ type: 'error', text: errorMessage(e) }))
  }, [load])
  useRecordsChanged(useCallback(() => load().catch(() => {}), [load]))

  const updateRow = (i, patch) =>
    setRows((rs) =>
      rs.map((r, idx) => {
        if (idx !== i) return r
        const next = { ...r, ...patch }
        // Constant items: amount always follows the fixed unit price × quantity
        if (next.is_constant) next.amount = next.unit * Number(next.quantity || 0)
        return next
      }),
    )
  const updateExtra = (i, patch) => setExtras((xs) => xs.map((x, idx) => (idx === i ? { ...x, ...patch } : x)))

  const selected = rows.filter((r) => r.include && Number(r.amount) > 0)
  const validExtras = extras.filter((x) => x.item_name.trim() && Number(x.amount) > 0)
  const total = [...selected, ...validExtras].reduce((s, r) => s + Number(r.amount), 0)

  const save = async () => {
    const items = [
      ...selected.map((r) => ({
        expense_date: day,
        item_name: r.name,
        category: r.category,
        quantity: Number(r.quantity),
        amount: Number(r.amount),
        daily_item_id: r.id,
        is_extra: false,
      })),
      ...validExtras.map((x) => ({
        expense_date: day,
        item_name: x.item_name.trim(),
        category: x.category,
        quantity: Number(x.quantity),
        amount: Number(x.amount),
        note: x.note || null,
        is_extra: true,
      })),
    ]
    if (!items.length) return setMsg({ type: 'error', text: 'Nothing to save. Select at least one item.' })
    const from = accounts.find((a) => a.id === accountId)
    if (!window.confirm(`Save ${items.length} item(s) totalling ${money(total)} for ${day}${from ? `, paid from ${accountLabel(from)}` : ''}?\n\nYou can edit them later on the Expenses page.`))
      return
    try {
      const r = await api.post('/expenses/daily', { expense_date: day, items, account_id: accountId ?? null }, { params })
      checkInvestments({ expenseIds: r.data.map((x) => x.id) })
      setAccountsVersion((v) => v + 1)
      setMsg({ type: 'ok', text: `Saved ${items.length} item(s) for ${day}.` })
      await load()
    } catch (e) {
      setMsg({ type: 'error', text: errorMessage(e) })
    }
  }

  // An expense already recorded becomes a daily item: its name, category, quantity and price per unit
  const makeDaily = async (e) => {
    const unit = Math.round((Number(e.amount) / (e.quantity || 1)) * 100) / 100
    if (!window.confirm(`Add "${e.item_name}" (${money(unit)} each) to your daily items?\n\nDaily Entry will then fill it in for you every day.`)) return
    try {
      await api.post(
        '/daily-items',
        { name: e.item_name.slice(0, 100), category: (e.category || 'General').slice(0, 50), default_amount: unit, default_quantity: e.quantity || 1, is_constant: true, is_active: true, sort_order: 0 },
        { params },
      )
      setMsg({ type: 'ok', text: `"${e.item_name}" is now a daily item.` })
      await load()
    } catch (err) {
      setMsg({ type: 'error', text: errorMessage(err) })
    }
  }
  const isDailyItem = (e) => e.daily_item_id || allItems.some((it) => sameName(it.name, e.item_name))

  const ro = !target?.writable
  const nothingToSave = !selected.length && !validExtras.length
  const savedTotal = saved.reduce((s, e) => s + Number(e.amount), 0)

  return (
    <div>
      <PageHeader title="Daily Entry" subtitle="Check your daily items, add anything extra, then confirm and save.">
        <label>Date</label>
        <DateInput value={day} max={todayISO()} onChange={(e) => setDay(e.target.value)} />
      </PageHeader>
      <ReadOnlyNotice />
      <Msg msg={msg} />
      {managing && <DailyItemsManager onClose={closeManager} onChanged={() => load().catch(() => {})} />}

      {!ro && (
        <>
          <div className="card flush">
            <div className="card-head">
              <div>
                <h3>Daily items</h3>
                <p>Untick anything you didn’t buy on this day.</p>
              </div>
              <button className="btn secondary small" onClick={() => setManaging(true)}>
                Manage items
              </button>
            </div>
            <div className="table-wrap" style={{ marginTop: 12 }}>
              <table className="table">
                <thead>
                  <tr>
                    <th style={{ width: 40 }}></th>
                    <th>Item</th>
                    <th>Category</th>
                    <th>Type</th>
                    <th className="num">Qty</th>
                    <th className="num">Amount</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r, i) => (
                    <tr key={r.id} className={r.include ? '' : 'dim'}>
                      <td>
                        <input type="checkbox" checked={r.include} onChange={(e) => updateRow(i, { include: e.target.checked })} aria-label={`Include ${r.name}`} />
                      </td>
                      <td className="strong">
                        {r.name} {r.alreadySaved && <span className="badge">already saved</span>}
                      </td>
                      <td>{r.category}</td>
                      <td>
                        <span className={`badge ${r.is_constant ? 'info' : ''}`}>{r.is_constant ? 'Same price' : 'Price changes'}</span>
                      </td>
                      <td className="num">
                        <input className="w-num" type="number" min="1" value={r.quantity} onChange={(e) => updateRow(i, { quantity: e.target.value })} />
                      </td>
                      <td className="num">
                        {r.is_constant ? (
                          <b>{money(r.amount)}</b>
                        ) : (
                          <input className="w-amt" type="number" min="0" step="0.01" value={r.amount} onChange={(e) => updateRow(i, { amount: e.target.value })} />
                        )}
                      </td>
                    </tr>
                  ))}
                  {!rows.length && (
                    <EmptyRow cols={6}>
                      You have no daily items yet.{' '}
                      <button className="link-btn" onClick={() => setManaging(true)}>Set up your daily items</button> such as chai, milk or
                      your bus fare, or use Make daily on something you already recorded below.
                    </EmptyRow>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          <div className="card">
            <div className="card-head">
              <div>
                <h3>Extra items</h3>
                <p>Anything that isn’t on your daily list.</p>
              </div>
              <button className="btn secondary small" onClick={() => setExtras([...extras, emptyExtra()])}>
                <Plus size={14} /> Add extra item
              </button>
            </div>
            {extras.map((x, i) => (
              <div className="extra-row" key={i}>
                <input placeholder="Item name" value={x.item_name} onChange={(e) => updateExtra(i, { item_name: e.target.value })} />
                <select value={x.category} onChange={(e) => updateExtra(i, { category: e.target.value })}>
                  {categories.map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
                <input className="w-num" type="number" min="1" value={x.quantity} onChange={(e) => updateExtra(i, { quantity: e.target.value })} aria-label="Quantity" />
                <input className="w-amt" type="number" min="0" step="0.01" placeholder="Amount" value={x.amount} onChange={(e) => updateExtra(i, { amount: e.target.value })} />
                <input placeholder="Note (optional)" value={x.note} onChange={(e) => updateExtra(i, { note: e.target.value })} />
                <button className="btn ghost small" onClick={() => setExtras(extras.filter((_, idx) => idx !== i))} aria-label="Remove">
                  <X size={16} />
                </button>
              </div>
            ))}
            {!extras.length && <p className="muted" style={{ margin: 0 }}>No extra items added.</p>}
          </div>

          <div className="card row-between">
            <div>
              <div className="tile-label">Total to save</div>
              <div className="tile-value">{money(total)}</div>
            </div>
            <div className="filters" style={{ alignItems: 'flex-end' }}>
            <AccountSelect accounts={accounts} value={accountId} onChange={setAccountId} />
            <button className="btn" onClick={save} disabled={nothingToSave}>
              <CheckCircle2 size={16} /> Confirm &amp; Save
            </button>
            </div>
            {nothingToSave && (
              <p className="muted small" style={{ margin: '8px 0 0', flexBasis: '100%', textAlign: 'right' }}>
                Nothing new to save: tick a daily item or add an extra item.
              </p>
            )}
          </div>
        </>
      )}

      <div className="card flush">
        <div className="card-head">
          <div>
            <h3>All expenses · {niceDate(day, { relative: true, weekday: true })}</h3>
            <p>
              {money(savedTotal)} in {saved.length} entries, however they were recorded. To edit or delete one, go to{' '}
              <Link to="/expenses">Expenses</Link>.
            </p>
          </div>
          {ro && (
            <button className="btn secondary small" onClick={() => setManaging(true)}>
              Daily items
            </button>
          )}
        </div>
        <div className="table-wrap" style={{ marginTop: 12 }}>
          <table className="table">
            <thead>
              <tr>
                <th>Item</th>
                <th>Category</th>
                <th>From</th>
                <th className="num">Qty</th>
                <th className="num">Amount</th>
                {!ro && <th></th>}
              </tr>
            </thead>
            <tbody>
              {saved.map((e) => {
                const [from, tone] = sourceOf(e)
                return (
                  <tr key={e.id}>
                    <td className="strong">{e.item_name}</td>
                    <td>{e.category}</td>
                    <td>
                      <span className={`badge ${tone}`}>{from}</span>
                    </td>
                    <td className="num">{e.quantity}</td>
                    <td className="num strong">{money(e.amount)}</td>
                    {!ro && (
                      <td className="num">
                        {!isDailyItem(e) && (
                          <button className="btn ghost small" title="Make it a daily item" onClick={() => makeDaily(e)}>
                            <Star size={14} /> Make daily
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                )
              })}
              {!saved.length && <EmptyRow cols={ro ? 5 : 6}>Nothing recorded for this day yet.</EmptyRow>}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
