
import { useState, useEffect, useCallback } from 'react'
import { createPortal } from 'react-dom'
import { callMCPTool, connectMCP, disconnectMCP } from '../../lib/mcpClient'
import './ChatAssistant.css'
import OrderManagement from './OrderManagement'
import CartPage from '../layout/CartPage'

const API_URL = import.meta.env.VITE_API_URL

function editDistance(left, right) {
  const a = left || ''
  const b = right || ''
  const row = Array.from({ length: b.length + 1 }, (_, index) => index)
  for (let i = 1; i <= a.length; i += 1) {
    let diagonal = row[0]
    row[0] = i
    for (let j = 1; j <= b.length; j += 1) {
      const above = row[j]
      row[j] = Math.min(row[j] + 1, row[j - 1] + 1, diagonal + (a[i - 1] === b[j - 1] ? 0 : 1))
      diagonal = above
    }
  }
  return row[b.length]
}

function cartItemMatches(item, query) {
  const nameWords = String(item.dish_name || '').toLowerCase().split(/\s+/).filter(Boolean)
  const queryWords = query.split(/\s+/).filter(Boolean)
  return queryWords.length > 0 && queryWords.every((word) =>
    nameWords.some((candidate) =>
      candidate.includes(word) || word.includes(candidate) ||
      (Math.min(word.length, candidate.length) >= 5 && editDistance(word, candidate) <= 2)
    )
  )
}

function getCartItem(cart, dishId) {
  if (!Array.isArray(cart?.items)) {
    throw new Error('The cart response was incomplete, so I could not verify the change.')
  }
  return cart.items.find((item) => String(item.dish_id) === String(dishId)) || null
}

function verifyCartQuantity(cart, dishId, expectedQuantity) {
  const item = getCartItem(cart, dishId)
  if (!item || Number(item.quantity) !== Number(expectedQuantity)) {
    throw new Error('The cart did not confirm the requested quantity. Please refresh your cart before trying again.')
  }
  return item
}

function verifyCartItemRemoved(cart, dishId) {
  if (getCartItem(cart, dishId)) {
    throw new Error('The cart still shows this item, so I cannot confirm that it was removed.')
  }
}

async function readApiResponse(response, fallbackMessage) {
  const responseText = await response.text()

  let data = {}
  if (responseText.trim()) {
    try {
      data = JSON.parse(responseText)
    } catch {
      if (!response.ok) {
        throw new Error(responseText || fallbackMessage)
      }
      throw new Error('The server returned an invalid response. Please try again.')
    }
  }

  if (!response.ok) {
    throw new Error(data.detail || data.message || fallbackMessage)
  }

  return data
}

