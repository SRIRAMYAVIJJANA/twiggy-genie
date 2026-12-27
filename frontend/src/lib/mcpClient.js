
import { Client } from '@modelcontextprotocol/sdk/client/index.js'
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js'

let client = null
let transport = null
let connectedToken = null

const MCP_URL =
  import.meta.env.VITE_MCP_URL ||
  'https://twiggy-genie-mcp-5xph.onrender.com/mcp'

export async function connectMCP(accessToken) {
  if (!accessToken) {
    throw new Error('Paste your access token first.')
  }

  if (client && connectedToken === accessToken) {
    return client
  }

  await disconnectMCP()

  transport = new StreamableHTTPClientTransport(
    new URL(MCP_URL),
    {
      requestInit: {
        headers: {
          Authorization: `Bearer ${accessToken}`
        }
      }
    }
  )

  client = new Client({
    name: 'twiggy-genie-web',
    version: '1.0.0'
  })

  await client.connect(transport)

  connectedToken = accessToken

  return client
}

export async function callMCPTool(name, args = {}) {
  if (!client) {
    throw new Error('Connect your Twiggy account first.')
  }

  const result = await client.callTool({
    name,
    arguments: args
  })

  if (result.isError) {
    const message = result.content
      ?.map((item) => item.text || '')
      .join('\n')

    throw new Error(message || `${name} failed`)
  }

  if (result.structuredContent) {
    return result.structuredContent
  }

  const textBlock = result.content?.find(
    (item) => item.type === 'text'
  )

  if (!textBlock?.text) {
    return result
  }

  try {
    return JSON.parse(textBlock.text)
  } catch {
    return { message: textBlock.text }
  }
}

export async function disconnectMCP() {
  const oldClient = client
  const oldTransport = transport

  client = null
  transport = null
  connectedToken = null

  try {
    if (oldClient) {
      await oldClient.close()
    } else if (oldTransport) {
      await oldTransport.close()
    }
  } catch {
    // Ignore an already-closed connection.
  }
}
