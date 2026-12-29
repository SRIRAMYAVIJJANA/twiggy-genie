
import { useEffect, useMemo, useState } from 'react'
import { createPortal } from 'react-dom'
import './ConversationHistoryDrawer.css'

const API_URL = import.meta.env.VITE_API_URL

async function readResponse(response, fallback) {
  const text = await response.text()
  let data = {}

  if (text.trim()) {
    try {
      data = JSON.parse(text)
    } catch {
      throw new Error(response.ok ? 'The server returned an invalid response.' : text)
    }
  }

  if (!response.ok) {
    throw new Error(data.detail || data.message || fallback)
  }

  return data
}

function getGroup(dateValue) {
  if (!dateValue) return 'Older'

  const date = new Date(dateValue)
  if (Number.isNaN(date.getTime())) return 'Older'

  const today = new Date()
  today.setHours(0, 0, 0, 0)

  const yesterday = new Date(today)
  yesterday.setDate(yesterday.getDate() - 1)

  const sevenDaysAgo = new Date(today)
  sevenDaysAgo.setDate(sevenDaysAgo.getDate() - 7)

  if (date >= today) return 'Today'
  if (date >= yesterday) return 'Yesterday'
  if (date >= sevenDaysAgo) return 'Previous 7 Days'
  return 'Older'
}

function ConversationHistoryDrawer({
  open,
  accessToken,
  onClose,
  onNavigate
}) {
  const [conversations, setConversations] = useState([])
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(false)
  const [openingId, setOpeningId] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!open || !accessToken) return

    let active = true

    async function loadConversations() {
      setLoading(true)
      setError('')

      try {
        const response = await fetch(`${API_URL}/conversations`, {
          headers: {
            Authorization: `Bearer ${accessToken}`
          }
        })

        const data = await readResponse(
          response,
          'Could not load your conversations.'
        )

        if (active) {
          setConversations(
            Array.isArray(data.conversations) ? data.conversations : []
          )
        }
      } catch (err) {
        if (active) setError(err.message)
      } finally {
        if (active) setLoading(false)
      }
    }

    loadConversations()

    return () => {
      active = false
    }
  }, [open, accessToken])

  useEffect(() => {
    if (!open) return

    function handleEscape(event) {
      if (event.key === 'Escape') onClose()
    }

    document.addEventListener('keydown', handleEscape)
    return () => document.removeEventListener('keydown', handleEscape)
  }, [open, onClose])

  const groups = useMemo(() => {
    const normalizedSearch = search.trim().toLowerCase()

    const filtered = conversations
      .filter((conversation) => {
        const title = conversation.title || 'New conversation'
        const preview = conversation.preview || ''

        return (
          !normalizedSearch ||
          title.toLowerCase().includes(normalizedSearch) ||
          preview.toLowerCase().includes(normalizedSearch)
        )
      })
      .sort((a, b) => {
        return new Date(b.updated_at || 0) - new Date(a.updated_at || 0)
      })

    const groupNames = ['Today', 'Yesterday', 'Previous 7 Days', 'Older']

    return groupNames
      .map((name) => ({
        name,
        items: filtered.filter(
          (conversation) => getGroup(conversation.updated_at) === name
        )
      }))
      .filter((group) => group.items.length > 0)
  }, [conversations, search])

  async function openConversation(conversation) {
    if (!accessToken || openingId) return

    setOpeningId(conversation.conversation_id)
    setError('')

    try {
      const response = await fetch(
        `${API_URL}/conversations/${encodeURIComponent(conversation.conversation_id)}`,
        {
          headers: {
            Authorization: `Bearer ${accessToken}`
          }
        }
      )

      const data = await readResponse(
        response,
        'Could not open this conversation.'
      )

      window.dispatchEvent(
        new CustomEvent('twiggy:restore-conversation', {
          detail: data
        })
      )

      onNavigate('home')
      onClose()
    } catch (err) {
      setError(err.message)
    } finally {
      setOpeningId(null)
    }
  }

  function startNewChat() {
    window.dispatchEvent(new Event('twiggy:new-conversation'))
    onNavigate('home')
    onClose()
  }

  if (!open) return null

  return createPortal(
    <div
      className="history-drawer-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose()
      }}
    >
      <aside
        className="history-drawer"
        role="dialog"
        aria-modal="true"
        aria-label="Chat history"
      >
        <div className="history-drawer-header">
          <div>
            <span className="history-drawer-eyebrow">TWIGGY GENIE</span>
            <h2>Your conversations</h2>
            <p>Pick up right where you left off.</p>
          </div>

          <button
            type="button"
            className="history-drawer-close"
            onClick={onClose}
            aria-label="Close chat history"
          >
            ×
          </button>
        </div>

        <button
          type="button"
          className="history-new-chat"
          onClick={startNewChat}
          disabled={Boolean(openingId)}
        >
          <span>＋</span>
          New chat
        </button>

        <label className="history-search">
          <span aria-hidden="true">⌕</span>
          <input
            type="search"
            placeholder="Search your conversations"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </label>

        {loading && (
          <p className="history-drawer-status">
            Loading your conversations...
          </p>
        )}

        {error && (
          <p className="history-drawer-error">{error}</p>
        )}

        {!loading && !error && conversations.length === 0 && (
          <div className="history-drawer-empty">
            <span>💬</span>
            <strong>No conversations yet</strong>
            <p>Your saved chats will appear here.</p>
          </div>
        )}

        {!loading && conversations.length > 0 && groups.length === 0 && (
          <p className="history-drawer-status">
            No conversations match that search.
          </p>
        )}

        <div className="history-drawer-list">
          {groups.map((group) => (
            <section className="history-group" key={group.name}>
              <h3>{group.name}</h3>

              {group.items.map((conversation) => (
                <button
                  type="button"
                  className="history-conversation"
                  key={conversation.conversation_id}
                  onClick={() => openConversation(conversation)}
                  disabled={Boolean(openingId)}
                >
                  <span className="history-conversation-icon">💬</span>

                  <span className="history-conversation-content">
                    <strong>
                      {conversation.title || 'New conversation'}
                    </strong>
                    <span>
                      {conversation.preview || 'Continue this conversation'}
                    </span>
                    <time>
                      {conversation.updated_at
                        ? new Date(conversation.updated_at).toLocaleString()
                        : ''}
                    </time>
                  </span>

                  {openingId === conversation.conversation_id && (
                    <span className="history-opening">Opening...</span>
                  )}
                </button>
              ))}
            </section>
          ))}
        </div>
      </aside>
    </div>,
    document.body
  )
}

export default ConversationHistoryDrawer
