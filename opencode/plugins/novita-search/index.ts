import { Plugin } from "@opencode/plugin"

type SearchItem = {
  url?: string
  title?: string
  text?: string
  highlights?: string[]
  summary?: string
  content?: string
  raw_content?: string
  snippet?: string
  publishedDate?: string
  published_date?: string
}

type SearchOutput = {
  results?: SearchItem[]
  answer?: string
}

const API = {
  exa: "https://api.novita.ai/v3/exa/search",
  tavily: "https://api.novita.ai/v3/tavily/search",
} as const

function getNovitaKey(): string {
  const key = process.env.NOVITA_API_KEY
  if (!key) {
    throw new Error(
      "NOVITA_API_KEY tidak terbaca. Jalankan OpenCode dari terminal baru setelah setx, lalu cek $env:NOVITA_API_KEY."
    )
  }
  return key
}

async function novitaPost(
  endpoint: string,
  body: Record<string, unknown>,
  signal: AbortSignal,
): Promise<SearchOutput> {
  const response = await fetch(endpoint, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${getNovitaKey()}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
    signal,
  })

  if (!response.ok) {
    const detail = await response.text()
    throw new Error(`Novita Search HTTP ${response.status}: ${detail}`)
  }

  return (await response.json()) as SearchOutput
}

function toOpenCodeResults(data: SearchOutput) {
  return (data.results ?? [])
    .filter((item): item is SearchItem & { url: string } =>
      typeof item.url === "string" && item.url.length > 0
    )
    .map((item) => {
      const snippets = [
        item.summary,
        item.text,
        item.content,
        item.raw_content,
        item.snippet,
        ...(Array.isArray(item.highlights) ? item.highlights : []),
      ].filter((value): value is string =>
        typeof value === "string" && value.trim().length > 0
      )

      return {
        url: item.url,
        title: item.title || item.url,
        content: [...new Set(snippets)].join("\n\n").slice(0, 12000),
        time: {},
      }
    })
}

export default Plugin.define({
  id: "novita-search",

  async setup(ctx) {
    // Register both Novita engines. Do not change the user's default automatically.
    await ctx.websearch.transform((editor) => {
      editor.add({
        id: "novita-exa",
        name: "Novita EXA",
        execute: async ({ query }, { signal }) => {
          const data = await novitaPost(
            API.exa,
            {
              query,
              type: "auto",
              numResults: 8,
              contents: {
                text: { maxCharacters: 5000 },
                highlights: { maxCharacters: 800 },
              },
            },
            signal,
          )
          return toOpenCodeResults(data)
        },
      })

      editor.add({
        id: "novita-tavily",
        name: "Novita Tavily",
        execute: async ({ query }, { signal }) => {
          const data = await novitaPost(
            API.tavily,
            {
              query,
              search_depth: "basic",
              max_results: 8,
              include_answer: false,
              include_raw_content: false,
            },
            signal,
          )
          return toOpenCodeResults(data)
        },
      })
    })

    // Commands switch the default provider for the current OpenCode server runtime.
    let activeSelection: { dispose(): Promise<void> } | undefined

    async function choose(providerID: string) {
      await activeSelection?.dispose()
      activeSelection = await ctx.websearch.transform((editor) => {
        editor.default.set(providerID)
      })
    }

    await ctx.command.transform((editor) => {
      const commands = [
        ["search-exa", "Pakai Novita EXA", "novita-exa"],
        ["search-tavily", "Pakai Novita Tavily", "novita-tavily"],
        ["search-opencode", "Pakai OpenCode Web Search (Console)", "opencode"],
        ["search-exa-direct", "Pakai Exa langsung (EXA_API_KEY)", "exa"],
        ["search-tavily-direct", "Pakai Tavily langsung (TAVILY_API_KEY)", "tavily"],
      ] as const

      for (const [name, description, providerID] of commands) {
        editor.add({
          name,
          description,
          execute: async () => {
            await choose(providerID)
          },
        })
      }
    })
  },
})
