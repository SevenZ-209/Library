export interface LibraryPolicy {
  max_active_borrows: number;
  hold_hours: number;
  loan_days: number;
  max_renewals: number;
  renewal_days: number;
  fine_per_day: number;
  max_unpaid_fines: number;
  updated_date: string;
}
