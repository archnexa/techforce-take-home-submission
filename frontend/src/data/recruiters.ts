import type { RecruiterOption } from '../types/candidate'

/** Exact roster from recruiters.csv. Visibility is enforced by the API, not this list. */
export const RECRUITERS: RecruiterOption[] = [
  { recruiter_id: 'R-101', full_name: 'Dana Whitmore' },
  { recruiter_id: 'R-102', full_name: 'Caleb Nguyen' },
  { recruiter_id: 'R-103', full_name: 'Marisol Vega' },
  { recruiter_id: 'R-104', full_name: 'Jordan Blake' },
  { recruiter_id: 'R-105', full_name: 'Tessa Iqbal' },
]
