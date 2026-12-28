import type { CandidateStatus } from '../types/candidate'

const STATUS_OPTIONS: CandidateStatus[] = [
  'Active',
  'Screening',
  'Interviewing',
  'Withdrawn',
]

interface CandidateFiltersProps {
  search: string
  status: CandidateStatus | ''
  onSearchChange: (value: string) => void
  onStatusChange: (value: CandidateStatus | '') => void
}

export function CandidateFilters({
  search,
  status,
  onSearchChange,
  onStatusChange,
}: CandidateFiltersProps) {
  return (
    <div className="filters">
      <label className="field">
        Search
        <input
          type="search"
          value={search}
          placeholder="Name, email, or role"
          onChange={(event) => onSearchChange(event.target.value)}
        />
      </label>
      <label className="field">
        Status
        <select
          value={status}
          onChange={(event) =>
            onStatusChange(event.target.value as CandidateStatus | '')
          }
        >
          <option value="">All statuses</option>
          {STATUS_OPTIONS.map((option) => (
            <option key={option} value={option}>
              {option}
            </option>
          ))}
        </select>
      </label>
    </div>
  )
}
