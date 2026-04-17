import { ERROR_CODE_MESSAGES } from "../constants"

export class BaseFetchProvider {
    private readonly api: string
    private readonly headers: HeadersInit
    private readonly config?: RequestInit

    constructor(api: string, headers: HeadersInit = {}, config: RequestInit = {}) {
        this.api = api
        this.headers = {
            'Content-Type': 'application/json',
            ...headers,
        }
        this.config = {
            ...config,
            credentials: "include"
        }
    }

    private _params(params: Record<string, any>): string {
        return Object.keys(params)
            .map((key) => {
                let value = params[key]
                value = typeof value == typeof {} ? JSON.stringify(value) : value
                return `${key}=${value}`
            })
            .join('&')
    }

    private async _extractErrorMessage(response: Response): Promise<string> {
        const fallback = response.statusText || 'Request failed'

        // Fast path: no content
        if (response.status === 204) return fallback

        // Try to safely read JSON first when appropriate
        try {
            const contentType = response.headers.get('content-type') || ''
            if (contentType.includes('application/json') || contentType.includes('+json')) {
                try {
                    const data: any = await response.clone().json()
                    if (data) {
                        const hasError = data?.error
                        const hasMessage = data?.message

                        if (hasError?.code !== undefined && hasError?.code !== null) {
                            const mapped = (ERROR_CODE_MESSAGES as any)[hasError.code]
                            if (mapped) return String(mapped)
                        }

                        if (hasError?.message !== undefined && hasError?.message !== null) {
                            return String(hasError.message)
                        }

                        if (hasMessage !== undefined && hasMessage !== null) {
                            return String(hasMessage)
                        }
                    }
                } catch {
                    // fall through to text handling
                }
            }
        } catch {
            // Ignore header access errors
        }

        // Fallback: try to read plain text (or JSON-looking text)
        try {
            const text = (await response.clone().text()).trim()
            if (text) {
                if ((text.startsWith('{') && text.endsWith('}')) || (text.startsWith('[') && text.endsWith(']'))) {
                    try {
                        const data: any = JSON.parse(text)
                        const hasError = data?.error
                        const hasMessage = data?.message

                        if (hasError?.code !== undefined && hasError?.code !== null) {
                            const mapped = (ERROR_CODE_MESSAGES as any)[hasError.code]
                            if (mapped) return String(mapped)
                        }

                        if (hasError?.message !== undefined && hasError?.message !== null) {
                            return String(hasError.message)
                        }

                        if (hasMessage !== undefined && hasMessage !== null) {
                            return String(hasMessage)
                        }
                    } catch {
                        // Not valid JSON after all; return raw text
                    }
                }
                return text
            }
        } catch {
            // Body may be unreadable due to CORS; fall back
        }

        return fallback
    }

    protected async get<TResponse = unknown, TQuery extends object = {}, THeaders extends HeadersInit = {}>(url: string, query: TQuery = {} as TQuery, headers: THeaders = {} as THeaders): Promise<TResponse> {
        const _isParam = Object.keys(query).length > 0
        const response = await fetch(`${this.api}${url}${_isParam ? `?${this._params(query)}` : ''}`, {
            ...this.config,
            headers: { ...this.headers, ...headers },
        })

        if (!response.ok) {
            throw new Error(await this._extractErrorMessage(response))
        }

        return response.json()
    }

    protected async _post<TResponse = unknown, TPayload extends object = {}, TQuery extends object = {}, THeaders extends HeadersInit = {}>(url: string, data: TPayload, query: TQuery = {} as TQuery, headers: THeaders = {} as THeaders): Promise<TResponse> {
        const _isParam = Object.keys(query).length > 0

        const response = await fetch(`${this.api}${url}${_isParam ? `?${this._params(query)}` : ''}`, {
            ...this.config,
            method: 'POST',
            headers: { ...this.headers, ...headers },
            body: JSON.stringify(data),
        })

        if (!response.ok) {
            throw new Error(await this._extractErrorMessage(response))
        }

        return response.json()
    }

    protected async _update<TResponse = unknown, TPayload extends object = {}, TQuery extends object = {}, THeaders extends HeadersInit = {}>(url: string, data: TPayload, query: TQuery = {} as TQuery, headers: THeaders = {} as THeaders): Promise<TResponse> {
        const _isParam = Object.keys(query).length > 0

        const response = await fetch(`${this.api}${url}${_isParam ? `?${this._params(query)}` : ''}`, {
            ...this.config,
            method: 'PATCH',
            headers: { ...this.headers, ...headers },
            body: JSON.stringify(data),
        })

        if (!response.ok) {
            throw new Error(await this._extractErrorMessage(response))
        }

        return response.json()
    }

    protected async _delete<TResponse = unknown, TQuery extends object = {}, THeaders extends HeadersInit = {}>(url: string, query: TQuery = {} as TQuery, headers: THeaders = {} as THeaders): Promise<TResponse> {
        const _isParam = Object.keys(query).length > 0

        const response = await fetch(`${this.api}${url}${_isParam ? `?${this._params(query)}` : ''}`, {
            ...this.config,
            method: 'DELETE',
            headers: { ...this.headers, ...headers },
        })

        if (!response.ok) {
            throw new Error(await this._extractErrorMessage(response))
        }

        return response.json()
    }
}
