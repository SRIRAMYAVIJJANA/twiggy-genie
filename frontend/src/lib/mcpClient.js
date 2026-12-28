
import { Client } from '@modelcontextprotocol/sdk/client/index.js'
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js'

let client = null
let transport = null
let connectedToken = null
let connectionPromise = null

const MCP_URL =
  import.meta.env.VITE_MCP_URL ||
  'https://twiggy-genie-mcp-5xph.onrender.com/mcp'

function isMissingSessionError(error) {
  const message = String(error?.message || error || '')
  return /session not found/i.test(message)
}

async function closeCurrentConnection() {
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
    // The connection may already be closed.
  }
}

export async function connectMCP(accessToken) {
  if (!accessToken) {
    throw new Error('Your access token is missing. Please sign in again.')
  }

  // Wait for any connection attempt already in progress.
  if (connectionPromise) {
    try {
      await connectionPromise
    } catch {
      // A fresh attempt will be made below.
    }
  }

  // Check whether the cached connection is actually alive.
  if (client && connectedToken === accessToken) {
    try {
      await client.ping()
      return client
    } catch {
      await closeCurrentConnection()
    }
  }

  await closeCurrentConnection()

  const attempt = (async () => {
    const newTransport = new StreamableHTTPClientTransport(
      new URL(MCP_URL),
      {
        requestInit: {
          headers: {
            Authorization: `Bearer ${accessToken}`
          }
        }
      }
    )

    const newClient = new Client({
      name: 'twiggy-genie-web',
      version: '1.0.0'
    })

    try {
      await newClient.connect(newTransport)

      client = newClient
      transport = newTransport
      connectedToken = accessToken

      return newClient
    } catch (error) {
      try {
        await newClient.close()
      } catch {
        try {
          await newTransport.close()
        } catch {
          // Ignore cleanup errors.
        }
      }

      throw error
    }
  })()

  connectionPromise = attempt

  try {
    return await attempt
  } finally {
    if (connectionPromise === attempt) {
      connectionPromise = null
    }
  }
}

export async function callMCPTool(name, args = {}) {
  const activeClient = client
  const activeToken = connectedToken

  if (!activeClient || !activeToken) {
    throw new Error('MCP is not connected. Please reconnect your account.')
  }

  const invoke = (targetClient) => targetClient.callTool({
    name,
    arguments: args
  })

  let result

  try {
    result = await invoke(activeClient)
  } catch (error) {
    // A missing Streamable HTTP session is rejected before the MCP tool
    // executes. Create one fresh session and retry this call exactly once.
    if (!isMissingSessionError(error)) {
      if (client === activeClient) {
        await closeCurrentConnection()
      }

      throw new Error(
        `MCP connection failed while calling ${name}: ${error.message}`,
        { cause: error }
      )
    }

    if (client === activeClient) {
      await closeCurrentConnection()
    }

    try {
      const recoveredClient = await connectMCP(activeToken)
      result = await invoke(recoveredClient)
    } catch (retryError) {
      if (isMissingSessionError(retryError) && client) {
        await closeCurrentConnection()
      }

      throw new Error(
        `MCP session recovery failed while calling ${name}: ${retryError.message}`,
        { cause: retryError }
      )
    }
  }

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
  if (connectionPromise) {
    try {
      await connectionPromise
    } catch {
      // Continue with cleanup.
    }
  }

  await closeCurrentConnection()
}