function ChatAssistant({ location, onGetLocation, accessToken, profile, activePage }) {
  const [message, setMessage] = useState('')
  const [conversationId, setConversationId] = useState(null)
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content: "Hey there! 👋 Hungry already? Let's find something delicious for you!"
    }
  ])
  const [recommendations, setRecommendations] = useState([])
  const [showAllRecommendations, setShowAllRecommendations] = useState(false)
  const [selectedDish, setSelectedDish] = useState(null)
  const [conversationDishes, setConversationDishes] = useState([])
  const [lastSelectedDishId, setLastSelectedDishId] = useState(null)
  const [loading, setLoading] = useState(false)

  const [mcpConnected, setMcpConnected] = useState(false)
  const [mcpBusy, setMcpBusy] = useState(false)
  const [mcpMessage, setMcpMessage] = useState('')
  const [cart, setCart] = useState(null)
  const [cartOpen, setCartOpen] = useState(false)
  const [preview, setPreview] = useState(null)
  const [extraConfirmed, setExtraConfirmed] = useState(false)

  const [conversations, setConversations] = useState([])
  const [historyOpen, setHistoryOpen] = useState(false)
  const [historyLoading, setHistoryLoading] = useState(false)
  const [historyError, setHistoryError] = useState('')

  // Load the user's saved conversation list, but always start this page session
  // with a fresh chat. Older chats are opened explicitly from the history panel.
  const refreshConversationList = useCallback(async () => {
    if (!accessToken) return
    setHistoryLoading(true)
    setHistoryError('')
    try {
      const response = await fetch(`${API_URL}/conversations`, {
        headers: { Authorization: `Bearer ${accessToken}` }
      })
      const data = await readApiResponse(response, 'Could not load conversation history')
      setConversations(Array.isArray(data.conversations) ? data.conversations : [])
    } catch (error) {
      setHistoryError(error.message)
    } finally {
      setHistoryLoading(false)
    }
  }, [accessToken])

  // Load history whenever the authenticated session becomes available or
  // its access token rotates. Existing chat state is preserved on token refresh.
  useEffect(() => {
  function restoreConversation(event) {
    const data = event.detail || {}

    const restoredMessages = Array.isArray(data.messages)
      ? data.messages.filter((item) =>
          item &&
          ['user', 'assistant'].includes(item.role) &&
          typeof item.content === 'string'
        )
      : []

    setConversationId(data.conversation_id || null)
    setMessages(restoredMessages.length ? restoredMessages : [{
      role: 'assistant',
      content: "Hey there! 👋 Hungry already? Let's find something delicious for you!"
    }])

    setRecommendations([])
    setConversationDishes([])
    setLastSelectedDishId(null)
    setSelectedDish(null)
    setShowAllRecommendations(false)
    setHistoryOpen(false)
  }

  function startFreshConversation() {
    setConversationId(null)
    setMessages([{
      role: 'assistant',
      content: "Hey there! 👋 Hungry already? Let's find something delicious for you!"
    }])
    setRecommendations([])
    setConversationDishes([])
    setLastSelectedDishId(null)
    setSelectedDish(null)
    setShowAllRecommendations(false)
    setHistoryOpen(false)
  }

  window.addEventListener('twiggy:restore-conversation', restoreConversation)
  window.addEventListener('twiggy:new-conversation', startFreshConversation)

  return () => {
    window.removeEventListener('twiggy:restore-conversation', restoreConversation)
    window.removeEventListener('twiggy:new-conversation', startFreshConversation)
  }
}, [])
  useEffect(() => {
    if (!accessToken) return

    let active = true

    async function loadConversationList() {
      try {
        const response = await fetch(`${API_URL}/conversations`, {
          headers: { Authorization: `Bearer ${accessToken}` }
        })
        const data = await readApiResponse(response, 'Could not load conversation history')
        if (active) {
          setConversations(Array.isArray(data.conversations) ? data.conversations : [])
          setHistoryError('')
        }
      } catch (error) {
        if (active) setHistoryError(error.message)
      }
    }

    loadConversationList()
    return () => {
      active = false
    }
  }, [accessToken])

  async function openSavedConversation(savedConversation) {
    if (!accessToken || loading) return
    setLoading(true)
    setHistoryError('')
    try {
      const response = await fetch(
        `${API_URL}/conversations/${encodeURIComponent(savedConversation.conversation_id)}`,
        { headers: { Authorization: `Bearer ${accessToken}` } }
      )
      const data = await readApiResponse(response, 'Could not open this conversation')
      const restoredMessages = Array.isArray(data.messages)
        ? data.messages.filter((item) =>
            item && ['user', 'assistant'].includes(item.role) && typeof item.content === 'string'
          )
        : []
      setConversationId(data.conversation_id)
      setMessages(restoredMessages.length ? restoredMessages : [{
        role: 'assistant',
        content: "Hey there! 👋 Hungry already? Let's find something delicious for you!"
      }])
      setRecommendations([])
      setConversationDishes([])
      setLastSelectedDishId(null)
      setSelectedDish(null)
      setHistoryOpen(false)
    } catch (error) {
      setHistoryError(error.message)
      await refreshConversationList()
    } finally {
      setLoading(false)
    }
  }

  function startNewConversation() {
    if (loading) return
    setConversationId(null)
    setMessages([{
      role: 'assistant',
      content: "Hey there! 👋 Hungry already? Let's find something delicious for you!"
    }])
    setRecommendations([])
    setConversationDishes([])
    setLastSelectedDishId(null)
    setSelectedDish(null)
    setShowAllRecommendations(false)
    setHistoryOpen(false)
  }

  // The backend loads the authoritative saved profile using the access token.
  // This prop keeps the already-fetched profile available to this component.
  void profile

  useEffect(() => {
    if (!accessToken) return

    let active = true

    async function initializeMCP() {
      setMcpBusy(true)
      setMcpMessage('Connecting to Twiggy MCP automatically...')

      try {
        await connectMCP(accessToken)

        const ping = await callMCPTool('ping')
        if (ping.error) throw new Error(ping.error)

        if (!active) return

        setMcpConnected(true)
        await refreshCart()

        if (active) {
          setMcpMessage('Connected securely! Your cart is ready.')
        }
      } catch (error) {
        await disconnectMCP()

        if (active) {
          setMcpConnected(false)
          setMcpMessage(`MCP connection failed: ${error.message}`)
        }
      } finally {
        if (active) setMcpBusy(false)
      }
    }

    initializeMCP()

    return () => {
      active = false
    }
  }, [accessToken])

  async function handleSend(event) {
    event.preventDefault()

    const userMessage = message.trim()
    if (!userMessage || loading) return

    setMessages((previous) => [
      ...previous,
      { role: 'user', content: userMessage }
    ])

    setMessage('')
    setLoading(true)

    const reply = (content) => {
      setMessages((previous) => [
        ...previous,
        { role: 'assistant', content }
      ])
    }

    const normalized = userMessage.toLowerCase().replace(/[^a-z0-9\s]/g, ' ').replace(/\s+/g, ' ').trim()
    const lastAssistantMessage = [...messages].reverse().find((item) => item.role === 'assistant')?.content || ''
    const isDeleteHistoryRequest = /\b(delete|clear|erase|remove)\b/.test(normalized)
      && /\b(chats?|conversations?|chat history)\b/.test(normalized)
      && !/\bcart\b/.test(normalized)
    const isHistoryDeleteConfirmation = /^(yes|yeah|yep|sure|okay|ok|confirm|do it)[!. ]*$/.test(normalized)
      && /delete all saved conversations/i.test(lastAssistantMessage)
    const pendingCartRemoval = /which cart item should i remove/i.test(lastAssistantMessage)
    const isCartRequest = /\b(show|view|open|check)\b.*\bcart\b|\bcart\b.*\b(show|view|open|check)\b/.test(normalized)
    const isPreviewRequest = /\b(checkout|preview order|review order|order it|place an order|order now)\b/.test(normalized)
    const isQuantityRequest = /\b(make it|make that|set it|set that|change it|update it|increase it|quantity|double it|triple it)\b/.test(normalized)
    const isRemoveRequest = /\b(remove|delete|take out)\b/.test(normalized)
    const isCartRemoveRequest = (isRemoveRequest && /\bcart\b/.test(normalized)) || pendingCartRemoval
    const isAddRequest = /^(please )?(add|put|include)\b/.test(normalized)

    let chatAction = null

    if (isDeleteHistoryRequest) {
      reply('This will permanently delete all saved conversations in your Twiggy chat history. Reply yes to confirm.')
      setLoading(false)
      return
    }

    if (isHistoryDeleteConfirmation) {
      if (!accessToken) {
        reply('Please sign in before deleting saved conversation history.')
        setLoading(false)
        return
      }

      try {
        const response = await fetch(API_URL + '/conversations', {
          method: 'DELETE',
          headers: { Authorization: 'Bearer ' + accessToken }
        })
        const data = await readApiResponse(response, 'Could not delete conversation history')
        setConversations([])
        setHistoryOpen(false)
        setConversationId(null)
        setRecommendations([])
        setConversationDishes([])
        setLastSelectedDishId(null)
        setMessages([{
          role: 'assistant',
          content: 'All saved chats have been deleted. I have started a fresh conversation. (' + (data.deleted_count || 0) + ' chats deleted.)'
        }])
      } catch (error) {
        reply('I could not delete your saved chats: ' + error.message)
      } finally {
        setLoading(false)
      }
      return
    }

    if (isCartRequest) {
      chatAction = { type: 'view_cart' }
    } else if (isPreviewRequest) {
      chatAction = { type: 'preview_order' }
    } else if (isQuantityRequest) {
      const quantityMatch = normalized.match(/\b(one|a|an|two|three|four|five|[0-9]+)\b(?!.{0,12}\b(?:minutes?|hours?)\b)/)
      const quantityWords = { one: 1, a: 1, an: 1, two: 2, three: 3, four: 4, five: 5 }
      let quantity = quantityMatch
        ? (quantityWords[quantityMatch[1]] || Number(quantityMatch[1]))
        : null
      if (/\bdouble it\b/.test(normalized)) quantity = 'double'
      if (/\btriple it\b/.test(normalized)) quantity = 'triple'
      if (quantity !== null && (Number.isInteger(quantity) || quantity === 'double' || quantity === 'triple')) {
        chatAction = { type: 'set_quantity', quantity }
      }
    } else if (isCartRemoveRequest) {
      chatAction = { type: 'remove_item' }
    } else if (isAddRequest) {
      chatAction = { type: 'add_item' }
    }

    if (chatAction) {
      if (!mcpConnected) {
        reply('Please sign in and connect Twiggy MCP before I can change or inspect your cart.')
        setLoading(false)
        return
      }

      if (mcpBusy) {
        reply('One moment — another cart action is still running. Please try again shortly.')
        setLoading(false)
        return
      }

      setMcpBusy(true)

      try {
        if (chatAction.type === 'view_cart') {
          const currentCart = await callMCPTool('view_cart')
          if (currentCart.error) throw new Error(currentCart.error)
          setCart(currentCart)

          const lines = (currentCart.items || []).map((item) =>
            item.dish_name + ' × ' + item.quantity + ' — ₹' + item.subtotal
          )
          reply(lines.length
            ? 'Your cart:\\n' + lines.join('\\n') + '\\nTotal: ₹' + currentCart.total_amount
            : 'Your cart is empty right now.')
        }

        if (chatAction.type === 'preview_order') {
          const orderPreview = await callMCPTool('preview_order')
          if (orderPreview.error) throw new Error(orderPreview.error)
          setPreview(orderPreview)
          setExtraConfirmed(false)
          reply('Here is your order preview. Please review the items and total in the order panel. I will not place the order until you explicitly confirm there.')
        }

        if (chatAction.type === 'set_quantity' || chatAction.type === 'remove_item') {
          const currentCart = await callMCPTool('view_cart')
          if (currentCart.error) throw new Error(currentCart.error)
          setCart(currentCart)

          const items = currentCart.items || []
          let targetItems = []

          if (chatAction.type === 'remove_item') {
            const refersToOnlyCartItem = /\b(only one|one item|one dish|only dish|remove it|delete it|take it out|there is only one)\b/.test(normalized)
            const query = normalized
              .replace(/^(please )?(remove|delete|take out)\s*/, '')
              .replace(/\b(from|out of)\s+(my\s+)?cart\b/g, '')
              .replace(/\b(there is|there are|only|one|item|dish|it|this|that|bro|please|the)\b/g, '')
              .replace(/\s+/g, ' ')
              .trim()
            if (items.length === 1 && (refersToOnlyCartItem || !query || /^(it|this|that)$/.test(query))) {
              targetItems = items
            } else if (!query || /^(it|this|that|one)$/.test(query)) {
              const selected = items.filter((item) => String(item.dish_id) === String(lastSelectedDishId))
              targetItems = selected.length ? selected : []
            } else {
              targetItems = items.filter((item) => cartItemMatches(item, query))
            }
          } else {
            const quantityQuery = normalized
              .replace(/\b(make|set|change|update|increase)\b/g, '')
              .replace(/\b(it|that|the quantity|quantity|to|by|please|cart|of)\b/g, '')
              .replace(/\b(one|a|an|two|three|four|five|[0-9]+)\b/g, '')
              .trim()
            if (quantityQuery) {
              targetItems = items.filter((item) => item.dish_name.toLowerCase().includes(quantityQuery))
            } else {
              const selected = items.filter((item) => String(item.dish_id) === String(lastSelectedDishId))
              targetItems = selected.length ? selected : (items.length === 1 ? items : [])
            }
          }

          if (targetItems.length !== 1) {
            reply(items.length
              ? 'Which cart item should I ' + (chatAction.type === 'remove_item' ? 'remove' : 'update') + '? Please mention its dish name.'
              : 'Your cart is empty. Add a dish first, then I can update its quantity.')
          } else {
            const item = targetItems[0]
            const quantity = chatAction.type === 'remove_item'
              ? 0
              : chatAction.quantity === 'double'
                ? Number(item.quantity) * 2
                : chatAction.quantity === 'triple'
                  ? Number(item.quantity) * 3
                  : chatAction.quantity
            const result = await callMCPTool('set_cart_item_quantity', {
              dish_id: String(item.dish_id),
              quantity
            })
            if (result.error) throw new Error(result.error)
            const refreshed = await callMCPTool('view_cart')
            if (refreshed.error) throw new Error(refreshed.error)

            if (quantity === 0) {
              verifyCartItemRemoved(refreshed, item.dish_id)
            } else {
              const updatedItem = verifyCartQuantity(refreshed, item.dish_id, quantity)
              if (updatedItem.subtotal === undefined || refreshed.total_amount === undefined) {
                throw new Error('The cart response is missing totals, so I could not confirm the update.')
              }
            }

            setCart(refreshed)
            setPreview(null)
            setExtraConfirmed(false)

            if (quantity === 0) {
              setLastSelectedDishId(null)
              reply(item.dish_name + ' has been removed from your cart.')
            } else {
              setLastSelectedDishId(String(item.dish_id))
              const updatedItem = getCartItem(refreshed, item.dish_id)
              reply('Done — your cart now has ' + quantity + ' ' + item.dish_name + '. Item subtotal: ₹' + updatedItem.subtotal + '. Cart total: ₹' + refreshed.total_amount + '.')
            }
          }
        }

        if (chatAction.type === 'add_item') {
          const rawQuery = normalized
            .replace(/^(please )?(add|put|include)\s+/, '')
            .replace(/\b(to|into)\s+(my\s+)?cart\b/g, '')
            .replace(/\b(another one|one more|more of it|more of that|the same again)\b/g, '')
            .replace(/\b(one|a|an)\b/g, '')
            .trim()
          const ordinalMatch = rawQuery.match(/\b(first|second|third)\b/)
          const ordinalIndex = ordinalMatch ? ({ first: 0, second: 1, third: 2 }[ordinalMatch[1]]) : -1
          const isPronoun = !rawQuery || /^(it|this|that|one|the same|another|another one|one more)$/.test(rawQuery)
          let matches = []

          if (ordinalIndex >= 0) {
            matches = recommendations[ordinalIndex] ? [recommendations[ordinalIndex]] : []
          } else if (isPronoun) {
            const selected = conversationDishes.filter((dish) => String(dish.id) === String(lastSelectedDishId))
            matches = selected.length ? selected : (recommendations.length === 1 ? recommendations : [])
          } else {
            const queryWords = rawQuery.split(' ').filter((word) => !['the', 'that', 'this', 'same', 'please'].includes(word))
            const dishQuery = queryWords.join(' ')
            matches = conversationDishes.filter((dish) => {
              const dishName = (dish.dish_name || '').toLowerCase()
              return dishName.includes(dishQuery) || dishQuery.includes(dishName)
            })
          }

          if (matches.length === 0) {
            // No matching item in the last grounded result set: let /ask search the catalogue.
            chatAction = null
          } else if (matches.length > 1) {
            reply('I found more than one matching option. Please choose the restaurant or tap Add to cart on the dish you want.')
          } else {
            const dish = matches[0]
            if (dish.id === undefined || dish.id === null) {
              throw new Error('That recommendation does not contain a dish ID, so I cannot safely add it.')
            }

            const before = await callMCPTool('view_cart')
            if (before.error) throw new Error(before.error)
            const previousItem = getCartItem(before, dish.id)
            const expectedQuantity = Number(previousItem?.quantity || 0) + 1

            const result = await callMCPTool('add_to_cart', {
              dish_id: String(dish.id),
              quantity: 1
            })
            if (result.error) throw new Error(result.error)

            const refreshed = await callMCPTool('view_cart')
            if (refreshed.error) throw new Error(refreshed.error)
            const cartItem = verifyCartQuantity(refreshed, dish.id, expectedQuantity)
            if (cartItem.subtotal === undefined || refreshed.total_amount === undefined) {
              throw new Error('The cart response is missing totals, so I could not confirm the addition.')
            }

            setCart(refreshed)
            setLastSelectedDishId(String(dish.id))
            setPreview(null)
            setExtraConfirmed(false)
            reply('Added 1 ' + dish.dish_name + ' to your cart from ' + dish.restaurant_name + '. Cart quantity: ' + cartItem.quantity + '. Item subtotal: ₹' + cartItem.subtotal + '. Cart total: ₹' + refreshed.total_amount + '.')
          }
        }
      } catch (error) {
        reply('I could not complete that cart action: ' + error.message)
      } finally {
        setMcpBusy(false)
      }

      if (chatAction !== null) {
        setLoading(false)
        return
      }
    }

    try {
      const previousMessages = messages.map((item) => ({
        role: item.role,
        content: item.content
      }))

      const response = await fetch(API_URL + '/ask', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(accessToken ? { Authorization: 'Bearer ' + accessToken } : {})
        },
        body: JSON.stringify({
          user_message: userMessage,
          conversation_id: conversationId,
          conversation_history: previousMessages,
          latitude: location?.latitude ?? null,
          longitude: location?.longitude ?? null
        })
      })

      const data = await readApiResponse(response, 'Something went wrong')

      if (data.conversation_id) {
        setConversationId(data.conversation_id)
      }

      const newRecommendations = data.recommendations || []
      setRecommendations(newRecommendations)
      setShowAllRecommendations(false)
      setConversationDishes((previous) => {
        const byId = new Map(previous.map((dish) => [String(dish.id), dish]))
        newRecommendations.forEach((dish) => {
          if (dish.id !== undefined && dish.id !== null) {
            byId.set(String(dish.id), dish)
          }
        })
        return Array.from(byId.values()).slice(-100)
      })

      setMessages((previous) => [
        ...previous,
        {
          role: 'assistant',
          content: data.message || (
            data.recommendations?.length > 0
              ? 'Yumm! I found ' + data.recommendations.length + ' dishes for you. Take a look! 😋'
              : "I couldn't find matching dishes. Want to try different preferences?"
          )
        }
      ])
      await refreshConversationList()
    } catch (error) {
      reply('Oops! ' + error.message + '. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  async function refreshCart() {
    const result = await callMCPTool('view_cart')

    if (result.error) throw new Error(result.details?.message || result.error)

    setCart(result)
    return result
  }

  async function handleRefreshCart() {
    if (!mcpConnected || mcpBusy) return

    setMcpBusy(true)
    setMcpMessage('Refreshing your cart...')

    try {
      await refreshCart()
      setMcpMessage('Your cart is up to date.')
    } catch (error) {
      setMcpMessage(`Could not refresh cart: ${error.message}`)
    } finally {
      setMcpBusy(false)
    }
  }

  async function handleConnect() {
    if (!accessToken || mcpBusy) return

    setMcpBusy(true)
    setMcpMessage('Reconnecting to Twiggy MCP...')

    try {
      await connectMCP(accessToken)
      const ping = await callMCPTool('ping')
      if (ping.error) throw new Error(ping.error)
      setMcpConnected(true)
      await refreshCart()
      setMcpMessage('Reconnected securely! Your cart is ready.')
    } catch (error) {
      await disconnectMCP()
      setMcpConnected(false)
      setMcpMessage(`Could not reconnect: ${error.message}`)
    } finally {
      setMcpBusy(false)
    }
  }

  async function handleDisconnect() {
    await disconnectMCP()
    setMcpConnected(false)
    setPreview(null)
    setMcpMessage('Disconnected from Twiggy MCP. Your cart is safe — reconnect whenever you need it.')
  }

  async function handleAddToCart(dish) {
    if (!mcpConnected || mcpBusy) return

    if (dish.id === undefined || dish.id === null) {
      setMcpMessage('This recommendation does not contain a dish ID.')
      return
    }

    setMcpBusy(true)
    setMcpMessage(`Adding ${dish.dish_name}...`)

    try {
      const before = await callMCPTool('view_cart')
      if (before.error) throw new Error(before.error)
      const previousItem = getCartItem(before, dish.id)
      const expectedQuantity = Number(previousItem?.quantity || 0) + 1

      const result = await callMCPTool('add_to_cart', {
        dish_id: String(dish.id),
        quantity: 1
      })

      if (result.error) {
        throw new Error(result.details?.message || result.error)
      }

      const refreshed = await callMCPTool('view_cart')
      if (refreshed.error) throw new Error(refreshed.error)
      verifyCartQuantity(refreshed, dish.id, expectedQuantity)
      setCart(refreshed)
      setLastSelectedDishId(String(dish.id))
      setConversationDishes((previous) => {
        const byId = new Map(previous.map((item) => [String(item.id), item]))
        byId.set(String(dish.id), dish)
        return Array.from(byId.values()).slice(-100)
      })
      setPreview(null)
      setMcpMessage(`${dish.dish_name} added to your cart.`)
    } catch (error) {
      setMcpMessage(error.message)
    } finally {
      setMcpBusy(false)
    }
  }

  async function handleQuantityChange(item, change) {
    if (!mcpConnected || mcpBusy) return

    const newQuantity = Number(item.quantity) + change

    if (newQuantity < 0) return

    setMcpBusy(true)
    setMcpMessage(
      newQuantity === 0
        ? `Removing ${item.dish_name}...`
        : `Updating ${item.dish_name}...`
    )

    try {
      const before = await callMCPTool('view_cart')
      if (before.error) throw new Error(before.error)
      const currentItem = getCartItem(before, item.dish_id)
      if (!currentItem) throw new Error('This item is no longer in your cart. Refresh before changing it.')
      const verifiedQuantity = Number(currentItem.quantity) + change
      if (verifiedQuantity < 0) return

      const result = await callMCPTool('set_cart_item_quantity', {
        dish_id: String(item.dish_id),
        quantity: verifiedQuantity
      })

      if (result.error) {
        throw new Error(result.error)
      }

      const refreshed = await callMCPTool('view_cart')
      if (refreshed.error) throw new Error(refreshed.error)
      if (verifiedQuantity === 0) {
        verifyCartItemRemoved(refreshed, item.dish_id)
      } else {
        verifyCartQuantity(refreshed, item.dish_id, verifiedQuantity)
      }
      setCart(refreshed)
      setPreview(null)
      setExtraConfirmed(false)

      setMcpMessage(
        newQuantity === 0
          ? `${item.dish_name} removed from your cart.`
          : `${item.dish_name} quantity updated to ${verifiedQuantity}.`
      )
    } catch (error) {
      setMcpMessage(error.message)
    } finally {
      setMcpBusy(false)
    }
  }

  async function handlePreviewOrder() {
    if (!mcpConnected || mcpBusy) return

    setMcpBusy(true)
    setMcpMessage('Preparing your order preview...')

    try {
      const result = await callMCPTool('preview_order')

      if (result.error) throw new Error(result.error)

      setPreview(result)
      setExtraConfirmed(false)
      setMcpMessage('Review every item and the total before confirming.')
    } catch (error) {
      setPreview(null)
      setMcpMessage(error.message)
    } finally {
      setMcpBusy(false)
    }
  }

  async function handleConfirmOrder() {
    if (!preview?.confirmation_id || !accessToken || mcpBusy) return
    if (preview.total_amount > 2000 && !extraConfirmed) return

    setMcpBusy(true)
    setMcpMessage('Recording your approval and placing the order...')

    try {
      const approvalResponse = await fetch(
        `${API_URL}/api/orders/${encodeURIComponent(preview.confirmation_id)}/approve`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${accessToken}`
          },
          body: JSON.stringify({ extra_confirmed: extraConfirmed })
        }
      )

      await readApiResponse(approvalResponse, 'Could not record order approval')

      const order = await callMCPTool('place_order', {
        confirmation_id: preview.confirmation_id
      })

      if (order.error) throw new Error(order.error)
      if (!order.order_id || order.status !== 'PLACED' || Number(order.total_amount) !== Number(preview.total_amount)) {
        throw new Error('The order service did not return a valid placed-order confirmation. Check your order history before retrying.')
      }

      setPreview(null)
      setExtraConfirmed(false)
      setMcpMessage(
        `Order #${order.order_id} placed successfully. Total: ₹${order.total_amount}.`
      )

      try {
        const refreshed = await callMCPTool('view_cart')
        if (refreshed.error) throw new Error(refreshed.error)
        if (!Array.isArray(refreshed.items) || refreshed.items.length > 0) {
          throw new Error('The order is placed, but the cart could not be verified as cleared.')
        }
        setCart(refreshed)
      } catch (refreshError) {
        setMcpMessage(`Order #${order.order_id} is confirmed as placed. Cart refresh failed: ${refreshError.message}`)
      }
    } catch (error) {
      setMcpMessage(error.message)
    } finally {
      setMcpBusy(false)
    }
  }

  if (activePage === 'cart') {
    return (
      <CartPage
        cart={cart}
        mcpConnected={mcpConnected}
        mcpBusy={mcpBusy}
        mcpMessage={mcpMessage}
        onRefresh={handleRefreshCart}
        onQuantityChange={handleQuantityChange}
        onPreview={handlePreviewOrder}
        preview={preview}
        extraConfirmed={extraConfirmed}
        onExtraConfirmed={setExtraConfirmed}
        onConfirm={handleConfirmOrder}
        onCancelPreview={() => setPreview(null)}
        onConnect={handleConnect}
        canConnect={Boolean(accessToken)}
      />
    )
  }

  if (activePage === 'profile') {
    return null
  }

  return (
    <div className="chat-assistant">
      <div className="chat-history-toolbar">
        <button type="button" className="new-chat-button" onClick={startNewConversation} disabled={loading}>
          + New chat
        </button>
        <button type="button" className="history-toggle-button" onClick={() => setHistoryOpen((open) => !open)}>
          {historyOpen ? 'Close history' : 'Chat history'}
          <span>{conversations.length}</span>
        </button>
      </div>

      {historyOpen && (
        <section className="chat-history-panel" aria-label="Saved conversations">
          <div className="chat-history-heading">
            <div>
              <h2>Your conversations</h2>
              <p>Pick up where you left off.</p>
            </div>
            <button type="button" onClick={startNewConversation}>New chat</button>
          </div>
          {historyLoading && <p className="chat-history-status">Loading conversations...</p>}
          {historyError && <p className="chat-history-error">{historyError}</p>}
          {!historyLoading && conversations.length === 0 && (
            <p className="chat-history-status">No saved conversations yet. Start chatting and they’ll appear here.</p>
          )}
          <div className="chat-history-list">
            {conversations.map((conversation) => (
              <button
                type="button"
                className={conversation.conversation_id === conversationId ? 'chat-history-item active' : 'chat-history-item'}
                key={conversation.conversation_id}
                onClick={() => openSavedConversation(conversation)}
                disabled={loading}
              >
                <strong>{conversation.title || 'New conversation'}</strong>
                <span>{conversation.preview || 'No messages yet'}</span>
                <time dateTime={conversation.updated_at}>
                  {conversation.updated_at ? new Date(conversation.updated_at).toLocaleString() : ''}
                </time>
              </button>
            ))}
          </div>
        </section>
      )}

      {messages.length <= 1 && <div className="chat-header">
        <span className="chat-tag">✨ YOUR PERSONAL FOOD GENIE</span>
        <h1>Your cravings called.<br />We answered. 🍜</h1>
        <p>
          Craving something spicy, cheesy, crispy or comforting?
          Tell me what you're in the mood for!
        </p>
      </div>}

      <div className="chat-messages">
        {messages.map((item, index) => (
          <div
            key={index}
            className={item.role === 'user' ? 'user-message' : 'assistant-message'}
          >
            {item.role === 'assistant'
              ? item.content.split(/\|\s*Dish\s*\|/i)[0].trim().replace(/\s*\|$/, '')
              : item.content}
          </div>
        ))}

        {loading && (
          <div className="assistant-message">
            🔎 Finding something delicious for you...
          </div>
        )}
      </div>

      {recommendations.length > 0 && (
        <div className="recommendation-section">
          <h3>Made for your cravings 🤤</h3>

          <div className="dish-grid">
            {(showAllRecommendations ? recommendations : recommendations.slice(0, 4)).map((dish) => (
              <div
                className="dish-card"
                key={dish.id}
                role="button"
                tabIndex={0}
                aria-label={`View details for ${dish.dish_name}`}
                onClick={() => setSelectedDish(dish)}
                onKeyDown={(event) => {
                  if (event.target !== event.currentTarget) return
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault()
                    setSelectedDish(dish)
                  }
                }}
              >
                <div className="dish-card-icon">{dish.image_url ? <img src={dish.image_url} alt="" loading="lazy" /> : "🍽️"}</div>

                <div className="dish-card-content">
                  <h4>{dish.dish_name}</h4>
                  <p className="dish-restaurant">{dish.restaurant_name}</p>

                  <div className="dish-details">
                    <span>⭐ {dish.dish_rating}</span>
                    <span>⏱️ {dish.prep_minutes} min</span>
                  </div>

                  <div className="dish-price">₹{dish.price}</div>
                  {dish.distance_km !== undefined && dish.distance_km !== null && (
                    <p className="dish-distance">📍 {dish.distance_km} km away</p>
                  )}

                  <div className="dish-tags">
                    <span>🌶️ Spice {dish.spice_level}/5</span>
                    <span>
                      {dish.veg_type === 'veg' ? '🟢 Veg' : '🍗 Non-veg'}
                    </span>
                  </div>

                  <p className="dish-cuisine">{dish.cuisine}</p>

                  {mcpConnected && (
                    <button
                      className="order-action-button"
                      type="button"
                      disabled={mcpBusy}
                      onClick={(event) => {
                        event.stopPropagation()
                        handleAddToCart(dish)
                      }}
                    >
                      Add to cart
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
          {selectedDish && createPortal((
            <div
              className="dish-detail-backdrop"
              role="presentation"
              onMouseDown={(event) => {
                if (event.target === event.currentTarget) setSelectedDish(null)
              }}
            >
              <section
                className="dish-detail-dialog"
                role="dialog"
                aria-modal="true"
                aria-labelledby="dish-detail-title"
              >
                <button
                  type="button"
                  className="dish-detail-close"
                  onClick={() => setSelectedDish(null)}
                  aria-label="Close dish details"
                >
                  ×
                </button>
                <span className="dish-detail-eyebrow">TWIGGY PICK</span>
                <h3 id="dish-detail-title">{selectedDish.dish_name}</h3>
                <p className="dish-detail-restaurant">{selectedDish.restaurant_name}</p>
                <div className="dish-detail-price">₹{selectedDish.price}</div>
                <div className="dish-detail-facts">
                  <span>⭐ Dish rating: {selectedDish.dish_rating ?? "Not rated"}</span>
                  <span>⭐ Restaurant: {selectedDish.restaurant_rating ?? "Not rated"}</span>
                  <span>⏱️ Prep time: {selectedDish.prep_minutes ?? "—"} min</span>
                  <span>🌶️ Spice: {selectedDish.spice_level ?? "—"}/5</span>
                  <span>{selectedDish.veg_type === "veg" ? "🟢 Vegetarian" : selectedDish.veg_type === "egg" ? "🥚 Egg" : "🍗 Non-vegetarian"}</span>
                  {selectedDish.distance_km !== undefined && selectedDish.distance_km !== null && (
                    <span>📍 {selectedDish.distance_km} km from your location</span>
                  )}
                </div>
                <p className="dish-detail-cuisine">{selectedDish.cuisine || "Cuisine not specified"}</p>
                {selectedDish.allergens && (
                  <p className="dish-detail-allergens">Allergen information: {selectedDish.allergens}</p>
                )}
                {selectedDish.jain_friendly && (
                  <p className="dish-detail-jain">✓ Marked Jain-friendly</p>
                )}
                {mcpConnected && (
                  <button
                    type="button"
                    className="order-action-button dish-detail-add"
                    disabled={mcpBusy}
                    onClick={() => handleAddToCart(selectedDish)}
                  >
                    {mcpBusy ? "Adding..." : "Add to cart"}
                  </button>
                )}
              </section>
            </div>
          ), document.body)}
          {recommendations.length > 4 && (
            <button
              type="button"
              className="show-more-dishes"
              onClick={() => setShowAllRecommendations((previous) => !previous)}
            >
              {showAllRecommendations ? 'Show fewer' : `See all ${recommendations.length} dishes`}
            </button>
          )}
        </div>
      )}

      <details className="mcp-order-panel" open={Boolean(preview)}>
        <summary className="mcp-panel-summary">
          <span className="mcp-summary-title">
            <strong>Order with Twiggy</strong>
            <span className={mcpConnected ? 'mcp-status connected' : 'mcp-status'}>
              {mcpConnected ? '● Connected' : 'Not connected'}
            </span>
          </span>
          <span className="mcp-summary-cart">
            {cart?.item_count || 0} {(cart?.item_count || 0) === 1 ? 'item' : 'items'} · ₹{cart?.total_amount || 0}
          </span>
        </summary>
        <div className="mcp-panel-content">

        {!mcpConnected ? (
          <div className="mcp-cart-actions">
            <button
              type="button"
              onClick={handleConnect}
              disabled={mcpBusy || !accessToken}
            >
              {mcpBusy ? 'Connecting...' : 'Connect / Reconnect'}
            </button>
          </div>
        ) : (
          <div className="mcp-cart-actions">
            <button type="button" onClick={handleRefreshCart} disabled={mcpBusy}>
              {mcpBusy ? 'Refreshing...' : 'Refresh cart'}
            </button>

            <button
              type="button"
              onClick={handlePreviewOrder}
              disabled={mcpBusy || !cart?.item_count}
            >
              Preview order
            </button>

            <button
              type="button"
              className="secondary-action"
              onClick={handleDisconnect}
              disabled={mcpBusy}
            >
              Disconnect
            </button>
          </div>
        )}

        {mcpMessage && <p className="mcp-feedback">{mcpMessage}</p>}

        {preview && (
          <div className="mcp-preview">
            <h4>Review your order</h4>

            {preview.items?.map((item) => (
              <div className="mcp-cart-row" key={item.dish_id}>
                <span>{item.dish_name} × {item.quantity}</span>
                <strong>₹{item.subtotal}</strong>
              </div>
            ))}

            <div className="mcp-cart-total">
              <span>Final total</span>
              <strong>₹{preview.total_amount}</strong>
            </div>

            <p className="mcp-expiry-note">
              This preview expires in five minutes. If the cart changes,
              create a new preview.
            </p>

            {preview.total_amount > 2000 && (
              <label className="mcp-extra-confirm">
                <input
                  type="checkbox"
                  checked={extraConfirmed}
                  onChange={(event) => setExtraConfirmed(event.target.checked)}
                />
                I explicitly approve this order above ₹2,000.
              </label>
            )}

            <button
              type="button"
              className="confirm-order-button"
              onClick={handleConfirmOrder}
              disabled={mcpBusy || (preview.total_amount > 2000 && !extraConfirmed)}
            >
              {mcpBusy ? 'Processing...' : `Confirm order · ₹${preview.total_amount}`}
            </button>

            <button
              type="button"
              className="cancel-preview-button"
              onClick={() => setPreview(null)}
              disabled={mcpBusy}
            >
              Cancel preview
            </button>
          </div>
        )}

        {mcpConnected && <OrderManagement />}
        </div>
      </details>

      <div className="chat-input-dock">
      <div className="chat-location">
        <button type="button" onClick={onGetLocation}>
          📍 Use my current location
        </button>
        {location && <span>Location detected!</span>}
      </div>

      <form className="chat-input-area" onSubmit={handleSend}>
        <input
          type="text"
          placeholder="I'm craving something spicy..."
          value={message}
          onChange={(event) => setMessage(event.target.value)}
          disabled={loading}
        />

        <button type="submit" disabled={loading || !message.trim()}>
          {loading ? '...' : '➤'}
        </button>
      </form>

      <div className="quick-suggestions">
        <span>Try asking:</span>

        <button type="button" onClick={() => setMessage("I'm craving biryani")}>
          🍛 Biryani
        </button>

        <button type="button" onClick={() => setMessage('Show me something spicy')}>
          🌶️ Something spicy
        </button>

        <button type="button" onClick={() => setMessage('Food under ₹200')}>
          💰 Under ₹200
        </button>
      </div>

      </div>

      {createPortal(
        <>
          <button
            type="button"
            className="floating-cart-button"
            onClick={() => setCartOpen(true)}
            aria-label={`Open cart with ${cart?.item_count || 0} items`}
          >
            <span className="floating-cart-icon" aria-hidden="true">🛒</span>
            <span className="floating-cart-copy">
              <strong>Your cart</strong>
              <small>
                {cart?.item_count || 0} {(cart?.item_count || 0) === 1 ? 'item' : 'items'} · ₹{cart?.total_amount || 0}
              </small>
            </span>
            <span className="floating-cart-arrow" aria-hidden="true">↗</span>
          </button>

          {cartOpen && (
            <div
              className="cart-drawer-backdrop"
              role="presentation"
              onMouseDown={(event) => {
                if (event.target === event.currentTarget) setCartOpen(false)
              }}
            >
              <section
                className="cart-drawer"
                role="dialog"
                aria-modal="true"
                aria-label="Your shopping cart"
              >
                <button
                  type="button"
                  className="cart-drawer-close"
                  onClick={() => setCartOpen(false)}
                  aria-label="Close cart"
                >
                  ×
                </button>
                <CartPage
                  cart={cart}
                  mcpConnected={mcpConnected}
                  mcpBusy={mcpBusy}
                  mcpMessage={mcpMessage}
                  onRefresh={handleRefreshCart}
                  onQuantityChange={handleQuantityChange}
                  onPreview={handlePreviewOrder}
                  preview={preview}
                  extraConfirmed={extraConfirmed}
                  onExtraConfirmed={setExtraConfirmed}
                  onConfirm={handleConfirmOrder}
                  onCancelPreview={() => setPreview(null)}
                  onConnect={handleConnect}
                  canConnect={Boolean(accessToken)}
                />
              </section>
            </div>
          )}
        </>,
        document.body
      )}
    </div>
  )
}

export default ChatAssistant
