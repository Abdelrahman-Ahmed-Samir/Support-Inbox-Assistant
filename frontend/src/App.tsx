import { useEffect, useMemo, useState } from "react"

interface TicketItem {
  id: string
  received_at: string
  channel: string
  from: string
  subject: string
  body: string
  category: string
  priority: string
  summary: string
  suggested_reply: string
  confidence: number
  escalate: boolean
  review_status: "pending" | "approved" | "rejected"
  edited_reply: string | null
}

const API_BASE = "http://localhost:8000"

async function listTickets(): Promise<TicketItem[]> {
  const res = await fetch(`${API_BASE}/api/tickets`)
  if (!res.ok) throw new Error(`Failed to load tickets (${res.status})`)
  return res.json()
}

async function patchReview(
  ticketId: string,
  action: "approve" | "reject" | "reopen",
  editedReply?: string
): Promise<TicketItem> {
  const res = await fetch(`${API_BASE}/api/tickets/${ticketId}/review`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action, edited_reply: editedReply }),
  })
  if (!res.ok) throw new Error(`Review action failed (${res.status})`)
  return res.json()
}

function priorityClass(priority: string) {
  switch (priority) {
    case "urgent": return "badge priority-urgent"
    case "high": return "badge priority-high"
    case "low": return "badge priority-low"
    default: return "badge priority-medium"
  }
}

function statusClass(status: string) {
  switch (status) {
    case "approved": return "status-approved"
    case "rejected": return "status-rejected"
    default: return "status-pending"
  }
}

