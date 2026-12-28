import type { Candidate } from '../types/candidate'

interface CandidateTableProps {
  candidates: Candidate[]
}

export function CandidateTable({ candidates }: CandidateTableProps) {
  return (
    <table className="candidate-table">
      <thead>
        <tr>
          <th>Name</th>
          <th>Email</th>
          <th>Region</th>
          <th>Role</th>
          <th>Status</th>
          <th>Applied date</th>
        </tr>
      </thead>
      <tbody>
        {candidates.map((candidate) => (
          <tr key={candidate.candidate_id}>
            <td>
              {candidate.first_name} {candidate.last_name}
            </td>
            <td>{candidate.email}</td>
            <td>{candidate.region_code}</td>
            <td>{candidate.desired_role}</td>
            <td>{candidate.status}</td>
            <td>{candidate.applied_date}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
