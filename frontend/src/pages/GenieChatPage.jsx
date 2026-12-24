import React, { useEffect, useRef, useState } from 'react'
import { orderStreamUrl, streamAgentChat } from '../api.js'

export default function GenieChatPage({ user }) {
  const [messages, setMessages] = useState([
    { role: 'assistant', text: `Hi ${user.name}! Tell me what you're craving (English or Hinglish). I respect your ${user.diet} diet and allergens.` },
  ])
  const [input, setInput] = useState('')
  const [sessionId, setSessionId] = useState(null)
  const [busy, setBusy] = useState(false)
  const [speakReplies, setSpeakReplies] = useState(false)
  const [listening, setListening] = useState(false)
  const [liveOrder, setLiveOrder] = useState(null)
  const boxRef = useRef(null)

  useEffect(() => {
    if (boxRef.current) boxRef.current.scrollTop = boxRef.current.scrollHeight
  }, [messages, liveOrder])

  const speak = (text) => {
    if (!speakReplies || !('speechSynthesis' in window)) return
    window.speechSynthesis.cancel()
    const u = new SpeechSynthesisUtterance(text)
    u.lang = 'en-IN'
    window.speechSynthesis.speak(u)
  }

  const startVoice = () => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition
    if (!SR) {
      alert('Web Speech API is not supported in this browser.')
      return
    }
    const rec = new SR()
    rec.lang = 'en-IN'
    rec.interimResults = false
    setListening(true)
    rec.onresult = (ev) => {
      const transcript = ev.results[0][0].transcript
      setInput(transcript)
      setListening(false)
    }
    rec.onerror = () => setListening(false)
    rec.onend = () => setListening(false)
    rec.start()
  }

  const trackLiveOrder = (orderId) => {
    setLiveOrder({ order_id: orderId, status: 'PLACED' })
    const es = new EventSource(orderStreamUrl(orderId))
    es.onmessage = (ev) => {
      const d = JSON.parse(ev.data)
      if (d.status) {
        setLiveOrder(d)
        if (d.status === 'DELIVERED') es.close()
      }
    }
    es.onerror = () => es.close()
  }

  const send = async (e) => {
    e?.preventDefault()
    const text = input.trim()
    if (!text || busy) return
    setInput('')
    setBusy(true)
    setMessages((prev) => [...prev, { role: 'user', text }, { role: 'assistant', text: '', trace: [] }])

    try {
      await streamAgentChat(text, sessionId, (ev) => {
        if (ev.type === 'tool_call') {
          setMessages((prev) => {
            const copy = [...prev]
            const last = { ...copy[copy.length - 1] }
            last.trace = [...(last.trace || []), { tool: ev.tool, args: ev.args }]
            copy[copy.length - 1] = last
            return copy
          })
        } else if (ev.type === 'token') {
          setMessages((prev) => {
            const copy = [...prev]
            const last = { ...copy[copy.length - 1] }
            last.text += ev.text
            copy[copy.length - 1] = last
            return copy
          })
        } else if (ev.type === 'done') {
          setSessionId(ev.session_id)
          speak(ev.reply)
          if (ev.placed_order_id) trackLiveOrder(ev.placed_order_id)
        }
      })
    } catch (err) {
      setMessages((prev) => {
        const copy = [...prev]
        copy[copy.length - 1] = { role: 'assistant', text: `Error: ${err.message}` }
        return copy
      })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <div className="row" style={{ justifyContent: 'space-between', marginBottom: 10 }}>
        <h2 style={{ margin: 0 }}>Genie Chat</h2>
        <div className="row">
          <button className="secondary" onClick={startVoice} disabled={listening}>
            {listening ? 'Listening...' : '🎤 Voice Input'}
          </button>
          <button className="secondary" onClick={() => setSpeakReplies((v) => !v)}>
            {speakReplies ? '🔊 Spoken Replies: ON' : '🔇 Spoken Replies: OFF'}
          </button>
        </div>
      </div>

      <div className="chat-box" ref={boxRef}>
        {messages.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            <div>{m.text || (busy && i === messages.length - 1 ? '...' : '')}</div>
            {m.trace && m.trace.length > 0 && (
              <details className="trace">
                <summary>Tool Trace ({m.trace.length} MCP call{m.trace.length > 1 ? 's' : ''})</summary>
                {m.trace.map((t, j) => (
                  <div key={j}>• <code>{t.tool}</code>({JSON.stringify(t.args)})</div>
                ))}
              </details>
            )}
          </div>
        ))}
        {liveOrder && (
          <div className="card" style={{ borderColor: 'var(--green)', margin: '6px 0' }}>
            <strong>Live Order {liveOrder.order_id}</strong>: <span className="badge">{liveOrder.status}</span>
          </div>
        )}
      </div>

      <form onSubmit={send} className="row" style={{ marginTop: 10 }}>
        <input
          style={{ flex: 1 }}
          placeholder="Ask Genie (e.g. 'Order spicy veg dosa under 350' or 'kuch jain snacks dikhao')..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={busy}
        />
        <button className="primary" type="submit" disabled={busy}>Send</button>
      </form>
    </div>
  )
}