export default function App() {
  const [tickets, setTickets] = useState<TicketItem[]>([])
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [filter, setFilter] = useState<"all" | "urgent" | "approved" | "rejected" | "pending">("all")
  const [search, setSearch] = useState("")
  const [editedReply, setEditedReply] = useState("")
  const [loadError, setLoadError] = useState<string | null>(null)

  useEffect(() => {
    fetchTickets()
  }, [])

  const fetchTickets = async () => {
    try {
      const data = await listTickets()
      setTickets(data)
      setLoadError(null)
      setSelectedId((prev) => prev ?? (data[0]?.id ?? null))
    } catch (err) {
      setLoadError(
        "Couldn't reach the backend at " + API_BASE + ". Is it running (`make run`)?"
      )
    }
  }

  const filteredTickets = useMemo(() => {
    const searchLower = search.toLowerCase()
    return tickets.filter((t) => {
      if (filter === "urgent" && t.priority !== "urgent") return false
      if (filter === "approved" && t.review_status !== "approved") return false
      if (filter === "rejected" && t.review_status !== "rejected") return false
      if (filter === "pending" && t.review_status !== "pending") return false
      if (!searchLower) return true
      return (
        t.id.toLowerCase().includes(searchLower) ||
        t.subject.toLowerCase().includes(searchLower) ||
        t.summary.toLowerCase().includes(searchLower) ||
        t.category.toLowerCase().includes(searchLower)
      )
    })
  }, [tickets, filter, search])

  const selected = tickets.find((t) => t.id === selectedId) ?? null

  useEffect(() => {
    setEditedReply(selected?.edited_reply ?? selected?.suggested_reply ?? "")
  }, [selectedId, selected?.suggested_reply, selected?.edited_reply])

  const handleReview = async (action: "approve" | "reject" | "reopen") => {
    if (!selected) return
    try {
      const updated = await patchReview(selected.id, action, editedReply)
      setTickets((prev) => prev.map((t) => (t.id === updated.id ? updated : t)))
    } catch (err) {
      console.error(err)
    }
  }

  return (
    <div className="app-root">
      <nav>
        <div className="nav-container">
          <h1 className="nav-brand">Support Inbox Assistant</h1>
          <div className="nav-actions">
            <label className="text-muted">Filter:</label>
            <select value={filter} onChange={(e) => setFilter(e.target.value as any)}>
              <option value="all">All tickets</option>
              <option value="urgent">Urgent only</option>
              <option value="pending">Pending review</option>
              <option value="approved">Approved</option>
              <option value="rejected">Rejected</option>
            </select>
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search tickets..."
            />
          </div>
        </div>
      </nav>

      <main>
        {loadError && <p className="status-rejected">{loadError}</p>}

        <div className="layout">
          <div>
            <h2 className="section-header">Ticket Queue ({filteredTickets.length})</h2>
            <div className="table-wrapper">
              <table>
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Category</th>
                    <th>Priority</th>
                    <th>Summary</th>
                    <th>Confidence</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredTickets.length === 0 && (
                    <tr>
                      <td colSpan={6} className="empty-row">
                        No tickets match the current filter
                      </td>
                    </tr>
                  )}
                  {filteredTickets.map((ticket) => (
                    <tr
                      key={ticket.id}
                      className={ticket.id === selectedId ? "selected" : ""}
                      onClick={() => setSelectedId(ticket.id)}
                    >
                      <td>{ticket.id}</td>
                      <td>{ticket.category}</td>
                      <td><span className={priorityClass(ticket.priority)}>{ticket.priority}</span></td>
                      <td className="summary-cell">{ticket.summary}</td>
                      <td className={ticket.confidence < 0.5 ? "confidence-low" : ""}>
                        {(ticket.confidence * 100).toFixed(0)}%
                      </td>
                      <td className={statusClass(ticket.review_status)}>{ticket.review_status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <h2 className="section-header" style={{ marginTop: "1.5rem" }}>Overview</h2>
            <Stats tickets={tickets} />
          </div>

          <TicketDetail
            ticket={selected}
            editedReply={editedReply}
            onEditedReplyChange={setEditedReply}
            onReview={handleReview}
          />
        </div>
      </main>
    </div>
  )
}

function TicketDetail({
  ticket,
  editedReply,
  onEditedReplyChange,
  onReview,
}: {
  ticket: TicketItem | null
  editedReply: string
  onEditedReplyChange: (value: string) => void
  onReview: (action: "approve" | "reject" | "reopen") => void
}) {
  if (!ticket) {
    return (
      <div className="card-detail">
        <p className="text-muted">Select a ticket from the list to review it.</p>
      </div>
    )
  }

  const isDecided = ticket.review_status !== "pending"

  return (
    <div className="card-detail">
      <div>
        <h2 className="card-title">{ticket.summary}</h2>
        <p className="card-meta">
          {ticket.id} &middot; {ticket.category} &middot; {ticket.priority} &middot; {ticket.channel}
        </p>
      </div>

      {ticket.confidence < 0.5 && (
        <p className="card-footer text-confidence-low">&#9888; Low confidence - human review recommended</p>
      )}
      {ticket.escalate && (
        <p className="card-footer text-confidence-red">&#128680; Flagged for escalation</p>
      )}

      <div className="card-section">
        <h3 className="card-subheader">Original Message</h3>
        <p className="card-text">
          From: {ticket.category === "security" ? "[redacted]" : ticket.from}
          {"\n"}Subject: {ticket.subject || "(no subject)"}
          {"\n\n"}{ticket.body || "(empty message)"}
        </p>
      </div>

      <div className="card-section">
        <h3 className="card-subheader">Reply (editable)</h3>
        <textarea
          rows={4}
          value={editedReply}
          onChange={(e) => onEditedReplyChange(e.target.value)}
          disabled={isDecided}
        />
      </div>

      <div className="card-section">
        <h3 className="card-subheader">Review status: <span className={statusClass(ticket.review_status)}>{ticket.review_status}</span></h3>
        <div className="actions-row">
          <button className="btn btn-approve" onClick={() => onReview("approve")} disabled={isDecided}>
            Approve
          </button>
          <button className="btn btn-reject" onClick={() => onReview("reject")} disabled={isDecided}>
            Reject
          </button>
          <button className="btn" onClick={() => onReview("reopen")} disabled={!isDecided}>
            Reopen
          </button>
        </div>
      </div>
    </div>
  )
}

function Stats({ tickets }: { tickets: TicketItem[] }) {
  const total = tickets.length
  const escalated = tickets.filter((t) => t.escalate).length
  const reviewed = tickets.filter((t) => t.review_status !== "pending").length

  const byCategory: Record<string, number> = {}
  const byPriority: Record<string, number> = {}
  tickets.forEach((t) => {
    byCategory[t.category] = (byCategory[t.category] || 0) + 1
    byPriority[t.priority] = (byPriority[t.priority] || 0) + 1
  })

  return (
    <div className="stat-panel">
      <div className="stat-item">
        <p className="stat-number">{total}</p>
        <p className="text-muted">Total tickets</p>
      </div>
      <div className="stat-item">
        <p className="stat-number">{escalated}</p>
        <p className="text-muted">Escalated</p>
      </div>
      <div className="stat-item">
        <p className="stat-number">{reviewed}</p>
        <p className="text-muted">Reviewed</p>
      </div>
      <div className="stat-item">
        <p className="text-muted">By priority</p>
        <ul className="breakdown">
          {Object.entries(byPriority).map(([pri, count]) => (
            <li key={pri}>{pri}: {count}</li>
          ))}
        </ul>
      </div>
    </div>
  )
}
