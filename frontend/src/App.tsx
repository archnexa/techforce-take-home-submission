import { useEffect, useState } from 'react'
import { fetchCandidates } from './api/client'
import { CandidateFilters } from './components/CandidateFilters'
import { CandidateTable } from './components/CandidateTable'
import { Pagination } from './components/Pagination'
import { RecruiterSwitcher } from './components/RecruiterSwitcher'
import { RECRUITERS } from './data/recruiters'
import { useDebouncedValue } from './hooks/useDebouncedValue'
import type { Candidate, CandidateStatus } from './types/candidate'
import './App.css'

const PAGE_SIZE = 10
const SEARCH_DEBOUNCE_MS = 300

function App() {
  const [recruiterId, setRecruiterId] = useState<string>(RECRUITERS[0].recruiter_id)
  const [searchInput, setSearchInput] = useState<string>('')
  const [status, setStatus] = useState<CandidateStatus | ''>('')
  const [page, setPage] = useState<number>(1)
  const [candidates, setCandidates] = useState<Candidate[]>([])
  const [total, setTotal] = useState<number>(0)
  const [isLoading, setIsLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)

  const debouncedSearch = useDebouncedValue(searchInput, SEARCH_DEBOUNCE_MS)

  useEffect(() => {
    const controller = new AbortController()

    async function loadCandidates(): Promise<void> {
      setIsLoading(true)
      setError(null)

      try {
        const response = await fetchCandidates(
          recruiterId,
          {
            search: debouncedSearch,
            status,
            page,
            pageSize: PAGE_SIZE,
          },
          controller.signal,
        )

        if (!controller.signal.aborted) {
          setCandidates(response.items)
          setTotal(response.total)
        }
      } catch (caught) {
        if (caught instanceof DOMException && caught.name === 'AbortError') {
          return
        }
        if (!controller.signal.aborted) {
          setCandidates([])
          setTotal(0)
          setError(
            caught instanceof Error
              ? caught.message
              : 'Unable to load candidates.',
          )
        }
      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false)
        }
      }
    }

    void loadCandidates()

    return () => {
      controller.abort()
    }
  }, [recruiterId, debouncedSearch, status, page])

  function handleRecruiterChange(nextRecruiterId: string): void {
    setRecruiterId(nextRecruiterId)
    setPage(1)
  }

  function handleSearchChange(nextSearch: string): void {
    setSearchInput(nextSearch)
    setPage(1)
  }

  function handleStatusChange(nextStatus: CandidateStatus | ''): void {
    setStatus(nextStatus)
    setPage(1)
  }

  return (
    <main className="dashboard">
      <header className="dashboard-header">
        <h1>TechForce Candidates</h1>
        <RecruiterSwitcher
          recruiters={RECRUITERS}
          selectedRecruiterId={recruiterId}
          onChange={handleRecruiterChange}
        />
      </header>

      <CandidateFilters
        search={searchInput}
        status={status}
        onSearchChange={handleSearchChange}
        onStatusChange={handleStatusChange}
      />

      {isLoading ? <p className="state">Loading candidates…</p> : null}
      {!isLoading && error !== null ? (
        <p className="state state-error">{error}</p>
      ) : null}
      {!isLoading && error === null && candidates.length === 0 ? (
        <p className="state">No candidates found.</p>
      ) : null}
      {!isLoading && error === null && candidates.length > 0 ? (
        <CandidateTable candidates={candidates} />
      ) : null}

      <Pagination
        page={page}
        pageSize={PAGE_SIZE}
        total={total}
        onPageChange={setPage}
      />
    </main>
  )
}

export default App
