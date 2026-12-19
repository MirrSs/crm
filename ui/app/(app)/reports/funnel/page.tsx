"use client"
import { useEffect, useState } from 'react'
import { api } from '@/lib/api'

type FunnelItem = {
  stage_id: number
  stage_name?: string
  is_closed_won: boolean
  is_closed_lost: boolean
  deals_count: number
  deals_amount: number
  win_rate: number
  avg_deal_size: number
}

export default function FunnelReportPage() {
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [pipeline, setPipeline] = useState<number | ''>('')
  const [data, setData] = useState<FunnelItem[]>([])
  const [totalAmount, setTotalAmount] = useState(0)
  const [totalCount, setTotalCount] = useState(0)
  const [pipelines, setPipelines] = useState<{ id: number; name: string }[]>([])
  const [loading, setLoading] = useState(false)

  const today = new Date()
  const firstDay = new Date(today.getFullYear(), today.getMonth(), 1)

  useEffect(() => {
    setStart(formatDate(firstDay))
    setEnd(formatDate(today))
  }, [])

  useEffect(() => {
    ;(async () => {
      const { data } = await api.get('/api/v1/pipelines/', { params: { page: 1, limit: 100 } })
      setPipelines((data as any).pipelines || [])
    })()
  }, [])

  function formatDate(d: Date) { return d.toISOString().slice(0, 10) }

  async function load() {
    if (!start || !end) return
    setLoading(true)
    try {
      const params: any = { start, end }
      if (pipeline) params.pipeline_id = Number(pipeline)
      const { data } = await api.get('/api/v1/stats/funnel/', { params })
      const items: FunnelItem[] = ((data as any).items || [])
      setData(items.slice().sort((a, b) => b.deals_amount - a.deals_amount))
      setTotalAmount(items.reduce((acc, i) => acc + i.deals_amount, 0))
      setTotalCount(items.reduce((acc, i) => acc + i.deals_count, 0))
    } finally { setLoading(false) }
  }

  const closed = data.filter(i => i.is_closed_won || i.is_closed_lost).length
  const won = data.filter(i => i.is_closed_won).length
  const winRate = closed ? (won / closed * 100) : 0

  return (
    <div className="space-y-3">
      <div className="cloud p-3 flex items-center gap-2 flex-wrap">
        <div className="font-medium">Воронка продаж</div>
        <input className="cloud p-2" type="date" value={start} onChange={e=>setStart(e.target.value)} />
        <input className="cloud p-2" type="date" value={end} onChange={e=>setEnd(e.target.value)} />
        <select className="cloud p-2" value={pipeline} onChange={e=>{ const v = e.target.value; setPipeline(v ? Number(v) : '') }}>
          <option value="">Все пайплайны</option>
          {pipelines.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
        <div className="ml-auto" />
        <button className="btn-primary" disabled={loading} onClick={load}>{loading ? '...' : 'Показать'}</button>
      </div>

      <div className="cloud p-3 grid grid-cols-4 gap-3">
        <div>
          <div className="text-xs text-gray-500">Всего сделок</div>
          <div className="text-lg font-semibold">{totalCount}</div>
        </div>
        <div>
          <div className="text-xs text-gray-500">Общая сумма</div>
          <div className="text-lg font-semibold">{totalAmount.toFixed(2)}</div>
        </div>
        <div>
          <div className="text-xs text-gray-500">Закрыто (выигрыш/проигрыш)</div>
          <div className="text-lg font-semibold">{closed}</div>
        </div>
        <div>
          <div className="text-xs text-gray-500">Конверсия в победу</div>
          <div className="text-lg font-semibold">{winRate.toFixed(1)}%</div>
        </div>
      </div>

      <div className="cloud p-0 overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-white/50">
            <tr>
              <th className="text-left p-3">Стадия</th>
              <th className="text-left p-3">Тип</th>
              <th className="text-left p-3">Сделок</th>
              <th className="text-left p-3">Сумма</th>
              <th className="text-left p-3">Конверсия</th>
              <th className="text-left p-3">Средний чек</th>
            </tr>
          </thead>
          <tbody>
            {data.map(i => (
              <tr key={i.stage_id} className="border-t border-white/40">
                <td className="p-3">{i.stage_name || '-'}</td>
                <td className="p-3">{i.is_closed_won ? 'Выигр.' : i.is_closed_lost ? 'Проигрыш' : 'В работе'}</td>
                <td className="p-3">{i.deals_count}</td>
                <td className="p-3">{i.deals_amount.toFixed(2)}</td>
                <td className="p-3">{i.win_rate.toFixed(1)}%</td>
                <td className="p-3">{i.avg_deal_size.toFixed(2)}</td>
              </tr>
            ))}
            {data.length === 0 && (
              <tr><td className="p-3 text-gray-500" colSpan={6}>Нет данных за выбранный период</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
