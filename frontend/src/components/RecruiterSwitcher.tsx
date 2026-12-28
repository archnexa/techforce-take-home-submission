import type { RecruiterOption } from '../types/candidate'

interface RecruiterSwitcherProps {
  recruiters: RecruiterOption[]
  selectedRecruiterId: string
  onChange: (recruiterId: string) => void
}

export function RecruiterSwitcher({
  recruiters,
  selectedRecruiterId,
  onChange,
}: RecruiterSwitcherProps) {
  return (
    <label className="field">
      Recruiter
      <select
        value={selectedRecruiterId}
        onChange={(event) => onChange(event.target.value)}
      >
        {recruiters.map((recruiter) => (
          <option key={recruiter.recruiter_id} value={recruiter.recruiter_id}>
            {recruiter.full_name} ({recruiter.recruiter_id})
          </option>
        ))}
      </select>
    </label>
  )
}
