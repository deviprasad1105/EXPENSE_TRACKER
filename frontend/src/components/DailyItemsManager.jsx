import { useCallback, useEffect, useRef, useState } from 'react'
import { Check, Pencil, Plus, Power, Trash2 } from 'lucide-react'
import api, { errorMessage, money } from '../api'
import { useAuth } from '../auth'
import Modal from './Modal'
import { CategoryTiles } from './QuickAdd'
import { EmptyRow, Msg } from './ui'

const blank = { name: '', category: 'General', default_amount: '', default_quantity: 1, is_constant: true, is_active: true, sort_order: 0 }

/** Your daily items (what Daily Entry fills in each day): add, edit, switch off or remove them, in a pop-up on
 *  Daily Entry. `onChanged` runs after every change, so the page shows the new list. */
export default function DailyItemsManager({ onClose, onChanged }) {
  const { params, target } = useAuth()
  const [items, setItems] = useState([])
  const [categories, setCategories] = useState([])
  const [form, setForm] = useState(blank)
  const [editId, setEditId] = useState(null)
  const [msg, setMsg] = useState(null)
  const formRef = useRef(null)
  const amountRef = useRef(null)

  const load = useCallback(async () => {
    const [r, c] = await Promise.all([api.get('/daily-items', { params }), api.get('/expenses/categories', { params })])
    setItems(r.data)
    setCategories(c.data)
  }, [params])

  useEffect(() => {
    load().catch((e) => setMsg({ type: 'error', text: errorMessage(e) }))
  }, [load])

  const changed = async () => {
    await load()
    onChanged?.()
  }

  const submit = async (e) => {
    e.preventDefault()
    if (!(Number(form.default_amount) > 0) && form.is_constant) {
      amountRef.current?.focus()
      return setMsg({ type: 'error', text: 'Enter the price for one' })
    }
    const body = {
      ...form, name: form.name.trim() || form.category, default_amount: Number(form.default_amount || 0),
      default_quantity: Math.max(1, Number(form.default_quantity) || 1), sort_order: Number(form.sort_order) || 0,
    }
    try {
      if (editId) await api.put(`/daily-items/${editId}`, body)
      else await api.post('/daily-items', body, { params })
      setForm(blank)
      setEditId(null)
      setMsg({ type: 'ok', text: editId ? 'Item updated' : 'Item added' })
      await changed()
    } catch (err) {
      setMsg({ type: 'error', text: errorMessage(err) })
    }
  }

  const run = async (call) => {
    try {
      await call()
      await changed()
    } catch (err) {
      setMsg({ type: 'error', text: errorMessage(err) })
    }
  }
  const toggleActive = (it) => run(() => api.put(`/daily-items/${it.id}`, { ...it, is_active: !it.is_active }))
  const remove = (it) => {
    if (!window.confirm(`Remove "${it.name}" from your daily items? Expenses you already saved are not changed.`)) return
    run(() => api.delete(`/daily-items/${it.id}`))
  }

  const ro = !target?.writable
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  return (
    <Modal
      wide
      title="My daily items"
      subtitle="Things you buy every day. Set them up once, like Quick add, and Daily Entry fills them in each day for one tap to save."
      onClose={onClose}
    >
      <Msg msg={msg} />

      {!ro && (
        <form className="quick-add daily-item-form" onSubmit={submit} ref={formRef}>
          <h4 style={{ margin: 0 }}>{editId ? `Edit ${form.name || 'item'}` : 'Add a daily item'}</h4>

          <label className="qa-amount">
            <span>₹</span>
            <input ref={amountRef} type="number" inputMode="decimal" min="0" step="0.01" placeholder="0" value={form.default_amount}
                   onChange={set('default_amount')} aria-label="Price for one" />
          </label>

          <CategoryTiles categories={categories} value={form.category} onChange={(category) => setForm((f) => ({ ...f, category }))} />

          <div className="field">
            <label>What is it? (optional)</label>
            <input value={form.name} maxLength={100} placeholder={`e.g. Chai (else “${form.category}”)`} onChange={set('name')} />
          </div>

          <div className="field">
            <label>How many a day</label>
            <div className="qa-chips">
              {[1, 2, 3].map((n) => (
                <button type="button" key={n} className={Number(form.default_quantity) === n ? 'on' : ''} onClick={() => setForm((f) => ({ ...f, default_quantity: n }))}>{n}</button>
              ))}
              <input type="number" min="1" value={form.default_quantity} onChange={set('default_quantity')} aria-label="Another quantity" style={{ width: 90 }} />
            </div>
          </div>

          <div className="field">
            <label>Price</label>
            <div className="qa-chips">
              <button type="button" className={form.is_constant ? 'on' : ''} onClick={() => setForm((f) => ({ ...f, is_constant: true }))}>Same every day</button>
              <button type="button" className={form.is_constant ? '' : 'on'} onClick={() => setForm((f) => ({ ...f, is_constant: false }))}>Changes, I'll type it</button>
            </div>
          </div>

          <div className="form-actions">
            {editId && (
              <button type="button" className="btn secondary" onClick={() => { setEditId(null); setForm(blank) }}>
                Cancel
              </button>
            )}
            <button className="btn">
              {editId ? <><Check size={16} /> Update item</> : <><Plus size={16} /> Add item</>}
            </button>
          </div>
        </form>
      )}

      <div className="table-wrap" style={{ marginTop: 12 }}>
        <table className="table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Category</th>
              <th className="num">Price</th>
              <th className="num">Qty</th>
              <th>Type</th>
              <th>Status</th>
              {!ro && <th></th>}
            </tr>
          </thead>
          <tbody>
            {items.map((it) => (
              <tr key={it.id} className={it.is_active ? '' : 'dim'}>
                <td className="strong">{it.name}</td>
                <td>{it.category}</td>
                <td className="num">{money(it.default_amount)}</td>
                <td className="num">{it.default_quantity}</td>
                <td>
                  <span className={`badge ${it.is_constant ? 'info' : ''}`}>{it.is_constant ? 'Same price' : 'Price changes'}</span>
                </td>
                <td>
                  <span className={`badge ${it.is_active ? 'ok' : ''}`}>{it.is_active ? 'Active' : 'Inactive'}</span>
                </td>
                {!ro && (
                  <td>
                    <div className="actions">
                      <button
                        className="btn ghost small"
                        title="Edit"
                        aria-label="Edit"
                        onClick={() => { setEditId(it.id); setForm({ ...it }); setMsg(null); formRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }) }}
                      >
                        <Pencil size={14} />
                      </button>
                      <button className="btn ghost small" title={it.is_active ? 'Disable' : 'Enable'} aria-label={it.is_active ? 'Disable' : 'Enable'} onClick={() => toggleActive(it)}>
                        <Power size={14} />
                      </button>
                      <button className="btn ghost small" title="Delete" aria-label="Delete" onClick={() => remove(it)} style={{ color: 'var(--danger)' }}>
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </td>
                )}
              </tr>
            ))}
            {!items.length && <EmptyRow cols={ro ? 6 : 7}>No daily items yet. Add the things you buy every day.</EmptyRow>}
          </tbody>
        </table>
      </div>
    </Modal>
  )
}
