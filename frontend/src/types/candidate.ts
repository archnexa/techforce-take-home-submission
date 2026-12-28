export type CandidateStatus = 'Active' | 'Screening' | 'Interviewing' | 'Withdrawn'

export type RegionCode = 'US-MW' | 'US-NE' | 'US-SE' | 'US-W' | 'PH-MNL' | 'CO-BOG'

export interface Candidate {
  candidate_id: string
  first_name: string
  last_name: string
  email: string
  phone: string | null
  region_code: RegionCode
  desired_role: string
  salary_expectation: number | null
  applied_date: string
  status: CandidateStatus
  source: string
  notes: string | null
  created_at: string
  updated_at: string
}

export interface CandidateListResponse {
  items: Candidate[]
  total: number
  page: number
  page_size: number
}

export interface CandidateQuery {
  search: string
  status: CandidateStatus | ''
  page: number
  pageSize: number
}

export interface RecruiterOption {
  recruiter_id: string
  full_name: string
}
