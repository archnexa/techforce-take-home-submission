import type { CandidateListResponse, CandidateQuery } from '../types/candidate'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? ''

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export async function fetchCandidates(
  recruiterId: string,
  query: CandidateQuery,
  signal?: AbortSignal,
): Promise<CandidateListResponse> {
  const params = new URLSearchParams({
    page: String(query.page),
    page_size: String(query.pageSize),
  })

  if (query.search.trim() !== '') {
    params.set('search', query.search.trim())
  }
  if (query.status !== '') {
    params.set('status', query.status)
  }

  const response = await fetch(`${API_BASE_URL}/api/v1/candidates?${params.toString()}`, {
    headers: {
      'X-Recruiter-Id': recruiterId,
    },
    signal,
  })

  if (!response.ok) {
    throw new ApiError(await readErrorMessage(response), response.status)
  }

  return (await response.json()) as CandidateListResponse
}

async function readErrorMessage(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { detail?: unknown }
    if (typeof payload.detail === 'string' && payload.detail !== '') {
      return payload.detail
    }
  } catch {
    // Fall through to the generic message when the body is not JSON.
  }

  if (response.status === 403) {
    return 'This recruiter is not authorized to view candidates.'
  }

  return `Request failed with status ${response.status}`
}
